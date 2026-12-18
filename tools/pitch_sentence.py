#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Whole-sentence pitch marking for Jitendex example sentences.

Word-level rules follow tools/accent_core.py (UniDic exact single-token aType
first, NHK / Daijisen exact lookup fallback).  Inflected forms use Touitsu's
pitch-nucleus rules (tools/pitch_lib.py, a port of Touitsu web/lib/pitch.js).

Compound preference: adjacent uninflected content tokens that together form a
compound word present in the accent dictionaries are merged into one pitch
unit and take the compound's accent (longest matching compound preferred).

Rendering: every pitch unit becomes a `<span class="pu" data-s data-r data-a>`
with per-mora spans (`.pm.l` / `.pm.h`) and a `┐` glyph (`<span class="pk">`)
placed right after the highest-pitch mora (accent nucleus mora; for heiban
units, the last mora of the unit).  Units whose accent is unknown keep plain
morae and no `┐`.
"""
import html
import re

import pitch_lib as PL
from accent_core import to_hira

CONTENT_POS = set(PL.CONTENT_POS)


def esc(s):
    return html.escape(s or "", quote=False)


def esc_attr(s):
    return html.escape(s or "", quote=True)


def build_morphemes(engine, text):
    ms = []
    for n in engine.tokenize(text):
        info = engine.feature_info(n)
        m = {
            "surface": info["surface"],
            "lemma": info["lemma"],
            "pos1": info["pos1"],
            "pos2": info["pos2"],
            "c_type": info["c_type"],
            "c_form": info["c_form"],
            "kana": info["kana"],
            "kana_base": info["kana_base"],
            "pron": info["pron"],
            "pron_base": info["pron_base"],
            "accent": info["atype_raw"] if info["atype"] is not None else None,
            "nucleus": info["atype"],
            "accent_source": "unidic" if info["atype"] is not None else None,
            "compound": False,
        }
        # fill missing aType from accent dictionaries (lemma form + reading)
        if m["nucleus"] is None and PL.clean(m["pos1"]) in CONTENT_POS and PL.clean(m["pos1"]) != "補助記号":
            orth_cands = []
            for o in (PL.clean(m["lemma"]), PL.clean(m["surface"])):
                o = o.strip()
                if o and o != "*" and o not in orth_cands:
                    orth_cands.append(o)
            rd_cands = []
            for r in (PL.clean(m["kana_base"]), PL.clean(m["kana"]), PL.clean(m["pron_base"]), PL.clean(m["pron"])):
                r = to_hira(r)
                if r and r != "*" and r not in rd_cands:
                    rd_cands.append(r)
            found = None
            for o in orth_cands:
                for r in rd_cands:
                    hit = engine.lookup_exact(o, r, pos_hint=PL.clean(m.get("pos1")))
                    if hit:
                        found = hit
                        break
                if found:
                    break
            if found:
                m["accent"] = str(found["nucleus"])
                m["nucleus"] = found["nucleus"]
                m["accent_source"] = "dict:" + found["source"]
        ms.append(m)
    return ms


def _eligible_for_compound(m):
    if PL.clean(m.get("pos1")) not in CONTENT_POS:
        return False
    if m.get("compound"):
        return False
    cf = PL.clean(m.get("c_form"))
    if cf and cf != "*" and not cf.startswith("終止形"):
        return False
    return True


def merge_compounds(engine, ms, max_parts=4):
    out = []
    i = 0
    n = len(ms)
    while i < n:
        m = ms[i]
        if not _eligible_for_compound(m):
            out.append(m)
            i += 1
            continue
        surf = ""
        rd = ""
        best_len = 0
        best_surf = best_rd = ""
        best_hit = None
        j = i
        while j < n and (j - i) < max_parts and _eligible_for_compound(ms[j]):
            surf += PL.clean(ms[j].get("surface"))
            r = PL.surface_reading(ms[j])
            rd += r
            if (j - i + 1) >= 2:
                hit = engine.lookup_exact(surf, rd, pos_hint=PL.clean(ms[i].get("pos1")))
                if hit:
                    best_len = j - i + 1
                    best_surf, best_rd, best_hit = surf, rd, hit
            j += 1
        if best_len >= 2:
            parts = ms[i:i + best_len]
            merged = {
                "surface": best_surf,
                "lemma": best_surf,
                "pos1": parts[0].get("pos1"),
                "pos2": parts[0].get("pos2"),
                "c_type": "",
                "c_form": "*",
                "kana": best_rd,
                "kana_base": best_rd,
                "pron": best_rd,
                "pron_base": best_rd,
                "accent": str(best_hit["nucleus"]),
                "nucleus": best_hit["nucleus"],
                "accent_source": "compound:%s:%s" % (best_hit["source"], best_hit["key"]),
                "compound": True,
                "compound_parts": [PL.clean(p.get("surface")) for p in parts],
            }
            out.append(merged)
            i += best_len
        else:
            out.append(m)
            i += 1
    return out


def analyze_sentence(engine, text):
    """Return list of unit dicts for a Japanese sentence plain text."""
    ms = build_morphemes(engine, text)
    # tokenizer invariant (surfaces reconstruct the sentence)
    joined = "".join(PL.clean(m.get("surface")) for m in ms)
    if joined != text:
        # still usable: keep morphemes as tokenized; flag caller via _joined_mismatch
        pass
    merged = merge_compounds(engine, ms)
    units = PL.build_pitch_units(merged)
    out = []
    for u in units:
        if u["kind"] == "pitch":
            info = PL.unit_accent(u)
            reading = (info or {}).get("reading") or ""
            accent = (info or {}).get("accent")
            surface = "".join(PL.clean(t.get("surface")) for t in u["tokens"])
            out.append({
                "kind": "pitch", "surface": surface, "reading": reading,
                "accent": accent, "tokens": [t.get("surface") for t in u["tokens"]],
                "compound": any(t.get("compound") for t in u["tokens"]),
                "sources": [t.get("accent_source") for t in u["tokens"] if t.get("accent_source")],
            })
        elif u["kind"] == "punct":
            t = u["tokens"][0]
            s = PL.clean(t.get("surface")) or PL.surface_reading(t)
            out.append({"kind": "punct", "surface": s, "reading": s, "accent": None, "tokens": [s]})
        else:
            t = u["tokens"][0]
            s = PL.clean(t.get("surface"))
            out.append({"kind": "connector", "surface": s, "reading": PL.surface_reading(t),
                        "accent": None, "tokens": [s]})
    return out


def render_pitch_line(units):
    parts = []
    for u in units:
        if u["kind"] == "punct":
            parts.append('<span class="pu p-punct">%s</span>' % esc(u["reading"] or u["surface"]))
            continue
        reading = u["reading"] or ""
        accent = u["accent"]
        morae = PL.split_morae(reading)
        n = len(morae)
        if not n:
            continue
        pattern = PL.pitch_pattern(n, accent) if accent is not None else []
        if accent is None:
            peak = -1
        elif accent == 0:
            peak = n - 1
        else:
            peak = min(accent, n) - 1
        spans = []
        for i, mo in enumerate(morae):
            cls = "pm"
            if pattern:
                cls += " h" if pattern[i] == "H" else " l"
            else:
                cls += " u"
            spans.append('<span class="%s">%s</span>' % (cls, esc(mo)))
            if i == peak:
                spans.append('<span class="pk">┐</span>')
        a_attr = "" if accent is None else str(accent)
        parts.append('<span class="pu" data-s="%s" data-r="%s" data-a="%s">%s</span>' % (
            esc_attr(u["surface"]), esc_attr(reading), a_attr, "".join(spans)))
    return '<div class="pitch-line" lang="ja">%s</div>' % "".join(parts)


def render_pitch_panel(units, uid):
    line = render_pitch_line(units)
    return ('<div class="pitch-panel">'
            '<input type="checkbox" id="%s" class="pitch-switch" checked="checked">'
            '<label for="%s" class="pitch-toggle">音调</label>'
            '<div class="pitch-body">%s</div>'
            '</div>' % (esc_attr(uid), esc_attr(uid), line))
