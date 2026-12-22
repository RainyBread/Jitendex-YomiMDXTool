#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pitch-accent decision engine shared by the main MDX update and the
example-sentence pitch dictionary.

Authority order (per project requirement):
  1. UniDic original data (aType) when the entry is *exactly* matched:
     a single MeCab token whose surface equals the headword and whose
     kana/kanaBase equals the headword reading (hiragana-normalized).
  2. Local accent dictionaries (NHK 日本語発音アクセント新辞典, デジタル大辞泉)
     when the headword + reading exactly matches an entry (orth variants and
     phonetic kana variants are normalized).  NHK is preferred when both
     dictionaries list the word; disagreements are flagged for audit.
  3. If UniDic exact match and NHK exact match disagree, the NHK (accent
     dictionary) value is used for display and the pair is flagged for audit.

All dictionary lookups are read-only; this module never modifies the source
MDX files.
"""
import collections
import os
import pickle
import re
import unicodedata

import fugashi

SMALL = set("ァィゥェォャュョヮぁぃぅぇぉゃゅょゎ")


def to_hira(s):
    return "".join(chr(ord(c) - 0x60) if 0x30a1 <= ord(c) <= 0x30f6 else c for c in (s or ""))


def nk(s):
    return unicodedata.normalize("NFC", s or "")


def split_morae(s):
    out = []
    for ch in s:
        if ch in SMALL and out:
            out[-1] += ch
        else:
            out.append(ch)
    return out


def strip_reading(s):
    s = nk(to_hira(s))
    return re.sub(r"[‐\-・･\s〜~]", "", s)


def surface_key(s):
    """Normalize a kana surface without changing hiragana/katakana script.

    Used only for dictionary entries whose ``orth`` is absent (kana-only
    entries).  Do NOT use ``to_hira`` here: ``とろい`` (slow) and ``トロイ``
    (Troy) normalize to the same reading but are different headwords.
    """
    s = nk(s)
    return re.sub(r"[‐\-・･\s〜~]", "", s)


def is_kana_key(s):
    return bool(s) and all(
        (0x3041 <= ord(ch) <= 0x3096) or (0x309d <= ord(ch) <= 0x309f)
        or (0x30a1 <= ord(ch) <= 0x30fa) or ch == "ー"
        for ch in s
    )


def mora_count(s):
    return sum(1 for ch in nk(to_hira(s)) if ch not in SMALL and ch not in "・･‐-−—–〜~ 　、。！？「」『』（）()[]【】…,.!?")


# ---------------------------------------------------------------------------
# Main-dictionary post-rules (2026-12-22 round 4)
# ---------------------------------------------------------------------------
_ADJ_POS = {"adj-i", "adj-ix", "adj-t", "adj-f"}
_ADJ_FORM_POS = {"adv", "adv-to", "exp", "adj-i", "adj-ix", "adj-na", "adj-f"}
_ADJ_EXCLUDE_BASE = {"着良い", "着よい", "難い"}

# Counters/suffixes covered by the numeral authority fallback (same scope as
# the round-4 screening list; embedded/other numeric words are handled by the
# orthography-variant propagation pass instead).
_NUM_SUFFIXES = frozenset("""
時 時間 時限 時間目 月 日 日間 ヶ月 か月 カ月 箇月 ヵ月 週 週間 分 分間 秒
年 年間 年代 年生 年次 年級 周年 光年 人 名 歳 才 円 ％ % パーセント 割 厘
本 匹 杯 階 軒 個 回 枚 冊 台 着 足 頭 羽 件 番 番目 番手 位 点 勝 敗 度
ページ 倍 キロ キロメートル メートル マイル フィート グラム リットル ミリ
センチ インチ ヤード ガロン トン 等分 号 級 等 機 隻 艘 丁 挺 周 巡 試合 人前
""".split())


def _orths_of_key(key):
    """Orthography candidates from an NHK key (same parser as the con_table cache)."""
    out = set()
    for m in re.finditer(r"【(.*?)】|《(.*?)》", key or ""):
        g = m.group(1) if m.group(1) is not None else m.group(2)
        g = re.sub(r"《[^》]*》", "", g or "")
        for p in re.split(r"[，,、]", g):
            p = p.strip().replace("×", "")
            if p:
                out.add(p)
    return out


def _clean_unidic_lemma(lemma):
    if lemma and "-" in lemma:
        head, tail = lemma.split("-", 1)
        if head and (tail in ("他動詞", "自動詞", "動詞")
                     or not re.search(r"[ぁ-んァ-ヶ一-龯]", tail)):
            return head
    return lemma


def _expected_passive_stem(lemma_reading, ctype, cform):
    lr = to_hira(lemma_reading or "")
    ct = ctype or ""
    if "五段" in ct:
        if not lr:
            return None
        mp = {"う": "わ", "く": "か", "ぐ": "が", "す": "さ", "つ": "た",
              "ぬ": "な", "ぶ": "ば", "む": "ま", "る": "ら"}
        return lr[:-1] + mp[lr[-1]] if lr[-1] in mp else None
    if "一段" in ct:
        return lr[:-1] if lr.endswith("る") else None
    if "カ変" in ct:
        return "こ" if lr == "くる" else None
    if "サ行変格" in ct or "サ変" in ct:
        if lr.endswith("する"):
            return "さ" if "サ" in (cform or "") or "一般" in (cform or "") else "せ"
        return None
    return None


def _norm_numeral_reading(s):
    s = unicodedata.normalize("NFKC", s or "")
    return to_hira(s).replace("ヶ", "か").replace("ヵ", "か").replace("箇", "か")


def orth_variants(raw):
    """Extract orthography candidates from NHK/Daijisen bracket markup."""
    if not raw:
        return []
    raw = raw.strip()
    if not raw or raw.startswith("〔"):
        return []
    groups = re.findall(r"【(.*?)】", raw) or re.findall(r"《(.*?)》", raw) or [raw]
    out = []
    for g in groups:
        mm = re.match(r"^(.*?)《(.*?)》$", g)
        parts = []
        if mm:
            if mm.group(1):
                parts.append(mm.group(1))
            parts += re.split(r"[，,]", mm.group(2))
        else:
            parts.append(g)
        for p in parts:
            p = re.sub(r"[×▽△＝]", "", p)
            for seg in re.split(r"┊", p):
                seg = seg.strip()
                if not seg:
                    continue
                cands = {seg, re.sub(r"（[^）]*）", "", seg), re.sub(r"（([^）]*)）", r"\1", seg)}
                for v in cands:
                    v = v.replace(" ", "").strip()
                    if v:
                        out.append(v)
    return out


def _parse_atype(a):
    if a is None:
        return None, []
    s = str(a).strip()
    if not s or s == "*":
        return None, []
    parts = [p.strip() for p in s.split(",") if p.strip()]
    try:
        first = int(parts[0])
    except ValueError:
        return None, []
    return first, parts


def variant_score(vkana, reading_hira):
    if not vkana:
        return 0.0
    if vkana == reading_hira:
        return 1.0
    a = split_morae(vkana)
    b = split_morae(reading_hira)
    if not a or not b:
        return 0.0
    if len(a) == len(b):
        m = sum(1 for x, y in zip(a, b) if x == y)
        return m / len(a)
    from difflib import SequenceMatcher
    return SequenceMatcher(None, vkana, reading_hira).ratio()


def usable_variants(entry):
    out = []
    for a in entry.get("accents", []):
        if a.get("nucleus") is None:
            continue
        flags = a.get("flags", [])
        if any(f in flags for f in ("compound_rule", "multi_phrase", "no_marker")):
            continue
        nuclei = a.get("nuclei") or [a["nucleus"]]
        if len(nuclei) > 1:
            continue
        out.append(a)
    return out


def select_variant(entry, reading_norm):
    """Pick the accent variant of one dictionary entry matching ``reading_norm``."""
    us = usable_variants(entry)
    if not us:
        return None
    if len(us) == 1:
        a = us[0]
        return {"nucleus": a["nucleus"], "nuclei": [a["nucleus"]],
                "flags": ["allow_other_head"] if a.get("head") else [],
                "raw": a["raw"], "score": 1.0, "kana": a.get("kana", "")}
    scored = [(variant_score(a.get("kana", ""), reading_norm), a) for a in us]
    best_score = max(s for s, _ in scored)
    best = [a for s, a in scored if abs(s - best_score) < 1e-9]
    nucs = sorted(set(a["nucleus"] for a in best))
    normal = [a for a in best if not a.get("head")]
    picked = (normal or best)[0]
    flags = []
    if best_score < 1.0:
        flags.append("fuzzy_reading_match")
    if len(nucs) > 1:
        flags.append("multi_candidate")
    if picked.get("head"):
        flags.append("tolerated_only")
    return {"nucleus": picked["nucleus"], "nuclei": nucs, "flags": flags,
            "raw": picked["raw"], "score": round(best_score, 3), "kana": picked.get("kana", "")}


def build_index(d):
    idx_pair = collections.defaultdict(list)
    idx_orth = collections.defaultdict(list)
    for e in d.values():
        r = strip_reading(e.get("reading", ""))
        ovs = set(orth_variants(e.get("orth")))
        for o in ovs:
            if r:
                idx_pair[(r, o)].append(e)
            idx_orth[o].append(e)
        if not e.get("orth") and r:
            idx_pair[(r, "")].append(e)
    return idx_pair, idx_orth


class AccentEngine:
    def __init__(self, db_pickle, unidic_dir, mecabrc, db=None,
                 adj_forms_pickle=None):
        if db is None:
            with open(db_pickle, "rb") as f:
                db = pickle.load(f)
        self.db = db
        self.nhk_pair, self.nhk_orth = build_index(db.get("nhk", {}))
        self.dj_pair, self.dj_orth = build_index(db.get("dj", {}))
        # Kana-only entries (orth is None) are not reachable through the
        # (reading, orth) pair index.  Keep a script-preserving surface index
        # for NHK conflict checking (used only when UniDic also has a result).
        self.nhk_kana = self._build_kana_index(db.get("nhk", {}))
        self.dj_kana = self._build_kana_index(db.get("dj", {}))

        # Reading-indexed raw entries for standalone accent checks (used by the
        # NHK adjective con_table pass: a standalone dictionary entry such as
        # よろしく⓪ takes precedence over the conjugated-form table).
        self._src_by_reading = {"nhk": collections.defaultdict(list),
                                "dj": collections.defaultdict(list)}
        for src in ("nhk", "dj"):
            for e in (db.get(src) or {}).values():
                r = strip_reading(e.get("reading") or "")
                if r:
                    self._src_by_reading[src][r].append(e)
        self._standalone_cache = {}

        # NHK adjective con_table sidecar (tools/extract_nhk_adj_forms.py).
        self._adj_forms = {}
        if adj_forms_pickle is None and db_pickle:
            cand = os.path.join(os.path.dirname(os.path.abspath(db_pickle)),
                                "nhk_adj_forms.pkl")
            if os.path.exists(cand):
                adj_forms_pickle = cand
        if adj_forms_pickle and os.path.exists(adj_forms_pickle):
            with open(adj_forms_pickle, "rb") as f:
                self._build_adj_forms(pickle.load(f))
        else:
            self._adj_forms_pickle = adj_forms_pickle

        # NHK multi-unit (・-separated) entries.  They are deliberately not
        # returned by usable_variants() because a single integer cannot
        # represent them; they are handled by _multi_phrase_fallback().
        self._nhk_multi_pair = collections.defaultdict(list)
        self._nhk_multi_rd = collections.defaultdict(list)
        for e in (db.get("nhk") or {}).values():
            accs = e.get("accents") or []
            if not any("multi_phrase" in (a.get("flags") or []) for a in accs):
                continue
            rd = strip_reading(e.get("reading") or "")
            if not rd:
                continue
            self._nhk_multi_rd[rd].append(e)
            for o in set(orth_variants(e.get("orth"))):
                self._nhk_multi_pair[(rd, o)].append(e)
                self._nhk_multi_pair[(rd, o.replace("×", ""))].append(e)

        self._numeral_index = None
        self.tagger = fugashi.Tagger('-d "%s" -r "%s"' % (unidic_dir, mecabrc))
        self._decisions = {}

    def _build_adj_forms(self, adj_db):
        form_map = collections.defaultdict(list)
        for ek, ev in (adj_db or {}).items():
            base = to_hira(nk(ev.get("base") or ""))
            if not base:
                continue
            orths = _orths_of_key(ek) or {base}
            for form, val in (ev.get("forms") or {}).items():
                if isinstance(val, (tuple, list)):
                    acc = int(val[0])
                    raw = val[1] if len(val) > 1 else ""
                else:
                    acc = int(val)
                    raw = ""
                if form == base:
                    kind = "base"
                elif form.endswith("かった") and form[:-3] + "い" == base:
                    kind = "katta"
                elif form.endswith("くて") and form[:-2] + "い" == base:
                    kind = "ku_te"
                elif form.endswith("ければ") and form[:-3] + "い" == base:
                    kind = "kereba"
                elif form.endswith("く") and form[:-1] + "い" == base:
                    kind = "ku"
                else:
                    kind = "other"
                form_map[(form, kind)].append({
                    "key": ek, "base": base, "kind": kind,
                    "acc": acc, "raw": raw, "orths": orths,
                })
        self._adj_forms = dict(form_map)

    @staticmethod
    def _build_kana_index(d):
        idx = collections.defaultdict(list)
        for e in d.values():
            if e.get("orth"):
                continue
            key = surface_key(e.get("reading", ""))
            if key and is_kana_key(key):
                idx[key].append(e)
        return idx

    # ------------------------------------------------------------------
    # UniDic exact single-token check
    # ------------------------------------------------------------------
    def tokenize(self, text):
        return list(self.tagger(text))

    @staticmethod
    def feature_info(node):
        f = node.feature
        atype, parts = _parse_atype(getattr(f, "aType", None))
        return {
            "surface": node.surface,
            "lemma": getattr(f, "lemma", None),
            "pos1": getattr(f, "pos1", None),
            "pos2": getattr(f, "pos2", None),
            "c_type": getattr(f, "cType", None),
            "c_form": getattr(f, "cForm", None),
            "kana": getattr(f, "kana", None),
            "kana_base": getattr(f, "kanaBase", None),
            "pron": getattr(f, "pron", None),
            "pron_base": getattr(f, "pronBase", None),
            "orth_base": getattr(f, "orthBase", None),
            "atype_raw": str(getattr(f, "aType", "")) if getattr(f, "aType", None) is not None else "",
            "atype": atype,
            "atype_multi": len(parts) > 1,
            "parts": parts,
        }

    def unidic_check(self, term, reading):
        nodes = self.tokenize(term)
        if len(nodes) != 1:
            return None, ("multi_token" if nodes else "zero_token")
        n = nodes[0]
        info = self.feature_info(n)
        if nk(info["surface"]) != nk(term):
            return None, "surface_mismatch"
        kana = to_hira(nk(info["kana"]))
        kanab = to_hira(nk(info["kana_base"]))
        if reading and reading != term:
            r = to_hira(nk(reading))
            if r != kana and r != kanab:
                return None, "reading_mismatch"
        else:
            t = to_hira(nk(term))
            if not t or (t != kana and t != kanab):
                return None, "noruby_reading_mismatch"
        if info["atype"] is None:
            return None, "no_aType"
        lemma = info.get("lemma") or ""
        # UniDic lemma occasionally carries an ASCII gloss suffix (e.g.
        # "フェデラル-federal"); keep the Japanese headword portion.
        if "-" in lemma:
            head, tail = lemma.split("-", 1)
            if head and tail and tail.isascii():
                lemma = head
        return {"atype": info["atype"], "aType_raw": info["atype_raw"],
                "multi": info["atype_multi"], "parts": info["parts"],
                "kana": kana, "pos1": info["pos1"], "pos2": info["pos2"],
                "lemma": lemma}, "ok"

    # ------------------------------------------------------------------
    # Dictionary lookups
    # ------------------------------------------------------------------
    @staticmethod
    def _sort_hits(hits, pos_hint=None):
        # Prefer the entry whose ［...］ usage qualifier matches the caller's
        # POS hint, then entries without a qualifier, then key order.
        if pos_hint:
            ph = "［%s］" % pos_hint
            hits.sort(key=lambda h: (0 if ph in h["key"] else 1,
                                     1 if "［" in h["key"] else 0, h["key"]))
        else:
            hits.sort(key=lambda h: (("［" in h["key"]), h["key"]))
        return hits

    def _hits(self, pair_idx, term, rnorm, pos_hint=None, kana_idx=None):
        seen = set()
        hits = []
        entries = list(pair_idx.get((rnorm, term)) or [])
        # Kana-only dictionary entries (orth is None) are looked up by the
        # original kana surface, preserving hiragana/katakana.  Only enabled
        # by decide() when UniDic has an exact token, so this repairs
        # UniDic-vs-NHK conflicts without blindly annotating all kana words.
        if kana_idx is not None:
            key = surface_key(term)
            if is_kana_key(key):
                entries.extend(kana_idx.get(key) or [])
        for e in entries:
            key = e.get("key")
            if key in seen:
                continue
            seen.add(key)
            sel = select_variant(e, rnorm)
            if sel:
                hits.append({"key": e["key"], "reading": e.get("reading", ""),
                             "orth": e.get("orth"), **sel})
        return self._sort_hits(hits, pos_hint=pos_hint)

    def lookup_hits(self, term, reading, pos_hint=None, kana_orthless=False,
                    kana_orthless_dj=None):
        rnorm = strip_reading(reading if (reading and reading != term) else term) or strip_reading(term)
        use_kana = kana_orthless and not reading
        if kana_orthless_dj is None:
            kana_orthless_dj = kana_orthless
        use_kana_dj = kana_orthless_dj and not reading
        return {
            "rnorm": rnorm,
            "nhk": self._hits(self.nhk_pair, term, rnorm, pos_hint=pos_hint,
                              kana_idx=self.nhk_kana if use_kana else None),
            "dj": self._hits(self.dj_pair, term, rnorm, pos_hint=pos_hint,
                             kana_idx=self.dj_kana if use_kana_dj else None),
        }

    def lookup_exact(self, term, reading, pos_hint=None):
        """Compound lookup for sentence pitch: NHK -> Daijisen exact match.

        Returns {"nucleus", "source", "key", "flags", "nuclei"} or None.
        """
        rnorm = strip_reading(reading)
        if not rnorm:
            return None
        for name, idx in (("nhk", self.nhk_pair), ("dj", self.dj_pair)):
            hits = self._hits(idx, term, rnorm, pos_hint=pos_hint)
            if hits:
                h = hits[0]
                return {"nucleus": h["nucleus"], "nuclei": h["nuclei"],
                        "source": name, "key": h["key"], "flags": h["flags"]}
        return None

    def _orth_lookup(self, term):
        for name, idx in (("nhk", self.nhk_orth), ("dj", self.dj_orth)):
            entries = idx.get(term) or []
            nucs = set()
            flags = set()
            for e in entries:
                for a in usable_variants(e):
                    nucs.add(a["nucleus"])
                    for f in a.get("flags", []):
                        flags.add(f)
                    if a.get("head"):
                        flags.add("tolerated_only")
            if nucs:
                if len(nucs) == 1:
                    return {"nucleus": next(iter(nucs)), "source": name, "nuclei": sorted(nucs),
                            "flags": sorted(flags)}
                return {"nucleus": None, "source": name, "nuclei": sorted(nucs),
                        "flags": sorted(flags) + ["multi_candidate"]}
        return None

    def _honorific_prefix_fallback(self, term, reading):
        """お/ご + rear compound accent for plain multi-token headwords.

        Uses the 2026-12-22 user-confirmed rule / Shinmeikai law 92 (rear 0 or
        o + 1 mora -> 0) and UniDic table 11 P1/P2 formulas.  Deliberately
        restricted to surface お/ご prefix tokens (not all P-prefixes) to keep
        the main-dictionary change scoped to the reviewed honorific list.
        """
        if not reading:
            return None
        nodes = self.tokenize(term)
        if len(nodes) != 2:
            return None
        p, rear = nodes
        if p.surface not in ("お", "ご"):
            return None
        pf, rf = p.feature, rear.feature
        if getattr(pf, "pos1", None) != "接頭辞":
            return None
        if getattr(pf, "aType", None) not in (None, "", "*"):
            return None
        ptag = (getattr(pf, "aConType", None) or "").upper()
        if ptag not in ("P1", "P2"):
            return None
        pkana = nk(getattr(pf, "kana", "") or "")
        rkana = nk(getattr(rf, "kana", "") or "")
        if not pkana or not rkana or to_hira(pkana + rkana) != to_hira(nk(reading)):
            return None
        if getattr(rf, "pos1", None) in (None, "記号"):
            return None
        m2, _parts = _parse_atype(getattr(rf, "aType", None))
        if m2 is None:
            return None
        n1 = mora_count(pkana)
        n2 = mora_count(rkana)
        if n1 <= 0 or n2 <= 0:
            return None
        tail_like = (m2 == 0) or (m2 == n2)
        if m2 == 0 or (p.surface == "お" and n2 == 1):
            total = 0
            why = "用户确认/新明解92：お/ご＋後部0型（或お＋一拍語）→0"
        elif ptag == "P1":
            total = 0 if tail_like else (n1 + m2)
            why = "UniDic表11 P1"
        else:  # P2
            total = (n1 + 1) if tail_like else (n1 + m2)
            why = "UniDic表11 P2"
        return total, why, (p.surface, ptag, rear.surface, getattr(rf, "pos1", None), m2, n2)

    # ------------------------------------------------------------------
    # Round-4 post rules: adjective con_table / passive / numerals / NHK
    # multi-unit phrases
    # ------------------------------------------------------------------
    def _standalone_accs(self, term, rd):
        """Usable accents of standalone NHK/Daijisen entries matching term+reading."""
        ck = (term, rd or term)
        if ck in self._standalone_cache:
            return self._standalone_cache[ck]
        out = set()
        rn = strip_reading(rd or term)
        for src in ("nhk", "dj"):
            for e in self._src_by_reading[src].get(rn, []):
                ovs = set(orth_variants(e.get("orth")))
                ovs |= {o.replace("×", "") for o in orth_variants(e.get("orth"))}
                if term in ovs or term in (e.get("key") or ""):
                    for a in e.get("accents", []):
                        if a.get("nucleus") is None:
                            continue
                        if set(a.get("flags") or []) & {
                                "multi_phrase", "compound_rule", "no_marker"}:
                            continue
                        out.add((src, a["nucleus"], e.get("key")))
        self._standalone_cache[ck] = out
        return out

    def _adjective_form_fallback(self, term, reading, pos_codes, current_atype):
        """NHK con_table for ク/シク活用 forms and orthographic base variants."""
        if not self._adj_forms:
            return None
        pc = set(pos_codes or ())
        trd = to_hira(unicodedata.normalize("NFKC", reading or term))
        if term.endswith("ければ"):
            kinds = [("kereba", term[:-3] + "い")]
        elif term.endswith("くて"):
            kinds = [("ku_te", term[:-2] + "い")]
        elif term.endswith("かった"):
            kinds = [("katta", term[:-3] + "い")]
        elif term.endswith("く"):
            kinds = [("ku", term[:-1] + "い")]
        elif term.endswith("い"):
            kinds = [("base", term)]
        else:
            return None
        for kind, guess in kinds:
            cands = self._adj_forms.get((trd, kind))
            if not cands:
                continue
            if kind == "base":
                if not (pc & _ADJ_POS):
                    continue
                if term in _ADJ_EXCLUDE_BASE:
                    continue
            else:
                if not (pc & _ADJ_FORM_POS):
                    continue
            guess_h = to_hira(nk(guess))
            sel = [c for c in cands
                   if guess in c["orths"]
                   or guess_h in {to_hira(o) for o in c["orths"]}]
            if not sel:
                if len({c["acc"] for c in cands}) == 1:
                    sel = cands
                else:
                    sel = []
            if not sel:
                continue
            if kind == "base" and guess not in sel[0]["orths"] and term not in sel[0]["orths"]:
                if current_atype is None and not all(
                        ("\u3041" <= c <= "\u3096") or c == "ー" for c in term):
                    return sel[0]["acc"], sel[0], "missing"
                continue
            accs = {c["acc"] for c in sel}
            if len(accs) > 1:
                continue
            cc = sel[0]
            if current_atype == cc["acc"]:
                continue
            if current_atype is None:
                return cc["acc"], cc, "missing"
            sa = self._standalone_accs(term, reading or term)
            if any(a == current_atype for _, a, _ in sa):
                continue
            return cc["acc"], cc, "override"
        return None

    def _direct_nhk_accs(self, term, rd):
        """Usable single accents of a direct NHK entry (needed for passive rule)."""
        out = set()
        keys = []
        for o in (set(orth_variants(term)) or {term}):
            for e in self.nhk_pair.get((strip_reading(rd or term), o), []):
                for a in e.get("accents", []):
                    if a.get("nucleus") is None:
                        continue
                    if set(a.get("flags") or []) & {
                            "multi_phrase", "compound_rule", "no_marker"}:
                        continue
                    out.add(a["nucleus"])
                keys.append(e.get("key"))
        return out, keys

    def _passive_form_fallback(self, term, reading):
        """User-confirmed passive rule (R-AUX-PASSIVE) for verb + れる/られる.

        Base verb heiban -> passive heiban; otherwise terminal/attributive
        passive = total mora count - 1.  Only fills a missing accent; an
        explicit NHK whole-word entry differing from the rule wins.
        """
        if not (re.search(r"(れる|られる)$", term)
                or re.search(r"(れる|られる)$", reading or "")):
            return None
        try:
            nodes = self.tokenize(term)
        except Exception:
            return None
        if len(nodes) != 2:
            return None
        prev, aux = nodes
        af = aux.feature
        if getattr(af, "pos1", None) != "助動詞" or getattr(af, "lemma", None) not in ("れる", "られる"):
            return None
        pf = prev.feature
        if getattr(pf, "pos1", None) != "動詞":
            return None
        if prev.surface + aux.surface != term:
            return None
        fpron = to_hira(getattr(pf, "pron", None) or "") + to_hira(getattr(af, "pron", None) or "")
        target_rd = to_hira(nk(reading or to_hira(term)))
        if fpron != target_rd:
            return None
        lemma = _clean_unidic_lemma(getattr(pf, "lemma", None))
        lr = to_hira(getattr(pf, "kanaBase", None) or "")
        exp = _expected_passive_stem(lr, getattr(pf, "cType", None) or "",
                                     getattr(pf, "cForm", None) or "")
        tok = to_hira(getattr(pf, "kana", None) or getattr(pf, "pron", None) or "")
        if not (exp is not None and (tok == exp or fpron.startswith(exp))):
            return None
        if not lemma:
            return None
        # Resolve the base verb's accent with the same engine (including
        # curated overrides), avoiding recursive use when the lemma equals term.
        pa = None
        br = nk(to_hira(getattr(pf, "kanaBase", None) or ""))
        candidates = [(lemma, br)]
        kana = to_hira(nk(getattr(pf, "kana", None) or ""))
        if kana and (lemma, kana) not in candidates:
            candidates.append((lemma, kana))
        for bt, brd in candidates:
            if not bt or not brd:
                continue
            if bt == term and brd == (reading or term):
                continue
            d = self.decide(bt, brd, pos_codes=())
            if d.get("atype") is not None:
                pa = d["atype"]
                break
        if pa is None:
            return None
        nf = mora_count(tok)
        am = 2 if aux.surface == "れる" else 3
        total = nf + am
        desired = 0 if pa == 0 else total - 1
        nhk_accs, nhk_keys = self._direct_nhk_accs(term, reading or term)
        if nhk_accs and desired not in nhk_accs:
            # Explicit NHK whole-word entry wins (e.g. 報われる⓪).
            return None
        return {
            "atype": desired, "base": lemma, "base_reading": br,
            "base_pitch": pa, "total": total, "verb_mora": nf,
            "aux": aux.surface, "nhk_keys": nhk_keys,
        }

    def _numeral_fallback(self, term, reading):
        """Numeral/counter authority fallback for a missing headword accent."""
        if not reading:
            return None
        try:
            import numeral_authority as NA
        except Exception:
            return None
        ps = NA.parse_surface(term)
        if not ps or ps[1] not in _NUM_SUFFIXES:
            return None
        if self._numeral_index is None:
            self._numeral_index = NA.build_index(self.db)
        res = NA.lookup(self._numeral_index, term, read_hint=reading)
        if not res:
            return None
        if _norm_numeral_reading(res.get("reading", "")) != _norm_numeral_reading(reading):
            return None
        return int(res["accent"]), res

    def _multi_phrase_fallback(self, term, reading):
        """NHK multi-unit (・-separated) accent for multi_phrase-only entries.

        Matching follows the round-4 screening: exact orth variants first, then
        reading-only fallback for kana/orthographic variants; entries carrying
        any usable single accent are excluded.  Returns a dict with ``nuclei``
        (collapsed to [0] when every unit is heiban), the first NHK pattern and
        its raw notation.
        """
        if not self._nhk_multi_rd:
            return None
        rn = strip_reading(reading or term)
        if not rn:
            return None
        cands = []
        pair_has_entry = False
        for o in (set(orth_variants(term)) or {term}):
            if self.nhk_pair.get((rn, o)):
                pair_has_entry = True
            cands.extend(self._nhk_multi_pair.get((rn, o), []))
        if not cands:
            # Only fall back to the reading index when no NHK entry matches
            # this orthography at all (e.g. 相容れない vs NHK 相いれない).
            # If a single-accent entry exists for this exact term (収入源),
            # do not borrow a homograph's multi-unit entry (収入減).
            if pair_has_entry:
                return None
            cands = self._nhk_multi_rd.get(rn, [])
        if not cands:
            return None
        seen = set()
        uniq = []
        for e in cands:
            k = e.get("key")
            if k in seen:
                continue
            seen.add(k)
            uniq.append(e)
        mps = [e for e in uniq
               if any("multi_phrase" in (a.get("flags") or [])
                      for a in e.get("accents", []))]
        if not mps:
            return None
        all_acc = [a for e in mps for a in e.get("accents", [])]
        singles = [a for a in all_acc if a.get("nucleus") is not None
                   and not (set(a.get("flags") or []) & {
                       "compound_rule", "multi_phrase", "no_marker"})]
        if singles:
            return None
        multi_accs = [a for a in all_acc if "multi_phrase" in (a.get("flags") or [])]
        from reading_authority import _parse_accent_raws
        parsed = [p for p in _parse_accent_raws(multi_accs) if p.get("segments")]
        segs = []
        seen_sig = set()
        for p in parsed:
            sig = (p["raw"], tuple((s["kana"], s["nucleus"]) for s in p["segments"]))
            if sig in seen_sig:
                continue
            seen_sig.add(sig)
            segs.append(p)
        if not segs:
            return None
        pats = [tuple(s["nucleus"] for s in p["segments"]) for p in segs]
        # Use the first NHK pattern; if every unit in it is heiban, render the
        # whole word as ⓪ rather than ⓪・⓪ (also covers entries where another
        # NHK variant is accented but the first/preferred pattern is heiban).
        chosen = list(pats[0])
        flat = all(n == 0 for n in chosen)
        nuclei = [0] if flat else chosen
        return {
            "nuclei": nuclei, "flat": flat, "raw": segs[0]["raw"],
            "patterns": pats, "keys": [e.get("key") for e in mps],
        }

    # ------------------------------------------------------------------
    # Decision
    # ------------------------------------------------------------------
    def decide(self, term, reading, pos_hint=None, allow_kana_new=False,
               allow_honorific_prefix=False, pos_codes=None):
        pos_codes = tuple(pos_codes) if pos_codes is not None else None
        key = (term, reading, pos_hint, bool(allow_kana_new),
               bool(allow_honorific_prefix), pos_codes)
        cached = self._decisions.get(key)
        if cached is not None:
            return cached
        u, ureason = self.unidic_check(term, reading)
        lk = self.lookup_hits(term, reading, pos_hint=pos_hint,
                              kana_orthless=bool(u) or (allow_kana_new and not reading),
                              kana_orthless_dj=bool(u))
        nhk_hits, dj_hits = lk["nhk"], lk["dj"]
        # Out-of-range UniDic aType: try the NHK entry for the UniDic lemma
        # orthography (same reading), e.g. 打振る (lemma 打ち振る) -> NHK
        # ウチフ＼ル[3].  Limited to invalid (> mora count) UniDic values so
        # mere orthographic variants are not rewritten en masse.
        if u and not nhk_hits and reading and u["atype"] > mora_count(u.get("kana", "")):
            lemma = u.get("lemma") or ""
            if lemma and lemma != term:
                alt = self._hits(self.nhk_pair, lemma, strip_reading(reading),
                                 pos_hint=pos_hint)
                if alt:
                    nhk_hits = alt
        flags = []
        detail = []
        atype = None
        source = None
        u_nucs = set()
        if u:
            u_nucs.add(u["atype"])
            if u["multi"]:
                flags.append("unidic_multi_atype")
                detail.append("UniDic aType 多值 %s，取首值 %d" % (u["aType_raw"], u["atype"]))
        nhk_nucs = set(x for h in nhk_hits for x in h["nuclei"])
        dj_nucs = set(x for h in dj_hits for x in h["nuclei"])
        if len(nhk_nucs) > 1:
            flags.append("dict_multi_candidate")
            detail.append("NHK 同词条多候选 %s，取 %s" % (sorted(nhk_nucs), nhk_hits[0]["nucleus"]))
        if len(dj_nucs) > 1:
            flags.append("dict_multi_candidate")
            detail.append("大辞泉 同词条多候选 %s，取 %s" % (sorted(dj_nucs), dj_hits[0]["nucleus"]))
        for h in nhk_hits + dj_hits:
            for f in h["flags"]:
                if f == "multi_candidate":
                    flags.append("dict_multi_candidate")
                elif f == "fuzzy_reading_match":
                    flags.append("dict_fuzzy_match")
                elif f == "tolerated_only":
                    flags.append("dict_tolerated_only")
        if u:
            if nhk_nucs:
                if u["atype"] in nhk_nucs:
                    atype = u["atype"]
                    source = "unidic+nhk"
                    if len(nhk_nucs) > 1 and "dict_multi_candidate" not in flags:
                        flags.append("dict_multi_candidate")
                else:
                    flags.append("conflict_unidic_nhk")
                    atype = nhk_hits[0]["nucleus"] if nhk_hits else u["atype"]
                    source = "nhk(conflict)"
                    detail.append("UniDic aType=%d 与 NHK %s 不一致，取 NHK=%s" % (
                        u["atype"], sorted(nhk_nucs), atype))
            elif nhk_hits:
                atype = nhk_hits[0]["nucleus"]
                source = "nhk"
            else:
                atype = u["atype"]
                source = "unidic"
                if dj_nucs:
                    if u["atype"] in dj_nucs:
                        source = "unidic+daijisen"
                        if len(dj_nucs) > 1 and "dict_multi_candidate" not in flags:
                            flags.append("dict_multi_candidate")
                    else:
                        flags.append("conflict_unidic_daijisen")
                        detail.append("UniDic aType=%d 与大辞泉 %s 不一致，取 UniDic" % (u["atype"], sorted(dj_nucs)))
            if dj_nucs and nhk_nucs and not (dj_nucs & nhk_nucs):
                flags.append("conflict_nhk_daijisen")
                detail.append("NHK %s 与大辞泉 %s 不一致，取 NHK" % (sorted(nhk_nucs), sorted(dj_nucs)))
        else:
            if nhk_hits:
                atype = nhk_hits[0]["nucleus"]
                source = "nhk"
                if dj_hits and not (dj_nucs & nhk_nucs):
                    flags.append("conflict_nhk_daijisen")
                    detail.append("NHK %s 与大辞泉 %s 不一致，取 NHK" % (sorted(nhk_nucs), sorted(dj_nucs)))
            elif dj_hits:
                atype = dj_hits[0]["nucleus"]
                source = "daijisen"
            elif not reading and term:
                # plain headword without reading: exact orthography-only fallback
                orth = self._orth_lookup(term)
                if orth and orth["nucleus"] is not None:
                    atype = orth["nucleus"]
                    source = orth["source"] + "(orth)"
                    flags.append("orth_only_match")
                    detail.append("无读音，按表记匹配 %s=%d" % (orth["source"], atype))
                elif orth and orth["nucleus"] is None:
                    flags.append("dict_multi_candidate")
                    detail.append("无读音，按表记匹配 %s 多候选 %s" % (orth["source"], orth["nuclei"]))
        if atype is None and allow_honorific_prefix:
            fb = self._honorific_prefix_fallback(term, reading)
            if fb:
                atype, why, info = fb
                source = "prefix_rule"
                pref, ptag, rear_s, rpos, m2, n2 = info
                detail.append(
                    "お/ご接頭辞规则：%s(%s)+%s(%s,aType=%s,%d拍) → %s 型（%s）"
                    % (pref, ptag, rear_s, rpos, m2, n2, atype, why))
        seq = None
        # A. NHK adjective con_table: ク/シク活用 forms have their own accents,
        # independent of the base adjective (e.g. うまい② -> うまく①).  Also
        # fills orthographic base variants such as 宜い / 勿体ない when the
        # table has a unique accent and no standalone entry supports a value.
        adj = self._adjective_form_fallback(term, reading, pos_codes or (), atype)
        if adj:
            new_acc, cc, why = adj
            old_atype, old_source = atype, source
            atype = new_acc
            source = "nhk_con_table"
            flags.append("adj_con_table")
            if old_atype is None:
                detail.append("NHK 形容词活用形表 %s %s（%d）：补标" % (
                    cc["key"], cc["raw"], new_acc))
            else:
                detail.append("UniDic/词典值 %d（%s）与 NHK 形容词活用形表 %s %s（%d）不一致，取 con_table" % (
                    old_atype, old_source or "—", cc["key"], cc["raw"], new_acc))
        # B. Passive verb + れる/られる rule (user-confirmed, R-AUX-PASSIVE).
        if atype is None:
            pas = self._passive_form_fallback(term, reading)
            if pas:
                atype = pas["atype"]
                source = "passive_rule"
                flags.append("passive_rule")
                if pas["base_pitch"] == 0:
                    detail.append("受身形规则：原形「%s」⓪（%s）为平板，受身形 %d 型（平板）" % (
                        pas["base"], pas["base_reading"], atype))
                else:
                    detail.append("受身形规则：原形「%s」%d（%s），总拍数%d−1=%d" % (
                        pas["base"], pas["base_pitch"], pas["base_reading"],
                        pas["total"], atype))
        # D2. Numeral / counter authority fallback for missing headwords.
        if atype is None:
            nf = self._numeral_fallback(term, reading)
            if nf:
                atype, nres = nf
                source = "numeral_authority"
                flags.append("numeral_authority")
                detail.append("数词/助数词权威索引 %s %s（%s）=%d" % (
                    nres.get("source"), nres.get("key"), nres.get("reading"), atype))
        # C. NHK multi-unit (・-separated) accents for multi_phrase-only entries
        # (e.g. 自画自賛 ジ＼ガ・ジサン━ = ①・⓪).  All-flat units collapse to ⓪.
        mp = self._multi_phrase_fallback(term, reading)
        if mp:
            old_atype, old_source = atype, source
            nuclei = mp["nuclei"]
            atype = nuclei[0]
            source = "nhk(multi-flat)" if mp["flat"] else "nhk(multi)"
            if len(nuclei) > 1:
                seq = list(nuclei)
            flags.append("nhk_multi_phrase")
            if mp["flat"]:
                detail.append("NHK 多单位全段平板（%s）→ ⓪" % mp["raw"])
            else:
                detail.append("NHK 多单位音调 %s（%s）" % (
                    "・".join(str(x) for x in nuclei), mp["raw"]))
            if old_atype is not None and old_atype != atype:
                detail.append("原值 %d（%s）与 NHK 多单位首单位 %d 不同，取 NHK 多单位" % (
                    old_atype, old_source or "—", atype))
        seen = set()
        flags = [f for f in flags if not (f in seen or seen.add(f))]
        rec = {
            "term": term, "reading": reading,
            "unidic": u, "unidic_reason": ureason,
            "atype": atype, "atype_seq": seq, "source": source,
            "flags": flags, "detail": detail,
            "nhk_hits": nhk_hits, "dj_hits": dj_hits,
            "nhk_nucs": sorted(nhk_nucs), "dj_nucs": sorted(dj_nucs),
            "u_nucs": sorted(u_nucs),
        }
        if pos_codes is not None:
            from main_pitch_fixes import apply_overrides
            rec = apply_overrides(rec, term, reading, pos_codes)
        self._decisions[key] = rec
        return rec
