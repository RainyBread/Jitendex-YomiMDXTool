#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tuned sentence pitch engine for the Jitendex example dictionary.

Wraps the vendored Utaer engine (NHK rulebook rules, MIT) and adds:

* authoritative reading correction before rule application:
  NHK 日本語発音アクセント新辞典 > 大辞林 > Jitendex example ruby;
* a renderer that turns Utaer's accent units into maintainable HTML pitch
  lines, including multiple nuclei within one unit (e.g. 〜でしょう), with a
  CSS-drawn ┐ drop corner connected to the horizontal high-pitch line;
* bookkeeping used to generate the example-pitch audit list;
* curated lexical corrections aligned with the fixed main Jitendex pitch
  edition / 主词典音调修复记录 (see ``example_pitch_main_fixes.py``).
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
import example_pitch_main_fixes as MAIN_FIXES  # noqa: E402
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
        # reading-key index for whole-word lookup (kana-only surfaces),
        # including reading-only NHK headwords such as おすすめ (no 【】).
        self._nhk_reading = {}
        seen_keys = set()
        for key, e in (db.get("nhk") or {}).items():
            if key in seen_keys:
                continue
            seen_keys.add(key)
            readpart = key.split("【", 1)[0]
            readpart = re.sub(r"[［（(].*?[］）)]", "", readpart)
            reads = set()
            for piece in re.split(r"[・，,／/]", readpart):
                r = RA.norm(piece)
                if r and RA.is_kana_text(r):
                    reads.add(r)
            for piece in re.split(r"[・，,／/]", e.get("reading") or ""):
                r = RA.norm(piece)
                if r and RA.is_kana_text(r):
                    reads.add(r)
            accents = RA._parse_accent_raws(e.get("accents"))
            prons = {a["kana"] for a in accents}
            rec = {"key": key, "reads": sorted(reads),
                   "prons": sorted(prons), "accents": accents,
                   "tags": re.findall(r"［(.*?)］", key)}
            for r in reads | prons:
                rk = RA.norm(r)
                if rk:
                    self._nhk_reading.setdefault(rk, []).append(rec)

    # ------------------------------------------------------------------
    # Pre-engine normalization / authoritative whole-word lexical units
    # ------------------------------------------------------------------
    def _normalize_prefix_tokens(self, ctx):
        """Reclassify mis-tagged お/ご prefixes before reading/rules run.

        UniDic sometimes tags sentence-initial ご (e.g. ごゆっくり) as a 副詞
        (lemma ごっ).  Official UniDic aConType for 御(ご) is P1 and for
        御(お) is P2; restoring 接頭辞 lets the UniDic table 11 prefix rule
        apply deterministically.
        """
        content_pos = {"名詞", "代名詞", "動詞", "形容詞", "形状詞",
                       "副詞", "連体詞", "接続詞", "感動詞"}
        for i, m in enumerate(ctx):
            if m.morph not in ("お", "ご"):
                continue
            if m.pos_head == "接頭辞":
                continue
            if RA.norm(m.pron or m.reading or "") not in ("お", "ご"):
                continue
            if i + 1 >= len(ctx):
                continue
            nxt = ctx[i + 1]
            if nxt.pos_head not in content_pos or nxt.is_symbol or not nxt.morph:
                continue
            m.pos = "接頭辞"
            m.lemma = "御"
            m.reading = "ゴ" if m.morph == "ご" else "オ"
            m.pron = m.reading
            m.pron_raw = m.pron
            m.mora_count = 1
            m.accent_raw = ""
            m.a_con_type = "P1" if m.morph == "ご" else "P2"
            m.is_unknown = False
            m.conj_type = ""
            m.conj_form = ""
            m.accent_source = "prefix_normalized"

    def _normalize_aux_stems(self, ctx):
        """Fix UniDic サ変 未然形-セ stems before passive られる/れる.

        E.g. 魅せられた is the passive + past of 魅せる; UniDic may tag 魅せ
        as サ行変格 未然形-セ with no aModType (accent 2 = apparent odaka),
        causing F3 to keep accent 2 instead of deriving passive accent 4.
        Treating the stem with M4@1 (next-dan stem behavior) lets the normal
        R-CONJ-MOD + R-PART-KIFUKU path derive ミセラレ＼ル (4) and then
        R-AUX-TA-TE gives ミセラ＼レタ (3).
        """
        for i, m in enumerate(ctx):
            if m.pos_head != "動詞":
                continue
            if "未然形-セ" not in (m.conj_form or ""):
                continue
            if "サ行変格" not in (m.conj_type or ""):
                continue
            if i + 1 >= len(ctx):
                continue
            nxt = ctx[i + 1]
            if (nxt.pos_head != "助動詞"
                    or nxt.lemma not in ("られる", "れる")
                    or not (nxt.morph or "").startswith(("られ", "れ"))):
                continue
            if not m.a_mod_type:
                m.a_mod_type = "M4@1"
                note = "未然形-セ＋受身助動詞を下一段相当として処理"
                if note not in (m.notes or []):
                    m.notes = list(m.notes or []) + [note]

    @staticmethod
    def _entry_orth_text(entry):
        key = entry.get("key") or entry.get("orth") or ""
        groups = re.findall(r"【(.*?)】", key)
        if groups:
            digit_kanji = str.maketrans("０１２３４５６７８９", "〇一二三四五六七八九")
            parts = []
            for g in groups:
                for p in re.split(r"[，,・]", g):
                    p = re.sub(r"《.*?》", "", p).replace("×", "")
                    if p:
                        parts.append(p)
                        pk = p.translate(digit_kanji)
                        if pk != p:
                            parts.append(pk)
            return "".join(parts)
        # reading-only headword (e.g. おすすめ, ために《×為》, ここに（...）)
        head = key.split("【", 1)[0]
        head = re.sub(r"[［（(].*?[］）)]", "", head)
        extra = []
        for g in re.findall(r"《(.*?)》", key):
            cleaned = g.replace("×", "").strip()
            if cleaned:
                extra.append(cleaned)
        return head + (" " + " ".join(extra) if extra else "")

    @staticmethod
    def _has_kanji(s):
        return any("\u4e00" <= ch <= "\u9fff" for ch in (s or ""))

    @classmethod
    def _entry_matches_tokens(cls, entry, span):
        """Check dictionary headword orthography against token spellings."""
        key = entry.get("key") or entry.get("orth") or ""
        groups = re.findall(r"【(.*?)】", key)
        if not groups:
            groups = re.findall(r"【(.*?)】", entry.get("orth") or "")
        if groups:
            orth_text = cls._entry_orth_text(entry)
            for t in span:
                if t.pos_head == "接頭辞":
                    continue
                morph = t.morph or ""
                lemma = t.lemma or ""
                if (morph and morph in orth_text) or (lemma and lemma in orth_text):
                    continue
                if cls._has_kanji(lemma) and any(
                        ch in orth_text for ch in lemma if cls._has_kanji(ch)):
                    continue
                return False
            return True
        # Reading-only headword: 《...》 annotation, if present, is the real
        # kanji orthography (e.g. ために《×為》, もって《×以》); kana is reading.
        head = re.sub(r"[［（(].*?[］）)]", "", key.split("【", 1)[0])
        ann = [g.replace("×", "").strip() for g in re.findall(r"《(.*?)》", key)]
        ann_text = " ".join(x for x in ann if x)
        if not ann_text:
            return True
        for t in span:
            if t.pos_head == "接頭辞":
                continue
            lemma = t.lemma or ""
            morph = t.morph or ""
            if cls._has_kanji(lemma):
                if not any(ch in ann_text for ch in lemma if cls._has_kanji(ch)):
                    return False
            elif morph and morph not in head and morph not in ann_text:
                return False
        return True

    @staticmethod
    def _entry_context_ok(entry, next_tok):
        """Disambiguate NHK usage-tagged homographs (e.g. 一日［名詞］/［副詞］)."""
        tags = " ".join(entry.get("tags") or [])
        if next_tok is None:
            return True
        if not tags:
            return False
        pos = next_tok.pos_head
        morph = next_tok.morph or ""
        noun_ctx = (pos in ("助詞", "助動詞", "名詞", "代名詞", "連体詞")
                    or next_tok.is_boundary)
        if noun_ctx:
            if "名詞" in tags:
                return True
            if "副詞" in tags:
                return False
        if pos in ("動詞", "形容詞", "形状詞") or morph == "な":
            if "副詞" in tags:
                return True
            if "名詞" in tags:
                return False
        return True

    def _lookup_wholeword(self, surface, pron_hira, reading_hira, span=None,
                          next_tok=None):
        """Look up a whole-word accent from NHK (Utaer-Doc authority) then Daijirin."""
        if not surface:
            return None
        rd = reading_hira or pron_hira
        # Exact orthographic surface lookup: NHK first, then Daijirin.
        if span is not None:
            if any(t.pos_head == "助動詞" for t in span):
                return None          # verb/aux chains are handled by F/chain rules
        has_prefix = bool(span and any(t.pos_head == "接頭辞" for t in span))
        has_particle = bool(span and any(t.pos_head == "助詞" for t in span))
        nhk_entries = sorted(
            self.nhk_index.get(surface, []),
            key=lambda e: (1 if str(e.get("key") or "").startswith("〜") else 0,
                           str(e.get("key") or "")))
        matched = []
        for e in nhk_entries:
            if not (any(RA.eq_read(rd, r) for r in e.get("reads") or [])
                    or any(RA.eq_read(pron_hira, r) for r in e.get("prons") or [])):
                continue
            # Kana-only reading headwords (e.g. ここに, ことに, どうか) may be
            # unrelated homographs of content+particle sequences; require a
            # kanji-bearing headword, a prefix construction, or a pure
            # content-token sequence to accept them.
            if span is not None:
                if not self._entry_matches_tokens(e, span):
                    continue
            accs = []
            for a in e.get("accents") or []:
                kana = a.get("kana") or ""
                if kana and (RA.eq_read(pron_hira, kana) or RA.eq_read(rd, kana)):
                    accs.append(a)
            if accs:
                matched.append((e, accs))
        # Curated lexical corrections aligned with the corrected main pitch
        # edition (see tools/example_pitch_main_fixes.py); only selected
        # entries whose main/local authority is unambiguous are listed.
        sf = MAIN_FIXES.SPAN_OVERRIDES.get(surface)
        if sf:
            sf_read, sf_nuc, sf_note = sf
            if any(RA.eq_read(sf_read, x) for x in (reading_hira, pron_hira) if x):
                return {
                    "source": "main_pitch_fix",
                    "nucleus": int(sf_nuc),
                    "key": "主词典修复：" + surface,
                    "variants": [],
                }
        if matched:
            first_nuclei = {
                int(accs[0]["nucleus"]) for _, accs in matched
                if accs and accs[0].get("nucleus") is not None}
            if len(first_nuclei) != 1:
                filtered = [(e, accs) for e, accs in matched
                            if self._entry_context_ok(e, next_tok)]
                if filtered:
                    matched = filtered
                    first_nuclei = {
                        int(accs[0]["nucleus"]) for _, accs in matched
                        if accs and accs[0].get("nucleus") is not None}
            if len(first_nuclei) != 1:
                # still context-free ambiguous (e.g. same-POS homographs):
                # leave the normal UniDic/rule path instead of guessing.
                return None
            e, accs = matched[0]
            return {
                "source": "nhk",
                "nucleus": int(accs[0]["nucleus"]),
                "key": e.get("key"),
                "variants": [int(a["nucleus"]) for a in accs[1:]
                             if a.get("nucleus") is not None],
            }
        dai_matches = []
        for e in self.dai_index.get(surface, []):
            if not RA.eq_read(rd, e.get("reading") or ""):
                continue
            accs = [int(x) for x in (e.get("accents") or []) if isinstance(x, int)]
            if accs:
                dai_matches.append((e, accs))
        if dai_matches:
            first = {accs[0] for _, accs in dai_matches}
            if len(first) == 1:
                e, accs = dai_matches[0]
                return {"source": "daijirin", "nucleus": accs[0],
                        "key": e.get("key"), "variants": accs[1:]}
        # Kana-only surface: consult NHK reading index.  To avoid matching a
        # homophone with unrelated kanji (e.g. いた→板, せいか→声価, した+い),
        # require the dictionary headword's orthography to be consistent with
        # the tokens' surface/lemma spellings, and require a unique first accent.
        surf_n = RA.norm(surface)
        if not RA.is_kana_text(surf_n):
            return None
        keys_to_try = []
        for x in (surf_n, RA.norm(reading_hira)):
            if x and x not in keys_to_try:
                keys_to_try.append(x)
        raw_entries = []
        seen = set()
        for key in keys_to_try:
            for e in self._nhk_reading.get(key) or []:
                ek = e.get("key")
                if ek in seen:
                    continue
                seen.add(ek)
                raw_entries.append(e)
        if not raw_entries:
            return None
        entries = []
        for e in raw_entries:
            if span is not None:
                orth_text = self._entry_orth_text(e)
                if not orth_text:
                    continue
                if (has_particle and not has_prefix
                        and not self._has_kanji(orth_text)):
                    continue
                if not self._entry_matches_tokens(e, span):
                    continue
            entries.append(e)
        if not entries:
            return None
        matches = []
        for e in entries:
            if str(e.get("key") or "").startswith("〜"):
                continue
            accs = []
            for a in e.get("accents") or []:
                kana = a.get("kana") or ""
                if kana and RA.eq_read(pron_hira, kana):
                    accs.append(a)
            if accs:
                matches.append((e, accs))
        nuclei = {int(accs[0]["nucleus"]) for _, accs in matches
                  if accs[0].get("nucleus") is not None}
        if len(nuclei) > 1:
            filtered = [(e, accs) for e, accs in matches
                        if self._entry_context_ok(e, next_tok)]
            if filtered:
                matches = filtered
                nuclei = {int(accs[0]["nucleus"]) for _, accs in matches
                          if accs[0].get("nucleus") is not None}
        if matches and len(nuclei) == 1:
            e, accs = matches[0]
            return {"source": "nhk-reading", "nucleus": int(accs[0]["nucleus"]),
                    "key": e.get("key"),
                    "variants": [int(a["nucleus"]) for a in accs[1:]
                                 if a.get("nucleus") is not None]}
        return None

    @staticmethod
    def _main_fix_reading_matches(m, fixed_reading):
        vals = [RA.norm(m.pron or ""), RA.norm(m.reading or "")]
        surf = RA.norm(m.morph or "")
        if RA.is_kana_text(surf):
            vals.append(surf)
        return any(v and RA.eq_read(fixed_reading, v) for v in vals)

    @staticmethod
    def _is_numeral_like(text):
        return bool(re.search(r"[0-9０-９一二三四五六七八九十百千万億]", text or ""))

    def _apply_main_fix_tokens(self, ctx):
        """Apply curated lexical corrections from the main pitch fixes.

        Setting accent_raw before stage2 lets compound/suffix/particle rules
        still derive context-sensitive units; whole-word claims and rule
        derivations can override the bare lexical value normally.
        """
        for idx, m in enumerate(ctx):
            surf = m.morph or ""
            if not surf:
                continue
            info = None
            if surf in MAIN_FIXES.POS_OVERRIDES:
                info = MAIN_FIXES.POS_OVERRIDES[surf].get(m.pos_head)
            if info is None and surf in MAIN_FIXES.TOKEN_OVERRIDES:
                info = MAIN_FIXES.TOKEN_OVERRIDES[surf]
                if surf == "たった":
                    # UniDic sometimes tags 立った/当たった as 副詞 唯; keep
                    # the existing rule/UniDic result in that verb context.
                    prev = ctx[idx - 1] if idx > 0 else None
                    nxt = ctx[idx + 1] if idx + 1 < len(ctx) else None
                    if (prev is not None and prev.pos_head == "助詞"
                            and prev.morph in ("に", "で")
                            and nxt is not None
                            and nxt.pos_head in ("名詞", "代名詞")
                            and not self._is_numeral_like(nxt.morph or "")):
                        continue
            if info is None:
                continue
            fixed_read, fixed_acc, _note = info
            if not self._main_fix_reading_matches(m, fixed_read):
                continue
            m.accent_raw = str(int(fixed_acc))
            m.variants = []
            m.accent_source = "main_pitch_fix"

    def _apply_wholeword_units(self, ctx, custom_reports):
        """Merge multi-token spans that form one authoritative dictionary word.

        Rules authority: Utaer-Doc/NHK dictionary whole-word entries (e.g.
        今まで イママ＼デ, 一生懸命 イッショーケ＼ンメー, 何も ナニモ━,
        その場 ソノバ━) take precedence over UniDic's minimal-token split.
        """
        n = len(ctx)
        i = 0
        while i < n:
            first = ctx[i]
            if (first.claimed or not first.morph
                    or first.pos_head in ("補助記号", "記号", "空白")
                    or first.pos_head in ("助詞", "助動詞")):
                i += 1
                continue
            # gather a short run of non-symbol tokens
            run = []
            j = i
            while j < n and len(run) < 5:
                t = ctx[j]
                if (not t.morph or t.is_symbol or t.claimed
                        or t.pos_head in ("補助記号", "記号", "空白")):
                    break
                run.append(t)
                j += 1
            matched = None
            for end in range(len(run), 1, -1):
                span = run[:end]
                surface = "".join(t.morph for t in span)
                pron_parts = [RA.norm(t.pron or "") for t in span]
                read_parts = [RA.norm(t.reading or "") for t in span]
                if any(not x for x in pron_parts) or any(not x for x in read_parts):
                    continue
                pron_h = "".join(pron_parts)
                read_h = "".join(read_parts)
                total_moras = sum(
                    (t.mora_count or len(mora_util.split_moras(t.pron or "")))
                    for t in span)
                nxt_tok = ctx[i + end] if i + end < n else None
                info = self._lookup_wholeword(surface, pron_h, read_h, span, nxt_tok)
                if info is None:
                    continue
                nuc = info["nucleus"]
                if nuc < 0 or nuc > total_moras:
                    continue
                matched = (span, surface, pron_h, nuc, info, total_moras)
                break
            if matched is None:
                i += 1
                continue
            span, surface, pron_h, nuc, info, total_moras = matched
            end_idx = i + len(span) - 1
            for k, t in enumerate(span):
                t.accent = 0
                t.claimed = True
                t.derived_by = "R-AUTH-WHOLEWORD"
                t.join_next = (k < len(span) - 1)
            if nuc > 0:
                cum = 0
                for t in span:
                    mc = t.mora_count or len(mora_util.split_moras(t.pron or ""))
                    if cum < nuc <= cum + mc:
                        t.accent = nuc - cum
                        break
                    cum += mc
            custom_reports.append({
                "rule_id": "R-AUTH-WHOLEWORD",
                "name": "权威词典整词调型（多形态素合并）",
                "source_ref": "Utaer 文档（third_party/Utaer-Doc）NHK 音调资料整词条目（次位：大辞林）",
                "target": [i, end_idx],
                "logic": (
                    f"「{surface}」为权威词典整词条目（{info.get('key') or surface}，"
                    f"读音 {pron_h}，调型 {nuc}）→ 无视 UniDic 最小切分，"
                    "合并为单一アクセント単位并按词典调型"
                ),
                "result": ctx.render_range(i, end_idx),
            })
            i = end_idx + 1

    # ------------------------------------------------------------------
    # Analysis
    # ------------------------------------------------------------------
    def analyze(self, text, ruby_spans=None):
        ruby_spans = ruby_spans or []
        corrections = []
        conflicts = []
        token_spans = []
        custom_reports = []

        def hook(ctx, stage1_result):
            nonlocal token_spans
            self._normalize_prefix_tokens(ctx)
            self._normalize_aux_stems(ctx)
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
            self._apply_main_fix_tokens(ctx)
            self._apply_wholeword_units(ctx, custom_reports)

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
        rules = utaer_pipeline.assemble_rule_report(ctx)["matched_rules"] + custom_reports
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
    elif RA.is_kana_text(RA.norm(t.get("morph") or "")):
        # kana surface (e.g. いっしょう + けんめい): keep the sentence spelling
        # instead of UniDic's phonetic long-vowel pron (いっしょー...).
        s = RA.norm(t.get("morph") or "")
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


def _peaks_from_hl(hl):
    """A ┐ is drawn after the last H of every continuous H run."""
    return {i for i in range(len(hl))
            if hl[i] == "H" and (i == len(hl) - 1 or hl[i + 1] == "L")}


def analyze_sentence_render(analysis):
    """Build sentence-level pitch groups (H/L runs independent of unit splits).

    Unit-local H/L patterns are concatenated; when a preceding unit is heiban
    (no downstep) and ends H while the next unit starts H, the two units are
    rendered as one continuous high plateau — e.g. この/りろん (LH + HLL) →
    このり↓ろん (LHHLL) rather than two separate drops.
    """
    units = analyze_units_for_render(analysis)
    out = []
    cur = None
    prev_local = None

    def flush():
        nonlocal cur, prev_local
        if cur is not None:
            out.append(cur)
        cur = None
        prev_local = None

    for g in units:
        if g["kind"] == "nonpitch":
            flush()
            for it in g["items"]:
                out.append({"kind": "nonpitch_item", "item": it})
            continue
        local_hl = list(g["hl"])
        local_falls = list(g["falls"])
        can_merge = False
        if (cur is not None and prev_local and local_hl
                and cur["items"] and cur["items"][-1]["kind"] == "pitch"
                and g["items"] and g["items"][0]["kind"] == "pitch"):
            prev_hl = prev_local["hl"]
            prev_falls = prev_local["falls"]
            if (not prev_falls and prev_hl and prev_hl[-1] == "H"
                    and local_hl[0] == "H"):
                can_merge = True
        if can_merge:
            offset = len(cur["hl"])
            cur["hl"].extend(local_hl)
            cur["falls"].extend(f + offset for f in local_falls)
            cur["items"].extend(g["items"])
            cur["unit_ids"].append(g["unit_id"])
            cur["surface"] += g["surface"]
            cur["reading"] += g["reading"]
            prev_local = {"hl": local_hl, "falls": local_falls}
        else:
            flush()
            cur = {
                "kind": "pitch", "items": list(g["items"]),
                "surface": g["surface"], "reading": g["reading"],
                "hl": list(local_hl), "falls": list(local_falls),
                "unit_ids": [g["unit_id"]],
            }
            prev_local = {"hl": local_hl, "falls": local_falls}
    flush()
    for grp in out:
        if grp.get("kind") == "pitch":
            grp["peaks"] = _peaks_from_hl(grp["hl"])
            grp["accent"] = grp["falls"][0] if grp["falls"] else 0
    return out


def render_pitch_line(analysis):
    """Render one sentence's pitch line HTML (without panel wrapper)."""
    groups = analyze_sentence_render(analysis)
    parts = []
    for grp in groups:
        if grp["kind"] == "nonpitch_item":
            it = grp["item"]
            cls = "pu p-punct" if it["kind"] == "punct" else "pu p-unknown"
            if it["surface"]:
                parts.append('<span class="%s">%s</span>' % (cls, esc(it["surface"])))
            continue
        g = grp
        idx = 0
        mora_by_item = {}
        for it in g["items"]:
            if it["kind"] != "pitch":
                continue
            for m in it["display_moras"]:
                mora_by_item.setdefault(id(it), []).append((m, idx))
                idx += 1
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


def render_pitch_panel(analysis, uid=None):
    """Pitch layer without any on/off toggle (always shown)."""
    return '<div class="pitch-panel">%s</div>' % render_pitch_line(analysis)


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
