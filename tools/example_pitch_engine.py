#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tuned sentence pitch engine for the Jitendex example dictionary.

Wraps the vendored Utaer engine (NHK rulebook rules, MIT) and adds:

* authoritative reading correction before rule application:
  NHK 日本語発音アクセント新辞典 > 大辞林 > Jitendex example ruby;
* a renderer that turns Utaer's accent units into maintainable HTML pitch
  lines, including multiple nuclei within one unit (e.g. 〜でしょう), with a
  CSS-drawn ┐ drop corner connected to the horizontal high-pitch line;
* bookkeeping used to generate the example-pitch audit list.
"""
from __future__ import annotations

import html
import os
import pickle
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UTAER_DIR = os.path.join(HERE, "utaer_engine")
for p in (HERE, UTAER_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)

import reading_authority as RA  # noqa: E402
from accent_core import to_hira, split_morae  # noqa: E402

# Utaer engine modules (vendored)
import env_util  # noqa: E402
import mora_util  # noqa: E402
import pipeline as utaer_pipeline  # noqa: E402


def esc(s):
    return html.escape(s or "", quote=False)


def esc_attr(s):
    return html.escape(s or "", quote=True)


def pos_head(pos):
    return (pos or "").split("*")[0]


def _token_spans_ok(text, tokens):
    spans, ok = RA.token_spans(text, tokens)
    return spans, ok


class ExamplePitchEngine:
    """Loads dictionaries once and analyzes example sentences with ruby context."""

    def __init__(self, accent_db, unidic_dir, mecabrc, daijirin_mdx=None,
                 daijirin_cache=None):
        self.unidic_dir = os.path.abspath(unidic_dir)
        self.mecabrc = os.path.abspath(mecabrc)
        os.environ["UTAER_MECABRC"] = self.mecabrc
        os.environ["UTAER_UNIDIC_DIC"] = self.unidic_dir
        cfg = env_util.load_rules_config()
        cfg.setdefault("dictionary", {})
        cfg["dictionary"]["default"] = "unidic-2025.12"
        cfg["dictionary"].setdefault("profiles", {})
        cfg["dictionary"]["profiles"]["unidic-2025.12"] = {"dir": self.unidic_dir}
        self.config = cfg
        with open(accent_db, "rb") as f:
            db = pickle.load(f)
        self.nhk_index = RA.build_nhk_index(db)
        if daijirin_mdx:
            cache = daijirin_cache or os.path.splitext(accent_db)[0] + "_daijirin.pkl"
            self.dai_index = RA.parse_daijirin_mdx(daijirin_mdx, cache_path=cache)
        else:
            self.dai_index = {}
        self.resolver = RA.ReadingResolver(self.nhk_index, self.dai_index)

    # ------------------------------------------------------------------
    # Analysis
    # ------------------------------------------------------------------
    def analyze(self, text, ruby_spans=None):
        ruby_spans = ruby_spans or []
        corrections = []
        conflicts = []
        token_spans = []

        def hook(ctx, stage1_result):
            nonlocal token_spans
            tokens_info = []
            for m in ctx:
                tokens_info.append({
                    "morph": m.morph,
                    "lemma": m.lemma,
                    "reading": m.reading,
                    "morph_reading": m.pron,
                    "pos": m.pos.replace("-", "*"),
                })
            sp, ok = _token_spans_ok(text, tokens_info)
            token_spans = sp
            confirmed = {}
            ruby_by_idx = {}
            if ok and ruby_spans:
                confirmed, ruby_by_idx = RA.validate_compounds(
                    text, tokens_info, ruby_spans, sp,
                    self.nhk_index, self.dai_index)
            else:
                for i, (ts, te) in enumerate(sp):
                    ruby_by_idx[i] = [x for x in RA.ruby_candidates_for_token(
                        text, ruby_spans, ts, te) if x]
            aux = {"助詞", "助動詞", "補助記号", "記号", "空白"}
            for i, m in enumerate(ctx):
                surf = m.morph
                if not surf:
                    continue
                pos_str = m.pos.replace("-", "*")
                if pos_head(pos_str) in ("補助記号", "記号"):
                    continue
                ruby_opts = list(ruby_by_idx.get(i) or [])
                conf = confirmed.get(i) or {}
                prev = ctx[i - 1] if i > 0 else None
                nxt = ctx[i + 1] if i + 1 < len(ctx) else None
                standalone = (
                    (prev is None or prev.pos_head in aux)
                    and (nxt is None or nxt.pos_head in aux)
                )
                res = self.resolver.resolve(
                    surf, m.lemma or surf, pos_str,
                    m.reading or "", m.pron or "", ruby_opts,
                    compound_nhk=conf.get("nhk"),
                    compound_dai=conf.get("dai"),
                    standalone=standalone,
                    c_type=m.conj_type, c_form=m.conj_form,
                )
                rec = {
                    "idx": i, "surface": surf, "lemma": m.lemma,
                    "pos": pos_str,
                    "old_reading": m.reading, "old_pron": m.pron,
                    "old_accent_raw": m.accent_raw,
                    "ruby": list(ruby_opts),
                    "nhk_reads": res.get("nhk_reads"),
                    "nhk_prons": res.get("nhk_prons"),
                    "dai_reads": res.get("dai_reads"),
                    "source": res.get("source"),
                    "flags": list(res.get("flags") or []),
                    "detail": res.get("detail") or "",
                }
                if res["changed"]:
                    chosen = res["reading"]
                    pron = res["pron"]
                    m.reading = RA.to_katakana(chosen)
                    m.pron = pron
                    m.pron_raw = pron
                    m.mora_count = mora_util.mora_count(pron)
                    m.is_unknown = False
                    m.accent_source = "reading_fix"
                    if res.get("accent_raw") is not None:
                        m.accent_raw = res["accent_raw"]
                    m.variants = []
                    rec.update({
                        "new_reading": chosen,
                        "new_pron": pron,
                        "new_accent_raw": m.accent_raw,
                        "accent_from_authority": res.get("accent_raw") is not None,
                    })
                    corrections.append(rec)
                    m._reading_fix = rec
                elif rec["flags"]:
                    conflicts.append(rec)
                    m._reading_conflict = rec

        ctx, stage1, cfg = utaer_pipeline._run_context(
            text, config=self.config, morph_hook=hook)
        tokens = []
        for i, m in enumerate(ctx):
            tokens.append({
                "idx": i,
                "morph": m.morph,
                "lemma": m.lemma,
                "reading": m.reading,
                "pron": m.pron,
                "pos": m.pos.replace("-", "*"),
                "accent": int(m.accent) if m.accent is not None else None,
                "accent_raw": m.accent_raw,
                "variants": list(m.variants or []),
                "mora_count": m.mora_count,
                "unit": m.unit_id if m.unit_id is not None else 0,
                "derived_by": m.derived_by,
                "accent_source": m.accent_source,
                "is_unknown": m.is_unknown,
                "notes": list(m.notes or []),
                "conj_type": m.conj_type,
                "conj_form": m.conj_form,
                "goshu": m.goshu,
                "a_con_type": m.a_con_type,
                "a_mod_type": m.a_mod_type,
                "reading_fix": getattr(m, "_reading_fix", None),
                "reading_conflict": getattr(m, "_reading_conflict", None),
            })
        units = [{"unit_id": u.unit_id, "start": u.start, "end": u.end}
                 for u in ctx.units]
        rules = utaer_pipeline.assemble_rule_report(ctx)["matched_rules"]
        rule_map = [[] for _ in tokens]
        for ru in rules:
            if ru["rule_id"] == "R-MULTI-UNIT":
                continue
            a, b = ru["target"]
            for k in range(max(0, a), min(len(tokens), b + 1)):
                if ru["rule_id"] not in rule_map[k]:
                    rule_map[k].append(ru["rule_id"])
        for i, t in enumerate(tokens):
            t["rule_ids"] = rule_map[i]
        corrected_idx = {c["idx"] for c in corrections}
        for i, t in enumerate(tokens):
            t["reading_fixed"] = i in corrected_idx
        return {
            "text": text,
            "tokens": tokens,
            "units": units,
            "rules": rules,
            "token_spans": token_spans,
            "corrections": corrections,
            "conflicts": conflicts,
        }


# ---------------------------------------------------------------------------
# Rendering helpers
# ---------------------------------------------------------------------------
def display_reading_token(t, pron_moras):
    """Return the hiragana reading used for display (orthographic spelling)."""
    if t.get("reading_fixed"):
        s = RA.norm(t.get("reading") or "")
    elif t.get("lemma") == t.get("morph"):
        # uninflected token: prefer the orthographic reading (がくせい, きょう, は, を)
        s = RA.norm(t.get("reading") or "")
    else:
        # inflected / auxiliary token: Utaer's ``reading`` column holds the
        # lemma reading (e.g. ませ→マス, で→テ), while ``pron`` is the surface form.
        s = RA.norm(t.get("pron") or "")
    if not s:
        s = RA.norm(t.get("pron") or t.get("reading") or "")
    if s and len(split_morae(s)) == len(pron_moras):
        return s
    return "".join(to_hira(m) for m in pron_moras)


def _unit_pitch_pattern(moras_per_token, accent_per_token):
    """Compute (H/L list, falls list, peaks set) for one accent unit.

    ``moras_per_token``: list of mora strings per token (empty for punctuation),
    ``accent_per_token``: accent integer per token (0 = heiban / no accent).
    Multiple accented tokens within one unit are supported (NHK allows a second
    fall for dependent words such as でしょう); each accented token starts its
    own local contour at its offset, while the first one starts at the unit start.
    """
    n = sum(len(x) for x in moras_per_token)
    if n <= 0:
        return [], [], set()
    offsets = []
    off = 0
    for ms in moras_per_token:
        offsets.append(off)
        off += len(ms)
    accented = []
    for i, (ms, acc) in enumerate(zip(moras_per_token, accent_per_token)):
        if ms and acc and acc > 0:
            accented.append((offsets[i], int(acc)))
    if not accented:
        pattern = ["L"] + ["H"] * (n - 1)
        return pattern, [], {n - 1}
    hl = ["L"] * n
    falls = []
    peaks = []
    # first accented token: contour over the whole unit from its start
    off0, acc0 = accented[0]
    f0 = off0 + acc0
    if f0 < 1:
        f0 = 1
    if f0 > n:
        f0 = n
    if f0 == 1:
        hl[0] = "H"
    else:
        for k in range(1, f0):
            hl[k] = "H"
    falls.append(f0)
    peaks.append(f0 - 1)
    # subsequent accented tokens: local contour from token start to unit end
    for offi, acci in accented[1:]:
        m = n - offi
        fl = min(max(acci, 1), m)
        if fl == 1:
            hl[offi] = "H"
            for k in range(offi + 1, n):
                hl[k] = "L"
        else:
            hl[offi] = "L"
            for k in range(offi + 1, offi + fl):
                hl[k] = "H"
            for k in range(offi + fl, n):
                hl[k] = "L"
        gf = min(offi + acci, n)
        falls.append(gf)
        peaks.append(gf - 1)
    # dedupe falls / peaks preserving order
    falls2 = []
    for f in falls:
        if f not in falls2:
            falls2.append(f)
    peaks2 = sorted({max(0, min(n - 1, p)) for p in peaks})
    return hl, falls2, set(peaks2)


def analyze_units_for_render(analysis):
    """Group tokens into render units with computed pitch patterns."""
    tokens = analysis["tokens"]
    out = []
    for u in analysis["units"]:
        toks = tokens[u["start"]:u["end"] + 1]
        items = []
        for t in toks:
            ph = pos_head(t.get("pos"))
            pron_moras = mora_util.split_moras(t.get("pron") or "")
            if not pron_moras:
                if ph in ("補助記号", "記号") or not (t.get("morph") or ""):
                    items.append({"kind": "punct", "token": t, "surface": t.get("morph") or ""})
                else:
                    items.append({"kind": "unknown", "token": t, "surface": t.get("morph") or ""})
                continue
            disp = display_reading_token(t, pron_moras)
            disp_moras = split_morae(disp)
            if len(disp_moras) != len(pron_moras):
                disp_moras = [to_hira(x) for x in pron_moras]
            items.append({
                "kind": "pitch", "token": t, "surface": t.get("morph") or "",
                "display": disp, "display_moras": disp_moras,
                "pron_moras": pron_moras, "accent": int(t.get("accent") or 0),
            })
        pitch_items = [x for x in items if x["kind"] == "pitch"]
        if not pitch_items:
            unit_meta = None
            out.append({"kind": "nonpitch", "unit_id": u["unit_id"], "items": items})
            continue
        moras_per = [x["pron_moras"] for x in pitch_items]
        acc_per = [x["accent"] for x in pitch_items]
        hl, falls, peaks = _unit_pitch_pattern(moras_per, acc_per)
        surface = "".join(x["surface"] for x in pitch_items)
        reading = "".join(x["display"] for x in pitch_items)
        out.append({
            "kind": "unit", "unit_id": u["unit_id"], "items": items,
            "surface": surface, "reading": reading,
            "hl": hl, "falls": falls, "peaks": peaks,
            "accent": falls[0] if falls else 0,
        })
    return out


def render_pitch_line(analysis):
    """Render one sentence's pitch line HTML (without panel wrapper)."""
    groups = analyze_units_for_render(analysis)
    parts = []
    for g in groups:
        if g["kind"] == "nonpitch":
            for it in g["items"]:
                cls = "pu p-punct" if it["kind"] == "punct" else "pu p-unknown"
                if it["surface"]:
                    parts.append('<span class="%s">%s</span>' % (cls, esc(it["surface"])))
            continue
        # assign global mora indices per pitch item
        idx = 0
        mora_entries = []  # (item, local mora index, global index)
        for it in g["items"]:
            if it["kind"] != "pitch":
                continue
            for m in it["display_moras"]:
                mora_entries.append((it, m, idx))
                idx += 1
        mora_by_item = {}
        for it, m, gi in mora_entries:
            mora_by_item.setdefault(id(it), []).append((m, gi))
        data_attrs = (
            'data-s="%s" data-r="%s" data-a="%s" data-f="%s" data-p="%s"'
            % (esc_attr(g["surface"]), esc_attr(g["reading"]), g["accent"],
               ",".join(str(x) for x in g["falls"]), "".join(g["hl"]))
        )
        buf = []
        open_pu = False
        for it in g["items"]:
            if it["kind"] != "pitch":
                if open_pu:
                    buf.append("</span>")
                    open_pu = False
                cls = "pu p-punct" if it["kind"] == "punct" else "pu p-unknown"
                if it["surface"]:
                    buf.append('<span class="%s">%s</span>' % (cls, esc(it["surface"])))
                continue
            if not open_pu:
                buf.append('<span class="pu" %s>' % data_attrs)
                open_pu = True
            for m, gi in mora_by_item[id(it)]:
                is_h = g["hl"][gi] == "H"
                buf.append('<span class="pm %s">%s</span>' % ("h" if is_h else "l", esc(m)))
                if gi in g["peaks"]:
                    buf.append('<span class="pk" aria-hidden="true">┐</span>')
        if open_pu:
            buf.append("</span>")
        parts.append("".join(buf))
    return '<div class="pitch-line" lang="ja">%s</div>' % "".join(parts)


def render_pitch_panel(analysis, uid):
    line = render_pitch_line(analysis)
    return ('<div class="pitch-panel">'
            '<input type="checkbox" id="%s" class="pitch-switch" checked="checked">'
            '<label for="%s" class="pitch-toggle">音调</label>'
            '<div class="pitch-body">%s</div>'
            '</div>' % (esc_attr(uid), esc_attr(uid), line))


def nhk_notation(analysis):
    """Rebuild Utaer-style NHK notation (unit falls) for verification/audit."""
    out = []
    for g in analyze_units_for_render(analysis):
        if g["kind"] == "nonpitch":
            for it in g["items"]:
                if it["surface"]:
                    out.append(it["surface"])
            continue
        moras = []
        for it in g["items"]:
            if it["kind"] == "pitch":
                moras.extend(it["display_moras"])
        if not g["falls"]:
            out.append("".join(moras) + "━")
            continue
        s = []
        falls = set(g["falls"])
        for i, m in enumerate(moras, 1):
            s.append(m)
            if i in falls:
                s.append("＼")
        # if last char ends with fall, no additional marker
        if not s or not (s[-1] == "＼"):
            # odaka fall after last mora already included as i==len; otherwise
            pass
        out.append("".join(s))
    return "・".join(out)
