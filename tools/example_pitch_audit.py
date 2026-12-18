#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Collect uncertain example-sentence pitch units for the review list."""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import reading_authority as RA  # noqa: E402
from example_pitch_engine import analyze_units_for_render, pos_head  # noqa: E402

# Rules whose basis is not a direct NHK rulebook citation / is a user-confirmed
# convention.  Units relying on these are listed for manual review.
RULE_BASIS_REVIEW = {
    "R-LEX-OYASUMI", "R-LEX-PHRASE", "R-LEX-TOKI", "R-LEX-TOORI",
    "R-LEX-NANI", "R-LEX-DEMO", "R-LEX-NARA", "R-UNIT-JOIN",
    "R-PART-RASHII", "R-PART-NADO", "R-COMPOUND-NO",
}

CONTENT_REVIEW_POS = {"名詞", "代名詞", "副詞", "形状詞", "連体詞", "感動詞", "接続詞"}
AUX_POS = {"助詞", "助動詞", "補助記号", "記号", "空白"}


def _unit_notation(group):
    moras = []
    for it in group.get("items", []):
        if it["kind"] == "pitch":
            moras.extend(it["display_moras"])
    falls = set(group.get("falls") or [])
    if not moras:
        return ""
    if not falls:
        return "".join(moras) + "━"
    out = []
    for i, m in enumerate(moras, 1):
        out.append(m)
        if i in falls:
            out.append("＼")
    return "".join(out)


def _dict_accents(engine, t):
    """Return (nhk_nuclei, dai_nuclei) matching the token's current reading."""
    surf = t.get("morph") or ""
    rd = RA.norm(t.get("reading") or "")
    pron = RA.norm(t.get("pron") or "")
    nhk = set()
    dai = set()
    nhk_entries = list(engine.nhk_index.get(surf, []))
    standalone_matches = []
    suffix_matches = []
    for e in nhk_entries:
        cands = list(e.get("reads") or []) + list(e.get("prons") or [])
        if not any(RA.eq_read(rd, x) or RA.eq_read(pron, x) for x in cands):
            continue
        if e.get("key", "").startswith("〜"):
            suffix_matches.append(e)
        else:
            standalone_matches.append(e)
    for e in (standalone_matches or suffix_matches):
        for a in e.get("accents") or []:
            nuc = a.get("nucleus")
            if nuc is None:
                continue
            k = a.get("kana") or ""
            if (k and (RA.eq_read(pron, k) or RA.eq_read(rd, k))) or not k:
                nhk.add(nuc)
    for e in engine.dai_index.get(surf, []):
        r = e.get("reading") or ""
        if RA.eq_read(rd, r) or RA.eq_read(pron, r):
            for a in e.get("accents") or []:
                if isinstance(a, int):
                    dai.add(a)
    return nhk, dai


def audit_sentence(engine, ex, analysis):
    """Return a list of audit row dicts for one sentence."""
    rows = []
    groups = analyze_units_for_render(analysis)
    for g in groups:
        items = g.get("items") or []
        toks = [it["token"] for it in items if it.get("token") is not None]
        if not toks:
            continue
        is_pitch = g["kind"] == "unit"
        categories = []
        details = []
        sources = []
        if is_pitch:
            surface = g.get("surface") or "".join(t.get("morph") or "" for t in toks)
            reading = g.get("reading") or ""
            falls = g.get("falls") or []
            notation = _unit_notation(g)
            hl = "".join(g.get("hl") or [])
            rule_set = []
            for t in toks:
                for r in t.get("rule_ids") or []:
                    if r not in rule_set:
                        rule_set.append(r)
                if t.get("derived_by") and t["derived_by"] not in rule_set:
                    rule_set.append(t["derived_by"])
        else:
            surface = "".join(it.get("surface") or "" for it in items)
            reading = ""
            falls = []
            notation = surface
            hl = ""
            rule_set = []
            for t in toks:
                for r in t.get("rule_ids") or []:
                    if r not in rule_set:
                        rule_set.append(r)

        # 1) unknown / fallback accent heuristics
        unknown_hits = []
        for t in toks:
            dB = t.get("derived_by") or ""
            notes = t.get("notes") or []
            if (t.get("is_unknown") or "词典未收录" in notes
                    or dB.startswith("R-FALLBACK-GOSHU") or dB == "R-FALLBACK-SASA"):
                unknown_hits.append(
                    "%s（%s, 调型=%s, %s）" % (
                        t.get("morph"), t.get("pos"), t.get("accent"),
                        "；".join(notes) if notes else (dB or "未收录")))
                if dB and dB not in sources:
                    sources.append(dB)
        if unknown_hits:
            categories.append("未知词/语种倾向兜底")
            details.append("未收录词或语种倾向推测：" + "；".join(unknown_hits[:4]) +
                           (" 等" if len(unknown_hits) > 4 else ""))

        # 2) reading corrections with uncertain reading/accent
        rf_details = []
        rf_uncertain = False
        for t in toks:
            rf = t.get("reading_fix")
            if not rf:
                continue
            flags = set(rf.get("flags") or [])
            unc = bool(flags & {
                "ruby_unconfirmed", "ruby_sandhi_only",
                "accent_from_unidic_mora_only", "accent_unverified_mora_change",
                "accent_variants",
            })
            if unc:
                rf_uncertain = True
            old = rf.get("old_pron") or rf.get("old_reading") or ""
            msg = "%s: %s→%s（来源 %s" % (
                rf.get("surface"), old, rf.get("new_reading"), rf.get("source"))
            if rf.get("new_accent_raw") is not None and rf.get("accent_from_authority"):
                msg += "，调型=%s" % rf.get("new_accent_raw")
            if flags:
                msg += "，标记 " + ",".join(sorted(flags))
            if rf.get("detail"):
                msg += "；" + rf["detail"]
            msg += "）"
            rf_details.append(msg)
            if unc:
                if rf.get("source") and ("reading_fix:" + str(rf.get("source"))) not in sources:
                    sources.append("reading_fix:" + str(rf.get("source")))
                refs = []
                if rf.get("nhk_reads"):
                    refs.append("NHK=" + "/".join(rf["nhk_reads"][:3]))
                if rf.get("dai_reads"):
                    refs.append("大辞林=" + "/".join(rf["dai_reads"][:3]))
                if rf.get("ruby"):
                    refs.append("ruby=" + "/".join(rf["ruby"][:2]))
                if refs:
                    msg += "；参考 " + "；".join(refs)
                rf_details[-1] = msg
        if rf_uncertain:
            categories.append("读音/调型修正待复核")
            details.append("；".join(rf_details))

        # 3) multiple nuclei within one accent unit
        if is_pitch and len(falls) > 1:
            categories.append("单位内多核")
            acc_toks = [t for t in toks if (t.get("accent") or 0) > 0]
            details.append("同一アクセント単位内有 %d 个下降核（位置 %s）；带核词：%s；" % (
                len(falls), ",".join(str(x) for x in falls),
                "、".join("%s(%s)" % (t.get("morph"), t.get("derived_by")) for t in acc_toks[:5])))

        # 4) rules with user-confirmed / non-rulebook basis
        basis_rules = [r for r in rule_set if r in RULE_BASIS_REVIEW]
        if basis_rules:
            categories.append("规则口径待核（用户确认/未载）")
            details.append("适用规则：" + "、".join(basis_rules))

        # 5) dictionary accent conflict for a single-lexical-token unit
        if is_pitch:
            pitch_toks = [t for t in toks if (t.get("pron") or "").strip()]
            if len(pitch_toks) == 1:
                t = pitch_toks[0]
                ph = pos_head(t.get("pos"))
                allowed_rules = {"R-LEX-DICT", "R-PART-FLAT", "R-MULTI-UNIT"}
                rset = set(t.get("rule_ids") or [])
                if (ph in CONTENT_REVIEW_POS and t.get("lemma") == t.get("morph")
                        and rset.issubset(allowed_rules)
                        and t.get("accent") is not None):
                    nhk_a, dai_a = _dict_accents(engine, t)
                    acc = int(t.get("accent"))
                    variants = set(int(x) for x in (t.get("variants") or []))
                    if nhk_a and acc not in nhk_a and not (variants & nhk_a):
                        categories.append("词典调型不一致")
                        details.append("目标词=%s：当前调型 %s（UniDic 原值=%s），NHK 词条调型 %s，大辞林调型 %s" % (
                            t.get("morph"), acc, t.get("accent_raw"),
                            sorted(nhk_a), sorted(dai_a) if dai_a else "—"))
                        if "NHK词条" not in sources:
                            sources.append("NHK词条")
                    elif not nhk_a and dai_a and acc not in dai_a and not (variants & dai_a):
                        categories.append("词典调型不一致")
                        details.append("目标词=%s：当前调型 %s（UniDic 原值=%s），大辞林词条调型 %s，NHK 无匹配词条" % (
                            t.get("morph"), acc, t.get("accent_raw"), sorted(dai_a)))
                        if "大辞林词条" not in sources:
                            sources.append("大辞林词条")

        if not categories:
            continue
        # de-duplicate categories preserving order
        cats = []
        for c in categories:
            if c not in cats:
                cats.append(c)
        # token-level reference strings
        unidic_refs = []
        for t in toks:
            if t.get("pron") or t.get("reading"):
                unidic_refs.append("%s(%s/%s,%s)" % (
                    t.get("morph"), t.get("reading"), t.get("pron"), t.get("accent")))
        rows.append({
            "类型": "；".join(cats),
            "Tatoeba": ex.get("sid") or "",
            "例句": ex.get("ja_plain") or "",
            "词/单位": surface,
            "读音": reading,
            "当前音调": notation,
            "最高点位置": ",".join(str(x) for x in falls) if falls else ("0" if is_pitch else ""),
            "H/L模式": hl,
            "来源规则": "、".join(rule_set) or "、".join(sources) or "",
            "疑点说明": "；".join(details),
            "UniDic/词形参考": "；".join(unidic_refs),
        })
    return rows
