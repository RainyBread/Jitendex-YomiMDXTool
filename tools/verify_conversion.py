#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verify the yomitan -> MDX conversion against the source Yomitan package.

Usage:
  python tools/verify_conversion.py <yomitan_dir> <mdx_dir> [--sample 300]

Exits non-zero on any failed check; prints a summary report.
"""
import argparse
import collections
import hashlib
import html
import json
import os
import random
import re
import sys

from mdict_utils.base.readmdict import MDX, MDD

ABOUT_KEY = "Jitendex-ZH 版权与署名"
STYLE_LINK = '<link rel="stylesheet" type="text/css" href="style.css">'
SPOT = [("たべる", "食べる"), ("にほんご", "日本語"), ("しめかす", "〆粕"),
        ("アルキメデスのらせん", "アルキメデスの螺線"), ("どう", "道")]
UNSAFE = frozenset("'#?%\\")


def walk_nodes(o, fn):
    if isinstance(o, dict):
        fn(o)
        for v in o.values():
            walk_nodes(v, fn)
    elif isinstance(o, list):
        for v in o:
            walk_nodes(v, fn)


def strip_tags(s):
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\s+", " ", html.unescape(s))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("yomitan_dir")
    ap.add_argument("mdx_dir")
    ap.add_argument("--sample", type=int, default=300)
    ap.add_argument("--translation-table", default="",
                    help="reviewed capsule/tooltip mapping CSV; when given, "
                         "also verify localization was applied")
    ap.add_argument("--ui-translation-table", default="",
                    help="reviewed UI labels/templates/language names CSV")
    args = ap.parse_args(argv)
    ui_loc = None
    if args.ui_translation_table:
        import csv as _csv
        urows = list(_csv.DictReader(open(args.ui_translation_table,
                                          encoding="utf-8-sig")))
        ui_loc = {
            "labels": [(r["代码"], r["英文原文"], r["建议中文"]) for r in urows
                       if r["类型"] == "界面标签"],
            "templates": {r["代码"]: (r["英文原文"], r["建议中文"])
                          for r in urows if r["类型"] == "文本模板"},
            "langs": {r["英文原文"]: r["建议中文"] for r in urows
                      if r["类型"] == "语言名称"},
        }
    loc = None
    if args.translation_table:
        import csv as _csv
        rows = list(_csv.DictReader(open(args.translation_table,
                                         encoding="utf-8-sig")))
        loc = {
            "content_zh_tips": {r["建议中文提示文字"] for r in rows
                                if r["类型"] == "正文胶囊"},
            "content_old_tips": {r["英文提示文字"] for r in rows
                                 if r["类型"] == "正文胶囊"},
            "entry_zh_tips": {r["建议中文提示文字"] for r in rows
                              if r["类型"] == "词头胶囊"},
            "entry_old_tips": {r["英文提示文字"] for r in rows
                               if r["类型"] == "词头胶囊"},
            "other_old_tips": {r["英文提示文字"] for r in rows
                               if r["类型"].startswith("附加")
                               and "{旧字}" not in r["英文提示文字"]},
        }
    src = os.path.abspath(args.yomitan_dir)
    mdx_dir = os.path.abspath(args.mdx_dir)
    failures = []

    def check(name, cond, detail=""):
        status = "PASS" if cond else "FAIL"
        print("[%s] %s%s" % (status, name, (" - " + detail) if detail else ""))
        if not cond:
            failures.append(name)

    with open(os.path.join(src, "index.json"), encoding="utf-8") as f:
        index = json.load(f)
    title = index["title"]
    mdx_files = [f for f in os.listdir(mdx_dir) if f.lower().endswith(".mdx")]
    mdd_files = [f for f in os.listdir(mdx_dir) if f.lower().endswith(".mdd")]
    check("single mdx/mdd pair in output dir",
          len(mdx_files) == 1 and len(mdd_files) == 1 and
          os.path.splitext(mdx_files[0])[0] == os.path.splitext(mdd_files[0])[0],
          "%s / %s" % (mdx_files, mdd_files))
    mdx_path = os.path.join(mdx_dir, mdx_files[0])
    mdd_path = os.path.join(mdx_dir, mdd_files[0])
    stem = os.path.splitext(mdx_files[0])[0]
    check("mdx stem equals Title", stem == title, stem)

    # ---- source pass: expected counts + samples ---------------------------
    random.seed(7)
    banks = sorted(
        (n for n in os.listdir(src) if re.match(r"^term_bank_\d+\.json$", n)),
        key=lambda n: int(re.search(r"(\d+)", n).group(1)))
    sampled_banks = set(random.sample(range(len(banks)),
                                      min(20, len(banks))))
    terms = set()
    readings = set()
    exp = collections.Counter()
    img_entries = []
    sample_entries = []
    for bi, bank in enumerate(banks):
        with open(os.path.join(src, bank), encoding="utf-8") as f:
            data = json.load(f)
        take_sample = bi in sampled_banks
        for ei, e in enumerate(data):
            term = e[0]
            reading = e[1] if len(e) > 1 else ""
            terms.add(term)
            dup = 1
            if reading and reading != term:
                readings.add(reading)
                dup = 2
            exp["entries_in"] += 1
            imgs = []
            q = 0
            a_ext = 0
            ruby = 0
            tags = collections.Counter()
            texts = []

            def fn(node):
                nonlocal q, a_ext, ruby
                tag = node.get("tag")
                if not tag:
                    return
                if tag == "img":
                    imgs.append((node.get("path"), node.get("alt")))
                elif tag == "a":
                    h = node.get("href", "")
                    if isinstance(h, str) and h.startswith("?query="):
                        q += 1
                    elif isinstance(h, str) and h.startswith(("http://", "https://")):
                        a_ext += 1
                elif tag == "ruby":
                    ruby += 1
                if tag in ("div", "span", "li", "ul", "ol", "table", "tr",
                           "th", "td", "ruby", "rt", "a"):
                    tags[tag] += 1
                c = node.get("content")
                ndata = node.get("data") if isinstance(node.get("data"), dict) else {}
                is_chip_node = ndata.get("class") == "tag"
                ndc = ndata.get("content", "")
                skip_ui_text = ui_loc is not None and (
                    ndc.endswith("-label") or ndc == "reference-label" or
                    ndc == "lang-source-content")
                if isinstance(c, str) and c.strip() and not is_chip_node \
                        and not skip_ui_text:
                    texts.append(c)

            for sc in e[5]:
                if isinstance(sc, dict) and sc.get("type") == "structured-content":
                    walk_nodes(sc.get("content"), fn)
                elif isinstance(sc, list) and sc:
                    texts.append(str(sc[0]))
                    if len(sc) > 1 and isinstance(sc[1], list):
                        for x in sc[1]:
                            if not x:
                                continue
                            sx = str(x)
                            if ui_loc is not None and sx.startswith("redirected from "):
                                continue
                            texts.append(sx)
            exp["img"] += dup * len(imgs)
            exp["a"] += dup * tags["a"]
            exp["entry_href"] += dup * q
            exp["ext_href"] += dup * a_ext
            for t in ("table", "tr", "th", "td", "ul", "ruby", "rt"):
                exp[t] += dup * tags[t]
            if reading and reading != term:
                exp["ruby"] += dup * 1  # headword ruby
                exp["rt"] += dup * 1
            if imgs:
                img_entries.append((term, imgs))
            if take_sample and ei % max(1, len(data) // 15) == 0:
                sample_entries.append((term, texts))
    expected_keys = terms | readings | {ABOUT_KEY}
    spot_keys = {rk for rk, _ in SPOT}
    sample_terms = {t for t, _ in sample_entries}
    img_terms = {t for t, _ in img_entries}

    # ---- read MDX ---------------------------------------------------------
    m = MDX(mdx_path)
    header = {k.decode(): v.decode("utf-8", "replace")
              for k, v in m.header.items()}
    check("MDX Title matches index.json", header.get("Title") == title,
          header.get("Title", ""))
    desc = header.get("Description", "")
    missing_attr = [s for s in ("Stephen Kraus",
                                "Creative Commons Attribution-ShareAlike",
                                "JMdict", "Tatoeba", "Kanji alive",
                                "JmdictFurigana", "Jiten Global",
                                "CC BY-SA 4.0", "greyindex")
                    if s not in desc]
    check("Description carries attribution", not missing_attr,
          "missing=%s" % missing_attr)
    check("Encoding=UTF-8, version 2.0",
          header.get("Encoding") == "UTF-8" and
          header.get("GeneratedByEngineVersion") == "2.0")

    obsk = collections.Counter()
    out = collections.Counter()
    keyset = set()
    bad_href = collections.Counter()
    unsafe_href = 0
    link_missing = 0
    html_by_key = {}
    spot_html = {}
    records = 0
    for k, v in m.items():
        records += 1
        ks = k.decode("utf-8")
        keyset.add(ks)
        obsk[ks] += 1
        s = v.decode("utf-8", "replace")
        if ks in sample_terms or ks in img_terms or ks in spot_keys:
            html_by_key[ks] = s
        if ks in spot_keys:
            spot_html[ks] = s
        if ks == ABOUT_KEY:
            continue
        if not s.startswith(STYLE_LINK):
            link_missing += 1
        out["img"] += s.count("<img ")
        out["a"] += s.count("<a ")
        out["ruby"] += s.count("<ruby")
        out["query_leftover"] += s.count("?query=")
        for am in re.finditer(r"<a\b([^>]*)>", s):
            aattrs = am.group(1)
            hm = re.search(r'href="entry://([^"]*)"', aattrs)
            if not hm:
                continue
            tgt = html.unescape(hm.group(1).split("#", 1)[0])
            if len(tgt.encode("utf-16-le")) // 2 == 1:
                out["short_links"] += 1
                marker = "window.external.notify('bword,%s ')" % tgt
                if marker not in aattrs:
                    out["short_unfixed"] += 1
        if loc is not None:
            for mm in re.finditer(r'<span[^>]*data-sc-class="tag"[^>]*'
                                  r'title="([^"]*)"[^>]*>([^<]*)</span>', s):
                out["chip_spans"] += 1
                if mm.group(1) not in loc["content_zh_tips"]:
                    out["chip_old_tip"] += 1
            for mm in re.finditer(r'<span class="entry-tag"[^>]*'
                                  r'title="([^"]*)"[^>]*>([^<]*)</span>', s):
                out["entry_tag_spans"] += 1
                if mm.group(1) not in loc["entry_zh_tips"]:
                    out["entry_old_tip"] += 1
            for tip in loc["other_old_tips"]:
                if 'title="%s"' % html.escape(tip, quote=True) in s:
                    out["other_old_tip"] += 1
            if " is the old character form of " in s:
                out["old_char_en"] += 1
        if ui_loc is not None:
            for dc, en, zh in ui_loc["labels"]:
                pat_old = r'data-sc-content="%s"[^>]*>%s<' % (
                    re.escape(dc), re.escape(html.escape(en, quote=False)))
                out["label_old"] += len(re.findall(pat_old, s))
                pat_new = r'data-sc-content="%s"[^>]*>%s<' % (
                    re.escape(dc), re.escape(html.escape(zh, quote=False)))
                if re.search(pat_new, s):
                    out["label_new_kinds_" + dc + "_" + zh] += 1
            tpl_red = ui_loc["templates"].get("redirect-note")
            if tpl_red:
                out["redirect_old"] += s.count(tpl_red[0].split("{原词}")[0])
                out["redirect_new"] += s.count(tpl_red[1].split("{原词}")[0])
            for mm in re.finditer(
                    r'<div[^>]*data-sc-content="lang-source-content"[^>]*>'
                    r'(.*?)</div>', s, flags=re.S):
                out["lang_divs"] += 1
                txt = re.sub(r"<[^>]+>", "", html.unescape(mm.group(1))).strip()
                for lang_en in ui_loc["langs"]:
                    if txt == lang_en or txt.startswith(lang_en + ": ") or \
                            txt.startswith(lang_en + "："):
                        out["lang_old"] += 1
                        break
        for tag in ("table", "tr", "th", "td", "ul", "rt"):
            out[tag] += s.count("<" + tag)
        for h in re.findall(r'href="([^"]*)"', s):
            if h.startswith("entry://"):
                out["entry_href"] += 1
                target = html.unescape(h[8:].split("#", 1)[0])
                if not target or any(ch in UNSAFE or ord(ch) < 32 for ch in target):
                    unsafe_href += 1
                bad_href[target] += 1
            elif h.startswith(("http://", "https://")):
                out["ext_href"] += 1
            elif h.startswith("style.css"):
                pass
            else:
                bad_href["UNEXPECTED:" + h[:60]] += 1
    dups = sum(1 for c in obsk.values() if c > 1)
    check("no duplicate keys (mdxfix dup=0)", dups == 0,
          "records=%d unique=%d" % (records, len(keyset)))
    check("key set equals source terms + reading keys + about",
          keyset == expected_keys,
          "records=%d expected=%d missing=%d extra=%d" % (
              records, len(expected_keys), len(expected_keys - keyset),
              len(keyset - expected_keys)))
    missing_targets = {t: c for t, c in bad_href.items() if t not in keyset}
    check("all entry:// targets exist (mdxfix href_miss=0)",
          not missing_targets,
          "checked=%d missing=%d sample=%s" % (
              sum(bad_href.values()), len(missing_targets),
              list(missing_targets)[:5]))
    check("no unsafe entry:// targets (mdxfix unsafe_href=0)",
          unsafe_href == 0, "unsafe=%d" % unsafe_href)
    check("no leftover ?query= links", out["query_leftover"] == 0,
          "leftover=%d" % out["query_leftover"])
    check("every record links style.css", link_missing == 0,
          "missing link=%d" % link_missing)
    diff = []
    for k in ("img", "a", "ruby", "entry_href", "ext_href", "table", "tr",
              "th", "td", "ul", "rt"):
        if out[k] != exp[k]:
            diff.append("%s out=%d exp=%d" % (k, out[k], exp[k]))
    check("tag/link/image counts equal source x copies", not diff,
          "; ".join(diff) or
          "img=%d a=%d ruby=%d entry_href=%d ext_href=%d" % (
              out["img"], out["a"], out["ruby"], out["entry_href"],
              out["ext_href"]))

    # ---- sample text + image checks ---------------------------------------
    bad_text = []
    for term, texts in sample_entries:
        s = html_by_key.get(term)
        if s is None:
            bad_text.append((term, "missing key"))
            continue
        plain = strip_tags(s)
        for tx in texts:
            tn = re.sub(r"\s+", " ", html.unescape(tx)).strip()
            if tn and tn not in plain:
                bad_text.append((term, tn[:40]))
                break
    check("sample text preservation (%d entries)" % len(sample_entries),
          not bad_text, "failures=%d %s" % (len(bad_text), bad_text[:3]))

    bad_img = []
    for term, imgs in img_entries:
        s = html_by_key.get(term)
        if s is None:
            bad_img.append((term, "missing key"))
            continue
        for path, alt in imgs:
            if ('src="%s"' % path) not in s:
                bad_img.append((term, path))
            elif alt and ('alt="%s"' % html.escape(str(alt), quote=True)) not in s:
                bad_img.append((term, "alt:" + str(alt)))
    check("all %d image entries rendered with src/alt" % len(img_entries),
          not bad_img, "failures=%d %s" % (len(bad_img), bad_img[:3]))

    # ---- reading keys spot checks -----------------------------------------
    bad_spot = []
    for rk, term in SPOT:
        s = spot_html.get(rk)
        if s is None:
            bad_spot.append(rk + ":key missing")
        elif term not in html.unescape(strip_tags(s)):
            bad_spot.append("%s lacks %s" % (rk, term))
    check("reading keys resolve (たべる→食べる, にほんご→日本語, "
          "しめかす→〆粕, どう→道)", not bad_spot, "fail=%s" % bad_spot)
    hana = html_by_key.get("しめかす", "")
    check("HanaMinA glyph image rendered (しめかす 乄)",
          "jitendex/HanaMinA/04e44.svg" in hana and 'alt="乄"' in hana)

    # ---- MDD checks --------------------------------------------------------
    mdd = MDD(mdd_path)
    md = {}
    media_root = os.path.join(src, "jitendex")
    for dirpath, _dirs, files in os.walk(media_root):
        for fn in files:
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, src).replace(os.sep, "/")
            if rel == "jitendex/HanaMinA/LICENSE":
                continue
            md["\\" + rel.replace("/", "\\")] = full
    mdd_keys_list = [k.decode("utf-8", "replace") for k in mdd.keys()]
    check("MDD key count == source media + style.css",
          len(mdd_keys_list) == len(md) + 1 and len(set(mdd_keys_list)) == len(mdd_keys_list),
          "mdd=%d expected=%d" % (len(mdd_keys_list), len(md) + 1))
    mdd_bad = []
    for k, v in mdd.items():
        ks = k.decode("utf-8", "replace")
        if ks == "\\style.css":
            with open(os.path.join(mdx_dir, "style.css"), "rb") as f:
                if f.read() != v:
                    mdd_bad.append(ks)
            continue
        src_path = md.get(ks)
        if not src_path:
            mdd_bad.append(ks + " (unexpected)")
            continue
        with open(src_path, "rb") as f:
            if hashlib.md5(f.read()).digest() != hashlib.md5(v).digest():
                mdd_bad.append(ks)
    check("MDD bytes identical to source media + style.css", not mdd_bad,
          "bad=%d %s" % (len(mdd_bad), mdd_bad[:3]))
    mdd_keys = {k.replace("\\", "/").lstrip("/") for k in mdd_keys_list}
    missing_res = set()
    for k, v in m.items():
        s = v.decode("utf-8", "replace")
        for src_attr in re.findall(r'<img\b[^>]*?\bsrc="([^"]+)"', s):
            p = html.unescape(src_attr).replace("\\", "/").lstrip("/")
            if p not in mdd_keys:
                missing_res.add(p)
    check("all image src refs exist in MDD (mdxfix res_miss=0)",
          not missing_res, "missing=%s" % sorted(missing_res)[:5])

    if loc is not None:
        check("localization applied to all content capsules",
              out["chip_spans"] > 0 and out["chip_old_tip"] == 0,
              "chip_spans=%d untranslated=%d" % (
                  out["chip_spans"], out["chip_old_tip"]))
        check("localization applied to all entry-tag capsules",
              out["entry_tag_spans"] > 0 and out["entry_old_tip"] == 0,
              "entry_tag_spans=%d untranslated=%d" % (
                  out["entry_tag_spans"], out["entry_old_tip"]))
        check("localization applied to non-capsule form tooltips",
              out["other_old_tip"] == 0 and out["old_char_en"] == 0,
              "old_titles=%d old_char_pattern=%d" % (
                  out["other_old_tip"], out["old_char_en"]))
    if ui_loc is not None:
        missing_label_kinds = []
        for dc, en, zh in ui_loc["labels"]:
            if not out.get("label_new_kinds_" + dc + "_" + zh):
                missing_label_kinds.append("%s:%s" % (dc, zh))
        check("all UI labels localized (no English leftover)",
              out["label_old"] == 0 and not missing_label_kinds,
              "old=%d missing_kinds=%s" % (out["label_old"],
                                          missing_label_kinds[:5]))
        tpl_red = ui_loc["templates"].get("redirect-note")
        if tpl_red:
            check("redirect note template localized",
                  out["redirect_old"] == 0 and out["redirect_new"] > 0,
                  "old=%d new=%d" % (out["redirect_old"],
                                    out["redirect_new"]))
        check("language-source names localized",
              out["lang_divs"] > 0 and out["lang_old"] == 0,
              "lang_divs=%d untranslated=%d" % (out["lang_divs"],
                                               out["lang_old"]))

    check("EBWin4 single-character link onclick workaround applied",
          out["short_links"] > 0 and out["short_unfixed"] == 0,
          "short_links=%d unfixed=%d" % (out["short_links"],
                                         out["short_unfixed"]))

    # ---- external files ----------------------------------------------------
    for fn in ("style.css", stem + ".css", "ATTRIBUTION.md",
               "HanaMinA-LICENSE.txt"):
        check("output file present: " + fn,
              os.path.isfile(os.path.join(mdx_dir, fn)))
    with open(os.path.join(mdx_dir, "style.css"), encoding="utf-8") as f:
        css = f.read()
    css_nc = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    check("style.css has no Yomitan GPL CSS and no CSS nesting/vars",
          "Yomitan Authors" not in css and "& ul" not in css_nc and
          "var(" not in css_nc and "color-mix" not in css_nc)

    print("\nRESULT:", "ALL CHECKS PASSED" if not failures
          else "%d FAILED: %s" % (len(failures), failures))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
