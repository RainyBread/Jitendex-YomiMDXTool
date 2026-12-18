#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the full-sentence pitch-accent edition of the Jitendex example
dictionary (does not overwrite the plain example dictionary).

Each entry keeps the plain edition's original example box, ruby, translation
and meta, and adds a structured full-sentence pitch layer with a CSS
checkbox toggle ("有/无音调").

Usage:
  python tools/build_example_pitch_dict.py \
      --source jitendex-yomitan-zh-full-review-dedup-20260927 \
      --out-dir "fixed/Jitendex例句词典（全句音调版）" \
      --title "Jitendex例句词典（全句音调版）" \
      --style tools/assets/style.css \
      --attribution tools/assets/EXAMPLE_ATTRIBUTION.md \
      --accent-db reports/accent_db.pkl \
      --unidic ../unidic-cwj-202512 --mecabrc ../Touitsu/data/mecabrc \
      --stats-out reports/example_pitch_stats.md --overwrite
"""
import argparse
import collections
import html
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import example_dict_lib as L  # noqa: E402
import pitch_sentence as PS  # noqa: E402
import yomitan2mdx as y2m  # noqa: E402
from accent_core import AccentEngine  # noqa: E402

ABOUT_KEY = "Jitendex例句词典（全句音调版） 版权与署名"


def render_about(about_md):
    return (y2m.STYLE_LINK
            + '<div class="entry about"><div class="headword">%s</div>' % html.escape(ABOUT_KEY, quote=False)
            + y2m.markdown_to_html(about_md) + "</div>")


def render_entry(ex, panel_html):
    return (y2m.STYLE_LINK
            + '<div class="entry example-dict pitch-edition">'
            + '<div class="example-sentence-wrap">' + L.render_example_box(ex) + '</div>'
            + panel_html
            + L.render_meta(ex)
            + "</div>")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--source", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--title", default="Jitendex例句词典（全句音调版）")
    ap.add_argument("--style", required=True)
    ap.add_argument("--attribution", required=True)
    ap.add_argument("--accent-db", required=True)
    ap.add_argument("--unidic", required=True)
    ap.add_argument("--mecabrc", required=True)
    ap.add_argument("--stats-out", default="")
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args(argv)
    t0 = time.time()
    out_dir = os.path.abspath(args.out_dir)
    if os.path.isdir(out_dir) and os.listdir(out_dir) and not args.overwrite:
        print("ERROR: output directory exists and is not empty: %s" % out_dir, file=sys.stderr)
        return 2
    os.makedirs(out_dir, exist_ok=True)
    engine = AccentEngine(args.accent_db, args.unidic, args.mecabrc)
    print("engine ready %.1fs" % (time.time() - t0), flush=True)
    examples = L.load_unique_examples(os.path.abspath(args.source))
    print("unique examples: %d (%.1fs)" % (len(examples), time.time() - t0), flush=True)

    stats = collections.Counter()
    unknown_samples = []
    compound_samples = []
    records = {}
    for idx, ex in enumerate(examples):
        units = PS.analyze_sentence(engine, ex["ja_plain"])
        uid = "pt" + ex["sid"] if ex["sid"].isdigit() else "ptx%d" % idx
        panel = PS.render_pitch_panel(units, uid)
        records[ex["key"]] = render_entry(ex, panel)
        has_unknown = False
        for u in units:
            if u["kind"] != "pitch":
                stats["units_punct_conn"] += 1
                continue
            stats["units_pitch"] += 1
            if u["accent"] is None:
                stats["units_unknown"] += 1
                has_unknown = True
                if len(unknown_samples) < 80:
                    unknown_samples.append((ex["sid"], ex["ja_plain"], u["surface"], u["reading"]))
            else:
                stats["units_known"] += 1
            if u.get("compound"):
                stats["units_compound"] += 1
                if len(compound_samples) < 40:
                    compound_samples.append((ex["sid"], u["surface"], u["reading"], u["accent"], u["sources"]))
            if any(str(s).startswith("dict:") for s in (u.get("sources") or [])):
                stats["units_dict_filled"] += 1
        stats["sentences"] += 1
        if has_unknown:
            stats["sentences_with_unknown"] += 1
        if (idx + 1) % 5000 == 0:
            print("  analyzed %d/%d (%.1fs)" % (idx + 1, len(examples), time.time() - t0), flush=True)

    with open(args.attribution, encoding="utf-8") as f:
        about_md = f.read()
    about_md += (
        "\n\n## 全句音调版补充说明（本次更新）\n\n"
        "- 例句词条额外包含“全句音调”层：以 UniDic（`unidic-cwj-202512`，NINJAL，"
        "GPL/LGPL/BSD 三许可）分词与 `aType` 为依据，并参考 Touitsu 的音调核（含活用形）"
        "推导逻辑；UniDic 未给出音调的词，回退检索 NHK 日本語発音アクセント新辞典 / "
        "デジタル大辞泉 的同词条音调；相邻内容词若可组成音调词典收录的复合词，则优先按"
        "复合词整体标注。\n"
        "- 音调层以结构化 HTML（音调单位 / 拍级 `span` 与 `data-*` 属性）生成，最高音高点"
        "以“┐”标示；样式表提供纯 CSS 开关切换“有/无音调”。\n")
    about_md += ("\n- 例句总数：%d 条\n- 转换构建时间：%s\n" % (len(examples), time.strftime("%Y-%m-%d")))
    if ABOUT_KEY in records:
        raise RuntimeError("about key collides with an example key")
    records[ABOUT_KEY] = render_about(about_md)
    with open(os.path.join(out_dir, "ATTRIBUTION.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(about_md)
    title = args.title
    safe = y2m.sanitize_title(title)
    css = L.write_style_with_extra(args.style, L.EXAMPLE_EXTRA_CSS + L.PITCH_EXTRA_CSS, out_dir, title)
    description = (
        "Jitendex 例句词典（全句音调版）：与 Jitendex例句词典 相同的 %d 条例句，"
        "每条追加基于 UniDic 与 Touitsu 音调核逻辑的全句音调标记（最高音高点以 ┐ 标示，"
        "复合词优先整体标注），并通过 CSS 提供“有/无音调”切换。\n\n"
        "Original Jitendex by Stephen Kraus (CC BY-SA 4.0). "
        "Example sentences provided by Tatoeba (CC BY 2.0 FR). "
        "Pitch data: UniDic (NINJAL, BSD) / NHK 日本語発音アクセント新辞典 / デジタル大辞泉 (local reference).\n"
        "完整署名与许可见随附 ATTRIBUTION.md 及词典内“%s”词条。" % (len(examples), ABOUT_KEY))
    mdd_path = os.path.join(out_dir, safe + ".mdd")
    y2m.write_mdd(mdd_path, [("\\style.css", css)], title=title, description="resources")
    mdx_path = os.path.join(out_dir, safe + ".mdx")
    y2m.write_mdx(mdx_path, records, title, description)
    print("wrote %s (%d bytes) and %s (%d bytes) in %.1fs" % (
        mdx_path, os.path.getsize(mdx_path), mdd_path, os.path.getsize(mdd_path), time.time() - t0))
    print("stats:", dict(stats), flush=True)
    if args.stats_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.stats_out)), exist_ok=True)
        lines = []
        lines.append("# 例句词典全句音调版 生成统计\n")
        lines.append("- 例句数：%d" % stats["sentences"])
        lines.append("- 音调单位（内容词+附属词）：%d，其中已知音调 %d，未知 %d（%.2f%% 已知）" % (
            stats["units_pitch"], stats["units_known"], stats["units_unknown"],
            (100.0 * stats["units_known"] / stats["units_pitch"]) if stats["units_pitch"] else 0))
        lines.append("- 复合词合并单位：%d" % stats["units_compound"])
        lines.append("- 由音调词典补齐音调的单位：%d" % stats["units_dict_filled"])
        lines.append("- 含未知音调单位的例句：%d" % stats["sentences_with_unknown"])
        lines.append("\n## 复合词合并示例（前 40 条）\n")
        lines.append("| Tatoeba | 复合词 | 读音 | 音调 | 来源 |")
        lines.append("|---|---|---|---|---|")
        for sid, surf, rd, acc, srcs in compound_samples:
            lines.append("| %s | %s | %s | %s | %s |" % (sid, surf, rd, acc, "；".join(str(s) for s in srcs)))
        lines.append("\n## 未知音调单位示例（前 80 条）\n")
        lines.append("| Tatoeba | 例句 | 词 | 读音 |")
        lines.append("|---|---|---|---|")
        for sid, sent, surf, rd in unknown_samples:
            lines.append("| %s | %s | %s | %s |" % (sid, sent.replace("|", "\\|"), surf, rd))
        with open(args.stats_out, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
        print("stats -> %s" % args.stats_out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
