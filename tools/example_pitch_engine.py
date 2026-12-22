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
import numeral_authority as NA  # noqa: E402
from accent_core import to_hira, split_morae  # noqa: E402

# Utaer engine modules (vendored)
import env_util  # noqa: E402
import mora_util  # noqa: E402
import pipeline as utaer_pipeline  # noqa: E402



_COUNTERISH_SURFACES = frozenset("""
年 年間 年代 年生 年次 年級 周年 光年 月 ヶ月 か月 カ月 ケ月 日 日間 時 時間 時限
分 分間 秒 週 週間 人 名 歳 才 円 ドル ユーロ ポンド セント ペニー ペンス ％ パーセント
割 厘 倍 回 階 個 件 軒 冊 本 匹 杯 枚 着 台 頭 羽 足 組 番 号 点 位 等 勝 敗 発 泊
ページ 語 行 文字 キロ キロメートル メートル センチ ミリ グラム キログラム リットル
マイル フィート ヤード インチ ガロン トン オンス ダース カ国 か国 カ所 か所 ヶ国
世紀 期 学期 学年 限 科目 チーム シーズン ラウンド ユニット ポイント パーセント
""".split())
_NUM_SUFFIX_SURFACES = frozenset("中 後 前 間 目 ごろ 頃 以内 以上 以下 未満 半 ぶり 振り おき 置き ずつ".split())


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
        try:
            self._numeral_index = NA.build_index(db)
        except Exception:
            self._numeral_index = {}
        # NHK con_table adjective conjugation accents (extracted sidecar;
        # generated from the local NHK accent dictionary by
        # tools/extract_nhk_adj_forms.py).  When unavailable, adjectives
        # outside the table still use the NHK III-3 general tendency rule.
        self._adj_conj_lookup = {}
        self._adj_surface_lookup = {}
        adj_cache = os.path.join(
            os.path.dirname(os.path.abspath(accent_db)), "nhk_adj_forms.pkl")
        if os.path.exists(adj_cache):
            try:
                with open(adj_cache, "rb") as f:
                    adj_db = pickle.load(f)
                for key, ent in (adj_db or {}).items():
                    base = to_hira(RA.norm(ent.get("base") or ""))
                    if not base:
                        continue
                    forms = ent.get("forms") or {}
                    orths = self._extract_adj_orths(key)
                    for form_kana, val in forms.items():
                        nuc = int(val[0]) if isinstance(val, (list, tuple)) else int(val)
                        self._adj_conj_lookup.setdefault(
                            (base, to_hira(RA.norm(form_kana))), []
                        ).append({"nucleus": nuc, "orths": orths, "key": key})
                    # Build surface-form lookup for compound adjectives whose
                    # UniDic tokenization splits the word (注意+深く etc.).
                    if not forms:
                        continue
                    def _acc(kk):
                        val = forms.get(kk)
                        if isinstance(val, (list, tuple)):
                            return int(val[0])
                        return int(val)
                    ku_keys = [k for k in forms if k.endswith("く")
                               and not k.endswith(("くて", "かった", "ければ"))]
                    katta_keys = [k for k in forms if k.endswith("かった")]
                    kute_keys = [k for k in forms if k.endswith("くて")]
                    kere_keys = [k for k in forms if k.endswith("ければ")]
                    if not (ku_keys and katta_keys and kute_keys and kere_keys):
                        continue
                    if base == "いい":
                        continue
                    if not orths:
                        orths = {base}
                    for orth in orths:
                        orth = to_hira(RA.norm(orth))
                        if not orth.endswith("い") or len(orth) < 2:
                            continue
                        stem = orth[:-1]
                        r_ku = ku_keys[0]
                        r_katta = katta_keys[0]
                        r_kute = kute_keys[0]
                        r_kere = kere_keys[0]
                        a_ku = _acc(r_ku)
                        a_katta = _acc(r_katta)
                        a_kute = _acc(r_kute)
                        a_kere = _acc(r_kere)
                        def add(surf, kind, reading, accent):
                            self._adj_surface_lookup.setdefault((surf, kind), []).append({
                                "reading": to_hira(RA.norm(reading)),
                                "accent": int(accent), "key": key,
                                "orths": orths,
                            })
                        add(stem + "く", "ku", r_ku, a_ku)
                        add(stem + "く", "ku_te", r_ku, a_kute)
                        add(stem + "かっ", "katta", r_katta[:-1] if r_katta.endswith("た") else r_katta, a_katta)
                        add(stem + "けれ", "kereba", r_kere[:-1] if r_kere.endswith("ば") else r_kere, a_kere)
            except Exception:
                self._adj_conj_lookup = {}
                self._adj_surface_lookup = {}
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

    @staticmethod
    def _kana_script_kind(s):
        """Return 'hira' / 'kata' for pure-kana text, else ''.

        Used to avoid matching a katakana homophone (e.g. コレラ 'cholera')
        to a hiragana surface (これら) in the reading-key NHK index, whose
        keys are normalized to hiragana."""
        hira = any("\u3041" <= ch <= "\u3096" for ch in (s or ""))
        kata = any("\u30a1" <= ch <= "\u30fa" for ch in (s or ""))
        if hira and not kata:
            return "hira"
        if kata and not hira:
            return "kata"
        return ""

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

    @staticmethod
    def _accent_signature(a):
        segs = a.get("segments")
        if segs:
            return ("multi", tuple(
                (int(x.get("mora_len") or 0), int(x.get("nucleus") or 0))
                for x in segs))
        return ("single", a.get("nucleus"))

    @classmethod
    def _accent_aligned(cls, a, span):
        """Check that a multi-unit NHK accent splits on token boundaries."""
        segs = a.get("segments")
        if not segs:
            return True
        if not span:
            return False
        token_mc = [
            (t.mora_count or len(mora_util.split_moras(t.pron or "")))
            for t in span
        ]
        if sum(token_mc) <= 0:
            return False
        if sum(int(x.get("mora_len") or 0) for x in segs) != sum(token_mc):
            return False
        bounds = set()
        c = 0
        for mc in token_mc[:-1]:
            c += mc
            bounds.add(c)
        c = 0
        for x in segs[:-1]:
            c += int(x.get("mora_len") or 0)
            if c not in bounds:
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
                    if span is not None and a.get("segments") and not self._accent_aligned(a, span):
                        continue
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
            first_sigs = {
                self._accent_signature(accs[0]) for _, accs in matched
                if accs}
            if len(first_sigs) != 1:
                filtered = [(e, accs) for e, accs in matched
                            if self._entry_context_ok(e, next_tok)]
                if filtered:
                    matched = filtered
                    first_sigs = {
                        self._accent_signature(accs[0]) for _, accs in matched
                        if accs}
            if len(first_sigs) != 1:
                # still context-free ambiguous (e.g. same-POS homographs):
                # leave the normal UniDic/rule path instead of guessing.
                return None
            e, accs = matched[0]
            first_a = accs[0]
            if first_a.get("segments"):
                return {
                    "source": "nhk",
                    "nucleus": int(first_a.get("nucleus") or 0),
                    "segments": first_a["segments"],
                    "key": e.get("key"),
                    "variants": [],
                }
            return {
                "source": "nhk",
                "nucleus": int(first_a["nucleus"]),
                "key": e.get("key"),
                "variants": [int(a["nucleus"]) for a in accs[1:]
                             if a.get("nucleus") is not None
                             and not a.get("segments")],
            }
        dai_matches = []
        for e in self.dai_index.get(surface, []):
            if not RA.eq_read(rd, e.get("reading") or ""):
                continue
            accs = [int(x) for x in (e.get("accents") or []) if isinstance(x, int)]
            if accs:
                dai_matches.append((e, accs))
        if (span and len(span) == 2 and span[-1].morph == "の"
                and span[-1].pos_head == "助詞"
                and span[0].pos_head in ("名詞", "代名詞")):
            # Productive noun + case particle の must not merge via a
            # Daijirin homograph such as ほんの【本の】 (本+の = book's).
            # NHK explicit entries (晴れの, 例の, 先の...) are handled above.
            dai_matches = []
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
        surf_script = self._kana_script_kind(surface)
        for e in raw_entries:
            if span is not None:
                orth_text = self._entry_orth_text(e)
                if not orth_text:
                    continue
                if (has_particle and not has_prefix
                        and not self._has_kanji(orth_text)):
                    continue
                # Reading-only NHK entries are indexed by hiragana-normalized
                # reading, so script-distinct homophones can collide: これら
                # (hiragana, ②) vs コレラ［医学］ (katakana, ①).  Reject a
                # katakana-only NHK headword for a hiragana surface; the
                # reverse is allowed because native words are sometimes
                # written in katakana in sentences (ノウノウ/カツカツ).
                if (surf_script == "hira"
                        and self._kana_script_kind(orth_text) == "kata"):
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
                    if span is not None and a.get("segments") and not self._accent_aligned(a, span):
                        continue
                    accs.append(a)
            if accs:
                matches.append((e, accs))
        sigs = {self._accent_signature(accs[0]) for _, accs in matches if accs}
        if len(sigs) > 1:
            filtered = [(e, accs) for e, accs in matches
                        if self._entry_context_ok(e, next_tok)]
            if filtered:
                matches = filtered
                sigs = {self._accent_signature(accs[0]) for _, accs in matches if accs}
        if matches and len(sigs) == 1:
            e, accs = matches[0]
            first_a = accs[0]
            if first_a.get("segments"):
                return {"source": "nhk-reading",
                        "nucleus": int(first_a.get("nucleus") or 0),
                        "segments": first_a["segments"],
                        "key": e.get("key"), "variants": []}
            return {"source": "nhk-reading", "nucleus": int(first_a["nucleus"]),
                    "key": e.get("key"),
                    "variants": [int(a["nucleus"]) for a in accs[1:]
                                 if a.get("nucleus") is not None
                                 and not a.get("segments")]}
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

    # Curated exclusions for clearly erroneous source ruby (reviewed against
    # the Chinese translation / local dictionaries).  Display spelling is
    # still not changed for these entries.
    RUBY_READING_IGNORE = {
        # Source-ruby errors verified against the translation / local
        # dictionaries (ruby itself is corrupt; keep UniDic reading).
        ("言い", "げんい"),
        ("遠から", "とおざから"),
        ("何百", "なにひゃく"),
        ("試着", "ためしちゃく"),
        ("うたた寝", "うたたねか"),
        ("一杯", "いちはい"),
        ("猫好き", "ねこすき"),
        ("とり入っ", "とりはいっ"),
        ("抱きかかえ", "いだきかかえ"),
        ("絞め", "しぼりめ"),
        ("端", "はした"),
        # Numeric source-ruby errors (per-character furigana that contradicts
        # the authoritative numeral/counter reading; numeric rules win).
        ("三十分", "さんじゅうふん"),
        ("三杯", "さんはい"),
        ("三階", "さんかい"),
        ("１９００年", "いっせんきゅうひゃくねん"),
    }

    def _apply_ruby_authority(self, ctx, ruby_by_idx):
        """Use example ruby as display spelling / final reading authority.

        * When ruby and the current pronunciation are phonetically equivalent
          (including づ/ず, おう/おー spelling differences), keep the current
          reading/pronunciation but display the ruby spelling in the pitch
          layer (e.g. おおきく not おーきく, きづい not きずい).
        * When ruby actually differs phonetically (e.g. 2人 ふたり, 4時 よじ,
          嵌合 はめあい, 抱き寄せ いだきよせ), correct reading/pron to ruby
          unless the pair is a reviewed source-ruby error.
        """
        for i, m in enumerate(ctx):
            opts = [RA.norm(x).replace("ヶ", "").replace("ゖ", "")
                    for x in (ruby_by_idx.get(i) or []) if x]
            if not opts or m.mora_count <= 0:
                continue
            pron_moras = mora_util.split_moras(m.pron or "")
            if not pron_moras:
                continue
            cur_ph = RA.phon(RA.norm(m.pron or ""))
            cur_read = RA.norm(m.reading or "")
            # candidates matching current sound (display spelling fix)
            phon_match = [c for c in opts
                          if RA.phon(c) == cur_ph
                          or (cur_read and RA.phon(c) == RA.phon(cur_read))]
            same_len = [c for c in opts
                        if len(RA.split_morae(c)) == len(pron_moras)]
            if phon_match:
                cand = (same_len[-1] if same_len else phon_match[-1])
                if len(RA.split_morae(cand)) == len(pron_moras):
                    m._ruby_display = cand
                continue
            # phonetically different ruby
            if (m.morph, opts[-1]) in self.RUBY_READING_IGNORE:
                continue
            cand = (same_len[-1] if same_len else opts[-1])
            if not cand:
                continue
            old_reading, old_pron, old_raw = m.reading, m.pron, m.accent_raw
            if getattr(m, "_numeral_record", None) is not None and cand == "えいと":
                pron_hira = cand      # English "eight" (ベスト８), not えーと
            else:
                pron_hira = RA.to_pron(cand)
            n_mora = len(mora_util.split_moras(RA.to_hira(pron_hira) or pron_hira))
            m.reading = RA.to_katakana(cand)
            m.pron = RA.to_katakana(pron_hira)
            m.pron_raw = m.pron
            m.mora_count = n_mora
            m.is_unknown = False
            m.accent_source = "ruby_authority"
            m._ruby_display = cand
            if m.accent_raw and m.accent_raw.isdigit():
                pass  # existing accent value remains; validation clamps out-of-range
            rec = {
                "idx": i, "surface": m.morph, "lemma": m.lemma,
                "pos": m.pos.replace("-", "*"),
                "old_reading": old_reading, "old_pron": old_pron,
                "old_accent_raw": old_raw,
                "ruby": [cand],
                "nhk_reads": None, "nhk_prons": None, "dai_reads": None,
                "source": "ruby_authority",
                "flags": ["ruby_reading_override"],
                "detail": f"例句 ruby「{cand}」与当前读音不一致，按 ruby 修正",
                "new_reading": cand, "new_pron": m.pron,
                "new_accent_raw": m.accent_raw,
                "accent_from_authority": False,
            }
            m._reading_fix = rec
            m._ruby_override_rec = rec

    @staticmethod
    def _mou_sense(text, tokens, idx, zh_text):
        """Return 0 / 1 for adverbial もう, or None to leave untouched."""
        t = tokens[idx]
        prev = tokens[idx - 1] if idx > 0 else None
        nxt = tokens[idx + 1] if idx + 1 < len(tokens) else None
        if prev is not None and prev.morph == "もう":
            return None
        if nxt is not None and nxt.morph == "もう":
            return None
        zh = zh_text or ""
        nm = nxt.morph if nxt is not None else ""
        # explicit negative/stop translations: already / no longer / stop
        if any(w in zh for w in ("不再", "再也不", "别再", "不能再", "再也", "别继续")):
            return 1
        more_zh = any(w in zh for w in (
            "再次", "重新", "再来", "再一", "再给", "再读", "再试", "再等",
            "再喝", "再吃", "再看", "再拨", "再买", "再犯", "再延长", "再多",
            "再便宜", "再稍微", "再明", "再退", "再努", "再使", "再往", "再烤",
            "再低", "再暖", "再加", "再说明", "再问", "再", "又", "另",
            "还有", "还要", "额外", "另外", "更多", "多一", "下一", "第二"))
        already_zh = any(w in zh for w in (
            "已经", "已", "早已", "早就", "够了", "行了", "算了", "快要",
            "即将", "将要", "就要", "马上", "差不多", "差点", "几乎",
            "没有", "没了", "该", "是时候", "现在", "只剩", "仍然"))
        # explicit soon / already adverbs
        if nm in ("すぐ", "じき", "そろそろ", "とっく", "既に", "すでに"):
            return 1
        if more_zh and not already_zh:
            return 0
        if already_zh and not more_zh:
            return 1
        # structural numeral/one-more pattern
        if re.match(r"^[0-9０-９一二三四五六七八九十百千万億]", nm or "") or nm in (
                "少し", "すこし", "ちょっと", "少々", "ひとつ", "ひとり", "ひと",
                "一方", "片方", "いちど", "いっぽん", "いっかい", "いちまい",
                "いっかい", "いちにん", "ひとり"):
            if already_zh:
                return 1
            return 0
        # if translation mentions again/more anywhere, prefer 0
        if more_zh:
            return 0
        if already_zh:
            return 1
        return 1

    def _apply_context_fixes(self, ctx, zh_text=""):
        """Context-dependent lexical accents (e.g. もう 0/1 by sense)."""
        for i, m in enumerate(ctx):
            if m.morph != "もう" or m.pos_head != "副詞" or m.claimed:
                continue
            acc = self._mou_sense(self._current_text or "", ctx, i, zh_text)
            if acc is None:
                continue
            m.accent_raw = str(acc)
            m.variants = []
            m.accent_source = "context_mou"

    @staticmethod
    def _numeral_is_token(t):
        """Whether a token is a standalone numeric (digit/kanji numeral) token."""
        m = t.morph or ""
        if not m:
            return False
        parts = (t.pos or "").split("-")
        if re.fullmatch(r"[0-9０-９]+", m):
            return True
        if "数詞" in parts:
            if any(c in m for c in "何数幾"):
                return False
            return bool(re.fullmatch(r"[0-9０-９〇零一二三四五六七八九十百千万億兆]+", m))
        return False

    def _numeral_single_compound(self, t):
        """A single token that already spells numeral+counter (１日/２人/一時)."""
        m = t.morph or ""
        if not m or not re.match(r"^[0-9０-９〇零一二三四五六七八九十百千万億]", m):
            return False
        if t.is_symbol or t.pos_head in (
                "助詞", "助動詞", "動詞", "形容詞", "形状詞", "感動詞",
                "接続詞", "連体詞", "接頭辞", "副詞"):
            return False
        ps = NA.parse_surface(m)
        if not ps or ps[0] <= 0 or not ps[1]:
            return False
        return ps[1] in _COUNTERISH_SURFACES

    @staticmethod
    def _numeral_counter_like(t):
        """Whether a following token can be a numeral counter/unit."""
        m = t.morph or ""
        if not m:
            return False
        pos = t.pos or ""
        parts = pos.split("-")
        if "助数詞" in pos or "接尾辞" in parts:
            return True
        if t.pos_head == "名詞" and len(m) <= 4:
            # noun counters are very often tagged 助数詞可能; accept short
            # noun units when they directly follow a numeral and are not
            # punctuation/quoted content.
            return m in _COUNTERISH_SURFACES or "普通名詞" in pos
        return False

    def _apply_numeral_units(self, ctx, text="", ruby_spans=None):
        """Authoritative numeral readings/accent (NHK/Daijirin + NHK II fallback).

        UniDic splits numeral expressions into minimal tokens (４/時間,
        ２/人, １/０/０/円 ...), often with context-dependent or sandhi-wrong
        readings (4時 しじ, 8番 はっばん, ２人 ににん).  Merge numeric groups
        and apply dictionary/numeral-rule readings before stage2.
        """
        try:
            from stage2_rules.base import MorphState
        except Exception:
            return
        n = len(ctx)
        new = []
        i = 0
        reports = []
        while i < n:
            t = ctx[i]
            single_comp = False
            if t.claimed:
                new.append(t)
                i += 1
                continue
            if not self._numeral_is_token(t):
                if self._numeral_single_compound(t):
                    single_comp = True
                else:
                    new.append(t)
                    i += 1
                    continue
            # numeric run
            j = i
            num_parts = []
            if single_comp:
                num_parts.append(t.morph)
                j = i + 1
            else:
                while j < n and not ctx[j].claimed and self._numeral_is_token(ctx[j]):
                    num_parts.append(ctx[j].morph)
                    j += 1
            num_surface = "".join(num_parts)
            # gather possible counter/suffix tokens (max 3), only if look
            # counter-like
            end = j
            if not single_comp and j < n and not ctx[j].claimed and self._numeral_counter_like(ctx[j]):
                end = j + 1
                # allow a suffix like 中/目/間/後/前 after a counter when the
                # combined surface is itself an authoritative entry
                for k in range(j + 1, min(n, j + 3)):
                    tk = ctx[k]
                    if tk.claimed or tk.is_symbol or tk.pos_head in ("助詞", "助動詞", "動詞"):
                        break
                    if (tk.morph in _NUM_SUFFIX_SURFACES or "接尾辞" in (tk.pos or "")
                            or tk.pos_head == "名詞"):
                        cand = num_surface + "".join(x.morph for x in ctx[j:k + 1])
                        if NA.lookup(self._numeral_index, cand,
                                     next_pos=(ctx[k + 1].pos if k + 1 < n else ""),
                                     next_morph=(ctx[k + 1].morph if k + 1 < n else "")):
                            end = k + 1
                        else:
                            break
                    else:
                        break
            span = ctx[i:end]
            surface = num_surface + "".join(x.morph for x in ctx[j:end])
            # bare kanji unit (万が一, 百まで ...) is not a quantity reading
            if end == j and surface in ("万", "億", "千", "百", "十", "兆"):
                new.append(t)
                i += 1
                continue
            # skip malformed / quote-like surfaces
            ps = NA.parse_surface(surface)
            if not ps or ps[0] <= 0:
                new.append(t)
                i += 1
                continue
            # skip if no counter and just a single digit? still normalize
            # reading of bare numbers (100 -> ひゃく, not いちれー etc)
            if end == j and len(span) == 1 and re.fullmatch(r"[0-9０-９]", surface):
                # single digit: leave to normal lexical rules unless it has
                # ruby/large value; but normalize fullwidth digit tokens too
                pass
            after = ctx[end] if end < n else None
            next_pos = after.pos if after else ""
            next_morph = after.morph if after else ""
            # 1日 after a month / date expression is ついたち (calendar date),
            # not いちにち (duration).
            prev_new = new[-1] if new else None
            date_one_day = False
            if ps == (1, "日") or ps == (1, "日間"):
                pv = prev_new.morph if prev_new is not None else ""
                if ("月" in pv and not pv.endswith(("ヶ月", "か月", "カ月", "ケ月", "ヵ月"))
                        and not pv.endswith("月間")) or pv in ("毎月", "先月", "来月", "今月", "何月", "正月"):
                    date_one_day = True
            if ps == (1, "日") and date_one_day:
                info = {"reading": "ついたち", "accent": 4 if (
                    after is not None and (after.pos_head in ("助詞", "助動詞") or after.is_symbol)
                ) else 0, "source": "fallback", "key": "暦日（1日=ついたち）"}
            elif ps == (1, "日"):
                # non-month context: duration いちにち (NHK 一日 名詞/副詞)
                noun_like = (after is not None and (
                    after.pos_head in ("助詞", "助動詞") or after.is_symbol))
                info = {"reading": "いちにち",
                        "accent": 4 if noun_like else 0,
                        "source": "fallback", "key": "一日（いちにち）"}
            # 対 read たい in score/ratio context (6対6, 三対一), つい for pairs
            elif ps[1] == "対":
                next_after = ctx[end + 1] if end + 1 < n else None
                if after is not None and (self._numeral_is_token(after)
                        or (next_after is None) is False and after.morph in ("の",)):
                    pass
                if after is not None and self._numeral_is_token(after):
                    # score context: override suffix reading
                    reading = NA._read_number(ps[0], {4: "よ", 7: "なな", 9: "きゅう"}) + "たい"
                    info = {"reading": reading, "accent": 1 if ps[0] <= 1 else 0,
                            "source": "fallback", "key": "対（比分）"}
                else:
                    info = NA.lookup(self._numeral_index, surface, "", next_pos, next_morph)
                    if info is None:
                        # pair reading つい, no over-sokuon
                        cr = "つい"
                        reading = NA._read_number(ps[0], {4: "よん", 7: "なな", 9: "きゅう"}) + cr
                        if ps[0] == 1:
                            reading = "いっつい"
                        info = {"reading": reading, "accent": 0, "source": "fallback"}
            else:
                read_hint = "".join(to_hira(RA.norm(x.reading or x.pron or "")) for x in span)
                cr = ""
                if end > j:
                    cr = "".join(to_hira(RA.norm(x.reading or x.pron or ""))
                                 for x in ctx[j:end])
                if ps[1] == "分":
                    # 分 is minute (ふん/ぷん) except in fractions such as
                    # 6分の1 / 25万分の1 (ぶん).  UniDic's reading of 分
                    # varies with following の, so decide from the next tokens.
                    after2 = ctx[end + 1] if end + 1 < n else None
                    frac = (after is not None and after.morph == "の"
                            and after2 is not None and self._numeral_is_token(after2))
                    info = NA.fallback_numeral(surface, "ぶん" if frac else "ふん", next_pos)
                else:
                    info = NA.lookup(self._numeral_index, surface, read_hint,
                                     next_pos, next_morph)
            if info is None:
                cr = ""
                if end > j:
                    cr = "".join(to_hira(RA.norm(x.reading or x.pron or ""))
                                 for x in ctx[j:end])
                info = NA.fallback_numeral(surface, cr, next_pos)
            if info is None:
                new.append(t)
                i += 1
                continue
            reading = info["reading"]
            accent = int(info.get("accent") or 0)
            total_m = mora_util.mora_count(RA.to_katakana(reading))
            if total_m <= 0:
                new.append(t)
                i += 1
                continue
            if accent > total_m:
                accent = 0
            m = MorphState(
                idx=0, morph=surface, lemma=surface,
                reading=RA.to_katakana(reading),
                pron=RA.to_katakana(RA.to_pron(reading)),
                pos="名詞-数詞",
                conj_type="", conj_form="",
                accent_raw=str(accent),
                mora_count=total_m,
                is_unknown=False,
                accent_source=("numeral_authority" if info.get("source") != "fallback"
                               else "numeral_fallback"),
                accent=accent,
                derived_by=("R-NUM-AUTH" if info.get("source") != "fallback"
                            else "R-NUM-FALLBACK"),
                claimed=True,
            )
            m.pron_raw = m.pron
            m._ruby_display = reading
            m._numeral_record = {
                "surface": surface, "reading": reading, "accent": accent,
                "source": info.get("source"), "key": info.get("key"),
            }
            gstart = len(new)
            new.append(m)
            reports.append({
                "rule_id": ("R-NUM-AUTH" if info.get("source") != "fallback"
                            else "R-NUM-FALLBACK"),
                "name": "数詞読み・アクセント（権威辞書）" if info.get("source") != "fallback" else "数詞読み・アクセント（NHKⅡ規則）",
                "source_ref": ("NHK 日本語発音アクセント新辞典 / 大辞林（数詞条目）"
                               if info.get("source") != "fallback" else "NHK Ⅱ 数詞＋助数詞"),
                "target": [gstart, gstart],
                "logic": f"「{surface}」→ 読み {reading}・アクセント {accent}（{info.get('source')}: {info.get('key') or 'fallback'}）",
                "result": mora_util.render_accent(m.pron, accent),
            })
            i = end
        if not reports:
            return
        ctx.clear()
        ctx.extend(new)
        for k, m in enumerate(ctx):
            m.idx = k
        ctx.report[:0] = reports

    @staticmethod
    def _extract_adj_orths(key):
        """Orthography variants from an NHK headword key (bracket groups)."""
        out = set()
        for m in re.finditer(r"【(.*?)】|《(.*?)》", key or ""):
            g = m.group(1) if m.group(1) is not None else m.group(2)
            g = re.sub(r"《[^》]*》", "", g or "")
            for p in re.split(r"[，,、]", g):
                p = p.strip().replace("×", "")
                if p:
                    out.add(p)
        return out

    def _adj_form_lookup(self, base_reading, form_reading, lemma):
        cands = self._adj_conj_lookup.get((base_reading, form_reading))
        if not cands:
            return None
        if lemma:
            hit = [c for c in cands if lemma in (c.get("orths") or [])]
            if hit:
                cands = hit
        # Prefer unique accent; otherwise first listed.
        vals = []
        for c in cands:
            n = int(c.get("nucleus") or 0)
            if n not in vals:
                vals.append(n)
        return vals[0] if vals else None

    def _adj_find_form(self, base_reading, form_reading, lemma):
        """Exact lookup, then same-base prefix fallback for かった/ければ."""
        nuc = self._adj_form_lookup(base_reading, form_reading, lemma)
        if nuc is not None:
            return nuc
        # e.g. token pron かっ + たら vs NHK form かった: use same base
        # forms whose reading starts with the token pron, preferring the
        # shortest such form (かった, ければ, くて).
        cands = []
        for (b, f), recs in self._adj_conj_lookup.items():
            if b != base_reading:
                continue
            if not form_reading.startswith(f) and not f.startswith(form_reading):
                continue
            for c in recs:
                if lemma and lemma in (c.get("orths") or []):
                    cands.append((len(f), int(c.get("nucleus") or 0)))
                else:
                    cands.append((len(f), int(c.get("nucleus") or 0)))
        if cands:
            cands.sort()
            return cands[0][1]
        return None

    @staticmethod
    def _adj_fallback_accent(base_acc, base_mora, base_reading, kind):
        """NHK III-3 general tendency for adjectives without con_table.

        kind: 'ku' (く), 'ku_te' (くて), 'katta' (かった), 'kereba' (ければ).
        """
        a = int(base_acc)
        n = int(base_mora or 0)
        if n <= 0:
            return None
        if a == 0:
            return 0 if kind == "ku" else max(1, n - 1)
        if a == 1:
            return 1
        if base_reading.endswith("しい"):
            k = max(1, a - 1)
        elif n == 3 and a == 2:
            k = 1
        else:
            k = a
        return k

    def _apply_ba_downstep_pass(self, ctx):
        """Guarantee a downstep before conditional ば (NHK pitch invariant).

        Phrases such as 〜なければならない / 〜ねばならない are sometimes
        merged into one unit by the auxiliary rule with the only nucleus
        after ば (なら).  User-confirmed rule: a conditional ば must always
        be preceded by a pitch drop (くれれ↓ば, 話↓せば).  Move the nucleus
        to the token immediately before ば (NHK suffix form なけれ[〜ナ＼ケレバ]
        / ね[〜ネ＼バ]) and clear later accents inside the same unit.
        """
        try:
            units = {}
            for k, m in enumerate(ctx):
                units.setdefault(m.unit_id, []).append(k)
            for uid, idxs in units.items():
                for pos_in_unit, i in enumerate(idxs):
                    m = ctx[i]
                    if m.morph != "ば" or m.pos_head != "助詞":
                        continue
                    if i <= 0:
                        continue
                    prev = ctx[i - 1]
                    if not ("仮定形" in (prev.conj_form or "")
                            or "已然形" in (prev.conj_form or "")
                            or prev.morph == "ね"):
                        continue
                    # mora position of ば within the unit
                    ppos = 0
                    for k in idxs:
                        if k == i:
                            break
                        ppos += max(0, int(ctx[k].mora_count or 0))
                    if ppos <= 0:
                        continue
                    hl, falls, _ = _unit_pitch_pattern(
                        [mora_util.split_moras(ctx[k].pron or "") for k in idxs],
                        [int(ctx[k].accent or 0) for k in idxs],
                    )
                    if any(f <= ppos for f in falls):
                        continue
                    # move nucleus to the token just before ば
                    if prev.accent is None or int(prev.accent or 0) <= 0:
                        prev.accent = 1 if prev.morph in ("なけれ", "ね") else max(1, min(prev.mora_count or 1, 1))
                        prev.accent_raw = str(prev.accent)
                        prev.accent_source = "ba_downstep"
                    # clear accents in this unit that lie after ば
                    seen_ba = False
                    for k in idxs:
                        if seen_ba:
                            if int(ctx[k].accent or 0) > 0:
                                ctx[k].accent = 0
                                ctx[k].accent_raw = "0"
                                ctx[k].accent_source = "ba_downstep"
                        if k == i:
                            seen_ba = True
        except Exception:
            return

    def _apply_ruby_authority_post(self, ctx, text, ruby_spans):
        """Re-apply ruby authority after pipeline preprocessing.

        The hook runs before UniDic resegment/merge; a small number of tokens
        (e.g. 血の気 split later into 血/の/気) can lose their hook-time ruby
        correction.  Recompute spans from the final token surfaces.
        """
        if not ruby_spans:
            return
        spans = []
        cur = 0
        for m in ctx:
            mo = m.morph or ""
            if not text.startswith(mo, cur):
                return
            spans.append((cur, cur + len(mo)))
            cur += len(mo)
        if cur != len(text):
            return
        for i, m in enumerate(ctx):
            if m.mora_count <= 0:
                continue
            ts, te = spans[i]
            opts = [RA.norm(x).replace("ヶ", "").replace("ゖ", "")
                    for x in RA.ruby_candidates_for_token(
                        text, ruby_spans, ts, te) if x]
            if not opts:
                continue
            pron_moras = mora_util.split_moras(m.pron or "")
            if not pron_moras:
                continue
            cur_ph = RA.phon(RA.norm(m.pron or ""))
            cur_read = RA.norm(m.reading or "")
            phon_match = [c for c in opts
                          if RA.phon(c) == cur_ph
                          or (cur_read and RA.phon(c) == RA.phon(cur_read))]
            same_len = [c for c in opts
                        if len(RA.split_morae(c)) == len(pron_moras)]
            if phon_match:
                cand = same_len[-1] if same_len else phon_match[-1]
                if len(RA.split_morae(cand)) == len(pron_moras):
                    m._ruby_display = cand
                continue
            if (m.morph, opts[-1]) in self.RUBY_READING_IGNORE:
                continue
            cand = same_len[-1] if same_len else opts[-1]
            if not cand:
                continue
            pron_hira = RA.to_pron(cand)
            n_mora = len(mora_util.split_moras(RA.to_hira(pron_hira) or pron_hira))
            m.reading = RA.to_katakana(cand)
            m.pron = RA.to_katakana(pron_hira)
            m.pron_raw = m.pron
            m.mora_count = n_mora
            m.is_unknown = False
            m.accent_source = "ruby_authority"
            m._ruby_display = cand
            if m.accent is not None and (m.accent > n_mora):
                m.accent = 0
                m.accent_raw = "0"

    def _apply_adjective_conj_pass(self, ctx):
        """Apply NHK adjective conjugation accents (ク活用/シク活用 etc.).

        NHK's adjective accent table gives a separate accent paradigm for
        conjugated forms (つよい 2 -> つよく 1, うまく 1, うれしい 3 ->
        うれしく 2 ...), largely independent from the citation-form accent.
        This runs after stage2 so particle/auxiliary unit joining is already
        decided; only the nucleus placement is authoritatively corrected.
        """
        for i, m in enumerate(ctx):
            if m.pos_head != "形容詞" or not m.conj_form:
                continue
            if getattr(m, "_adj_conj_done", False):
                continue
            cf = m.conj_form or ""
            pron = to_hira(RA.norm(m.pron or ""))
            base = to_hira(RA.norm(m.reading or ""))
            if not pron or not base:
                continue
            nxt = ctx[i + 1] if i + 1 < len(ctx) else None
            nxt_m = nxt.morph if nxt is not None else ""
            kind = None
            target = None
            if "連用形" in cf and "促音便" in cf:
                kind = "katta"
                target = pron + "た"
            elif "連用形" in cf:
                if "ウ音便" in cf:
                    continue
                if nxt_m == "て":
                    kind = "ku_te"
                    target = pron + "て"
                else:
                    kind = "ku"
                    target = pron
            elif "仮定形" in cf:
                kind = "kereba"
                target = pron + "ば"
            else:
                continue
            # Try a multi-token compound adjective whose orthography is in the
            # NHK con_table (e.g. 注意+深く -> 注意深く, 心+細く ...).
            compound_applied = False
            for back in (2, 1):
                s0 = i - back
                if s0 < 0:
                    continue
                seg = ctx[s0:i + 1]
                if any(t.is_symbol or t.pos_head in ("助詞", "助動詞", "動詞") for t in seg[:-1]):
                    continue
                surf_span = "".join(t.morph for t in seg)
                recs = self._adj_surface_lookup.get((surf_span, kind))
                if not recs:
                    continue
                rec = recs[0]
                rd = rec["reading"]
                mora_units = split_morae(rd)
                token_mc = [len(split_morae(to_hira(RA.norm(t.pron or "")))) for t in seg]
                if sum(token_mc) != len(mora_units):
                    continue
                # distribute reading slices to tokens
                off = 0
                for t, mc in zip(seg, token_mc):
                    sl = "".join(mora_units[off:off + mc])
                    sl_h = to_hira(sl)
                    cur_sl_ph = RA.phon(to_hira(RA.norm(t.pron or "")))
                    if cur_sl_ph != RA.phon(sl_h):
                        t.pron = RA.to_katakana(RA.to_pron(sl_h))
                        t.pron_raw = t.pron
                        t._ruby_display = sl_h
                    t.accent = 0
                    t.accent_raw = "0"
                    t.accent_source = "nhk_adj_conj"
                    t._adj_conj_source = "nhk_table"
                    t.claimed = True
                    t._adj_conj_done = True
                    off += mc
                nuc = int(rec["accent"])
                if nuc > 0:
                    cum = 0
                    for t, mc in zip(seg, token_mc):
                        if cum < nuc <= cum + mc:
                            t.accent = nuc - cum
                            t.accent_raw = str(t.accent)
                            break
                        cum += mc
                for t in seg[:-1]:
                    t.join_next = True
                seg[0].new_unit = True
                compound_applied = True
                break
            if compound_applied:
                continue
            nuc = self._adj_find_form(base, target, m.lemma)
            adj_src = "nhk_table" if nuc is not None else "fallback"
            if nuc is None and "ウ音便" in cf:
                # ウ音便 (おめでとう/おもしろう) is outside the NHK con_table
                # ku/siku paradigm; keep the regular engine result.
                continue
            if nuc is None:
                base_acc = getattr(m, "_adj_base_accent", None)
                base_mora = getattr(m, "_adj_base_mora", None)
                if base_acc is None:
                    try:
                        base_acc = int(str(m.accent_raw).strip().split(",")[0])
                    except Exception:
                        base_acc = None
                if base_acc is not None and base_mora:
                    nuc = self._adj_fallback_accent(
                        base_acc, base_mora, base, kind)
            if nuc is None:
                continue
            # Assign nucleus within token sequence (normally inside m).
            m.accent = int(nuc)
            m.accent_raw = str(int(nuc))
            m.accent_source = "nhk_adj_conj"
            m._adj_conj_source = adj_src
            m._adj_conj_done = True
            m.variants = []
            m.claimed = True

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

    def _mark_adverbial_noncompound(self, ctx):
        """Keep adverbial 副詞可能 nouns separate from following nouns.

        A noun marked UniDic ``副詞可能`` used adverbially (すべて無に, 今朝部屋で,
        去年アメリカに, ため閉鎖...) is not a compound noun.  Only allow the
        compound reading when the concatenated surface is an authoritative
        dictionary word (e.g. 現在完了, 土曜日, 過去問); otherwise mark the
        front token so R-COMPOUND-* skips the pair.
        """
        for i in range(len(ctx) - 1):
            front, rear = ctx[i], ctx[i + 1]
            if front.claimed or rear.claimed:
                continue
            if "副詞可能" not in (front.pos or ""):
                continue
            if rear.pos_head != "名詞" or rear.is_symbol:
                continue
            surf = (front.morph or "") + (rear.morph or "")
            if self.nhk_index.get(surf) or self.dai_index.get(surf):
                continue
            front.adverbial_noncompound = True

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
                if info.get("segments"):
                    if not self._accent_aligned(info, span):
                        continue
                    matched = (span, surface, pron_h, info, total_moras)
                    break
                nuc = info["nucleus"]
                if nuc < 0 or nuc > total_moras:
                    continue
                matched = (span, surface, pron_h, info, total_moras)
                break
            if matched is None:
                i += 1
                continue
            span, surface, pron_h, info, total_moras = matched
            end_idx = i + len(span) - 1
            segs = info.get("segments")
            if segs:
                token_mc = [
                    (t.mora_count or len(mora_util.split_moras(t.pron or "")))
                    for t in span
                ]
                for t in span:
                    t.accent = 0
                    t.claimed = True
                    t.derived_by = "R-AUTH-WHOLEWORD"
                    t.join_next = False
                    t.new_unit = False
                seg_ranges = []
                t_idx = 0
                for seg in segs:
                    need = int(seg.get("mora_len") or 0)
                    start = t_idx
                    got = 0
                    while t_idx < len(span) and got < need:
                        got += token_mc[t_idx]
                        t_idx += 1
                    if got != need:
                        seg_ranges = []
                        break
                    seg_ranges.append((start, t_idx - 1, seg))
                if len(seg_ranges) != len(segs):
                    i += 1
                    continue
                for si, (a, b, seg) in enumerate(seg_ranges):
                    for k in range(a, b):
                        span[k].join_next = True
                    if si > 0:
                        span[a].new_unit = True
                    nuc = int(seg.get("nucleus") or 0)
                    if nuc > 0:
                        cum = 0
                        for k in range(a, b + 1):
                            mc = token_mc[k]
                            if cum < nuc <= cum + mc:
                                span[k].accent = nuc - cum
                                break
                            cum += mc
                result_parts = []
                for a, b, seg in seg_ranges:
                    result_parts.append(ctx.render_range(a, b))
                custom_reports.append({
                    "rule_id": "R-AUTH-WHOLEWORD",
                    "name": "权威词典整词调型（多单位・NHK 中点分隔）",
                    "source_ref": "Utaer 文档（third_party/Utaer-Doc）NHK 音调资料整词条目（多アクセント単位）",
                    "target": [i, end_idx],
                    "logic": (
                        f"「{surface}」为 NHK 多单位整词条目（{info.get('key') or surface}，"
                        f"读音 {pron_h}，调型 " + "・".join(
                            str(int(x.get('nucleus') or 0)) for x in segs) +
                        "）→ 按中点切分为独立アクセント単位"
                    ),
                    "result": "・".join(result_parts),
                })
                i = end_idx + 1
                continue
            nuc = info["nucleus"]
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
    def analyze(self, text, ruby_spans=None, zh_text=""):
        ruby_spans = ruby_spans or []
        corrections = []
        conflicts = []
        token_spans = []
        custom_reports = []
        self._current_text = text

        def hook(ctx, stage1_result):
            nonlocal token_spans
            self._normalize_prefix_tokens(ctx)
            self._normalize_aux_stems(ctx)
            self._apply_numeral_units(ctx, text, ruby_spans)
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
                if getattr(m, "_numeral_record", None) is not None:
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
            self._apply_ruby_authority(ctx, ruby_by_idx)
            self._apply_context_fixes(ctx, zh_text)
            self._apply_main_fix_tokens(ctx)
            for _m in ctx:
                if _m.pos_head == "形容詞":
                    try:
                        _m._adj_base_accent = int(
                            str(_m.accent_raw).strip().split(",")[0])
                    except Exception:
                        _m._adj_base_accent = None
                    _br = to_hira(RA.norm(_m.reading or _m.pron or ""))
                    try:
                        _m._adj_base_mora = len(split_morae(_br))
                    except Exception:
                        _m._adj_base_mora = 0
            self._mark_adverbial_noncompound(ctx)
            self._apply_wholeword_units(ctx, custom_reports)
            # append ruby-authority reading fixes after all hook steps
            for m in ctx:
                rr = getattr(m, "_ruby_override_rec", None)
                if rr is not None:
                    corrections.append(rr)
                    m._ruby_override_rec = None

        ctx, stage1, cfg = utaer_pipeline._run_context(
            text, config=self.config, morph_hook=hook)
        self._apply_adjective_conj_pass(ctx)
        try:
            from stage2_rules.multi_unit import compute_units
            new_units = compute_units(ctx)
            ctx.units = new_units
            for u in new_units:
                for k in range(u.start, u.end + 1):
                    ctx[k].unit_id = u.unit_id
        except Exception:
            pass
        self._apply_ba_downstep_pass(ctx)
        self._apply_ruby_authority_post(ctx, text, ruby_spans)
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
                "display_reading": getattr(m, "_ruby_display", None),
                "numeral_record": getattr(m, "_numeral_record", None),
                "adj_conj_source": getattr(m, "_adj_conj_source", None),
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
    if t.get("display_reading"):
        s = RA.norm(t.get("display_reading") or "")
        if s and len(split_morae(s)) == len(pron_moras):
            return s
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
    # dedupe falls and keep only real H->L (or final-mora) transitions:
    # a downstep between two consecutive H morae is never valid (HH↓ / H↓H).
    falls2 = []
    for f in falls:
        if f not in falls2:
            falls2.append(f)
    falls2 = [
        f for f in falls2
        if 0 < f <= n and hl[f - 1] == "H" and (f == n or hl[f] == "L")
    ]
    peaks2 = sorted({i for i in range(n)
                     if hl[i] == "H" and (i == n - 1 or hl[i + 1] == "L")})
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
            # Any two adjacent H morae (across a unit boundary too) form one
            # continuous high plateau; never leave a downstep between H and H.
            if prev_hl and prev_hl[-1] == "H" and local_hl[0] == "H":
                can_merge = True
        if can_merge:
            offset = len(cur["hl"])
            # The old boundary fall (after the final mora of cur) is swallowed
            # by the following H mora; drop it before extending.
            cur["falls"] = [f for f in cur["falls"] if f != offset]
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
