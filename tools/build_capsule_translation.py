#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the capsule/tooltip Chinese translation review table (CSV + Markdown).

Reads the raw extraction reports/_raw_chips.json and
reports/_raw_nonchip_titles.txt (produced from the source Yomitan package by
tools/extract_capsules.py) and writes:
  reports/capsule_translation_table.csv
  reports/胶囊与提示中文对照表.md

The CSV is the reviewable source of truth used later by yomitan2mdx.py
(--translation-table) to localize capsule text and hover tooltips.
"""
import ast
import collections
import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REP = os.path.join(ROOT, "reports")

# keyed by data-sc-code (category part-of-speech-info)
POS = {
"adj-f": ("定语形", "作定语的名词或动词（连体修饰）"),
"adj-i": ("形容词", "形容词（い形容词／形容詞）"),
"adj-ix": ("形容词", "形容词（よい／いい类）"),
"adj-ku": ("ク活用", "「ク」型形容词（古语）"),
"adj-na": ("形容动词", "形容动词（な形容词／形容動詞）"),
"adj-nari": ("ナリ活用", "形容动词的文言形式（ナリ活用）"),
"adj-no": ("ノ格名词", "可接格助词「の」的名词"),
"adj-pn": ("连体词", "连体词（連体詞）"),
"adj-shiku": ("シク活用", "「シク」型形容词（古语）"),
"adj-t": ("タリ活用", "「タリ」型形容词"),
"adv": ("副词", "副词（副詞）"),
"adv-to": ("ト副词", "接「と」的副词"),
"aux": ("辅助词", "辅助词（auxiliary）"),
"aux-adj": ("补助形容词", "补助形容词（auxiliary adjective）"),
"aux-v": ("助动词", "助动词（auxiliary verb）"),
"conj": ("接续词", "接续词（连词）"),
"cop": ("系词", "系词（コピュラ）"),
"ctr": ("量词", "量词（计数单位）"),
"exp": ("惯用表达", "惯用表达（短语、从句等）"),
"int": ("感叹词", "感叹词（感動詞）"),
"n": ("名词", "名词（普通名词）"),
"n-pref": ("名词前缀", "用作前缀的名词"),
"n-suf": ("名词后缀", "用作后缀的名词"),
"num": ("数词", "数词"),
"pn": ("代词", "代词"),
"pref": ("前缀", "前缀"),
"prt": ("助词", "助词"),
"suf": ("后缀", "后缀"),
"unc": ("未分类", "未分类"),
"v-unspec": ("动词", "动词（未指明活用类型）"),
"v1": ("一段", "一段动词"),
"v1-s": ("一段（特殊）", "一段动词——くれる特殊类"),
"v2a-s": ("二段", "二段动词（「う」结尾，古语）"),
"v2b-k": ("二段", "二段动词（上二段・「ぶ」结尾，古语）"),
"v2d-s": ("二段", "二段动词（下二段・「づ」结尾，古语）"),
"v2g-k": ("二段", "二段动词（上二段・「ぐ」结尾，古语）"),
"v2g-s": ("二段", "二段动词（下二段・「ぐ」结尾，古语）"),
"v2h-k": ("二段", "二段动词（上二段・「ふ」结尾，古语）"),
"v2h-s": ("二段", "二段动词（下二段・「ふ」结尾，古语）"),
"v2k-k": ("二段", "二段动词（上二段・「く」结尾，古语）"),
"v2k-s": ("二段", "二段动词（下二段・「く」结尾，古语）"),
"v2m-s": ("二段", "二段动词（下二段・「む」结尾，古语）"),
"v2n-s": ("二段", "二段动词（下二段・「ぬ」结尾，古语）"),
"v2r-k": ("二段", "二段动词（上二段・「る」结尾，古语）"),
"v2r-s": ("二段", "二段动词（下二段・「る」结尾，古语）"),
"v2s-s": ("二段", "二段动词（下二段・「す」结尾，古语）"),
"v2t-k": ("二段", "二段动词（上二段・「つ」结尾，古语）"),
"v2t-s": ("二段", "二段动词（下二段・「つ」结尾，古语）"),
"v2w-s": ("二段", "二段动词（下二段・「う」结尾并采用「ゑ」活用，古语）"),
"v2y-k": ("二段", "二段动词（上二段・「ゆ」结尾，古语）"),
"v2y-s": ("二段", "二段动词（下二段・「ゆ」结尾，古语）"),
"v2z-s": ("二段", "二段动词（下二段・「ず」结尾，古语）"),
"v4b": ("四段", "四段动词（「ぶ」结尾，古语）"),
"v4g": ("四段", "四段动词（「ぐ」结尾，古语）"),
"v4h": ("四段", "四段动词（「ふ」结尾，古语）"),
"v4k": ("四段", "四段动词（「く」结尾，古语）"),
"v4m": ("四段", "四段动词（「む」结尾，古语）"),
"v4r": ("四段", "四段动词（「る」结尾，古语）"),
"v4s": ("四段", "四段动词（「す」结尾，古语）"),
"v4t": ("四段", "四段动词（「つ」结尾，古语）"),
"v5aru": ("五段（特殊）", "五段动词——ある特殊类（-aru）"),
"v5b": ("五段", "五段动词（「ぶ」结尾）"),
"v5g": ("五段", "五段动词（「ぐ」结尾）"),
"v5k": ("五段", "五段动词（「く」结尾）"),
"v5k-s": ("五段（特殊）", "五段动词——行く／ゆく特殊类"),
"v5m": ("五段", "五段动词（「む」结尾）"),
"v5n": ("五段", "五段动词（「ぬ」结尾）"),
"v5r": ("五段", "五段动词（「る」结尾）"),
"v5r-i": ("五段（不规则）", "五段动词（「る」结尾，不规则动词）"),
"v5s": ("五段", "五段动词（「す」结尾）"),
"v5t": ("五段", "五段动词（「つ」结尾）"),
"v5u": ("五段", "五段动词（「う」结尾）"),
"v5u-s": ("五段（特殊）", "五段动词（「う」结尾，特殊类）"),
"vi": ("自动词", "自动词（不及物动词）"),
"vk": ("カ变", "カ变动词——来る特殊类"),
"vn": ("ヌ变", "ヌ变动词（不规则）"),
"vr": ("ラ变", "ラ变动词（不规则，终止形以「り」结尾）"),
"vs": ("サ变", "サ变动词（接助动词「する」的名词或分词）"),
"vs-c": ("文语サ变", "文语サ变动词（现代「する」的前身）"),
"vs-i": ("サ变", "サ变动词（包含型）"),
"vs-s": ("サ变", "サ变动词（特殊类）"),
"vt": ("他动词", "他动词（及物动词）"),
"vz": ("ザ变", "一段动词——ザ变（「-じる」类动词的异形）"),
}

MISC = {
"abbr": ("缩写", "缩写（略语）"),
"arch": ("古语", "古语（古旧用法）"),
"chn": ("儿语", "儿童用语"),
"col": ("口语", "口语（口语表达）"),
"dated": ("过时", "过时用语"),
"derog": ("贬义", "贬义（轻蔑语）"),
"euph": ("委婉语", "委婉表达"),
"fam": ("亲昵", "亲昵用语（亲近说法）"),
"fem": ("女性用语", "女性用语"),
"form": ("书面语", "正式或书面用语"),
"hist": ("历史", "历史用语"),
"hon": ("尊敬语", "尊敬语（尊他语）"),
"hum": ("谦让语", "谦让语（自谦语）"),
"id": ("惯用语", "惯用表达（成语性表达）"),
"joc": ("诙谐", "诙谐、幽默用语"),
"leg": ("传说", "传说用语"),
"m-sl": ("漫画俚语", "漫画俚语"),
"male": ("男性用语", "男性用语"),
"net-sl": ("网络用语", "网络俚语（网络用语）"),
"obs": ("废语", "已废弃用语"),
"on-mim": ("拟声拟态", "拟声词或拟态词"),
"person": ("人名", "特定人物的全名"),
"place": ("地名", "地名"),
"poet": ("诗歌用语", "诗歌用语"),
"pol": ("礼貌语", "礼貌语（丁宁语）"),
"proverb": ("谚语", "谚语（格言）"),
"quote": ("引语", "引文（引用语）"),
"rare": ("罕用", "罕用词"),
"relig": ("宗教", "宗教用语"),
"sens": ("敏感", "敏感用语"),
"sl": ("俚语", "俚语"),
"uk": ("假名", "通常只使用假名书写"),
"vulg": ("粗俗", "粗俗表达或词语"),
"work": ("作品名", "艺术作品、文学、音乐等作品名"),
"yoji": ("四字熟语", "四字熟语（四字成语）"),
}

FIELD = {
"Buddh": ("佛教", "佛教"), "Christn": ("基督教", "基督教"), "MA": ("武术", "武术"),
"Shinto": ("神道", "神道"), "agric": ("农业", "农业"), "anat": ("解剖学", "解剖学"),
"archeol": ("考古学", "考古学"), "archit": ("建筑学", "建筑学"), "art": ("艺术", "艺术、美学"),
"astron": ("天文学", "天文学"), "audvid": ("视听", "视听（影音）"), "aviat": ("航空", "航空"),
"baseb": ("棒球", "棒球"), "biochem": ("生物化学", "生物化学"), "biol": ("生物学", "生物学"),
"bot": ("植物学", "植物学"), "boxing": ("拳击", "拳击"), "bus": ("商业", "商业"),
"cards": ("纸牌游戏", "纸牌游戏（卡牌游戏）"), "chem": ("化学", "化学"), "chmyth": ("中国神话", "中国神话"),
"civeng": ("土木工程", "土木工程"), "cloth": ("服装", "服装"), "comp": ("计算机", "计算机（计算技术）"),
"cryst": ("晶体学", "结晶学（晶体学）"), "dent": ("牙科", "牙科学（牙科）"), "ecol": ("生态学", "生态学"),
"econ": ("经济学", "经济学"), "elec": ("电气", "电学、电气工程"), "electr": ("电子学", "电子学"),
"embryo": ("胚胎学", "胚胎学"), "engr": ("工程学", "工程学"), "ent": ("昆虫学", "昆虫学"),
"figskt": ("花样滑冰", "花样滑冰"), "film": ("电影", "电影"), "finc": ("金融", "金融"),
"fish": ("钓鱼", "钓鱼（垂钓）"), "food": ("食物", "食物、烹饪"), "gardn": ("园艺", "园艺、园艺学"),
"genet": ("遗传学", "遗传学"), "geogr": ("地理学", "地理学"), "geol": ("地质学", "地质学"),
"geom": ("几何学", "几何学"), "go": ("围棋", "围棋"), "golf": ("高尔夫", "高尔夫"),
"gramm": ("语法", "语法"), "grmyth": ("希腊神话", "希腊神话"), "hanaf": ("花札", "花札（日本花牌）"),
"horse": ("赛马", "赛马"), "internet": ("互联网", "互联网（Internet）"), "jpmyth": ("日本神话", "日本神话"),
"kabuki": ("歌舞伎", "歌舞伎"), "law": ("法律", "法律"), "ling": ("语言学", "语言学"),
"logic": ("逻辑学", "逻辑学"), "mahj": ("麻将", "麻将"), "manga": ("漫画", "漫画"),
"math": ("数学", "数学"), "mech": ("机械工程", "机械工程"), "med": ("医学", "医学"),
"met": ("气象学", "气象学"), "mil": ("军事", "军事"), "min": ("矿物学", "矿物学"),
"mining": ("采矿", "采矿（矿业）"), "motor": ("赛车运动", "赛车运动（赛车）"), "music": ("音乐", "音乐"),
"noh": ("能乐", "能乐（能剧）"), "ornith": ("鸟类学", "鸟类学"), "paleo": ("古生物学", "古生物学"),
"pathol": ("病理学", "病理学"), "pharm": ("药理学", "药理学"), "phil": ("哲学", "哲学"),
"photo": ("摄影", "摄影"), "physics": ("物理学", "物理学"), "physiol": ("生理学", "生理学"),
"politics": ("政治", "政治"), "print": ("印刷", "印刷"), "prowres": ("职业摔角", "职业摔角"),
"psy": ("精神病学", "精神病学"), "psyanal": ("精神分析", "精神分析"), "psych": ("心理学", "心理学"),
"rail": ("铁路", "铁路"), "rommyth": ("罗马神话", "罗马神话"), "shogi": ("将棋", "将棋（日本将棋）"),
"ski": ("滑雪", "滑雪"), "sports": ("体育", "体育"), "stat": ("统计学", "统计学"),
"stockm": ("股票市场", "股票市场"), "sumo": ("相扑", "相扑"), "surg": ("外科", "外科（外科学）"),
"telec": ("电信", "电信（电信通信）"), "tradem": ("商标", "商标"), "tv": ("电视", "电视"),
"vet": ("兽医学", "兽医学（兽医用语）"), "vidg": ("电子游戏", "电子游戏"), "zool": ("动物学", "动物学"),
}

DIALECT = {
"bra": ("巴西", "巴西葡萄牙语"), "hob": ("北海道", "北海道方言"),
"ksb": ("关西", "关西方言（近畿方言）"), "ktb": ("关东", "关东方言"),
"kyb": ("京都", "京都方言"), "kyu": ("九州", "九州方言"),
"nab": ("长野", "长野方言"), "osb": ("大阪", "大阪方言"),
"rkb": ("琉球", "琉球方言（冲绳方言）"), "thb": ("东北", "东北方言（日本东北）"),
"tsb": ("土佐", "土佐方言"), "tsug": ("津轻", "津轻方言"),
}

SPECIAL = {
("forms-label", ""): ("词形", "拼写与读音变体"),
("lang-source-wasei", ""): ("和制", "和制词（在日本创造的借词）"),
}

BY_CAT = {
    "part-of-speech-info": POS,
    "misc-info": MISC,
    "field-info": FIELD,
    "dialect-info": DIALECT,
}
CAT_ZH = {
    "part-of-speech-info": "词性",
    "misc-info": "用法/语域",
    "field-info": "领域",
    "dialect-info": "方言/地区",
    "forms-label": "活用表标签",
    "lang-source-wasei": "造词来源",
}

# entry-level definitionTags (tag_bank_1.json): display name -> (zh text, zh tooltip)
# counts are computed from the source term banks by the extractor (passed via json)
ENTRY_TAGS = {
    "★": ("★", "高优先级词条"),
    "priority form": ("优先词形", "本词条的高优先级拼写或读音"),
    "irregular form": ("不规则词形", "本词条的不规则拼写或读音"),
    "old kanji form": ("旧字体", "旧字体（旧字形）"),
    "obsolete reading": ("废弃读音", "本词条的古旧或废弃读音"),
    "rarely used form": ("罕用词形", "本词条的罕用词形"),
    "ateji form": ("借字", "借字表音（当て字）"),
    "special reading": ("特殊读音", "熟字训（汉字词组的惯用读法）或义训（特定汉字的特殊读法）"),
}

# non-capsule hover tooltips (forms table markers etc.): English title -> zh
OTHER_TITLES = {
    "valid form/reading combination": "有效的词形／读音组合",
    "rarely used form": "罕用词形",
    "high priority form": "高优先级词形",
    "no associated kanji forms": "无对应的汉字词形",
    "irregular form": "不规则词形",
    "archaic or obsolete reading": "古旧或废弃读音",
    "valid only for these forms and/or readings": "仅适用于这些词形和／或读音",
    "reading applies only to this sense number": "该读音仅适用于此义项编号",
    "reading applies to every sense number above": "该读音适用于上述所有义项编号",
    "ateji (phonetic) reading": "借字表音（当て字）读音",
    "old kanji form (kyūjitai)": "旧字体（旧字形）",
    "form applies to every sense number above": "该词形适用于上述所有义项编号",
    "form applies only to this sense number": "该词形仅适用于此义项编号",
    "reading applies only to these sense numbers": "该读音仅适用于这些义项编号",
    "jukujikun (idiomatic reading of a kanji compound) or gikun (idiosyncratic reading of a particular kanji)":
        "熟字训（汉字词组的惯用读法）或义训（特定汉字的特殊读法）",
    "form applies only to these sense numbers": "该词形仅适用于这些义项编号",
}
OLD_CHAR_PATTERN_EN = "{旧字} is the old character form of {新字}"
OLD_CHAR_PATTERN_ZH = "{旧字} 是 {新字} 的旧字体"


def main():
    raw = json.load(open(os.path.join(REP, "_raw_chips.json"), encoding="utf-8"))
    # raw rows: [content, code, text, title, count]
    rows = []
    for c, cd, tx, ti, n in raw:
        zh = BY_CAT.get(c, {}).get(cd) or SPECIAL.get((c, cd))
        if not zh:
            raise SystemExit("missing translation for %r %r %r" % (c, cd, tx))
        rows.append({
            "类型": "正文胶囊",
            "类别": CAT_ZH.get(c, c),
            "代码": cd,
            "英文胶囊文字": tx,
            "英文提示文字": ti,
            "建议中文胶囊文字": zh[0],
            "建议中文提示文字": zh[1],
            "出现次数": n,
            "备注": "",
        })
    # entry tags
    tag_counts = collections.Counter()
    for f in sorted(os.listdir(os.path.join(ROOT, "jitendex-yomitan-zh-full-review-dedup-20260927"))):
        if f.startswith("term_bank_") and f.endswith(".json"):
            for e in json.load(open(os.path.join(ROOT, "jitendex-yomitan-zh-full-review-dedup-20260927", f), encoding="utf-8")):
                for t in (e[2] or "").split(" "):
                    if t:
                        tag_counts[t.replace("\xa0", " ")] += 1
    tagbank = json.load(open(os.path.join(ROOT, "jitendex-yomitan-zh-full-review-dedup-20260927", "tag_bank_1.json"), encoding="utf-8"))
    for name, cat, order, desc, level in tagbank:
        disp = name.replace("\xa0", " ")
        zh = ENTRY_TAGS.get(disp)
        if not zh:
            raise SystemExit("missing entry tag translation: %r" % disp)
        rows.append({
            "类型": "词头胶囊",
            "类别": "词头标签（tag_bank）",
            "代码": disp,
            "英文胶囊文字": disp,
            "英文提示文字": desc,
            "建议中文胶囊文字": zh[0],
            "建议中文提示文字": zh[1],
            "出现次数": tag_counts.get(disp, 0),
            "备注": "分类=%s" % cat,
        })
    # non-capsule tooltips
    nonchip = []
    for line in open(os.path.join(REP, "_raw_nonchip_titles.txt"), encoding="utf-8"):
        n, k = line.rstrip("\n").split("\t", 1)
        nonchip.append((int(n), ast.literal_eval(k)))
    old_total = 0
    old_rows = 0
    for n, (tag, cls, content, code, title) in nonchip:
        if "is the old character form of" in title:
            old_total += n
            old_rows += 1
            continue
        zh = OTHER_TITLES.get(title)
        if not zh:
            raise SystemExit("missing non-capsule tooltip translation: %r" % title)
        rows.append({
            "类型": "附加：表单悬浮提示（非胶囊）",
            "类别": "span" + (("." + cls) if cls else ""),
            "代码": cls,
            "英文胶囊文字": "（无胶囊文字）",
            "英文提示文字": title,
            "建议中文胶囊文字": "（无）",
            "建议中文提示文字": zh,
            "出现次数": n,
            "备注": "词形/活用表单元格的鼠标悬浮提示",
        })
    rows.append({
        "类型": "附加：表单悬浮提示（非胶囊）",
        "类别": "span.old-character",
        "代码": "old-character",
        "英文胶囊文字": "（旧字体汉字）",
        "英文提示文字": "{旧字} is the old character form of {新字}",
        "建议中文胶囊文字": "（不变）",
        "建议中文提示文字": "{旧字} 是 {新字} 的旧字体",
        "出现次数": old_total,
        "备注": "共 %d 种旧字/新字组合，按模板逐条替换" % old_rows,
    })

    # ---- CSV ----
    cols = ["序号", "类型", "类别", "代码", "英文胶囊文字", "英文提示文字",
            "建议中文胶囊文字", "建议中文提示文字", "出现次数", "备注"]
    csv_path = os.path.join(REP, "capsule_translation_table.csv")
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for i, r in enumerate(rows, 1):
            w.writerow([i] + [r[c] for c in cols[1:]])

    # ---- Markdown ----
    md = []
    md.append("# 胶囊文字与悬浮提示中文翻译对照表（待审核）\n")
    md.append("来源：`jitendex-yomitan-zh-full-review-dedup-20260927`（Jitendex.org [2026-08-11] 中文版 全库校订去重版）。")
    md.append("本表同时保存为 CSV：`reports/capsule_translation_table.csv`（可用 Excel 编辑，建议直接修改“建议中文胶囊文字 / 建议中文提示文字”两列后回复确认）。\n")
    md.append("统计：")
    n_content = sum(1 for r in rows if r["类型"] == "正文胶囊")
    n_entry = sum(1 for r in rows if r["类型"] == "词头胶囊")
    n_other = sum(1 for r in rows if r["类型"].startswith("附加"))
    md.append("- 正文胶囊（`span[data-sc-class=\"tag\"]`）：%d 种（覆盖 %d 次出现）" % (
        n_content, sum(r["出现次数"] for r in rows if r["类型"] == "正文胶囊")))
    md.append("- 词头胶囊（`definitionTags` / tag_bank）：%d 种（覆盖 %d 次出现）" % (
        n_entry, sum(r["出现次数"] for r in rows if r["类型"] == "词头胶囊")))
    md.append("- 附加非胶囊悬浮提示（词形/活用表）：%d 行（另含 1 条旧字体模板，覆盖 %d 次出现）\n" % (
        n_other - 1, old_total))
    md.append("说明：汉化只替换胶囊内文字与 `title` 提示文字，不改变标签结构、`data-sc-*` 属性、`title` 的挂载位置及样式；源数据中的 `data-sc-code`（如 `n`、`adj-i`、`v5r`）保持不变。\n")

    groups = [
        ("正文胶囊", "词性", "一、词性胶囊（part-of-speech-info）"),
        ("正文胶囊", "用法/语域", "二、用法/语域胶囊（misc-info）"),
        ("正文胶囊", "领域", "三、领域胶囊（field-info）"),
        ("正文胶囊", "方言/地区", "四、方言/地区胶囊（dialect-info）"),
        ("正文胶囊", "活用表标签", "五、活用表标签胶囊（forms-label）"),
        ("正文胶囊", "造词来源", "六、造词来源胶囊（lang-source-wasei）"),
        ("词头胶囊", "词头标签（tag_bank）", "七、词头胶囊（definitionTags，来自 tag_bank_1.json）"),
    ]
    for typ, cat, title in groups:
        sub = [r for r in rows if r["类型"] == typ and r["类别"] == cat]
        md.append("## %s（%d 种）\n" % (title, len(sub)))
        md.append("| 代码 | 英文胶囊文字 | 英文提示文字 | 建议中文胶囊文字 | 建议中文提示文字 | 次数 |")
        md.append("|---|---|---|---|---|---:|")
        for r in sub:
            md.append("| `%s` | %s | %s | **%s** | %s | %s |" % (
                r["代码"], r["英文胶囊文字"].replace("|", "\\|"),
                r["英文提示文字"].replace("|", "\\|"),
                r["建议中文胶囊文字"], r["建议中文提示文字"].replace("|", "\\|"),
                f"{r['出现次数']:,}"))
        md.append("")
    md.append("## 八、附加：词形/活用表的悬浮提示（非胶囊，可选汉化）\n")
    md.append("这些 `title` 挂在词形/活用表的符号格（如 △ ◇ ✕ 等）上，不是胶囊，但同为鼠标悬浮提示。\n")
    md.append("| 所在元素 | 英文提示文字 | 建议中文提示文字 | 次数 |")
    md.append("|---|---|---|---:|")
    for r in rows:
        if r["类型"].startswith("附加"):
            md.append("| `%s` | %s | **%s** | %s |" % (
                r["类别"], r["英文提示文字"].replace("|", "\\|"),
                r["建议中文提示文字"], f"{r['出现次数']:,}"))
    md.append("")
    md.append("## 待确认事项\n")
    md.append("1. 词性胶囊按日语语法惯用中文术语翻译（如 `v1`→一段、`v5r`→五段、`adj-na`→形容动词、`vs`→サ变、`uk`→假名、`exp`→惯用表达）；如你偏好其他译名，可直接在 CSV 对应行修改。")
    md.append("2. 英文原胶囊有共用文字的情况（如 `5-dan` 对应 9 个 `v5*` 代码、`suru` 对应 `vs/vs-i/vs-s`、`suffix` 对应 `suf/n-suf`），本表将中文胶囊文字保持相同（五段 / サ变 / 后缀），完整差异放在提示文字中；若希望胶囊本身也区分（如「五段(る)」），可在 CSV 中直接改。")
    md.append("3. 第八节“附加”项（非胶囊的表格悬浮提示，含“旧字体”模板）是否一并汉化，请一并确认（默认一并汉化）。")
    md.append("4. `★` 胶囊文字保持 `★` 不变，仅汉化其提示文字“高优先级词条”。\n")

    md_path = os.path.join(REP, "胶囊与提示中文对照表.md")
    with open(md_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(md))
    print("wrote", csv_path, len(rows), "rows")
    print("wrote", md_path)


if __name__ == "__main__":
    main()
