#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Extract NHK adjective conjugation accents (con_table) from the local NHK MDX.

The local NHK 日本語発音アクセント新辞典 MDX contains a ``con_table`` block for
adjective entries with independent accents for the ク/シク活用 forms (e.g.
うまい ウマ＼イ② -> うまく ウ＼マク①).  This sidecar cache is read by
``accent_core.py`` (main dictionary) and ``example_pitch_engine.py`` (example
sentences).  The source MDX is only read, never modified.

Usage:
    python tools/extract_nhk_adj_forms.py \
        --nhk "<NHK 日本語発音アクセント新辞典.mdx>" \
        --out reports/nhk_adj_forms.pkl
"""
import argparse
import html
import os
import pickle
import re
import sys
import time
import unicodedata

from mdict_utils.base.readmdict import MDX

TAG_RE = re.compile(r"<[^>]+>")
SMALL = set("ァィゥェォャュョヮぁぃぅぇぉゃゅょゎ")
_NASAL_MAP = {
    "か\u309a": "が", "き\u309a": "ぎ", "く\u309a": "ぐ",
    "け\u309a": "げ", "こ\u309a": "ご",
    "カ\u309a": "ガ", "キ\u309a": "ギ", "ク\u309a": "グ",
    "ケ\u309a": "ゲ", "コ\u309a": "ゴ",
}


def to_hira(s):
    return "".join(chr(ord(c) - 0x60) if 0x30a1 <= ord(c) <= 0x30f6 else c for c in s)


def norm_kana(s):
    s = unicodedata.normalize("NFC", s or "")
    for a, b in _NASAL_MAP.items():
        s = s.replace(a, b)
    return to_hira(s)


def is_kana(ch):
    o = ord(ch)
    return ((0x3041 <= o <= 0x3096) or (0x309d <= o <= 0x309f)
            or (0x30a1 <= o <= 0x30fa) or o == 0x30fc)


def is_kana_mark(ch):
    o = ord(ch)
    return is_kana(ch) or o in (0x3099, 0x309a, 0x309b, 0x309c)


def mora_count(s):
    n = 0
    for ch in s:
        if ch in SMALL:
            continue
        if is_kana(ch):
            n += 1
    return n


def parse_accent(raw):
    raw = raw.replace(" ", "").replace("\u3000", "")
    if "＼" in raw:
        before = raw.split("＼", 1)[0]
        return mora_count(before), raw
    if "━" in raw:
        return 0, raw
    return None, raw


def extract_forms(seg):
    forms = []
    for part in re.split(r'<span[^>]*data-monokakido-tag="accent"', seg)[1:]:
        m = re.search(r'<span[^>]*data-monokakido-tag="sound"', part)
        pre = part[:m.start()] if m else part[:400]
        txt = html.unescape(TAG_RE.sub("", pre))
        txt = txt.lstrip(">").strip().replace(" ", "").replace("\u3000", "")
        if not txt:
            continue
        nuc, raw = parse_accent(txt)
        if nuc is None:
            continue
        kana = norm_kana("".join(ch for ch in txt if is_kana_mark(ch)))
        if not kana:
            continue
        forms.append((kana, nuc, txt))
    return forms


def extract(nhk_mdx):
    out = {}
    entries = 0
    adj_entries = 0
    for kb, vb in MDX(os.path.abspath(nhk_mdx)).items():
        key = kb.decode("utf-8", "replace")
        s = vb.decode("utf-8", "replace")
        if 'con_table' not in s or 'data-monokakido-tag="head-g"' not in s:
            continue
        entries += 1
        i = s.find('data-monokakido-tag="con_table"')
        forms = extract_forms(s[i:])
        if not forms:
            continue
        base = re.split(r"【|《", key, 1)[0]
        base = re.sub(r"［.*?］|（.*?）|\(.*?\)", "", base)
        base = norm_kana(base)
        if not base.endswith("い"):
            continue
        if not any(f[0].endswith(("く", "くて", "かった", "ければ")) for f in forms):
            continue
        adj_entries += 1
        first = {}
        for kana, nuc, raw in forms:
            if kana not in first:
                first[kana] = (nuc, raw)
        out.setdefault(key, {
            "key": key, "base": base, "forms": first, "raw_forms": forms,
        })
    return out, entries, adj_entries


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--nhk", required=True, help="NHK 日本語発音アクセント新辞典 MDX path")
    ap.add_argument("--out", default="reports/nhk_adj_forms.pkl",
                    help="output pickle cache")
    args = ap.parse_args(argv)
    t0 = time.time()
    out, entries, adj_entries = extract(args.nhk)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "wb") as f:
        pickle.dump(out, f)
    print("time %.1fs entries=%d adj=%d out=%d -> %s" % (
        time.time() - t0, entries, adj_entries, len(out), args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
