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
    def __init__(self, db_pickle, unidic_dir, mecabrc, db=None):
        if db is None:
            with open(db_pickle, "rb") as f:
                db = pickle.load(f)
        self.db = db
        self.nhk_pair, self.nhk_orth = build_index(db.get("nhk", {}))
        self.dj_pair, self.dj_orth = build_index(db.get("dj", {}))
        self.tagger = fugashi.Tagger('-d "%s" -r "%s"' % (unidic_dir, mecabrc))
        self._decisions = {}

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
        return {"atype": info["atype"], "aType_raw": info["atype_raw"],
                "multi": info["atype_multi"], "parts": info["parts"],
                "kana": kana, "pos1": info["pos1"], "pos2": info["pos2"]}, "ok"

    # ------------------------------------------------------------------
    # Dictionary lookups
    # ------------------------------------------------------------------
    def _hits(self, pair_idx, term, rnorm, pos_hint=None):
        seen = set()
        hits = []
        for e in pair_idx.get((rnorm, term)) or []:
            key = e.get("key")
            if key in seen:
                continue
            seen.add(key)
            sel = select_variant(e, rnorm)
            if sel:
                hits.append({"key": e["key"], "reading": e.get("reading", ""),
                             "orth": e.get("orth"), **sel})
        # Prefer the entry whose ［...］ usage qualifier matches the caller's
        # POS hint, then entries without a qualifier, then key order.
        if pos_hint:
            ph = "［%s］" % pos_hint
            hits.sort(key=lambda h: (0 if ph in h["key"] else 1,
                                     1 if "［" in h["key"] else 0, h["key"]))
        else:
            hits.sort(key=lambda h: (("［" in h["key"]), h["key"]))
        return hits

    def lookup_hits(self, term, reading, pos_hint=None):
        rnorm = strip_reading(reading if (reading and reading != term) else term) or strip_reading(term)
        return {
            "rnorm": rnorm,
            "nhk": self._hits(self.nhk_pair, term, rnorm, pos_hint=pos_hint),
            "dj": self._hits(self.dj_pair, term, rnorm, pos_hint=pos_hint),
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

    # ------------------------------------------------------------------
    # Decision
    # ------------------------------------------------------------------
    def decide(self, term, reading, pos_hint=None):
        key = (term, reading, pos_hint)
        cached = self._decisions.get(key)
        if cached is not None:
            return cached
        u, ureason = self.unidic_check(term, reading)
        lk = self.lookup_hits(term, reading, pos_hint=pos_hint)
        nhk_hits, dj_hits = lk["nhk"], lk["dj"]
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
        seen = set()
        flags = [f for f in flags if not (f in seen or seen.add(f))]
        rec = {
            "term": term, "reading": reading,
            "unidic": u, "unidic_reason": ureason,
            "atype": atype, "source": source, "flags": flags, "detail": detail,
            "nhk_hits": nhk_hits, "dj_hits": dj_hits,
            "nhk_nucs": sorted(nhk_nucs), "dj_nucs": sorted(dj_nucs),
            "u_nucs": sorted(u_nucs),
        }
        self._decisions[key] = rec
        return rec
