#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Inventory remaining English UI markers / remnants and build the second
translation review table (UI labels, templates, language names, other remnants).

Writes:
  reports/english_ui_translation_table.csv
  reports/other_english_remnants.csv
  reports/英文标记与残留中文对照表.md
"""
import collections
import csv
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REP = os.path.join(ROOT, "reports")
SRC = os.path.join(ROOT, "jitendex-yomitan-zh-full-review-dedup-20260927")
CJK = re.compile(r"[぀-ヿ㐀-鿿]")

# ---------------- suggested translations ----------------
LABELS = {
    ("reference-label", "See also"): ("参见", "引用框（xref）标签"),
    ("sense-note-label", "Note"): ("注", "义项注释（sense-note）标签"),
    ("lang-source-label", "Language of Origin"): ("语源", "语源（lang-source）标签"),
    ("info-gloss-label", "Explanation"): ("说明", "补充说明（info-gloss）标签"),
    ("info-gloss-label", "Literally"): ("字面义", "补充说明（info-gloss）标签"),
    ("reference-label", "Antonym"): ("反义词", "反义框（antonym）标签"),
    ("info-gloss-label", "Figuratively"): ("比喻义", "补充说明（info-gloss）标签"),
    ("forms-label", "forms"): ("词形", "已在前一轮汉化（词头/胶囊表）"),
}

TEMPLATES = [
    ("redirect-note", "redirected from {原词}", "重定向自 {原词}",
     "重定向词条的说明文字（当前显示为「: redirected from X」）"),
    ("lang-source-quote", "{语言}: \"{引文}\"", "{语言}：“{引文}”",
     "语源中的引文格式（引文本身为外来原词，保留原文）"),
    ("lang-source-sep", " & ", "；",
     "语源中多个语言条目之间的连接符"),
]

LANGS = {
    "English": "英语", "French": "法语", "German": "德语", "Italian": "意大利语",
    "Chinese": "汉语", "Latin": "拉丁语", "Portuguese": "葡萄牙语", "Spanish": "西班牙语",
    "Korean": "韩语", "Dutch": "荷兰语", "Russian": "俄语", "Arabic": "阿拉伯语",
    "Sanskrit": "梵语", "Modern Greek": "现代希腊语", "Ainu": "阿伊努语",
    "Ancient Greek": "古希腊语", "Hindi": "印地语", "Hebrew": "希伯来语",
    "Thai": "泰语", "Turkish": "土耳其语", "Vietnamese": "越南语",
    "Hawaiian": "夏威夷语", "Swedish": "瑞典语", "Malay": "马来语",
    "Ukrainian": "乌克兰语", "Hungarian": "匈牙利语", "Indonesian": "印度尼西亚语",
    "Persian": "波斯语", "Finnish": "芬兰语", "Norwegian": "挪威语",
    "Afrikaans": "南非荷兰语（阿非利卡语）", "Tibetan": "藏语", "Mongolian": "蒙古语",
    "Danish": "丹麦语", "Malayalam": "马拉雅拉姆语", "Czech": "捷克语",
    "Polish": "波兰语", "Khmer": "高棉语", "Urdu": "乌尔都语", "Breton": "布列塔尼语",
    "Kurdish": "库尔德语", "Georgian": "格鲁吉亚语", "Icelandic": "冰岛语",
    "Romanian": "罗马尼亚语", "Yiddish": "意第绪语", "Somali": "索马里语",
    "Amharic": "阿姆哈拉语", "Tamil": "泰米尔语", "Maori": "毛利语",
    "Galician": "加利西亚语", "Lithuanian": "立陶宛语", "Uzbek": "乌兹别克语",
    "Lao": "老挝语", "Tagalog": "他加禄语", "Tahitian": "塔希提语",
    "Algonquian": "阿尔冈昆语", "Burmese": "缅甸语", "Bantu": "班图语",
    "Filipino": "菲律宾语", "Manchu": "满语", "Slovenian": "斯洛文尼亚语",
    "Croatian": "克罗地亚语", "Swahili": "斯瓦希里语", "Estonian": "爱沙尼亚语",
    "Armenian": "亚美尼亚语", "Mapudungun": "马普切语", "Bulgarian": "保加利亚语",
    "Bengali": "孟加拉语", "Kazakh": "哈萨克语", "Tajik": "塔吉克语",
    "Albanian": "阿尔巴尼亚语", "Azerbaijani": "阿塞拜疆语", "Turkmen": "土库曼语",
    "Malagasy": "马尔加什语", "Samoan": "萨摩亚语", "Nepali": "尼泊尔语",
    "Esperanto": "世界语",
    "Divehi; Dhivehi; Maldivian": "迪维希语（马尔代夫语）",
    "Sotho, Southern": "南索托语",
    "Kirghiz; Kyrgyz": "吉尔吉斯语",
}


def text_of(c):
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return "".join(text_of(x) for x in c)
    if isinstance(c, dict):
        return text_of(c.get("content", ""))
    return ""


def render_raw(c):
    """Render lang-source content: wasei tag spans -> {和制}."""
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return "".join(render_raw(x) for x in c)
    if isinstance(c, dict):
        d = c.get("data") or {}
        if d.get("class") == "tag":
            return "{和制}"
        return render_raw(c.get("content", ""))
    return ""


def parse_lang_part(part):
    p = part.strip()
    wasei = p.endswith("{和制}")
    if wasei:
        p = p[:-4]
    quote = None
    if ': "' in p and p.endswith('"'):
        lang, quote = p.split(': "', 1)
        quote = quote[:-1]
        lang = lang.strip()
    else:
        lang = p
    return lang, quote


def main():
    labels = collections.Counter()
    lang_tpl = collections.Counter()
    other_ant = collections.Counter()
    other_xref = collections.Counter()
    other_graph = collections.Counter()
    attr_names = collections.Counter()

    def walk(o):
        if isinstance(o, dict):
            if not o.get("tag"):
                return
            d = o.get("data") or {}
            dc = d.get("content", "")
            cls = d.get("class", "")
            c = o.get("content")
            if isinstance(c, str) and c.strip():
                if dc.endswith("-label") or "label" in cls or dc == "reference-label":
                    labels[(dc, c)] += 1
            if dc == "lang-source-content":
                lang_tpl[render_raw(c).strip()] += 1
            if dc in ("graphic-attribution", "antonym-glossary", "xref-glossary"):
                t = text_of(c).strip()
                if t:
                    if dc == "graphic-attribution":
                        other_graph[t] += 1
                    elif dc == "antonym-glossary":
                        other_ant[t] += 1
                    elif not CJK.search(t) and re.search(r"[A-Za-z]", t):
                        other_xref[t] += 1
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    for f in sorted(os.listdir(SRC)):
        if not re.match(r"^term_bank_\d+\.json$", f):
            continue
        with open(os.path.join(SRC, f), encoding="utf-8") as fh:
            for e in json.load(fh):
                for it in e[5]:
                    if isinstance(it, dict) and it.get("type") == "structured-content":
                        walk(it.get("content"))

    # ---- parse lang-source templates ----
    langs = collections.Counter()
    sep_occ = 0
    quote_occ = 0
    unknown = []
    for t, n in lang_tpl.items():
        if " & " in t:
            sep_occ += n
        if ': "' in t:
            quote_occ += n
        for part in t.split(" & "):
            lang, quote = parse_lang_part(part)
            if lang not in LANGS:
                unknown.append((t, lang))
            langs[lang] += n
            if not lang:
                unknown.append((t, repr(part)))

    # ---- build UI CSV ----
    ui_rows = []
    for (dc, text), n in sorted(labels.items(), key=lambda kv: -kv[1]):
        zh, note = LABELS.get((dc, text), ("", ""))
        ui_rows.append({
            "类型": "界面标签", "类别": "extra-label" if dc != "reference-label" else "",
            "代码": dc, "英文原文": text, "建议中文": zh,
            "出现次数": n, "备注": note or "未定义译文",
        })
    tmpl_counts = {"redirect-note": None, "lang-source-quote": quote_occ,
                   "lang-source-sep": sep_occ}
    # redirect note count requires a separate scan (list-type glossary items)
    redirect_occ = 0
    redirect_unique = 0
    for f in sorted(os.listdir(SRC)):
        if not re.match(r"^term_bank_\d+\.json$", f):
            continue
        with open(os.path.join(SRC, f), encoding="utf-8") as fh:
            for e in json.load(fh):
                for it in e[5]:
                    if isinstance(it, list) and len(it) > 1 and isinstance(it[1], list):
                        for note in it[1]:
                            if isinstance(note, str) and note.startswith("redirected from "):
                                redirect_occ += 1
    tmpl_counts["redirect-note"] = redirect_occ
    for code, en, zh, note in TEMPLATES:
        ui_rows.append({
            "类型": "文本模板", "类别": "", "代码": code,
            "英文原文": en, "建议中文": zh,
            "出现次数": tmpl_counts.get(code),
            "备注": note + ("；覆盖 %d 次出现" % redirect_occ if code == "redirect-note" else ""),
        })
    for lang, n in sorted(langs.items(), key=lambda kv: -kv[1]):
        ui_rows.append({
            "类型": "语言名称", "类别": "lang-source-content", "代码": lang,
            "英文原文": lang, "建议中文": LANGS.get(lang, ""),
            "出现次数": n,
            "备注": "语源中出现的语言名称（含 & 组合时按语言计次）",
        })
    os.makedirs(REP, exist_ok=True)
    ui_csv = os.path.join(REP, "english_ui_translation_table.csv")
    cols = ["序号", "类型", "类别", "代码", "英文原文", "建议中文", "出现次数", "备注"]
    with open(ui_csv, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for i, r in enumerate(ui_rows, 1):
            w.writerow([i] + [r[c] for c in cols[1:]])

    # ---- other remnants CSV ----
    rem_rows = []
    for t, n in sorted(other_ant.items(), key=lambda kv: -kv[1]):
        rem_rows.append(("反义词释义（antonym-glossary）", n, t, "内容（非标记）：建议制作翻译表后汉化"))
    for t, n in sorted(other_xref.items(), key=lambda kv: -kv[1]):
        rem_rows.append(("交叉引用释义（xref-glossary，纯英文）", n, t,
                         "内容（非标记）：多为专名/英文释义，建议人工确认"))
    for t, n in sorted(other_graph.items(), key=lambda kv: -kv[1]):
        rem_rows.append(("图片署名（graphic-attribution）", n, t,
                         "署名/许可信息（必要文本）：建议保留原文"))
    rem_rows.extend([
        ("来源链接名", 296919, "JMdict", "专有名称：保留"),
        ("来源链接名", 41020, "Tatoeba", "专有名称：保留"),
        ("来源链接名", 0, "[1] / [2] …", "例句角标编号：保留"),
    ])
    rem_csv = os.path.join(REP, "other_english_remnants.csv")
    with open(rem_csv, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["类型", "出现次数", "英文原文", "建议处理"])
        for row in rem_rows:
            w.writerow(row)

    # ---- Markdown ----
    md = []
    md.append("# 英文界面标记与残留英文对照表（待审核）\n")
    md.append("来源：`jitendex-yomitan-zh-full-review-dedup-20260927`。"
              "目标：尽可能排除词典中的英文元素（必要文本除外）。")
    md.append("机器可读表：`reports/english_ui_translation_table.csv`；"
              "其他英文残留全量清单：`reports/other_english_remnants.csv`。\n")
    md.append("## 一、界面标签（文字标记）\n")
    md.append("| 类型 | 代码 | 英文原文 | 建议中文 | 出现次数 | 备注 |")
    md.append("|---|---|---|---|---:|---|")
    lab_rows = [r for r in ui_rows if r["类型"] == "界面标签"]
    for r in sorted(lab_rows, key=lambda r: -(r["出现次数"] or 0)):
        md.append("| 界面标签 | `%s` | %s | **%s** | %s | %s |" % (
            r["代码"], r["英文原文"], r["建议中文"] or "（未定义）",
            f"{r['出现次数']:,}", r["备注"]))
    md.append("")
    md.append("## 二、文本模板\n")
    md.append("| 代码 | 英文原文 | 建议中文 | 出现次数 | 说明 |")
    md.append("|---|---|---|---:|---|")
    for r in [r for r in ui_rows if r["类型"] == "文本模板"]:
        md.append("| `%s` | %s | **%s** | %s | %s |" % (
            r["代码"], r["英文原文"].replace("|", "\\|"),
            r["建议中文"].replace("|", "\\|"),
            f"{r['出现次数']:,}", r["备注"]))
    md.append("")
    md.append("说明：语源内容内的 `wasei` 胶囊（4,114 处）已在上一轮汉化为「和制」；"
              "带引文的语源如 `English: \"free talking\"` 将变为 `英语：“free talking”`，"
              "引文为外来原词（必要文本）保留原样。\n")
    md.append("## 三、语言名称（语源 lang-source-content，%d 种）\n" % len(langs))
    md.append("| 代码 | 英文原文 | 建议中文 | 出现次数（按语言计） |")
    md.append("|---|---|---|---:|")
    for lang, n in sorted(langs.items(), key=lambda kv: -kv[1]):
        md.append("| `%s` | %s | **%s** | %s |" % (
            lang, lang, LANGS.get(lang, "（未定义）"), f"{n:,}"))
    md.append("")
    md.append("## 四、其他英文残留清单（非标记，供决策）\n")
    md.append("以下不属于“标记”，但确实是正文中仍为英文的内容；全量清单见 "
              "`reports/other_english_remnants.csv`。\n")
    md.append("| 类别 | 种类 | 出现次数 | 建议 | 示例 |")
    md.append("|---|---:|---:|---|---|")
    md.append("| 反义词释义 `antonym-glossary` | %d | %d | 建议汉化（内容，非标记） | %s |" % (
        len(other_ant), sum(other_ant.values()),
        (next(iter(other_ant), "")[:70] + "…")))
    md.append("| 交叉引用释义 `xref-glossary`（纯英文残留） | %d | %d | 人工确认（多为专名/英文释义） | %s |" % (
        len(other_xref), sum(other_xref.values()),
        (next(iter(other_xref), "")[:70])))
    md.append("| 图片署名 `graphic-attribution` | %d | %d | 保留原文（署名/许可，必要文本） | %s |" % (
        len(other_graph), sum(other_graph.values()),
        (next(iter(other_graph), "")[:70] + "…")))
    md.append("")
    md.append("必要且不翻译的文本：`JMdict` / `Tatoeba` 来源链接名、`[1] [2]` 例句角标、"
              "图片作者/许可协议名称、图中物种拉丁学名、语源引文中的外文原词、"
              "词典内“版权与署名”页及 MDX 头部英文署名（许可要求）。\n")
    md.append("## 五、待确认\n")
    md.append("1. 界面标签、文本模板、语言名称（第一至三节）是否全部按建议汉化？")
    md.append("2. 第四节的“反义词释义”（1,080 种 / 1,496 次纯英文释义）是否纳入本轮汉化？"
              "如需要，我会另外生成完整的英文→中文审核表。")
    md.append("3. 图片署名、JMdict/Tatoeba 等必要文本建议保持英文，是否同意？")
    md_path = os.path.join(REP, "英文标记与残留中文对照表.md")
    with open(md_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(md))
    print("labels:", len(labels), "lang templates:", len(lang_tpl),
          "languages:", len(langs), "unknown:", unknown[:5])
    print("other: antonym=%d/%d xref=%d/%d graph=%d/%d" % (
        len(other_ant), sum(other_ant.values()), len(other_xref),
        sum(other_xref.values()), len(other_graph), sum(other_graph.values())))
    print("wrote", ui_csv, "rows", len(ui_rows))
    print("wrote", rem_csv, "rows", len(rem_rows))
    print("wrote", md_path)


if __name__ == "__main__":
    main()
