#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the tuned full-sentence pitch-accent edition of the Jitendex example
dictionary (does not overwrite the plain example dictionary).

Engine: vendored Utaer engine (Utaer 文档 / third_party/Utaer-Doc 的
NHK 日本語発音アクセント新辞典 Ⅰ/Ⅱ/Ⅲ 规则书与 UniDic-CWJ 2025.12),
plus authoritative reading correction (Utaer 文档所载 NHK 音调资料 >
大辞林 > Jitendex example ruby) before rule application.  The pitch layer
renders sentence-level H/L mora marks joined to CSS-drawn ┐ drop corners,
supports multiple nuclei, and has no on/off toggle (always shown).

Audit list (uncertain units) is written outside the repository (reports/):
  --audit-md reports/after_example_tuning/例句音调审核清单.md
  --audit-csv reports/after_example_tuning/例句音调审核清单.csv
  --reading-fixes-csv reports/after_example_tuning/例句读音修正表.csv

Usage:
  python tools/build_example_pitch_dict.py \
      --source jitendex-yomitan-zh-full-review-dedup-20260927 \
      --out-dir "fixed/Jitendex例句词典（全句音调版）" \
      --title "Jitendex例句词典（全句音调版）" \
      --style tools/assets/style.css \
      --attribution tools/assets/EXAMPLE_ATTRIBUTION.md \
      --accent-db reports/accent_db.pkl \
      --daijirin "E:/MyStorage/JapaneseDicts/MyDicts/5-日日/大辞林4/大辞林4.mdx" \
      --unidic ../unidic-cwj-202512 --mecabrc ../Touitsu/data/mecabrc \
      --stats-out reports/example_pitch_stats.md \
      --audit-md reports/after_example_tuning/例句音调审核清单.md \
      --audit-csv reports/after_example_tuning/例句音调审核清单.csv \
      --reading-fixes-csv reports/after_example_tuning/例句读音修正表.csv \
      --overwrite
"""
import argparse
import collections
import csv
import html
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import example_dict_lib as L  # noqa: E402
import yomitan2mdx as y2m  # noqa: E402
from example_pitch_engine import (  # noqa: E402
    ExamplePitchEngine, analyze_units_for_render, render_pitch_panel,
)
from example_pitch_audit import audit_sentence  # noqa: E402
from reading_authority import extract_ruby_spans  # noqa: E402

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


def write_audit(path_md, path_csv, rows, stats):
    if path_csv:
        os.makedirs(os.path.dirname(os.path.abspath(path_csv)), exist_ok=True)
        cols = ["类型", "Tatoeba", "例句", "词/单位", "读音", "当前音调",
                "最高点位置", "H/L模式", "来源规则", "疑点说明", "UniDic/词形参考"]
        with open(path_csv, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            for r in rows:
                w.writerow(r)
    if path_md:
        os.makedirs(os.path.dirname(os.path.abspath(path_md)), exist_ok=True)
        by_cat = collections.OrderedDict()
        for r in rows:
            for cat in r["类型"].split("；"):
                by_cat.setdefault(cat, []).append(r)
        lines = []
        lines.append("# 例句词典（全句音调版）音调审核清单\n")
        lines.append("本清单仅收录自动判定存在疑点的例句音调单位，供人工复核；完整明细见同目录 CSV。")
        lines.append("")
        lines.append("- 例句总数：%d" % stats["sentences"])
        lines.append("- 审核条目（单位）：%d" % len(rows))
        lines.append("- 疑点分类计数（同一单位可属多类）：")
        for cat, rs in sorted(by_cat.items(), key=lambda kv: -len(kv[1])):
            lines.append("  - %s：%d" % (cat, len(rs)))
        lines.append("")
        lines.append("## 审核依据与说明\n")
        lines.append("- 读音权威顺序：Utaer 文档（third_party/Utaer-Doc，含 NHK 日本語発音アクセント新辞典 规则/音调资料）> 大辞林 > 例句自带 ruby；")
        lines.append("  仅当 Utaer 文档音调资料/大辞林未命中或支持 ruby 时采用 ruby 读音；UniDic 读音与权威冲突时以权威为准。")
        lines.append("- 音调规则：以 Utaer 文档（third_party/Utaer-Doc 的 NHK Ⅰ/Ⅱ/Ⅲ 规则书与 UniDic 手册）"
                     "及 UniDic-CWJ 2025.12 原始数据为第一权威；Utaer 规则引擎的确定性推导。")
        lines.append("- 审核分类含义：")
        lines.append("  - **未知词/语种倾向兜底**：词条未收录或仅按 NHK 語種傾向/默认平板兜底，非词典直取。")
        lines.append("  - **读音/调型修正待复核**：读音按 ruby/连浊/促音变或词典改写，且缺少独立调型确认或多调型候选取首。")
        lines.append("  - **单位内多核**：同一アクセント単位内有多个下降核（NHK 允许部分付属語叠加，但需复核）。")
        lines.append("  - **规则口径待核（用户确认/未载）**：所依据规则为项目用户确认口径或规则书未载/惯例。")
        lines.append("  - **词典调型不一致**：Utaer/UniDic 给出的单词调型与 NHK/大辞林 同词条调型不一致。")
        lines.append("")
        for cat, rs in sorted(by_cat.items(), key=lambda kv: -len(kv[1])):
            lines.append("## %s（%d 条，示前 60 条）\n" % (cat, len(rs)))
            lines.append("| Tatoeba | 例句 | 词/单位 | 读音 | 当前音调 | 来源规则 | 疑点说明 |")
            lines.append("|---|---|---|---|---|---|---|")
            for r in rs[:60]:
                lines.append("| %s | %s | %s | %s | %s | %s | %s |" % (
                    r["Tatoeba"],
                    (r["例句"] or "").replace("|", "\\|"),
                    (r["词/单位"] or "").replace("|", "\\|"),
                    (r["读音"] or "").replace("|", "\\|"),
                    (r["当前音调"] or "").replace("|", "\\|"),
                    (r["来源规则"] or "").replace("|", "\\|"),
                    (r["疑点说明"] or "").replace("|", "\\|"),
                ))
            lines.append("")
        with open(path_md, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")


def write_reading_fixes_csv(path, analysis_list):
    if not path:
        return
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    cols = ["Tatoeba", "例句", "词", "词性", "原读音", "原发音", "新读音", "新发音",
            "原UniDic调型", "新调型", "来源", "标记", "说明", "NHK候选", "大辞林候选", "例句ruby"]
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for ex, an in analysis_list:
            for t in an["tokens"]:
                rf = t.get("reading_fix")
                if not rf:
                    continue
                w.writerow([
                    ex.get("sid") or "", ex.get("ja_plain") or "",
                    rf.get("surface") or "", rf.get("pos") or "",
                    rf.get("old_reading") or "", rf.get("old_pron") or "",
                    rf.get("new_reading") or "", rf.get("new_pron") or "",
                    t.get("accent_raw") or "", rf.get("new_accent_raw") or "",
                    rf.get("source") or "", ",".join(rf.get("flags") or []),
                    rf.get("detail") or "",
                    "/".join(rf.get("nhk_reads") or []) + (
                        (" | " + "/".join(rf.get("nhk_prons") or [])) if rf.get("nhk_prons") else ""),
                    "/".join(rf.get("dai_reads") or []),
                    "/".join(rf.get("ruby") or []),
                ])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--source", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--title", default="Jitendex例句词典（全句音调版）")
    ap.add_argument("--style", required=True)
    ap.add_argument("--attribution", required=True)
    ap.add_argument("--accent-db", required=True)
    ap.add_argument("--daijirin", default="", help="大辞林 MDX path (local read-only)")
    ap.add_argument("--daijirin-cache", default="")
    ap.add_argument("--unidic", required=True)
    ap.add_argument("--mecabrc", required=True)
    ap.add_argument("--stats-out", default="")
    ap.add_argument("--audit-md", default="")
    ap.add_argument("--audit-csv", default="")
    ap.add_argument("--reading-fixes-csv", default="")
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args(argv)
    t0 = time.time()
    out_dir = os.path.abspath(args.out_dir)
    if os.path.isdir(out_dir) and os.listdir(out_dir) and not args.overwrite:
        print("ERROR: output directory exists and is not empty: %s" % out_dir, file=sys.stderr)
        return 2
    os.makedirs(out_dir, exist_ok=True)
    engine = ExamplePitchEngine(
        args.accent_db, args.unidic, args.mecabrc,
        daijirin_mdx=args.daijirin or None,
        daijirin_cache=args.daijirin_cache or None)
    print("engine ready %.1fs" % (time.time() - t0), flush=True)
    examples = L.load_unique_examples(os.path.abspath(args.source))
    print("unique examples: %d (%.1fs)" % (len(examples), time.time() - t0), flush=True)

    stats = collections.Counter()
    corrections_count = collections.Counter()
    flag_count = collections.Counter()
    audit_rows = []
    analysis_list = []
    records = {}
    ruby_text_mismatch = 0
    for idx, ex in enumerate(examples):
        plain, spans = extract_ruby_spans(ex["a"])
        if plain != ex["ja_plain"]:
            ruby_text_mismatch += 1
            spans = []
        an = engine.analyze(ex["ja_plain"], spans, zh_text=ex.get("zh_plain") or "")
        analysis_list.append((ex, an))
        uid = "pt" + ex["sid"] if ex["sid"].isdigit() else "ptx%d" % idx
        panel = render_pitch_panel(an, uid)
        records[ex["key"]] = render_entry(ex, panel)
        stats["sentences"] += 1
        groups = analyze_units_for_render(an)
        for g in groups:
            if g["kind"] == "unit":
                stats["units_pitch"] += 1
                if len(g.get("falls") or []) == 0:
                    stats["units_heiban"] += 1
                elif len(g.get("falls") or []) > 1:
                    stats["units_multi_nucleus"] += 1
                else:
                    stats["units_single_nucleus"] += 1
                for it in g["items"]:
                    if it["kind"] == "pitch":
                        t = it["token"]
                        if t.get("is_unknown") or "词典未收录" in (t.get("notes") or []):
                            stats["tokens_unknown"] += 1
            elif g["kind"] == "unknown":
                stats["units_unknown_text"] += 1
            else:
                for it in g["items"]:
                    if it["kind"] == "punct":
                        stats["puncts"] += 1
                    elif it["kind"] == "unknown":
                        stats["units_unknown_text"] += 1
        for t in an["tokens"]:
            if t.get("reading_fix"):
                rf = t["reading_fix"]
                corrections_count[rf.get("source") or "?"] += 1
                for fl in rf.get("flags") or []:
                    flag_count[fl] += 1
        audit_rows.extend(audit_sentence(engine, ex, an))
        if (idx + 1) % 5000 == 0:
            print("  analyzed %d/%d (%.1fs); audit rows %d" % (
                idx + 1, len(examples), time.time() - t0, len(audit_rows)), flush=True)

    with open(args.attribution, encoding="utf-8") as f:
        about_md = f.read()
    about_md += (
        "\n\n## 全句音调版补充说明（本次更新）\n\n"
        "- 例句词条额外包含“全句音调”层：以 UniDic-CWJ 2025.12（NINJAL，GPL/LGPL/BSD）"
        "的分词与 `aType`/`aConType`/`aModType` 为依据，音调核推导采用 Utaer 项目的确定性规则引擎"
        "（MIT License，参考 third_party/Utaer-Doc 的 NHK 日本語発音アクセント新辞典 Ⅰ/Ⅱ/Ⅲ 规则书与 UniDic 手册）；"
        "不采用统计/机器学习推测。\n"
        "- 读音/音调权威顺序：Utaer 文档（third_party/Utaer-Doc，含 NHK 音调资料）> 大辞林 > 例句自带 ruby；"
        "UniDic 读音或调型与权威资料不符时（如「琴」ごと→こと），以权威覆盖后重新推导。\n"
        "- 依据 Utaer 文档／新明解アクセント辞典规则复核补充/校正：助詞连链在已下降句节不再二次下降的前提下插入下降核；"
        "「の」特殊处理优先于单词固有调型（如 花の・米の・一日の）；接頭辞 お/ご 按 UniDic 表11 P1/P2/P4/P6/P13/P14 结合"
        "（後部 0 型保持平板：皿 さら 0 → お皿 おさら 0；ご利用 0；ごゆっくり 4）；"
        "提示助詞なら为 1 型（酒なら サケナ＼ラ；起伏式前部为第2単位 ナ＼ラ；用言＋なら按 NHK 下がり目挿入型）；"
        "なさい前接连用形按付属語決定型 〜ナサ＼イ（食べなさい タベナサ＼イ = LHHHL；おやすみなさい／ごめんなさい 同）；"
        "ない類（ない・ないで・なかった・なくて・なければ）及 ましょう・にくい／やすい・たかった等・そうだ（推量）・"
        "すぎる・らしい 按 NHK Ⅲ-2/Ⅲ-3 接続表；"
        "「一生懸命」「今まで」「何も」「その場」等整词条目按权威词典整体定调；"
        "句子级 H/L 连续高音平台（如 この理論 → このり↓ろん）按 L/H 标记决定下降位置，不依赖単位切分；"
        "助動詞「ず」与「ない」同型（知られず 0）、受身/使役活用（魅せられた 3、守らせて 3、守らせ 3、守らせない 4）、"
        "形式名詞「ものだ」保持 2 型；準体助詞「の」＋です按 NHK Ⅲ-1 1.2 取 デ＼ス（お返事が来ないのですが／お会いしたかったのですが）；"
        "助詞/助動詞连链在已下降句节不二次下降前提下插入下降核（反対なの → な↓の；過ご↓したのよ・食↓べたので 保持前部核）；"
        "接尾辞「たち／達」は前部が平板語のとき前に下降点を立てる（わたし↓たち、野生の動物↓たち、お客さん↓たち；前部が起伏式なら既存核を保持）；"
        "「これら」は NHK これら（コレ＼ラ）② とし、カタカナ同音語「コレラ」①と混同しない；"
        "受身（見られる3・見られ2・見られて2）；形容詞ク/シク活用の NHK 活用形音调（つよく1・うまく1・美しく3・注意深く4 等）；"
        "数词权威读法/アクセント（4時→よじ・2人→ふたり・一本→いっぽん・八番→はちばん・一ヶ月→いっかげつ・100円→ひゃくえん 等、NHK/大辞林＋NHK Ⅱ 回退）；"
        "「もう」は再来/另一个=0・已经/将要=1 の语境区分；假定形「ば」前必有下降点；连续 H 之间不出现下降点；"
        "「本の」「すべて＋無」、人名＋職称、NHK 多单位条目（自画自賛）等。\n"
        "- 音调层以结构化 HTML（句子级音调组 / 拍级 `span` 与 `data-*` 属性）生成；最高音高点"
        "以 CSS 绘制的“┐”下降线与前接高拍横线连成一体；不设音调开关，音调层始终显示。\n"
        "- 按已修复的《Jitendex中文音调版》主词典及主词典音调修复记录（2026-12-22 二轮＋追加复核）对齐单词调型："
        "メール⓪・リンク①・オンライン③・おいおい①・ふける②・フェデラル①・まま②（儘）等；"
        "同形异义/词性未决项按本机 NHK/大辞泉/大辞林/新明解词典区分"
        "（如 ああ 感動詞①/副詞⓪、たった 仅副词用法⓪，マス・ポール(人名)・させる 等不套用）。\n"
        "- 不确定条目的音调审核清单另行生成，不包含在本词典包内。\n")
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
        "每条追加基于 UniDic 2025.12 与 Utaer 文档（NHK 音调规则书/UniDic 手册）的全句音调标记；"
        "读音经 Utaer 文档音调资料/大辞林/原例句 ruby 权威校正；单词调型与已修复的 Jitendex 中文音调版主词典对齐；最高点以与横线连体的 ┐ 下降线标示，"
        "不设音调开关。\n\n"
        "Original Jitendex by Stephen Kraus (CC BY-SA 4.0). "
        "Example sentences provided by Tatoeba (CC BY 2.0 FR). "
        "Pitch data: UniDic (NINJAL, BSD) / Utaer engine (MIT) / NHK 日本語発音アクセント新辞典 / 大辞林 (local reference).\n"
        "完整署名与许可见随附 ATTRIBUTION.md 及词典内“%s”词条。" % (len(examples), ABOUT_KEY))
    mdd_path = os.path.join(out_dir, safe + ".mdd")
    y2m.write_mdd(mdd_path, [("\\style.css", css)], title=title, description="resources")
    mdx_path = os.path.join(out_dir, safe + ".mdx")
    y2m.write_mdx(mdx_path, records, title, description)
    print("wrote %s (%d bytes) and %s (%d bytes) in %.1fs" % (
        mdx_path, os.path.getsize(mdx_path), mdd_path, os.path.getsize(mdd_path), time.time() - t0))
    print("stats:", dict(stats), flush=True)
    print("reading corrections:", dict(corrections_count), flush=True)
    print("reading flags:", dict(flag_count), flush=True)
    write_audit(args.audit_md, args.audit_csv, audit_rows, stats)
    write_reading_fixes_csv(args.reading_fixes_csv, analysis_list)
    if args.stats_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.stats_out)), exist_ok=True)
        lines = []
        lines.append("# 例句词典全句音调版 生成统计（Utaer 文档/NHK 规则校正版）\n")
        lines.append("- 例句数：%d" % stats["sentences"])
        lines.append("- 音调单位：%d（平板 %d，单核 %d，单位内多核 %d）" % (
            stats["units_pitch"], stats["units_heiban"],
            stats["units_single_nucleus"], stats["units_multi_nucleus"]))
        lines.append("- 标点：%d；未知文本单位：%d" % (
            stats["puncts"], stats["units_unknown_text"]))
        lines.append("- 未收录词 token：%d" % stats["tokens_unknown"])
        lines.append("- ruby 文本与例句纯文本不一致的例句（已忽略 ruby 对齐）：%d" % ruby_text_mismatch)
        lines.append("- 读音修正 token：%d" % sum(corrections_count.values()))
        for k, v in corrections_count.most_common():
            lines.append("  - 来源 %s：%d" % (k, v))
        for k, v in flag_count.most_common():
            lines.append("  - 标记 %s：%d" % (k, v))
        lines.append("- 审核条目：%d" % len(audit_rows))
        cat_counts = collections.Counter()
        for r in audit_rows:
            for c in r["类型"].split("；"):
                cat_counts[c] += 1
        for k, v in cat_counts.most_common():
            lines.append("  - %s：%d" % (k, v))
        lines.append("\n## 读音修正示例（前 50 条）\n")
        lines.append("| Tatoeba | 例句 | 词 | 原发音 | 新读音 | 来源 | 标记 |")
        lines.append("|---|---|---|---|---|---|---|")
        shown = 0
        for ex, an in analysis_list:
            for t in an["tokens"]:
                rf = t.get("reading_fix")
                if not rf:
                    continue
                lines.append("| %s | %s | %s | %s | %s | %s | %s |" % (
                    ex["sid"], ex["ja_plain"].replace("|", "\\|"),
                    rf.get("surface"), rf.get("old_pron") or rf.get("old_reading"),
                    rf.get("new_reading"), rf.get("source"),
                    ",".join(rf.get("flags") or [])))
                shown += 1
                if shown >= 50:
                    break
            if shown >= 50:
                break
        with open(args.stats_out, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
        print("stats -> %s" % args.stats_out)
    if args.audit_md or args.audit_csv:
        print("audit -> %s / %s (%d rows)" % (args.audit_md, args.audit_csv, len(audit_rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
