#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Convert a Jitendex-zh Yomitan dictionary folder into MDict MDX + MDD.

Project: E:\\MyStorage\\JapaneseDicts\\Jitendex-ZH
Source : jitendex-yomitan-zh Yomitan package (index.json + term_bank_*.json + media)
Output : <out_root>/<Title>/<Title>.mdx, <Title>.mdd, style.css, <Title>.css,
         ATTRIBUTION.md, HanaMinA-LICENSE.txt

Design notes (aligned with _fixtools WORKFLOW / mdxfix conventions):
  * Source folder is read-only.
  * One record per key; duplicate keys (same headword) are merged with
    <hr class="mdxfix-multi-article-sep"/> like mdxfix's converter does.
  * Reading (kana) keys are added: each entry is also stored under its
    reading when the reading is non-empty and differs from the term.
  * Yomitan cross-reference hrefs (?query=...) become cross-reader safe
    entry://<raw unicode> with named HTML entities only (rules mirrored from
    _fixtools/mdxfix/links.py). All targets in this data set are safe.
  * Images are rendered (pangloss 0.1.11 dropped every <img>) and all media
    files are packed into the MDD with backslash keys.
  * CSS is our own IE11-friendly adaptation of Jitendex's CC BY-SA 4.0
    stylesheet; no Yomitan GPL-3.0 CSS is embedded.
  * MDX header Description carries the full attribution text.

Usage:
  python tools/yomitan2mdx.py <yomitan_dir> <out_root> [--max-banks N] [--overwrite]
"""
import argparse
import collections
import contextlib
import functools
import html
import json
import os
import re
import shutil
import string
import sys
import tempfile
import time
import urllib.parse

from mdict_utils.writer import MDictWriter
from mdict_utils.base.writemdict import _MdxKeyBlock
import mdict_utils.writer as _writer_mod

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")

MULTI_ARTICLE_SEP = '<hr class="mdxfix-multi-article-sep"/>'
STYLE_LINK = '<link rel="stylesheet" type="text/css" href="style.css">'
ABOUT_KEY = "Jitendex-ZH 版权与署名"

# Cross-reader entry:// rules mirrored from _fixtools/mdxfix/links.py
UNSAFE_ENTRY_CHARS = frozenset("'#?%\\")
MAX_ENTRY_KEY_LEN = 256


def _u16len(s):
    return len(s.encode("utf-16-le")) // 2


class CompatMDictWriter(MDictWriter):
    """MDictWriter with two EBWin4 compatibility fixes for MDX key index:

    1. Keys are sorted in Unicode code point order (no locale.strxfrm).
       On Windows locale.strxfrm orders supplementary-plane characters by
       UTF-16 code units (before U+E000-U+FFFF BMP characters), while EBWin4
       compares them by code point, so keys containing non-BMP characters
       (e.g. 𠮟 U+20B9F) could not be found by EBWin4 exact search.
    2. Key block boundaries never fall between a key and a longer key that
       starts with it. EBWin4's key-block binary search mis-handles the case
       where a block tail key is a strict prefix of the searched key
       (e.g. block tail 対策 / target 対策チーム), returning 0 results.
    """

    def _build_offset_table(self, items):
        regex_strip = re.compile("[%s ]+" % string.punctuation)

        def mdict_cmp(item1, item2):
            key1 = item1["key"].lower()
            key2 = item2["key"].lower()
            if not self._is_mdd:
                key1 = regex_strip.sub("", key1)
                key2 = regex_strip.sub("", key2)
            # Unicode code point order (EBWin4-compatible; no locale.strxfrm)
            if key1 > key2:
                return 1
            elif key1 < key2:
                return -1
            if len(key1) > len(key2):
                return -1
            elif len(key1) < len(key2):
                return 1
            key1 = key1.rstrip(string.punctuation)
            key2 = key2.rstrip(string.punctuation)
            if key1 > key2:
                return -1
            elif key1 < key2:
                return 1
            return 0

        items.sort(key=functools.cmp_to_key(mdict_cmp))
        self._offset_table = []
        self._cmp_keys = []
        offset = 0
        for record in items:
            key = record["key"]
            key_enc = key.encode(self._python_encoding)
            key_null = (key + "\0").encode(self._python_encoding)
            key_len = len(key_enc) // self._encoding_length
            self._cmp_keys.append(
                regex_strip.sub("", key.lower()) if not self._is_mdd else key.lower())
            self._offset_table.append(_writer_mod._OffsetTableEntry(
                key0=record["key"], key=key_enc, key_null=key_null,
                key_len=key_len, offset=offset, record_pos=record["pos"],
                record_null=record["path"], record_size=record["size"],
                encoding=self._python_encoding, is_mdd=self._is_mdd))
            offset += record["size"]
        self._total_record_len = offset

    def _build_key_blocks(self):
        self._block_size = self._key_block_size
        table = self._offset_table
        raw_keys = [t.key0 for t in table]
        cmp_keys = getattr(self, "_cmp_keys", raw_keys)
        n = len(table)
        blocks = []
        start = 0
        cur_size = 0
        for ind in range(n + 1):
            t = table[ind] if ind < n else None
            if ind == 0:
                flush = False
            elif ind == n:
                flush = True
            elif cur_size + _MdxKeyBlock._len_block_entry(t) > self._block_size:
                # Do not end a block with a key that is a strict prefix of
                # the next key (EBWin4 block-boundary prefix defect).
                prev_raw, next_raw = raw_keys[ind - 1], raw_keys[ind]
                prev_cmp, next_cmp = cmp_keys[ind - 1], cmp_keys[ind]
                if (next_raw.startswith(prev_raw) or
                        (prev_cmp and next_cmp.startswith(prev_cmp))):
                    flush = False
                else:
                    flush = True
            else:
                flush = False
            if flush:
                blocks.append(_MdxKeyBlock(
                    table[start:ind], self._compression_type, self._version))
                cur_size = 0
                start = ind
            if t is not None:
                cur_size += _MdxKeyBlock._len_block_entry(t)
        self._key_blocks = blocks
        self._block_size = self._record_block_size

# Optional capsule/tooltip localization (loaded from the reviewed CSV table;
# disabled by default so the converter can also build the original text).
TRANSLATION = {"chips": {}, "entries": {}, "titles": {}, "old_char": None}

# Optional UI label / template / language-name localization.
UI_TRANSLATION = {"labels": {}, "langs": {}, "templates": {}}


def load_ui_translation_table(path):
    """Load reports/english_ui_translation_table.csv (reviewed mapping)."""
    import csv
    labels, langs, templates = {}, {}, {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            typ = (row.get("类型") or "").strip()
            en = row.get("英文原文") or ""
            zh = row.get("建议中文") or ""
            code = row.get("代码") or ""
            if not zh:
                continue
            if typ == "界面标签":
                labels[(code, en)] = zh
            elif typ == "语言名称":
                langs[code] = zh
            elif typ == "文本模板":
                templates[code] = (en, zh)
    UI_TRANSLATION.update(labels=labels, langs=langs, templates=templates)
    print("  UI translation table loaded: labels=%d langs=%d templates=%d"
          % (len(labels), len(langs), len(templates)), flush=True)


def _localize_lang_string(s):
    """Localize one lang-source string (handles ' & '-joined languages)."""
    if not UI_TRANSLATION["langs"] and not UI_TRANSLATION["templates"]:
        return html.escape(s, quote=False)
    langs = UI_TRANSLATION["langs"]
    tpl_quote = UI_TRANSLATION["templates"].get("lang-source-quote")
    tpl_sep = UI_TRANSLATION["templates"].get("lang-source-sep")
    sep_zh = tpl_sep[1] if tpl_sep else " & "
    out_parts = []
    for part in s.split(" & "):
        p = part.strip()
        lang, quote = p, None
        if ': "' in p and p.endswith('"'):
            lang, quote = p.split(': "', 1)
            quote = quote[:-1]
            lang = lang.strip()
        zh_lang = langs.get(lang, lang)
        if quote is not None:
            if tpl_quote:
                res = tpl_quote[1].replace("{语言}", zh_lang).replace("{引文}", quote)
            else:
                res = '%s：“%s”' % (zh_lang, quote)
        else:
            res = zh_lang
        out_parts.append(res)
    return html.escape(sep_zh.join(out_parts), quote=False)


def _localize_lang_content(c):
    """Render lang-source-content children, translating language strings."""
    if isinstance(c, str):
        return _localize_lang_string(c)
    if isinstance(c, list):
        return "".join(_localize_lang_content(x) for x in c)
    if isinstance(c, dict):
        return render_node(c)  # nested tag spans (e.g. wasei chip)
    return render_node(c)


def _translate_redirect_note(note):
    tpl = UI_TRANSLATION["templates"].get("redirect-note")
    if tpl and isinstance(note, str):
        en_tpl, zh_tpl = tpl
        prefix = en_tpl.split("{原词}")[0]
        if prefix and note.startswith(prefix):
            return zh_tpl.replace("{原词}", note[len(prefix):])
    return note


def load_translation_table(path):
    """Load reports/capsule_translation_table.csv (reviewed mapping)."""
    import csv
    chips, entries, titles = {}, {}, {}
    old_char = None
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            typ = (row.get("类型") or "").strip()
            en_tip = row.get("英文提示文字") or ""
            zh_tip = row.get("建议中文提示文字") or ""
            zh_txt = row.get("建议中文胶囊文字") or ""
            if not zh_tip and not zh_txt:
                continue  # untranslated / skipped row
            if typ == "正文胶囊":
                chips[en_tip] = (zh_txt or None, zh_tip or en_tip)
            elif typ == "词头胶囊":
                entries[row.get("英文胶囊文字", "")] = (
                    zh_txt or None, zh_tip or en_tip)
            elif typ.startswith("附加"):
                if "{旧字}" in en_tip and "{新字}" in en_tip:
                    pat = re.escape(en_tip)
                    pat = pat.replace(re.escape("{旧字}"), r"(?P<old>\S+)")
                    pat = pat.replace(re.escape("{新字}"), r"(?P<new>\S+)")
                    old_char = (re.compile(pat), zh_tip)
                elif zh_tip:
                    titles[en_tip] = zh_tip
    TRANSLATION.update(chips=chips, entries=entries, titles=titles,
                       old_char=old_char)
    print("  translation table loaded: chips=%d entries=%d titles=%d old_char=%s"
          % (len(chips), len(entries), len(titles), bool(old_char)), flush=True)


def is_unsafe_entry_target(key):
    if not key or len(key) > MAX_ENTRY_KEY_LEN:
        return True
    return any(ch in UNSAFE_ENTRY_CHARS or ord(ch) < 32 or ord(ch) == 127
               for ch in key)


def escape_href_attr(value):
    """Named entities only (GoldenDict's entry:// regex stops at '#')."""
    return (value.replace("&", "&amp;")
                 .replace('"', "&quot;")
                 .replace("<", "&lt;")
                 .replace(">", "&gt;"))


# --------------------------------------------------------------------------
# HTML rendering of Yomitan structured content
# --------------------------------------------------------------------------

def fmt_num(v):
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def render_href(href):
    if href.startswith("?query="):
        qs = urllib.parse.parse_qs(href[1:])
        target = qs.get("query", [""])[0]
        if target:
            if is_unsafe_entry_target(target):
                raise ValueError(
                    "unsafe entry:// target needs an @@@LINK alias: %r" % target)
            return "entry://" + escape_href_attr(target)
    return html.escape(href, quote=True)


def render_style(style):
    """Yomitan structured-content styles are objects (camelCase -> CSS)."""
    if isinstance(style, str):
        return style
    if not isinstance(style, dict):
        return ""
    parts = []
    for k, v in style.items():
        css_key = re.sub(r"([A-Z])", lambda m: "-" + m.group(1).lower(), k)
        if isinstance(v, str) and len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            val = v
        else:
            val = str(v)
        parts.append("%s:%s;" % (css_key, val))
    return "".join(parts)


def render_img(node):
    path = node.get("path") or node.get("src") or ""
    classes = ["gloss-image"]
    if node.get("background"):
        classes.append("gloss-image-bg")
    if node.get("appearance") == "monochrome":
        classes.append("gloss-image-mono")
    attrs = [
        'src="%s"' % html.escape(path, quote=True),
        'class="%s"' % " ".join(classes),
    ]
    alt = node.get("alt")
    if alt is not None:
        attrs.append('alt="%s"' % html.escape(str(alt), quote=True))
    units = node.get("sizeUnits") or "px"
    styles = []
    if node.get("width") is not None:
        styles.append("width:%s%s" % (fmt_num(node["width"]), units))
    if node.get("height") is not None:
        styles.append("height:%s%s" % (fmt_num(node["height"]), units))
    if styles:
        attrs.append('style="%s"' % ";".join(styles))
    return "<img " + " ".join(attrs) + ">"


def render_node(node):
    if node is None:
        return ""
    if isinstance(node, str):
        return html.escape(node, quote=False)
    if isinstance(node, (int, float)):
        return html.escape(str(node), quote=False)
    if isinstance(node, list):
        return "".join(render_node(x) for x in node)
    if not isinstance(node, dict):
        return html.escape(str(node), quote=False)
    tag = node.get("tag")
    if not tag:
        return render_node(node.get("content"))
    if tag == "img":
        return render_img(node)

    data = node.get("data") if isinstance(node.get("data"), dict) else {}
    dc = data.get("content") or ""
    is_chip = data.get("class") == "tag"
    orig_title = node.get("title")
    title_out = orig_title
    chip_text = None
    label_text = None
    if isinstance(orig_title, str):
        if is_chip and orig_title in TRANSLATION["chips"]:
            zh_txt, title_out = TRANSLATION["chips"][orig_title]
            if zh_txt:
                chip_text = zh_txt
        elif not is_chip:
            if orig_title in TRANSLATION["titles"]:
                title_out = TRANSLATION["titles"][orig_title]
            elif TRANSLATION["old_char"] is not None:
                pat, tpl = TRANSLATION["old_char"]
                title_out = pat.sub(
                    lambda m: tpl.replace("{旧字}", m.group("old"))
                                  .replace("{新字}", m.group("new")),
                    orig_title)
    if chip_text is None and isinstance(node.get("content"), str):
        zh_label = UI_TRANSLATION["labels"].get((dc, node["content"]))
        if zh_label:
            label_text = zh_label

    href = node.get("href")
    attrs = []
    href_rendered = None
    if tag == "a" and isinstance(href, str):
        href_rendered = render_href(href)
        # EBWin4's Form1.notify() starts with msg.Substring(0, 8); a bword
        # message "bword," + 1-character key has length 7 and throws there.
        # Emit a safe onclick with a trailing space (DoSearch trims it) before
        # href so EBWin4's own rewrite leaves a duplicate onclick that IE
        # ignores (first attribute wins). Other readers ignore onclick and
        # use href normally.
        if href_rendered.startswith("entry://"):
            raw_target = html.unescape(href_rendered[8:])
            if _u16len(raw_target) == 1:
                # Simple call only (IE treats window.external as falsy in
                # feature tests); other readers ignore the exception and
                # still follow href. Trailing space makes the message length
                # 8 so EBWin4's Substring(0, 8) succeeds; DoSearch trims it.
                js = ("window.external.notify('bword,%s ');" % raw_target)
                attrs.append('onclick="%s"' % escape_href_attr(js))
        # keep anchors minimal: <a href="..."> or <a href="..." lang="..">
        attrs.append('href="%s"' % href_rendered)
    if data:
        for k, v in data.items():
            if v is None:
                continue
            attrs.append('data-sc-%s="%s"' % (
                k, html.escape(str(v), quote=True)))
    if title_out is not None:
        attrs.append('title="%s"' % html.escape(str(title_out), quote=True))
    for k in ("lang", "alt"):
        if node.get(k) is not None:
            attrs.append('%s="%s"' % (k, html.escape(str(node[k]), quote=True)))
    if tag != "a" and isinstance(href, str):
        attrs.append('href="%s"' % (href_rendered or render_href(href)))
    if node.get("style"):
        attrs.append('style="%s"' % html.escape(
            render_style(node["style"]), quote=True))
    for src, dst in (("colSpan", "colspan"), ("rowSpan", "rowspan")):
        if node.get(src) is not None:
            attrs.append('%s="%s"' % (
                dst, html.escape(str(node[src]), quote=True)))
    attr_s = (" " + " ".join(attrs)) if attrs else ""
    if tag in ("br", "hr", "wbr"):
        return "<%s%s>" % (tag, attr_s)
    if chip_text is not None:
        inner = html.escape(chip_text, quote=False)
    elif label_text is not None:
        inner = html.escape(label_text, quote=False)
    elif dc == "lang-source-content" and (
            UI_TRANSLATION["langs"] or UI_TRANSLATION["templates"]):
        inner = _localize_lang_content(node.get("content"))
    else:
        inner = render_node(node.get("content"))
    return "<%s%s>%s</%s>" % (tag, attr_s, inner, tag)


def render_chips(def_tags, tag_info):
    # tag_info values are [category, order, description, level]
    tags = [t for t in (def_tags or "").split(" ") if t]
    if not tags:
        return ""
    ordered = sorted(
        tags,
        key=lambda t: tag_info[t][1] if t in tag_info and len(tag_info[t]) > 1
        else 999)
    chips = []
    for t in ordered:
        info = tag_info.get(t)
        disp_en = t.replace("\xa0", " ")
        disp = disp_en
        desc = str(info[2]) if info and len(info) > 2 else ""
        tr = TRANSLATION["entries"].get(disp_en)
        if tr:
            if tr[0]:
                disp = tr[0]
            if tr[1]:
                desc = tr[1]
        disp = html.escape(disp, quote=True)
        if info:
            cat = html.escape(str(info[0]), quote=True)
            desc = html.escape(desc, quote=True)
            chips.append('<span class="entry-tag" data-category="%s" '
                         'title="%s">%s</span>' % (cat, desc, disp))
        else:
            if desc:
                chips.append('<span class="entry-tag" title="%s">%s</span>'
                             % (html.escape(desc, quote=True), disp))
            else:
                chips.append('<span class="entry-tag">%s</span>' % disp)
    return '<div class="entry-tags">' + "".join(chips) + "</div>"


def render_entry(entry, tag_info):
    term = entry[0]
    reading = entry[1] if len(entry) > 1 else ""
    def_tags = entry[2] if len(entry) > 2 else ""
    glossary = entry[5] if len(entry) > 5 else []

    term_html = html.escape(term, quote=False)
    if reading and reading != term:
        head = "<ruby>%s<rt>%s</rt></ruby>" % (
            term_html, html.escape(reading, quote=False))
    else:
        head = term_html

    parts = [
        STYLE_LINK,
        '<div class="entry">',
        '<div class="headword">%s</div>' % head,
    ]
    chips = render_chips(def_tags, tag_info)
    if chips:
        parts.append(chips)

    item_html = []
    for it in glossary:
        if isinstance(it, dict) and it.get("type") == "structured-content":
            item_html.append(render_node(it.get("content")))
        elif isinstance(it, list):
            target = str(it[0]) if len(it) > 0 else ""
            notes = it[1] if len(it) > 1 else []
            if isinstance(notes, str):
                notes = [notes]
            note_html = "".join(
                '<span class="redirect-note">: %s</span>'
                % html.escape(_translate_redirect_note(str(n)), quote=False)
                for n in notes if n)
            item_html.append(
                '<div><b>%s</b>%s</div>'
                % (html.escape(target, quote=False), note_html))
        elif isinstance(it, str):
            item_html.append('<div>%s</div>' % html.escape(it, quote=False))
        elif isinstance(it, dict) and "content" in it:
            item_html.append(render_node(it.get("content")))

    if len(item_html) == 1:
        body = item_html[0]
    elif item_html:
        body = ('<ol class="definition-items">'
                + "".join('<li class="definition-item">%s</li>' % h
                          for h in item_html)
                + "</ol>")
    else:
        body = ""
    parts.append(body)
    parts.append("</div>")
    return "".join(parts)


def markdown_to_html(md_text):
    """Minimal Markdown renderer for the attribution/about page."""
    out = []
    state = {"list": False}
    para = []

    def inline(s):
        s = html.escape(s, quote=False)
        s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
        s = re.sub(r"(https?://[^\s<）)]+)", r'<a href="\1">\1</a>', s)
        return s

    def flush_para():
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>")
            del para[:]

    def close_list():
        if state["list"]:
            out.append("</ul>")
            state["list"] = False

    for line in md_text.splitlines():
        s = line.rstrip()
        if not s.strip():
            flush_para()
            close_list()
            continue
        stripped = s.lstrip()
        if stripped.startswith("- "):
            flush_para()
            if not state["list"]:
                out.append("<ul>")
                state["list"] = True
            out.append("<li>" + inline(stripped[2:]) + "</li>")
            continue
        if s.startswith(" ") and state["list"]:
            # continuation line of the previous list item
            out[-1] = out[-1][:-5] + " " + inline(stripped) + "</li>"
            continue
        close_list()
        m = re.match(r"^(#{1,6})\s+(.*)$", s)
        if m:
            flush_para()
            level = min(6, len(m.group(1)) + 1)
            out.append("<h%d>%s</h%d>" % (level, inline(m.group(2)), level))
            continue
        para.append(s.strip())
    flush_para()
    close_list()
    return "\n".join(out)


def render_about_entry(about_md):
    return (STYLE_LINK
            + '<div class="entry about"><div class="headword">%s</div>'
              % html.escape(ABOUT_KEY, quote=False)
            + markdown_to_html(about_md)
            + "</div>")


# --------------------------------------------------------------------------
# Writing MDX / MDD
# --------------------------------------------------------------------------

@contextlib.contextmanager
def _fast_mdd_writer():
    """Read MDD record slices directly (adapted from _fixtools/mdxfix/mdd.py).

    mdict_utils' writer re-reads the whole blob for every MDD item; serve
    pos/size slices from an open handle instead.
    """
    original = _writer_mod.get_record_null
    handles = {}

    def fast_get_record_null(mdict_file, key, pos, size, encoding, is_mdd):
        if not is_mdd:
            return original(mdict_file, key, pos, size, encoding, is_mdd)
        fh = handles.get(mdict_file)
        if fh is None:
            fh = open(mdict_file, "rb")
            handles[mdict_file] = fh
        fh.seek(pos)
        return fh.read(size)

    _writer_mod.get_record_null = fast_get_record_null
    try:
        yield
    finally:
        _writer_mod.get_record_null = original
        for fh in handles.values():
            try:
                fh.close()
            except OSError:
                pass


def write_mdd(path, pairs, title="", description=""):
    tmpdir = tempfile.mkdtemp(prefix="y2m-mdd-")
    try:
        blob = os.path.join(tmpdir, "records.bin")
        items = []
        with open(blob, "wb") as f:
            for key, value in pairs:
                pos = f.tell()
                f.write(value)
                items.append({"key": key, "pos": pos, "path": blob,
                              "size": len(value)})
        w = MDictWriter(items, title=title, description=description,
                        encoding="UTF-16", version="2.0",
                        key_size=128 * 1024, record_size=512 * 1024,
                        is_mdd=True)
        with _fast_mdd_writer():
            with open(path, "wb") as f:
                w.write(f)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def write_mdx(path, records, title, description,
              key_size=128 * 1024, record_size=512 * 1024):
    tmpdir = tempfile.mkdtemp(prefix="y2m-mdx-")
    try:
        blob = os.path.join(tmpdir, "records.bin")
        items = []
        with open(blob, "wb") as f:
            for k, v in records.items():
                vb = v.encode("utf-8")
                pos = f.tell()
                f.write(vb)
                f.write(b"\0")
                items.append({"key": k, "pos": pos, "path": blob,
                              "size": len(vb) + 1})
        writer = CompatMDictWriter(items, title=title, description=description,
                                   encoding="UTF-8", version="2.0",
                                   key_size=key_size, record_size=record_size)
        with open(path, "wb") as f:
            writer.write(f)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


# --------------------------------------------------------------------------
# Main conversion
# --------------------------------------------------------------------------

def sanitize_title(title):
    """Make a Windows-safe dictionary title (mirrors mdxfix rename rules)."""
    repl = {"\\": "＼", "/": "／", ":": "：", "*": "＊", "?": "？",
            '"': "＂", "<": "＜", ">": "＞", "|": "｜"}
    s = "".join(repl.get(ch, ch) for ch in title
                if ord(ch) >= 32 and ord(ch) != 127)
    s = re.sub(r"\s+", " ", s).strip().strip(".").strip()
    if s.upper().split(".")[0] in {"CON", "PRN", "AUX", "NUL"} or \
            re.match(r"^(COM|LPT)[1-9]$", s.upper()):
        s = "_" + s
    return s[:120] or "dictionary"


def _wrap_latin(text, width=78, cont="", first=""):
    words = text.split(" ")
    lines = []
    cur = ""
    prefix = first
    for w in words:
        cand = w if not cur else cur + " " + w
        if cur and len(prefix) + len(cand) > width:
            lines.append(prefix + cur)
            prefix = cont
            cur = w
        else:
            cur = cand
    if cur or not lines:
        lines.append(prefix + cur)
    return lines


def _format_prose(text):
    """Insert line breaks for readability without altering the wording."""
    paras = []
    for para in re.split(r"\n+", text.strip()):
        para = para.strip()
        if not para:
            continue
        lines = []
        if re.search(r"[぀-ヿ一-鿿]", para):
            # Chinese/Japanese paragraph: one sentence per line
            for sent in re.findall(r"[^。！？]+[。！？]?", para):
                sent = sent.strip()
                if sent:
                    lines.append(sent)
        else:
            # English paragraph: sentence breaks + word wrap
            for sent in re.split(r"(?<=[.!?])\s+(?=[A-Z(])", para):
                lines.extend(_wrap_latin(sent.strip(), 78))
        if lines:
            paras.append("\n".join(lines))
    return "\n\n".join(paras)


def _format_attribution(attrib):
    lines = []
    for raw in attrib.split("\n"):
        s = raw.strip()
        if not s:
            continue
        if s.startswith("• "):
            wrapped = _wrap_latin(s[2:].strip(), 74, cont="  ", first="• ")
            lines.extend(wrapped)
        else:
            for sent in re.split(r"(?<=[.!?])\s+(?=[A-Z(])", s):
                sent = sent.strip()
                if sent:
                    lines.extend(_wrap_latin(sent, 78))
    return "\n".join(lines)


def _format_extra(extra):
    lines = []
    for raw in extra.split("\n"):
        s = raw.strip()
        if not s:
            continue
        if "；" in s:
            for part in re.split(r"(?<=；)", s):
                if part.strip():
                    lines.append(part.strip())
        elif re.search(r"[一-鿿]", s):
            for sent in re.findall(r"[^。！？]+[。！？]?", s):
                if sent.strip():
                    lines.append(sent.strip())
        else:
            lines.extend(_wrap_latin(s, 78))
    return "\n".join(lines)


def build_description(index, extra_attrib):
    desc = _format_prose(index.get("description") or "")
    attrib = _format_attribution(index.get("attribution") or "")
    extra = _format_extra(extra_attrib)
    pieces = [p for p in (desc, attrib, extra) if p]
    return "\n\n".join(pieces)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("yomitan_dir")
    ap.add_argument("out_root")
    ap.add_argument("--max-banks", type=int, default=0,
                    help="convert only the first N term banks (smoke test)")
    ap.add_argument("--overwrite", action="store_true",
                    help="overwrite files in an existing output directory")
    ap.add_argument("--translation-table", default="",
                    help="reviewed capsule/tooltip Chinese mapping CSV "
                         "(tools/data/capsule_translation_table.csv)")
    ap.add_argument("--ui-translation-table", default="",
                    help="reviewed UI labels/templates/language names CSV "
                         "(tools/data/english_ui_translation_table.csv)")
    args = ap.parse_args(argv)

    if args.translation_table:
        load_translation_table(args.translation_table)
    if args.ui_translation_table:
        load_ui_translation_table(args.ui_translation_table)

    t0 = time.time()
    src = os.path.abspath(args.yomitan_dir)
    with open(os.path.join(src, "index.json"), encoding="utf-8") as f:
        index = json.load(f)
    title = index.get("title") or "Jitendex"
    safe_title = sanitize_title(title)

    # tag bank metadata: raw name -> [category, order, description, level]
    tag_info = {}
    for name in sorted(os.listdir(src)):
        if re.match(r"^tag_bank_\d+\.json$", name):
            with open(os.path.join(src, name), encoding="utf-8") as f:
                for row in json.load(f):
                    if isinstance(row, list) and len(row) >= 4:
                        tag_info[row[0]] = row[1:]

    banks = sorted(
        (n for n in os.listdir(src) if re.match(r"^term_bank_\d+\.json$", n)),
        key=lambda n: int(re.search(r"(\d+)", n).group(1)))
    if args.max_banks:
        banks = banks[:args.max_banks]

    # records: key -> list of HTML parts (shared string objects)
    records = collections.defaultdict(list)
    term_entry_count = collections.Counter()
    reading_keys_all = set()
    stats = collections.Counter()
    for i, bank in enumerate(banks):
        with open(os.path.join(src, bank), encoding="utf-8") as f:
            data = json.load(f)
        for e in data:
            stats["entries_in"] += 1
            term = e[0]
            reading = e[1] if len(e) > 1 else ""
            h = render_entry(e, tag_info)
            records[term].append(h)
            term_entry_count[term] += 1
            if reading and reading != term:
                records[reading].append(h)
                reading_keys_all.add(reading)
                stats["reading_copies"] += 1
        if (i + 1) % 25 == 0 or i + 1 == len(banks):
            print("  read %d/%d banks, entries=%d keys=%d (%.1fs)"
                  % (i + 1, len(banks), stats["entries_in"], len(records),
                     time.time() - t0), flush=True)

    # Merge per-key parts into a single record
    merged = {}
    term_keys = set(term_entry_count)
    for k, parts in records.items():
        if len(parts) == 1:
            merged[k] = parts[0]
        else:
            merged[k] = MULTI_ARTICLE_SEP.join(parts)
            stats["merged_keys"] += 1
            stats["merged_extra_records"] += len(parts) - 1
    stats["unique_term_keys"] = len(term_keys)
    stats["reading_keys_new"] = len(reading_keys_all - term_keys)
    stats["reading_keys_existing"] = len(reading_keys_all & term_keys)
    print("  built %d unique keys (term keys=%d, new reading keys=%d, "
          "reading keys already terms=%d)"
          % (len(merged), len(term_keys), stats["reading_keys_new"],
             stats["reading_keys_existing"]), flush=True)

    # Attribution / about entry + description
    with open(os.path.join(ASSETS, "ATTRIBUTION.md"), encoding="utf-8") as f:
        about_md = f.read()
    about_md += ("\n\n- 转换构建时间：%s\n- 源词典包：%s\n"
                 % (time.strftime("%Y-%m-%d"), os.path.basename(src)))
    if ABOUT_KEY in merged:
        raise RuntimeError("about key collides with an existing headword")
    merged[ABOUT_KEY] = render_about_entry(about_md)

    extra_attrib = (
        "历史词频来自 Jiten Global 26-09-19 / CC BY-SA 4.0。\n"
        "Example pronunciation audio: Kanji alive project (CC BY 4.0).\n"
        "Furigana position data: JmdictFurigana project (CC BY-SA).\n"
        "中文版仓库：https://github.com/greyindex/jitendex-yomitan-zh/\n"
        "MDX 格式转换版沿用原许可 CC BY-SA 4.0；完整署名见随附 ATTRIBUTION.md "
        "及词典内“%s”词条。" % ABOUT_KEY)
    description = build_description(index, extra_attrib)

    # Output dir
    out_root = os.path.abspath(args.out_root)
    out_dir = os.path.join(out_root, safe_title)
    if os.path.isdir(out_dir) and os.listdir(out_dir) and not args.overwrite:
        print("ERROR: output directory exists and is not empty: %s"
              % out_dir, file=sys.stderr)
        return 2
    os.makedirs(out_dir, exist_ok=True)

    mdx_path = os.path.join(out_dir, safe_title + ".mdx")
    mdd_path = os.path.join(out_dir, safe_title + ".mdd")
    print("  writing MDX -> %s" % mdx_path, flush=True)
    write_mdx(mdx_path, merged, title, description)
    stats["mdx_bytes"] = os.path.getsize(mdx_path)

    # MDD: style.css + all media under jitendex/ (except LICENSE)
    with open(os.path.join(ASSETS, "style.css"), "rb") as f:
        css_bytes = f.read()
    with open(os.path.join(out_dir, "style.css"), "wb") as f:
        f.write(css_bytes)
    with open(os.path.join(out_dir, safe_title + ".css"), "wb") as f:
        f.write(css_bytes)
    with open(os.path.join(out_dir, "ATTRIBUTION.md"), "w",
              encoding="utf-8", newline="\n") as f:
        f.write(about_md)

    media_root = os.path.join(src, "jitendex")
    pairs = [("\\style.css", css_bytes)]
    missing_media = []
    referenced = set()
    for k, v in merged.items():
        if v is about_md:
            continue
        for m in re.finditer(r'<img\b[^>]*?\bsrc="([^"]+)"', v):
            referenced.add(html.unescape(m.group(1)))
    for dirpath, _dirs, files in os.walk(media_root):
        for fn in sorted(files):
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, src).replace(os.sep, "/")
            if rel == "jitendex/HanaMinA/LICENSE":
                continue
            key = "\\" + rel.replace("/", "\\")
            with open(full, "rb") as f:
                pairs.append((key, f.read()))
    pairs.sort(key=lambda kv: kv[0])
    mdd_keys = {k[1:].replace("\\", "/") for k, _ in pairs}
    missing_media = sorted(r for r in referenced if r not in mdd_keys)
    if missing_media:
        print("ERROR: referenced media missing from MDD: %s" % missing_media,
              file=sys.stderr)
        return 3
    print("  writing MDD (%d entries) -> %s" % (len(pairs), mdd_path),
          flush=True)
    write_mdd(mdd_path, pairs, title=title, description="resources")
    stats["mdd_bytes"] = os.path.getsize(mdd_path)
    stats["mdd_entries"] = len(pairs)
    stats["img_refs"] = sum(
        v.count("<img ") for v in merged.values())

    lic = os.path.join(media_root, "HanaMinA", "LICENSE")
    if os.path.exists(lic):
        shutil.copyfile(lic, os.path.join(out_dir, "HanaMinA-LICENSE.txt"))

    stats["keys_total"] = len(merged)
    stats["elapsed_s"] = round(time.time() - t0, 1)
    print("=== conversion report ===")
    for k in sorted(stats):
        print("  %s: %s" % (k, stats[k]))
    print("  output: %s" % out_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
