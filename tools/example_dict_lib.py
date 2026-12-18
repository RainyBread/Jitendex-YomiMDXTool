#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Shared helpers for building the Jitendex example-sentence dictionaries.

Extracts unique example sentences from the Jitendex Yomitan source package
(term_bank_*.json), preserving the original structure / ruby / keyword
highlight / Chinese translation.  Each unique Tatoeba sentence id becomes one
independent entry keyed by its plain Japanese sentence text.
"""
import collections
import glob
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import yomitan2mdx as y2m  # noqa: E402

NODE_TAG_RE = re.compile(r"<[^>]+>")
TATOEBA_URL = "https://tatoeba.org/en/sentences/show/%s"


def _walk_examples(node, out):
    if isinstance(node, dict):
        data = node.get("data") or {}
        if isinstance(data, dict) and data.get("content") == "example-sentence":
            out.append(node)
        for v in node.values():
            _walk_examples(v, out)
    elif isinstance(node, list):
        for x in node:
            _walk_examples(x, out)


def plain_text(node):
    """Plain display text of a structured-content node (ruby base only)."""
    if isinstance(node, str):
        return node
    if isinstance(node, list):
        return "".join(plain_text(x) for x in node)
    if isinstance(node, dict):
        if node.get("tag") == "rt":
            return ""
        return plain_text(node.get("content"))
    return ""


def _child_div(example, content_name):
    for c in example.get("content") or []:
        if isinstance(c, dict) and (c.get("data") or {}).get("content") == content_name:
            return c
    return None


def _node_sig(node):
    return json.dumps(node, ensure_ascii=False, sort_keys=True)


def load_unique_examples(source_dir):
    """Return ordered list of unique example dicts (one per Tatoeba id).

    If the same Tatoeba sentence appears in several entries (with different
    highlighted keywords / occasional translation variants), the most common
    exact variant is kept as canonical; all sentence-keys are recorded.
    """
    banks = sorted(
        (n for n in os.listdir(source_dir) if re.match(r"^term_bank_\d+\.json$", n)),
        key=lambda n: int(re.search(r"(\d+)", n).group(1)))
    by_sid = collections.OrderedDict()
    for bank in banks:
        with open(os.path.join(source_dir, bank), encoding="utf-8") as f:
            data = json.load(f)
        for e in data:
            out = []
            _walk_examples(e[5] if len(e) > 5 else [], out)
            for ex in out:
                d = ex.get("data") or {}
                sid = str(d.get("source") or "")
                skey = str(d.get("sentence-key") or "")
                stype = str(d.get("source-type") or "")
                a = _child_div(ex, "example-sentence-a")
                b = _child_div(ex, "example-sentence-b")
                if a is None or b is None:
                    continue
                rec = by_sid.get(sid)
                if rec is None:
                    rec = {"sid": sid, "a_counts": collections.Counter(),
                           "b_counts": collections.Counter(),
                           "a_first": a, "b_first": b,
                           "keywords": [], "kw_counts": collections.Counter(),
                           "stype_counts": collections.Counter()}
                    by_sid[sid] = rec
                rec["a_counts"][_node_sig(a)] += 1
                if len(rec["a_counts"]) == 1:
                    rec["a_first"] = a
                rec["b_counts"][_node_sig(b)] += 1
                if len(rec["b_counts"]) == 1:
                    rec["b_first"] = b
                if skey and skey not in rec["keywords"]:
                    rec["keywords"].append(skey)
                rec["kw_counts"][skey] += 1
                rec["stype_counts"][stype] += 1
    examples = []
    seen_keys = {}
    for sid, rec in by_sid.items():
        # canonical variant: highest count, tie -> first seen (dict order)
        def pick(counts, first):
            best_sig, best_n = None, -1
            for sig, n in counts.items():
                if n > best_n:
                    best_sig, best_n = sig, n
            return json.loads(best_sig) if best_sig else first
        a = pick(rec["a_counts"], rec["a_first"])
        b = pick(rec["b_counts"], rec["b_first"])
        ja_plain = plain_text(a).strip()
        zh_plain = plain_text(b).strip()
        if not ja_plain:
            continue
        key = ja_plain
        if key in seen_keys:
            # extremely rare: merge keyword info into the earlier entry
            prev = seen_keys[key]
            for k in rec["keywords"]:
                if k and k not in prev["keywords"]:
                    prev["keywords"].append(k)
            continue
        primary_kw = ""
        if rec["kw_counts"]:
            primary_kw = rec["kw_counts"].most_common(1)[0][0]
        stype = rec["stype_counts"].most_common(1)[0][0] if rec["stype_counts"] else ""
        ex = {
            "sid": sid, "key": key, "ja_plain": ja_plain, "zh_plain": zh_plain,
            "a": a, "b": b, "keywords": rec["keywords"], "primary_keyword": primary_kw,
            "source_type": stype, "count": sum(rec["a_counts"].values()),
        }
        seen_keys[key] = ex
        examples.append(ex)
    # stable order: numeric sid order when possible
    def sort_key(ex):
        return (0, int(ex["sid"]), "") if ex["sid"].isdigit() else (1, 0, ex["sid"])
    examples.sort(key=sort_key)
    return examples


def render_example_box(ex):
    """Render the Jitendex-styled example-sentence box (original structure)."""
    a_html = y2m.render_node(ex["a"])
    b_html = y2m.render_node(ex["b"])
    attrs = [
        'data-sc-class="extra-box"',
        'data-sc-content="example-sentence"',
    ]
    if ex.get("primary_keyword"):
        attrs.append('data-sc-sentence-key="%s"' % html.escape(ex["primary_keyword"], quote=True))
    if ex.get("sid"):
        attrs.append('data-sc-source="%s"' % html.escape(ex["sid"], quote=True))
    if ex.get("source_type"):
        attrs.append('data-sc-source-type="%s"' % html.escape(ex["source_type"], quote=True))
    return "<div %s>%s%s</div>" % (" ".join(attrs), a_html, b_html)


def render_meta(ex):
    parts = []
    if ex.get("keywords"):
        kw = "、".join(html.escape(k, quote=False) for k in ex["keywords"])
        parts.append('<span class="em-keywords"><span class="em-label">关键词</span>%s</span>' % kw)
    sid = ex.get("sid") or ""
    if sid and ex.get("source_type") == "tat":
        parts.append('<span class="em-source"><span class="em-label">来源</span>'
                     '<a href="%s">Tatoeba #%s</a>（CC BY 2.0 FR）</span>'
                     % (html.escape(TATOEBA_URL % sid, quote=True), html.escape(sid, quote=False)))
    elif sid:
        parts.append('<span class="em-source"><span class="em-label">来源</span>%s（%s）</span>'
                     % (html.escape(sid, quote=False), html.escape(ex.get("source_type") or "")))
    return '<div class="example-meta">%s</div>' % "".join(parts)


STYLE_LINK = y2m.STYLE_LINK

EXAMPLE_EXTRA_CSS = """
/* ---- Jitendex example-sentence dictionary additions ------------------- */
.entry.example-dict {
    padding: 0.45em 0.65em;
}

.entry.example-dict div[data-sc-content="example-sentence"] {
    margin-top: 0;
}

.entry.example-dict .example-sentence-wrap {
    margin-bottom: 0.25em;
}

.entry.example-dict .example-meta {
    color: #555;
    font-size: 0.82em;
    line-height: 1.5;
    margin-top: 0.35em;
}

.entry.example-dict .example-meta .em-label {
    background-color: #565656;
    border-radius: 0.3em;
    color: #ffffff;
    font-size: 0.9em;
    margin-right: 0.35em;
    padding: 0.05em 0.35em;
}

.entry.example-dict .example-meta .em-keywords {
    margin-right: 0.9em;
}

.entry.example-dict .example-meta a {
    color: #1a73e8;
}

.entry.example-dict .example-about,
.entry.example-dict .about {
    font-size: 0.92em;
}
"""

PITCH_EXTRA_CSS = """
/* ---- full-sentence pitch-accent layer (with / without toggle) --------- */
.pitch-panel {
    margin-top: 0.3em;
    position: relative;
}

.pitch-panel input.pitch-switch {
    height: 1px;
    margin: 0;
    opacity: 0;
    position: absolute;
    width: 1px;
}

.pitch-toggle {
    background-color: #f2f2f2;
    border: 1px solid #8a8a8a;
    border-radius: 0.9em;
    color: #444444;
    cursor: pointer;
    display: inline-block;
    font-size: 0.72em;
    line-height: 1.4;
    padding: 0.05em 0.55em;
    -webkit-user-select: none;
    user-select: none;
}

.pitch-toggle::after {
    content: "：有";
}

.pitch-panel input.pitch-switch:not(:checked) ~ .pitch-toggle {
    background-color: #fafafa;
    color: #999999;
}

.pitch-panel input.pitch-switch:not(:checked) ~ .pitch-toggle::after {
    content: "：无";
}

.pitch-panel input.pitch-switch:not(:checked) ~ .pitch-body {
    display: none;
}

/* optional global switch: add class "pitch-off" on a wrapper to hide all */
.pitch-off .pitch-body {
    display: none;
}

.pitch-body {
    margin-top: 0.2em;
}

.pitch-line {
    background-color: #fbfbfb;
    border: 1px dashed #bbbbbb;
    border-radius: 0.3em;
    color: #333333;
    display: inline-block;
    font-family: "Yu Gothic", "Meiryo", "MS PGothic", "Noto Sans JP", sans-serif;
    font-size: 0.95em;
    line-height: 1.7;
    max-width: 100%;
    padding: 0.15em 0.45em;
}

.pitch-line .pu {
    display: inline-block;
    line-height: 1.45em;
    margin-right: 0.12em;
    padding: 0 0.05em;
    white-space: nowrap;
}

.pitch-line .pu.p-punct {
    color: #555555;
    margin-right: 0.02em;
}

.pitch-line .pu.p-unknown {
    border-bottom: 1px dotted #aaaaaa;
    color: #777777;
    margin-right: 0.08em;
}

.pitch-line .pm {
    display: inline-block;
    line-height: 1.45em;
    position: relative;
    vertical-align: top;
}

.pitch-line .pm.h {
    color: #0b57d0;
}

.pitch-line .pm.h::before {
    background-color: #0b57d0;
    content: "";
    height: 2px;
    left: 0;
    position: absolute;
    right: 0;
    top: 0;
}

.pitch-line .pm.l {
    color: #333333;
}

/* ┐ drop corner: drawn as a continuous top border (joined to the horizontal
   high-pitch line of the preceding morae) plus a vertical right border,
   forming one horizontal + vertical pitch-drop line.  The glyph itself is
   kept in the DOM for text access but hidden visually. */
.pitch-line .pk {
    color: transparent;
    display: inline-block;
    font-size: inherit;
    height: 1.05em;
    line-height: 0;
    overflow: hidden;
    position: relative;
    text-indent: -9999px;
    vertical-align: top;
    width: 0.34em;
}

.pitch-line .pk::before {
    background-color: #0b57d0;
    content: "";
    height: 2px;
    left: 0;
    position: absolute;
    right: 0;
    top: 0;
}

.pitch-line .pk::after {
    background-color: #0b57d0;
    content: "";
    height: 100%;
    position: absolute;
    right: 0;
    top: 0;
    width: 2px;
}
"""


def write_style_with_extra(base_style_path, extra_css, out_dir, title):
    with open(base_style_path, "rb") as f:
        css = f.read()
    css = css + extra_css.encode("utf-8")
    with open(os.path.join(out_dir, "style.css"), "wb") as f:
        f.write(css)
    safe = y2m.sanitize_title(title)
    with open(os.path.join(out_dir, safe + ".css"), "wb") as f:
        f.write(css)
    return css
