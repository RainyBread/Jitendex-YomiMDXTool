#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the plain Jitendex example-sentence dictionary (MDX + MDD).

Each unique Tatoeba example becomes an independent entry keyed by its plain
Japanese sentence text.  Original Jitendex example styling, ruby, keyword
highlight and Chinese translation are preserved.

Usage:
  python tools/build_example_dict.py \
      --source jitendex-yomitan-zh-full-review-dedup-20260927 \
      --out-dir "fixed/Jitendex例句词典" --title "Jitendex例句词典" \
      --style tools/assets/style.css \
      --attribution tools/assets/EXAMPLE_ATTRIBUTION.md \
      --overwrite
"""
import argparse
import html
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import example_dict_lib as L  # noqa: E402
import yomitan2mdx as y2m  # noqa: E402

ABOUT_KEY = "Jitendex例句词典 版权与署名"


def render_about(about_md):
    return (y2m.STYLE_LINK
            + '<div class="entry about"><div class="headword">%s</div>' % html.escape(ABOUT_KEY, quote=False)
            + y2m.markdown_to_html(about_md) + "</div>")


def render_entry(ex, extra_html=""):
    return (y2m.STYLE_LINK
            + '<div class="entry example-dict">'
            + '<div class="example-sentence-wrap">' + L.render_example_box(ex) + '</div>'
            + L.render_meta(ex)
            + extra_html
            + "</div>")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--source", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--title", default="Jitendex例句词典")
    ap.add_argument("--style", required=True)
    ap.add_argument("--attribution", required=True)
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args(argv)
    t0 = time.time()
    out_dir = os.path.abspath(args.out_dir)
    if os.path.isdir(out_dir) and os.listdir(out_dir) and not args.overwrite:
        print("ERROR: output directory exists and is not empty: %s" % out_dir, file=sys.stderr)
        return 2
    os.makedirs(out_dir, exist_ok=True)
    examples = L.load_unique_examples(os.path.abspath(args.source))
    print("unique examples: %d (%.1fs)" % (len(examples), time.time() - t0), flush=True)
    records = {}
    for ex in examples:
        records[ex["key"]] = render_entry(ex)
    with open(args.attribution, encoding="utf-8") as f:
        about_md = f.read()
    about_md += ("\n\n- 例句总数：%d 条（按 Tatoeba 来源编号去重）\n- 转换构建时间：%s\n"
                 % (len(examples), time.strftime("%Y-%m-%d")))
    if ABOUT_KEY in records:
        raise RuntimeError("about key collides with an example key")
    records[ABOUT_KEY] = render_about(about_md)
    with open(os.path.join(out_dir, "ATTRIBUTION.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(about_md)
    title = args.title
    safe = y2m.sanitize_title(title)
    css = L.write_style_with_extra(args.style, L.EXAMPLE_EXTRA_CSS, out_dir, title)
    description = (
        "Jitendex 例句词典：从 Jitendex.org [2026-08-11] 中文版 全库校订去重版 抽取全部例句，"
        "按 Tatoeba 来源编号去重，共 %d 条例句；每条例句为独立词条（检索键为日文原文纯文本），"
        "保留原例句样式、逐字振假名、关键词高亮与中文译文，并附 Tatoeba 来源链接。\n\n"
        "Original Jitendex by Stephen Kraus (CC BY-SA 4.0). "
        "Example sentences provided by Tatoeba (CC BY 2.0 FR). "
        "中文版仓库：https://github.com/greyindex/jitendex-yomitan-zh/\n"
        "完整署名与许可见随附 ATTRIBUTION.md 及词典内“%s”词条。" % (len(examples), ABOUT_KEY))
    mdd_path = os.path.join(out_dir, safe + ".mdd")
    y2m.write_mdd(mdd_path, [("\\style.css", css)], title=title, description="resources")
    mdx_path = os.path.join(out_dir, safe + ".mdx")
    y2m.write_mdx(mdx_path, records, title, description)
    print("wrote %s (%d bytes) and %s (%d bytes) in %.1fs" % (
        mdx_path, os.path.getsize(mdx_path), mdd_path, os.path.getsize(mdd_path), time.time() - t0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
