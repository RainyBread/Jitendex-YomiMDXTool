#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Extract all capsule texts (span[data-sc-class="tag"]) and every hover
tooltip (title attribute) from the source Yomitan term banks.

Usage: python tools/extract_capsules.py <yomitan_dir> [reports_dir]
Writes reports/_raw_chips.json and reports/_raw_nonchip_titles.txt.
"""
import collections
import glob
import json
import os
import re
import sys


def text_of(c):
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return "".join(text_of(x) for x in c)
    if isinstance(c, dict):
        return text_of(c.get("content", ""))
    return ""


def walk(o, chips, titles):
    if isinstance(o, dict):
        tag = o.get("tag")
        if tag:
            d = o.get("data") or {}
            t = o.get("title")
            if t is not None:
                titles[(tag, d.get("class", ""), d.get("content", ""),
                        d.get("code", ""), t)] += 1
            if d.get("class") == "tag":
                chips[(d.get("content", ""), d.get("code", ""),
                       text_of(o.get("content")), t)] += 1
        for v in o.values():
            walk(v, chips, titles)
    elif isinstance(o, list):
        for v in o:
            walk(v, chips, titles)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    src = os.path.abspath(argv[0]) if argv else os.path.abspath(os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "jitendex-yomitan-zh-full-review-dedup-20260927"))
    rep = os.path.abspath(argv[1]) if len(argv) > 1 else os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reports")
    os.makedirs(rep, exist_ok=True)
    chips = collections.Counter()
    titles = collections.Counter()
    banks = sorted(
        (n for n in os.listdir(src) if re.match(r"^term_bank_\d+\.json$", n)),
        key=lambda n: int(re.search(r"(\d+)", n).group(1)))
    for bank in banks:
        with open(os.path.join(src, bank), encoding="utf-8") as f:
            for e in json.load(f):
                for sc in e[5]:
                    if isinstance(sc, dict) and sc.get("type") == "structured-content":
                        walk(sc.get("content"), chips, titles)
    with open(os.path.join(rep, "_raw_chips.json"), "w", encoding="utf-8") as f:
        json.dump([[c, cd, tx, ti, n] for (c, cd, tx, ti), n in sorted(
            chips.items(), key=lambda kv: (-kv[1], kv[0][0]))],
            f, ensure_ascii=False, indent=1)
    with open(os.path.join(rep, "_raw_nonchip_titles.txt"), "w", encoding="utf-8") as f:
        for k, n in titles.most_common():
            if k[1] != "tag":
                f.write("%d\t%s\n" % (n, repr(k)))
    print("chips=%d (occurrences=%d) nonchip_titles=%d" % (
        len(chips), sum(chips.values()), sum(1 for k in titles if k[1] != "tag")))


if __name__ == "__main__":
    main()
