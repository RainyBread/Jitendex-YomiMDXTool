#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Update the existing Jitendex-ZH MDX with:

  1. aligned furigana split for headword rubies (JmdictFurigana + DP fallback);
  2. a pitch-accent nucleus numeral (⓪/①/②/③...) appended to every headword
     after a space, as plain normal-weight text (inherit font size/family).

Accent authority: UniDic exact single-token aType -> NHK / Daijisen exact
lookup fallback (see tools/accent_core.py).  Every headword is processed by
the pipeline; headwords without a confident accent are left unchanged.
Kana-only dictionary entries (orth is None) are matched by a script-preserving
surface index when UniDic has an exact token, so UniDic-vs-NHK conflicts for
plain kana headwords are resolved in favour of NHK.  An out-of-range UniDic
aType may fall back to NHK via the UniDic lemma orthography (same reading).

Round-4 additions: NHK adjective con_table (ク/シク活用, --adj-forms),
passive verb rule, numeral authority fallback, NHK multi-unit accents
(rendered in one span as ①・⓪; all-heiban units collapse to ⓪), plus a
post-pass propagating unambiguous accents to numeral orthography variants
and same-record variant spellings (D3/F; gloss/POS-aware, conflicts left).

Also writes an audit report (only doubtful cases) under --audit-dir.

Usage:
  python tools/update_mdx_accent.py \
      --input-mdx "fixed/<Title>/<Title>.mdx" \
      --out-dir "fixed/<Title>（音调版）" \
      --title "<Title>（音调版）" \
      --accent-db reports/accent_db.pkl \
      --jf third_party/JmdictFurigana/JmdictFurigana.json \
      --unidic ../unidic-cwj-202512 --mecabrc ../Touitsu/data/mecabrc \
      --media-root "<yomitan src>/jitendex" \
      --style tools/assets/style.css --attribution tools/assets/ATTRIBUTION.md \
      --audit-dir reports/after_accent
"""
import argparse
import collections
import csv
import html
import os
import re
import shutil
import sys
import time
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from accent_core import AccentEngine  # noqa: E402
from furigana_split import FuriganaSplitter  # noqa: E402
from mdict_utils.base.readmdict import MDX  # noqa: E402
import yomitan2mdx as y2m  # noqa: E402

ABOUT_KEY = y2m.ABOUT_KEY
HW_RE = re.compile(r'(<div class="headword">)(.*?)(</div>)')
RUBY_RE = re.compile(r"^<ruby>(.*?)<rt>(.*?)</rt></ruby>$", re.S)
RUBY_INNER_RE = re.compile(r"<ruby>(.*?)<rt>(.*?)</rt></ruby>", re.S)
PITCH_SPAN_RE = re.compile(r'\s*<span class="pitch-accent">([^<]*)</span>')
VARIANT_LABELS = ["优先词形", "罕用词形", "不规则词形", "借字", "假名",
                  "旧字体", "★", "＊", "废弃读音", "词形"]
VARIANT_POS_SKIP = {"uk", "rare", "arch", "obs", "sens", "abbr", "yoji", "id", "exp"}

PITCH_CSS = """
/* ---- accent-edition additions ----------------------------------------- */
/* Pitch-accent numeral appended after the headword: normal weight, same
   font size and font family as the headword itself. */
.entry .headword .pitch-accent {
    font-weight: normal;
    font-size: inherit;
    font-family: inherit;
    font-style: normal;
}
"""

AUDIT_HEADER = ["表記", "读音", "判定音调", "来源", "疑点类型", "UniDic", "NHK", "大辞泉", "说明"]


def circled(n):
    """0 -> ⓪, 1..20 -> ①..⑳, 21..35 -> ㉑..㉟, 36..50 -> ㊱..㊿."""
    if n is None:
        return ""
    if n == 0:
        return "⓪"
    if 1 <= n <= 20:
        return chr(0x2460 + n - 1)
    if 21 <= n <= 35:
        return chr(0x3251 + n - 21)
    if 36 <= n <= 50:
        return chr(0x32b1 + n - 36)
    return "(%d)" % n


def format_accent(dec):
    """Render a decision: ① for single-unit, ①・⓪ for NHK multi-unit."""
    seq = dec.get("atype_seq")
    if seq and len(seq) > 1:
        return "・".join(circled(n) for n in seq)
    return circled(dec.get("atype"))


def fmt_unidic(dec):
    if dec.get("unidic"):
        u = dec["unidic"]
        return "%d%s" % (u["atype"], "(多值%s)" % u["aType_raw"] if u.get("multi") else "")
    return "—(%s)" % dec.get("unidic_reason", "")


def fmt_hits(hits):
    if not hits:
        return "—"
    parts = []
    for h in hits[:3]:
        n = "/".join(str(x) for x in h["nuclei"])
        parts.append("%s[%s]" % (h.get("raw", ""), n))
    return "；".join(parts)


def write_audit(audit_dir, engine, stats):
    os.makedirs(audit_dir, exist_ok=True)
    flagged = []
    for dec in engine._decisions.values():
        if not dec.get("flags"):
            continue
        flagged.append(dec)
    flagged.sort(key=lambda d: (d["term"], d["reading"]))
    csv_path = os.path.join(audit_dir, "音调审核明细.csv")
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(AUDIT_HEADER)
        for dec in flagged:
            w.writerow([
                dec["term"], dec["reading"],
                format_accent(dec) if dec["atype"] is not None else "（无）",
                dec.get("source") or "",
                "；".join(dec["flags"]),
                fmt_unidic(dec),
                fmt_hits(dec.get("nhk_hits")),
                fmt_hits(dec.get("dj_hits")),
                "；".join(dec.get("detail") or []),
            ])
    # category counts
    cat = collections.Counter()
    for dec in flagged:
        for fl in dec["flags"]:
            cat[fl] += 1
    # markdown summary
    md_path = os.path.join(audit_dir, "音调审核明细.md")
    lines = []
    lines.append("# 音调审核明细（仅收录有疑点词条）\n")
    lines.append("本明细仅列出主词典音调标注流水线中带有疑点的词条；"
                 "其余词条为 UniDic 单 token 完全匹配或音调词典精确匹配且无冲突。\n")
    by_pair = {}
    for d in engine._decisions.values():
        pk = (d["term"], d["reading"])
        prev = by_pair.get(pk)
        if prev is None or (prev.get("atype") is None and d.get("atype") is not None):
            by_pair[pk] = d
    src_counts = collections.Counter((d.get("source") or "无") for d in by_pair.values()
                                     if d.get("atype") is not None)
    lines.append("- 唯一词头（表记+读音）总数：%d" % stats["unique_pairs"])
    lines.append("- 成功追加音调序号：%d（未确定音调、保持原样：%d）" % (
        stats["accent_added_unique"], stats["unique_pairs"] - stats["accent_added_unique"]))
    lines.append("- 音调来源分布：" + "；".join("%s %d" % (k, v) for k, v in src_counts.most_common()))
    lines.append("- 疑点词条数：%d" % len(flagged))
    lines.append("- 完整明细 CSV：`音调审核明细.csv`（UTF-8 BOM，可用 Excel 打开）\n")
    lines.append("## 疑点类别统计\n")
    lines.append("| 类别 | 数量 | 含义 |\n|---|---|---|")
    meanings = {
        "conflict_unidic_nhk": "UniDic 完全匹配与 NHK 精确匹配音调核不一致（已取 NHK，需人工确认）",
        "conflict_nhk_daijisen": "NHK 与大辞泉同词条音调核不一致（已取 NHK）",
        "conflict_unidic_daijisen": "UniDic 完全匹配与大辞泉不一致（无 NHK 条目，取 UniDic）",
        "dict_multi_candidate": "音调词典列出多个不同音调核（已取首选）",
        "dict_fuzzy_match": "音调词典多候选读音匹配不够精确（已按相似度取首选）",
        "dict_tolerated_only": "仅命中“許容”等非首选音调",
        "unidic_multi_atype": "UniDic aType 为多值（已取首值）",
        "orth_only_match": "词条无读音，按表记匹配音调词典得到唯一音调",
        "adj_con_table": "NHK 形容词活用形表（con_table）：活用形/原形表记补标或修正",
        "passive_rule": "受身形规则（原形平板→平板，起伏→总拍数−1）补标",
        "numeral_authority": "数词/助数词权威索引补标",
        "nhk_multi_phrase": "NHK 多单位音调（multi_phrase）：同 span 以・分隔（全段平板用⓪）",
    }
    for k, v in cat.most_common():
        lines.append("| `%s` | %d | %s |" % (k, v, meanings.get(k, "")))
    # conflict tables (all rows)
    for key, title in (("conflict_unidic_nhk", "UniDic 与 NHK 音调冲突"),
                       ("conflict_nhk_daijisen", "NHK 与大辞泉音调冲突"),
                       ("conflict_unidic_daijisen", "UniDic 与大辞泉音调冲突")):
        rows = [d for d in flagged if key in d["flags"]]
        if not rows:
            continue
        lines.append("\n## %s（%d 条）\n" % (title, len(rows)))
        lines.append("| 表記 | 读音 | 判定音调 | 来源 | UniDic | NHK | 大辞泉 | 说明 |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for d in rows:
            lines.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
                d["term"].replace("|", "\\|"), d["reading"].replace("|", "\\|"),
                format_accent(d) if d["atype"] is not None else "（无）",
                d.get("source") or "",
                fmt_unidic(d), fmt_hits(d.get("nhk_hits")), fmt_hits(d.get("dj_hits")),
                "；".join(d.get("detail") or []).replace("|", "\\|")))
    # bulk categories: first examples + pointer to CSV
    for key, title in (("dict_multi_candidate", "音调词典多候选"),
                       ("dict_fuzzy_match", "音调词典模糊读音匹配"),
                       ("unidic_multi_atype", "UniDic aType 多值"),
                       ("dict_tolerated_only", "仅許容音调"),
                       ("orth_only_match", "无读音仅表记匹配")):
        rows = [d for d in flagged if key in d["flags"]]
        if not rows:
            continue
        lines.append("\n## %s（%d 条，以下仅列前 60 条，完整见 CSV）\n" % (title, len(rows)))
        lines.append("| 表記 | 读音 | 判定音调 | 来源 | UniDic | NHK | 大辞泉 |")
        lines.append("|---|---|---|---|---|---|---|")
        for d in rows[:60]:
            lines.append("| %s | %s | %s | %s | %s | %s | %s |" % (
                d["term"].replace("|", "\\|"), d["reading"].replace("|", "\\|"),
                format_accent(d) if d["atype"] is not None else "（无）",
                d.get("source") or "", fmt_unidic(d),
                fmt_hits(d.get("nhk_hits")), fmt_hits(d.get("dj_hits"))))
    with open(md_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    return len(flagged), cat, csv_path, md_path


def _parse_rendered_inner(inner):
    """Extract (term, reading, pitch_text) from a rendered headword inner."""
    pm = PITCH_SPAN_RE.search(inner)
    pitch = pm.group(1).strip() if pm else None
    no_pitch = PITCH_SPAN_RE.sub("", inner) if pm else inner
    term = RUBY_INNER_RE.sub(lambda mm: mm.group(1), no_pitch)
    term = html.unescape(re.sub(r"<[^>]+>", "", term)).strip()
    has_ruby = bool(RUBY_INNER_RE.search(no_pitch))
    if has_ruby:
        rd = RUBY_INNER_RE.sub(lambda mm: mm.group(2), no_pitch)
        rd = html.unescape(re.sub(r"<[^>]+>", "", rd)).strip()
    else:
        rd = ""
    return term, rd, pitch


def _norm_variant_gloss(s):
    s = s or ""
    for w in VARIANT_LABELS:
        s = s.replace(w, " ")
    return re.sub(r"\s+", " ", s).strip()[:60]


def _norm_surf_digit(s):
    """Same normalization as the round-4 D3 screen: NFKC + digits->kanji + ヶ."""
    s = unicodedata.normalize("NFKC", s or "")
    kan = "〇一二三四五六七八九"
    for i, ch in enumerate("0123456789"):
        s = s.replace(ch, kan[i])
    return re.sub(r"[ヶヵ箇]", "か", s)


def fill_variant_accents(new_records):
    """Propagate accents from annotated sibling spellings (round-4 D3/F).

    D3: numeral orthography variants (１時間/一時間 etc.) sharing the same
        normalized surface + reading and a unique annotated accent.
    F : same-record, same-reading, same-POS-class and same-gloss variant
        spellings where at least one sibling is annotated and the annotated
        siblings agree on a single pitch.  Groups with conflicting sibling
        pitches are left unchanged.
    """
    sep = y2m.MULTI_ARTICLE_SEP
    # ---- D3: numeral orthography variants ----
    num_groups = {}  # (norm_term, reading) -> [terms, pitch_values, missing_terms]
    for rec_key, rec_html in new_records.items():
        if rec_key == ABOUT_KEY or '<div class="headword">' not in rec_html:
            continue
        parts = rec_html.split(sep) if sep in rec_html else (rec_html,)
        for part in parts:
            m = HW_RE.search(part)
            if not m:
                continue
            term, rd, pitch = _parse_rendered_inner(m.group(2))
            if not rd:
                continue
            nt = _norm_surf_digit(term)
            if nt == term and not any(c in term for c in "〇一二三四五六七八九十百千万億兆"):
                continue
            g = num_groups.get((nt, rd))
            if g is None:
                g = num_groups[(nt, rd)] = [set(), set(), set()]
            g[0].add(term)
            if pitch:
                g[1].add(pitch)
            else:
                g[2].add(term)
    num_fill = {}
    for (nt, rd), (terms, vals, missing) in num_groups.items():
        if len(terms) >= 2 and len(vals) == 1 and missing:
            val = next(iter(vals))
            for t in missing:
                num_fill[(t, rd)] = val

    # ---- F: variant spellings inside the same record ----
    variant_suggest = collections.defaultdict(set)
    variant_conflict = set()
    for rec_key, rec_html in new_records.items():
        if rec_key == ABOUT_KEY or '<div class="headword">' not in rec_html:
            continue
        parts = rec_html.split(sep) if sep in rec_html else (rec_html,)
        arts = []
        for part in parts:
            m = HW_RE.search(part)
            if not m:
                continue
            inner = m.group(2)
            term, rd, pitch = _parse_rendered_inner(inner)
            if pitch is None and rd:
                # Account for D3 fills that will be applied in the final pass.
                pitch = num_fill.get((term, rd))
            tail = part[m.end():]
            codes = tuple(re.findall(r'data-sc-code="([^"]+)"', tail))
            pkey = tuple(sorted(set(codes) - VARIANT_POS_SKIP))
            plain = re.sub(r"<[^>]+>", " ", tail)
            plain = html.unescape(re.sub(r"\s+", " ", plain)).strip()[:120]
            ng = _norm_variant_gloss(plain)
            arts.append((term, rd or term, pitch, pkey, ng))
        if len(arts) < 2:
            continue
        groups = collections.defaultdict(list)
        for term, rdkey, pitch, pkey, ng in arts:
            groups[(rdkey, pkey, ng)].append((term, pitch))
        for (rdkey, pkey, ng), items in groups.items():
            if len(items) < 2:
                continue
            ps = [p for _t, p in items]
            if not (any(ps) and any(p is None for p in ps)):
                continue
            vals = {p for p in ps if p}
            for t, p in items:
                if p is None:
                    tk = (t, rdkey, pkey, ng)
                    if len(vals) == 1:
                        variant_suggest[tk].add(next(iter(vals)))
                    else:
                        variant_conflict.add(tk)

    variant_fill = {}
    for tk, vals in variant_suggest.items():
        if tk in variant_conflict or len(vals) != 1:
            continue
        variant_fill[tk] = next(iter(vals))

    # ---- apply fills ----
    filled_num = filled_var = 0
    for rec_key, rec_html in list(new_records.items()):
        if rec_key == ABOUT_KEY or '<div class="headword">' not in rec_html:
            continue
        parts = rec_html.split(sep) if sep in rec_html else [rec_html]
        dirty = False
        for i, part in enumerate(parts):
            m = HW_RE.search(part)
            if not m:
                continue
            inner = m.group(2)
            if PITCH_SPAN_RE.search(inner):
                continue
            term, rd, pitch = _parse_rendered_inner(inner)
            if pitch is not None:
                continue
            text = num_fill.get((term, rd)) if rd else None
            kind = "num" if text else None
            if not text:
                tail = part[m.end():]
                codes = tuple(re.findall(r'data-sc-code="([^"]+)"', tail))
                pkey = tuple(sorted(set(codes) - VARIANT_POS_SKIP))
                plain = re.sub(r"<[^>]+>", " ", tail)
                plain = html.unescape(re.sub(r"\s+", " ", plain)).strip()[:120]
                ng = _norm_variant_gloss(plain)
                text = variant_fill.get((term, rd or term, pkey, ng))
                kind = "var" if text else None
            if not text:
                continue
            new_part = (part[:m.start(2)] + inner +
                        ' <span class="pitch-accent">%s</span>' % text +
                        part[m.end(2):])
            parts[i] = new_part
            dirty = True
            if kind == "num":
                filled_num += 1
            else:
                filled_var += 1
        if dirty:
            new_records[rec_key] = sep.join(parts)
    return {
        "num_fill_keys": len(num_fill),
        "variant_fill_keys": len(variant_fill),
        "variant_conflict_keys": len(variant_conflict),
        "filled_numeral_occurrences": filled_num,
        "filled_variant_occurrences": filled_var,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--input-mdx", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--title", default="")
    ap.add_argument("--accent-db", required=True)
    ap.add_argument("--adj-forms", default="",
                    help="optional NHK adjective con_table pickle (default: nhk_adj_forms.pkl next to --accent-db)")
    ap.add_argument("--jf", default="")
    ap.add_argument("--unidic", required=True)
    ap.add_argument("--mecabrc", required=True)
    ap.add_argument("--media-root", required=True, help="path of the source 'jitendex' media directory")
    ap.add_argument("--style", required=True)
    ap.add_argument("--attribution", required=True)
    ap.add_argument("--audit-dir", required=True)
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args(argv)

    t0 = time.time()
    out_dir = os.path.abspath(args.out_dir)
    if os.path.isdir(out_dir) and os.listdir(out_dir) and not args.overwrite:
        print("ERROR: output directory exists and is not empty: %s" % out_dir, file=sys.stderr)
        return 2
    os.makedirs(out_dir, exist_ok=True)

    engine = AccentEngine(args.accent_db, args.unidic, args.mecabrc,
                          adj_forms_pickle=args.adj_forms or None)
    splitter = FuriganaSplitter(args.jf or None)
    print("engine ready (nhk=%d dj=%d, jf=%d) %.1fs" % (
        len(engine.db.get("nhk", {})), len(engine.db.get("dj", {})), len(splitter.jf), time.time() - t0), flush=True)

    # ---- read existing MDX ----
    md = MDX(os.path.abspath(args.input_mdx))
    header = {k.decode("utf-8", "replace"): v for k, v in md.header.items()}
    orig_title = header.get("Title", b"").decode("utf-8", "replace") if isinstance(header.get("Title"), bytes) else ""
    orig_desc = header.get("Description", b"")
    if isinstance(orig_desc, bytes):
        orig_desc = orig_desc.decode("utf-8", "replace")
    title = args.title or (orig_title + "（音调版）")
    safe_title = y2m.sanitize_title(title)

    records = {}
    for kb, vb in md.items():
        records[kb.decode("utf-8")] = vb.decode("utf-8")
    print("read %d records in %.1fs" % (len(records), time.time() - t0), flush=True)

    # ---- transform headwords ----
    stats = collections.Counter()
    cache = {}
    POS_MAP = {
        "n": "名詞", "n-adv": "名詞", "n-suf": "名詞", "n-pref": "名詞", "n-t": "名詞",
        "n-pr": "名詞", "pn": "名詞", "num": "名詞", "ctr": "名詞",
        "adv": "副詞", "adv-to": "副詞",
        "adj-i": "形容詞", "adj-ix": "形容詞", "adj-na": "形状詞", "adj-t": "形容詞", "adj-f": "形容詞",
        "v1": "動詞", "v1-s": "動詞", "vk": "動詞", "vs": "動詞", "vs-c": "動詞", "vs-i": "動詞",
        "vs-s": "動詞", "vz": "動詞", "vi": "動詞", "vt": "動詞", "vn": "動詞", "vr": "動詞",
        "v5u": "動詞", "v5k": "動詞", "v5g": "動詞", "v5s": "動詞", "v5t": "動詞", "v5n": "動詞",
        "v5b": "動詞", "v5m": "動詞", "v5r": "動詞", "v5k-s": "動詞", "v5r-i": "動詞",
        "v5aru": "動詞", "v5iku": "動詞", "v5uru": "動詞",
    }

    def pos_hint_from_context(full, end):
        tail = full[end:]
        cut = tail.find(y2m.MULTI_ARTICLE_SEP)
        if cut >= 0:
            tail = tail[:cut]
        codes = re.findall(r'data-sc-code="([^"]+)"', tail[:4000])[:10]
        hints = set()
        for c in codes:
            if c in POS_MAP:
                hints.add(POS_MAP[c])
            elif c.startswith("v5") or c.startswith("v1"):
                hints.add("動詞")
        if len(hints) == 1:
            return next(iter(hints))
        return None

    ENTRY_MARK = '<link rel="stylesheet" type="text/css" href="style.css"><div class="entry">'

    def pos_codes_from_context(full, end):
        tail = full[end:]
        cuts = []
        for marker in (ENTRY_MARK, y2m.MULTI_ARTICLE_SEP):
            pos = tail.find(marker)
            if pos >= 0:
                cuts.append(pos)
        if cuts:
            tail = tail[:min(cuts)]
        return tuple(re.findall(r'data-sc-code="([^"]+)"', tail))

    def transform_inner(inner, pos_hint=None, pos_codes=None):
        pos_codes = tuple(pos_codes or ())
        ck = (inner, pos_hint, pos_codes)
        cached = cache.get(ck)
        if cached is not None:
            return cached
        if inner == ABOUT_KEY:
            cache[ck] = inner
            return inner
        new = inner
        if inner.startswith("<ruby>") and inner.endswith("</ruby>"):
            mm = RUBY_RE.match(inner)
            if mm:
                base = html.unescape(mm.group(1))
                reading = html.unescape(mm.group(2))
                dec = engine.decide(base, reading, pos_hint=pos_hint,
                                    allow_kana_new=True, allow_honorific_prefix=True,
                                    pos_codes=pos_codes)
                split_html = splitter.render(base, reading)
                if split_html is not None:
                    new = split_html
                    stats["split_ok"] += 1
                else:
                    new = inner
                    stats["split_kept"] += 1
                if dec["atype"] is not None:
                    new += ' <span class="pitch-accent">%s</span>' % format_accent(dec)
                    stats["accent_num_ruby"] += 1
                else:
                    stats["no_accent_ruby"] += 1
            else:
                stats["unknown_ruby_headword"] += 1
        elif "<" not in inner:
            term = html.unescape(inner)
            dec = engine.decide(term, "", pos_hint=pos_hint,
                                allow_kana_new=True, allow_honorific_prefix=True,
                                pos_codes=pos_codes)
            if dec["atype"] is not None:
                new = inner + ' <span class="pitch-accent">%s</span>' % format_accent(dec)
                stats["accent_num_plain"] += 1
            else:
                stats["no_accent_plain"] += 1
        else:
            stats["unknown_headword"] += 1
        cache[ck] = new
        return new

    def repl(m):
        stats["headword_occurrences"] += 1
        hint = pos_hint_from_context(m.string, m.end())
        codes = pos_codes_from_context(m.string, m.end())
        return m.group(1) + transform_inner(m.group(2), hint, codes) + m.group(3)

    new_records = {}
    for i, (k, v) in enumerate(records.items()):
        if '<div class="headword">' in v:
            new_records[k] = HW_RE.sub(repl, v)
        else:
            new_records[k] = v
        if (i + 1) % 100000 == 0:
            print("  transformed %d/%d records (%.1fs)" % (i + 1, len(records), time.time() - t0), flush=True)
    print("headword occurrences=%d unique inners=%d stats=%s" % (
        stats["headword_occurrences"], len(cache), dict(stats)), flush=True)

    # ---- propagate unambiguous numeral/variant accents (D3/F) ----
    fill_stats = fill_variant_accents(new_records)
    print("variant fills: %s" % fill_stats, flush=True)

    # ---- about entry / attribution ----
    with open(args.attribution, encoding="utf-8") as f:
        about_md = f.read()
    about_md += ("\n\n- 本版：音调标注与振假名拆分版（基于「%s」）\n- 转换构建时间：%s\n"
                 % (orig_title, time.strftime("%Y-%m-%d")))
    if ABOUT_KEY in new_records:
        new_records[ABOUT_KEY] = y2m.render_about_entry(about_md)
    else:
        print("WARN: about entry key not found; leaving existing content", file=sys.stderr)
    with open(os.path.join(out_dir, "ATTRIBUTION.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(about_md)

    title_esc = y2m.sanitize_title(title)
    extra = ("本版为音调标注与振假名拆分版：在词头后追加音调核序号（⓪/①/②/③…），"
             "词头振假名按 JmdictFurigana 位置数据及对齐规则拆分显示。"
             "音调核优先取自 UniDic（unidic-cwj-202512，NINJAL，BSD 许可）单 token 完全匹配的 aType，"
             "未命中时回退检索 NHK 日本語発音アクセント新辞典 / デジタル大辞泉 的同词条音调；"
             "无法确定的词条保持原样。")
    description = orig_desc.rstrip() + "\n\n" + extra if orig_desc else extra

    # ---- write CSS / MDD / MDX ----
    with open(args.style, "rb") as f:
        css_bytes = f.read()
    css_bytes = css_bytes + PITCH_CSS.encode("utf-8")
    with open(os.path.join(out_dir, "style.css"), "wb") as f:
        f.write(css_bytes)
    with open(os.path.join(out_dir, safe_title + ".css"), "wb") as f:
        f.write(css_bytes)
    lic = os.path.join(args.media_root, "HanaMinA", "LICENSE")
    if os.path.exists(lic):
        shutil.copyfile(lic, os.path.join(out_dir, "HanaMinA-LICENSE.txt"))

    pairs = [("\\style.css", css_bytes)]
    for dirpath, _dirs, files in os.walk(args.media_root):
        for fn in sorted(files):
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, args.media_root).replace(os.sep, "/")
            if rel == "HanaMinA/LICENSE":
                continue
            key = "\\jitendex\\" + rel.replace("/", "\\")
            with open(full, "rb") as f:
                pairs.append((key, f.read()))
    pairs.sort(key=lambda kv: kv[0])
    mdd_path = os.path.join(out_dir, safe_title + ".mdd")
    print("writing MDD (%d entries) -> %s" % (len(pairs), mdd_path), flush=True)
    y2m.write_mdd(mdd_path, pairs, title=title, description="resources")
    mdx_path = os.path.join(out_dir, safe_title + ".mdx")
    print("writing MDX -> %s" % mdx_path, flush=True)
    y2m.write_mdx(mdx_path, new_records, title, description)
    print("done in %.1fs; mdx=%d bytes mdd=%d bytes" % (
        time.time() - t0, os.path.getsize(mdx_path), os.path.getsize(mdd_path)), flush=True)

    # ---- audit ----
    n_acc = sum(1 for d in engine._decisions.values() if d["atype"] is not None)
    uniq_pairs = set((d["term"], d["reading"]) for d in engine._decisions.values())
    uniq_acc = set((d["term"], d["reading"]) for d in engine._decisions.values() if d["atype"] is not None)
    astats = {"unique_pairs": len(uniq_pairs), "accent_added_unique": len(uniq_acc)}
    nflag, cat, csv_path, md_path = write_audit(args.audit_dir, engine, astats)
    print("audit: flagged=%d categories=%s" % (nflag, dict(cat)), flush=True)
    print("audit files: %s ; %s" % (md_path, csv_path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
