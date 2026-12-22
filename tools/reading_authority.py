#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Authoritative reading lookup for example-sentence pitch analysis.

Reading authority order (per user requirement):
  1. NHK 日本語発音アクセント新辞典 (local, read-only) -- orthography + reading
  2. 大辞林 (local, read-only) -- orthography + reading / accent
  3. The example sentence's own Jitendex ruby (the built-in ruby)

UniDic's reading is used as the baseline token reading; it is corrected when
the authoritative sources support a different reading.  The resolver never
modifies source dictionaries; it only reads local caches.
"""
from __future__ import annotations

import collections
import html
import os
import pickle
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from accent_core import to_hira, strip_reading, orth_variants, split_morae  # noqa: E402

# ---------------------------------------------------------------------------
# Basic kana helpers
# ---------------------------------------------------------------------------
VOWELS = {}


def _init_vowels():
    pairs = [
        ("アイウエオ", "アイウエオ"), ("カキクケコ", "アイウエオ"),
        ("ガギグゲゴ", "アイウエオ"), ("サシスセソ", "アイウエオ"),
        ("ザジズゼゾ", "アイウエオ"), ("タチツテト", "アイウエオ"),
        ("ダヂヅデド", "アイウエオ"), ("ナニヌネノ", "アイウエオ"),
        ("ハヒフヘホ", "アイウエオ"), ("バビブベボ", "アイウエオ"),
        ("パピプペポ", "アイウエオ"), ("マミムメモ", "アイウエオ"),
        ("ヤユヨ", "アウオ"), ("ラリルレロ", "アイウエオ"),
        ("ワヲ", "アオ"), ("ァィゥェォ", "アイウエオ"),
        ("ャュョ", "アウオ"), ("ヮ", "ア"),
    ]
    for chars, vowels in pairs:
        for c, v in zip(chars, vowels):
            VOWELS[to_hira(c)] = to_hira(v)


_init_vowels()

# unvoiced -> voiced/semi-voiced (hiragana, first character of a mora)
VOICE_MAP = {
    "か": "が", "き": "ぎ", "く": "ぐ", "け": "げ", "こ": "ご",
    "さ": "ざ", "し": "じ", "す": "ず", "せ": "ぜ", "そ": "ぞ",
    "た": "だ", "ち": "ぢ", "つ": "づ", "て": "で", "と": "ど",
    "は": "ば", "ひ": "び", "ふ": "ぶ", "へ": "べ", "ほ": "ぼ",
}
SEMI_VOICE = {"は": "ぱ", "ひ": "ぴ", "ふ": "ぷ", "へ": "ぺ", "ほ": "ぽ"}


def norm(s):
    """Normalise kana for comparison: hiragana, no separators/notation."""
    return strip_reading(to_hira(s or ""))


def mora_vowel(mora):
    m = to_hira(mora)
    for ch in reversed(m):
        if ch in VOWELS:
            return VOWELS[ch]
    return ""


def to_pron(s):
    """Approximate reading -> pronunciation kana (collapse long vowels to ー)."""
    s = norm(s)
    morae = split_morae(s)
    out = []
    prev = None
    for m in morae:
        v = mora_vowel(m)
        if prev is not None:
            pv = mora_vowel(prev)
            if (m == "う" and pv == "お") or (m == "い" and pv == "え") or (
                m in ("お", "え", "い", "う", "あ") and v == pv and m == pv
            ):
                out.append("ー")
                prev = m
                continue
        out.append(m)
        prev = m
    return "".join(out)


def phon(s):
    """Pronunciation-normalised form (long vowels + ず/づ・じ/ぢ neutralised)."""
    return to_pron(s).replace("づ", "ず").replace("ぢ", "じ")


def eq_read(a, b):
    if not a or not b:
        return False
    a = norm(a)
    b = norm(b)
    if a == b:
        return True
    if phon(a) == phon(b):
        return True
    return False


def _mora_voice(seq):
    out = []
    for m in split_morae(norm(seq)):
        if not m:
            continue
        ch = m[0]
        if ch in VOICE_MAP:
            out.append(VOICE_MAP[ch] + m[1:])
        elif ch in SEMI_VOICE:
            out.append(SEMI_VOICE[ch] + m[1:])
        else:
            out.append(m)
    return out


def is_voice_related(ruby, base):
    """True if ruby is the voiced/semi-voiced (rendaku) form of base."""
    if not ruby or not base:
        return False
    mr = split_morae(norm(ruby))
    mb = split_morae(norm(base))
    if len(mr) != len(mb):
        return False
    if eq_read(ruby, base):
        return False
    changed = 0
    for r, b in zip(mr, mb):
        if r == b:
            continue
        if len(r) == len(b) and r[1:] == b[1:]:
            if r[0] in (VOICE_MAP.get(b[0]), SEMI_VOICE.get(b[0])):
                changed += 1
                continue
        return False
    return changed > 0


def is_sokuon_related(ruby, base):
    """True for simple final-mora sokuon alternation (いち→いっ, ろく→ろっ)."""
    if not ruby or not base:
        return False
    mr = split_morae(norm(ruby))
    mb = split_morae(norm(base))
    if len(mr) != len(mb) or len(mr) < 2:
        return False
    if mr[:-1] != mb[:-1]:
        return False
    return mr[-1] == "っ" and mb[-1] in ("つ", "ち", "く", "き", "きょ", "し", "しょ")


def is_sandhi_variant(ruby, base):
    return is_voice_related(ruby, base) or is_sokuon_related(ruby, base)


def is_kana_text(s):
    if not s:
        return False
    for ch in s:
        code = ord(ch)
        if (0x3041 <= code <= 0x3096) or (0x30A1 <= code <= 0x30FA) or ch == "ー":
            continue
        return False
    return True


def to_katakana(s):
    return "".join(chr(ord(c) + 0x60) if 0x3041 <= ord(c) <= 0x3096 else c for c in (s or ""))


# ---------------------------------------------------------------------------
# NHK index
# ---------------------------------------------------------------------------
_NASAL_G_MAP = {
    "カ": "ガ", "キ": "ギ", "ク": "グ", "ケ": "ゲ", "コ": "ゴ",
    "か": "が", "き": "ぎ", "く": "ぐ", "け": "げ", "こ": "ご",
}


def _clean_raw_accent(raw):
    raw = raw or ""
    # NHK nasal-g notation: カ + U+309A means ガ (ガ行鼻音).  Map to voiced
    # kana before stripping combining marks; otherwise お手紙 オテ＼カ゚ミ
    # collapses to おてかみ and fails reading/whole-word lookups.
    out = []
    for ch in raw:
        if ch == "゚" and out and out[-1] in _NASAL_G_MAP:
            out[-1] = _NASAL_G_MAP[out[-1]]
        else:
            out.append(ch)
    raw = "".join(out)
    raw = raw.replace("゚", "").replace("゙", "")  # other combining marks
    raw = raw.replace("○", "")
    return raw.strip()


def _parse_accent_raws(accents):
    out = []
    for a in accents or []:
        raw = a.get("raw") or ""
        for part in re.split(r"[，,]", raw):
            part = _clean_raw_accent(part)
            if not part:
                continue
            if "（" in part or "(" in part:
                part = re.sub(r"[（(].*?[）)]", "", part)
            if "・" in part:
                # NHK multi-unit notation: segments separated by ・ each carry
                # their own nucleus (e.g. 自画自賛 ジ＼ガ・ジサン━ = 自画①+自賛⓪).
                segs = []
                ok = True
                for sp in part.split("・"):
                    sp = _clean_raw_accent(sp)
                    if "（" in sp or "(" in sp:
                        sp = re.sub(r"[（(].*?[）)]", "", sp)
                    if not sp:
                        ok = False
                        break
                    if "＼" in sp:
                        before = sp.split("＼", 1)[0]
                        nuc = len(split_morae(to_hira(re.sub(r"[━＼\s]", "", before))))
                    else:
                        nuc = 0
                    kana_seg = norm(re.sub(r"[＼━＼！!？?／/]", "", sp))
                    if not kana_seg or not is_kana_text(kana_seg):
                        ok = False
                        break
                    segs.append({
                        "kana": kana_seg,
                        "mora_len": len(split_morae(kana_seg)),
                        "nucleus": nuc,
                    })
                if ok and len(segs) >= 2:
                    total_kana = "".join(x["kana"] for x in segs)
                    out.append({
                        "kana": total_kana,
                        "nucleus": segs[0]["nucleus"],
                        "raw": part,
                        "segments": segs,
                        "multi_phrase": True,
                    })
                continue
            # kana between optional prefix and markers
            # remove trailing markers; keep only kana part
            kana_src = part
            # nucleus = moras before first ＼
            if "＼" in kana_src:
                before = kana_src.split("＼", 1)[0]
                nucleus = len(split_morae(to_hira(re.sub(r"[━＼\s]", "", before))))
            else:
                nucleus = 0
            kana = norm(re.sub(r"[＼━＼！!？?／/]", "", kana_src))
            if not kana or not is_kana_text(kana):
                continue
            out.append({"kana": kana, "nucleus": nucleus, "raw": part})
    # dedupe identical
    seen = set()
    res = []
    for x in out:
        key = (x["kana"], x["nucleus"],
               tuple((s["mora_len"], s["nucleus"]) for s in x.get("segments") or ()))
        if key in seen:
            continue
        seen.add(key)
        res.append(x)
    return res


def build_nhk_index(accent_db):
    """orth -> list of {key, reads, prons, accents}."""
    idx = collections.defaultdict(list)
    digit_kanji = str.maketrans("０１２３４５６７８９", "〇一二三四五六七八九")
    for key, e in (accent_db.get("nhk") or {}).items():
        groups = re.findall(r"【(.*?)】", key)
        if not groups:
            groups = re.findall(r"【(.*?)】", e.get("orth") or "")
        cands = set()
        for g in groups:
            for piece in re.split(r"[，,・]", g):
                for v in orth_variants("【" + piece + "】"):
                    if not v:
                        continue
                    v = v.replace(" ", "").replace("　", "")
                    if "《" in v or "×" in v:
                        continue
                    cands.add(v)
                    vk = v.translate(digit_kanji)
                    if vk != v:
                        cands.add(vk)
        if not cands:
            continue
        # reading alternatives from key prefix and stored reading
        readpart = key.split("【", 1)[0]
        readpart = re.sub(r"[［（(].*?[］）)]", "", readpart)
        reads = set()
        for src in (readpart, e.get("reading") or ""):
            for piece in re.split(r"[・，,／/]", src):
                r = norm(piece)
                if r and is_kana_text(r):
                    reads.add(r)
        accents = _parse_accent_raws(e.get("accents"))
        prons = {a["kana"] for a in accents}
        if not reads and not prons:
            continue
        tags = re.findall(r"［(.*?)］", key)
        rec = {"key": key, "reads": sorted(reads), "prons": sorted(prons),
               "accents": accents, "tags": tags}
        for o in cands:
            idx[o].append(rec)
    return dict(idx)


# ---------------------------------------------------------------------------
# Daijirin index (parsed directly from the local MDX, cached)
# ---------------------------------------------------------------------------
_DAI_TAG_RE = re.compile(r"<[^>]+>")
_DAI_RT_RE = re.compile(r"<rt>.*?</rt>", re.S)
_DAI_ACC_RE = re.compile(r'<span alt="\[([0-9]+)\]"[^>]*data-name="accent"')


def _dai_clean_text(x):
    x = _DAI_RT_RE.sub("", x)
    x = _DAI_TAG_RE.sub("", x)
    x = html.unescape(x)
    return x.replace("\xa0", "").replace(" ", "").replace("　", "")


def _find_span_inner(s, data_name, start=0):
    marker = '<span data-name="%s">' % data_name
    i = s.find(marker, start)
    if i < 0:
        return None, -1
    j = i + len(marker)
    depth = 1
    while j < len(s):
        a = s.find("<span", j)
        b = s.find("</span>", j)
        if b < 0:
            return None, -1
        if a >= 0 and a < b:
            depth += 1
            j = a + 5
        else:
            depth -= 1
            j = b + 7
            if depth == 0:
                return s[i + len(marker):b], j
    return None, -1


def _iter_spans(s, data_name):
    marker = '<span data-name="%s">' % data_name
    pos = 0
    while True:
        i = s.find(marker, pos)
        if i < 0:
            return
        j = i + len(marker)
        depth = 1
        while j < len(s):
            a = s.find("<span", j)
            b = s.find("</span>", j)
            if b < 0:
                return
            if a >= 0 and a < b:
                depth += 1
                j = a + 5
            else:
                depth -= 1
                j = b + 7
                if depth == 0:
                    yield s[i + len(marker):b]
                    pos = j
                    break


def parse_daijirin_mdx(path, cache_path=None):
    """orth -> list of {key, reading, accents} (accents = list of ints)."""
    if cache_path and os.path.exists(cache_path):
        try:
            if os.path.getmtime(cache_path) >= os.path.getmtime(path):
                with open(cache_path, "rb") as f:
                    return pickle.load(f)
        except Exception:
            pass
    from mdict_utils.base.readmdict import MDX

    m = MDX(path)
    idx = collections.defaultdict(list)
    for kb, vb in m.items():
        k = kb.decode("utf-8", "replace") if isinstance(kb, bytes) else kb
        if not k.startswith("@daijirin2-"):
            continue
        v = vb.decode("utf-8", "replace") if isinstance(vb, bytes) else vb
        hi = v.find('<span data-name="見出部">')
        di = v.find('<span data-name="解説部">')
        if hi < 0:
            continue
        head = v[hi:di if di > hi else hi + 8000]
        read_inner, _ = _find_span_inner(head, "見出仮名")
        if not read_inner:
            continue
        reading_raw = _dai_clean_text(read_inner)
        reading = norm(reading_raw)
        if not reading:
            continue
        accents = [int(x.group(1)) for x in _DAI_ACC_RE.finditer(head)]
        orths = []
        for inner in _iter_spans(head, "標準表記"):
            txt = _dai_clean_text(inner)
            for ch in "《》〈〉":
                txt = txt.replace(ch, "")
            if txt:
                orths.append(txt)
        if not orths:
            for inner in _iter_spans(head, "漢字見出"):
                txt = _dai_clean_text(inner)
                if txt:
                    orths.append(txt)
        rec = {"key": k, "reading": reading, "reading_raw": reading_raw, "accents": accents}
        for o in set(orths):
            idx[o.replace(" ", "").replace("　", "")].append(rec)
    out = dict(idx)
    if cache_path:
        try:
            with open(cache_path, "wb") as f:
                pickle.dump(out, f)
        except OSError:
            pass
    return out


# ---------------------------------------------------------------------------
# Ruby reading extraction (character offsets in plain sentence)
# ---------------------------------------------------------------------------
def _raw_text(x):
    if isinstance(x, str):
        return x
    if isinstance(x, list):
        return "".join(_raw_text(y) for y in x)
    if isinstance(x, dict):
        if x.get("tag") == "rt":
            return ""
        return _raw_text(x.get("content"))
    return ""


def extract_ruby_spans(node):
    """Return (plain_text, [(start, end, base, rt), ...]) for a Jitendex node."""
    out = []
    spans = []

    def walk(n):
        if isinstance(n, str):
            out.append(n)
            return
        if isinstance(n, list):
            for x in n:
                walk(x)
            return
        if isinstance(n, dict):
            if n.get("tag") == "ruby":
                c = n.get("content")
                base = ""
                rt = ""
                if isinstance(c, list):
                    for ch in c:
                        if isinstance(ch, dict) and ch.get("tag") == "rt":
                            rt += _raw_text(ch.get("content"))
                        else:
                            base += _raw_text(ch)
                elif isinstance(c, str):
                    base = c
                start = sum(len(x) for x in out)
                out.append(base)
                spans.append((start, start + len(base), base, rt))
                return
            walk(n.get("content"))

    walk(node)
    return "".join(out), spans


def token_spans(text, tokens):
    """Map Utaer tokens (surface morphs) to char spans in ``text``.

    Returns (list_of_spans, ok).  Whitespace skipped by MeCab is tolerated.
    """
    pos = 0
    out = []
    ok = True
    for t in tokens:
        surf = t.get("morph") or ""
        if not surf:
            out.append((pos, pos))
            continue
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if text.startswith(surf, pos):
            out.append((pos, pos + len(surf)))
            pos += len(surf)
        else:
            j = text.find(surf, pos)
            ok = False
            if j >= 0:
                out.append((j, j + len(surf)))
                pos = j + len(surf)
            else:
                out.append((pos, pos))
    return out, ok


def ruby_candidates_for_token(text, spans, ts, te):
    """Reconstruct possible ruby readings for token span [ts, te).

    Returns (naive, deduped) candidates (each str or None).  Handles the
    Jitendex/JmdictFurigana quirk where an rt often includes the following
    okurigana (e.g. 魔除(まよけ)け / 荒(あれ)れる): the naive concatenation
    duplicates it, while the deduped form removes the overlap.
    """
    if ts >= te:
        return None, None
    rel = []
    partial = False
    for s, e, b, rt in spans:
        if e <= ts or s >= te:
            continue
        if s < ts or e > te:
            partial = True
        rel.append((s, e, b, rt))
    if partial:
        return None, None
    rel.sort(key=lambda x: x[0])

    def build(mode):
        out = []
        p = ts
        last_rt = ""
        for s, e, b, rt in rel:
            if s > p:
                seg = text[p:s]
                if mode == "dedup" and last_rt:
                    for ln in range(min(len(last_rt), len(seg)), 0, -1):
                        if last_rt.endswith(seg[:ln]):
                            seg = seg[ln:]
                            break
                out.append(seg)
            if mode == "dedup" and last_rt and rt and last_rt.endswith(rt):
                # overlapping ruby rt (e.g. １００(ひゃくさい)歳(さい))
                pass
            else:
                out.append(rt)
            last_rt = rt
            p = e
        if p < te:
            seg = text[p:te]
            if mode == "dedup" and last_rt:
                for ln in range(min(len(last_rt), len(seg)), 0, -1):
                    if last_rt.endswith(seg[:ln]):
                        seg = seg[ln:]
                        break
            out.append(seg)
        recon = "".join(out)
        if re.search(r"[一-鿿]", recon):
            return None
        rb = norm(recon)
        if not rb or rb == norm(text[ts:te]):
            return None
        if not is_kana_text(rb):
            return None
        if rb[0] in "ぁぃぅぇぉゃゅょゎっゕゖゟ":
            return None
        return rb

    naive = build("naive")
    dedup = build("dedup")
    if naive == dedup:
        dedup = None
    return naive, dedup


# ---------------------------------------------------------------------------
# Resolver
# ---------------------------------------------------------------------------
class ReadingResolver:
    def __init__(self, nhk_index, dai_index):
        self.nhk = nhk_index
        self.dai = dai_index
        self._lead_cache = None
        self._forms_cache = {}

    def _lemma_readings(self, lemma):
        reads = set()
        for e in self.nhk.get(lemma, []):
            reads.update(e.get("reads") or [])
            reads.update(e.get("prons") or [])
        for e in self.dai.get(lemma, []):
            if e.get("reading"):
                reads.add(e["reading"])
        return reads

    def _candidate_lemma_readings(self, surface, lemma, include_same_kanji=True):
        """Readings for lemma plus dictionary lemmas sharing the same kanji stem."""
        reads = set(self._lemma_readings(lemma))
        m = re.match(r"^([一-鿿々〆]+)", surface or "")
        if m and include_same_kanji:
            if self._lead_cache is None:
                lead = collections.defaultdict(set)
                for src in (self.nhk, self.dai):
                    for orth in src:
                        mm = re.match(r"^([一-鿿々〆]+)", orth)
                        if mm:
                            lead[mm.group(1)].add(orth)
                # deterministic candidate order across runs (set iteration order
                # must not change which first 40 orthographies are consulted)
                self._lead_cache = {k: sorted(v) for k, v in lead.items()}
            lead_run = m.group(1)
            # Inspect all dictionary orthographies sharing the leading kanji
            # run (sorted deterministically); the old arbitrary first-40 cap
            # made accepted ruby forms depend on hash order (e.g. 通る vs 通う).
            for orth in self._lead_cache.get(lead_run, []):
                reads.update(self._lemma_readings(orth))
        return reads

    def _verb_forms(self, reading):
        key = reading
        if key in self._forms_cache:
            return self._forms_cache[key]
        forms = set()
        r = norm(reading)
        if not r:
            return forms
        # kana ending of reading
        last = r[-1]
        forms.add(r)
        # adjective
        if last == "い":
            stem = r[:-1]
            forms.update([stem + "く", stem + "かった", stem + "くて", stem + "ければ",
                          stem + "かっ", stem + "けれ", stem + "さ"])
        # godan / ichidan stems
        rows = {
            "う": ["い", "っ", "わ", "え", "お"],
            "く": ["き", "い", "っ", "け", "こ"],
            "ぐ": ["ぎ", "い", "っ", "げ", "ご"],
            "す": ["し", "さ", "せ", "そ"],
            "つ": ["ち", "っ", "た", "て", "と"],
            "ぬ": ["に", "ん", "な", "ね", "の"],
            "ぶ": ["び", "ん", "ば", "べ", "ぼ"],
            "む": ["み", "ん", "ま", "め", "も"],
            "る": ["り", "っ", "ら", "れ", "ろ"],
        }
        if last in rows:
            stem = r[:-1]
            for suf in rows[last]:
                forms.add(stem + suf)
            if last == "る":
                forms.add(stem)  # ichidan stem
        # te/ta forms appended to stems (also useful when token spans た/て)
        base_forms = list(forms)
        for f in base_forms:
            if f.endswith(("っ", "い", "ん", "ち")):
                forms.update([f + "て", f + "た", f + "たら", f + "たり"])
        self._forms_cache[key] = forms
        return forms

    def _inflection_ok(self, surface, lemma, ruby, c_type="", c_form="", pos=""):
        """Check whether ruby is a plausible surface reading of the lemma."""
        if eq_read(surface, ruby):
            return True
        # Only apply to inflected verbs/adjectives (lemma differs from surface)
        # or tokens explicitly marked with a conjugation type.
        if not c_type and (lemma == surface):
            return True
        pos_head = (pos or "").split("*")[0]
        reads = self._candidate_lemma_readings(
            surface, lemma, include_same_kanji=pos_head not in ("形容詞", "形状詞"))
        if not reads:
            return True
        target = phon(ruby)
        for r in reads:
            for f in self._verb_forms(r):
                if phon(f) == target or norm(f) == norm(ruby):
                    return True
        return False

    def _nhk_sets(self, orth):
        reads = set()
        prons = set()
        for e in self.nhk.get(orth, []):
            reads.update(e["reads"])
            prons.update(e["prons"])
        return reads, prons

    def _dai_set(self, orth):
        return {e["reading"] for e in self.dai.get(orth, []) if e.get("reading")}

    def find_accent(self, orth, reading_hira, source_preference=None):
        """Find (source, nucleus, reading_used, pron_hira_opt) from NHK/Dai."""
        # NHK first: matching orth and reading/pron; standalone entries
        # (not 〜 suffix entries) take precedence over suffix entries.
        nhk_entries = list(self.nhk.get(orth, []))
        nhk_entries.sort(key=lambda e: (1 if e.get("key", "").startswith("〜") else 0,
                                        e.get("key", "")))
        for e in nhk_entries:
            cands = []
            for a in e.get("accents", []):
                if a.get("segments"):
                    continue
                if eq_read(reading_hira, a["kana"]) or any(eq_read(reading_hira, r) for r in e["reads"]) and eq_read(to_pron(reading_hira), a["kana"]):
                    cands.append(a)
            if not cands:
                # if reading matches entry reading but accent kana differs only by phonetic
                for a in e.get("accents", []):
                    if a.get("segments"):
                        continue
                    if eq_read(reading_hira, a["kana"]):
                        cands.append(a)
            if cands:
                # prefer accent whose kana exactly matches pron form
                pr = to_pron(reading_hira)
                exact = [a for a in cands if a["kana"] == pr]
                a = (exact or cands)[0]
                return {"source": "nhk", "nucleus": a["nucleus"], "kana": a["kana"],
                        "key": e["key"], "variants": [x["nucleus"] for x in cands if x is not a]}
        # Daijirin
        for e in self.dai.get(orth, []):
            if eq_read(reading_hira, e.get("reading", "")):
                accs = e.get("accents") or []
                if accs:
                    return {"source": "daijirin", "nucleus": accs[0], "kana": e["reading"],
                            "key": e["key"], "variants": accs[1:]}
                return {"source": "daijirin", "nucleus": None, "kana": e["reading"],
                        "key": e["key"], "variants": []}
        return None

    def resolve(self, surface, lemma, pos, u_reading, u_pron, ruby_opts,
                compound_nhk=None, compound_dai=None,
                standalone=True, c_type="", c_form=""):
        """Resolve reading for one token.

        ruby_opts: list of plausible ruby reading candidates (naive/dedup) or [].
        Returns dict:
          changed: bool
          reading: chosen hiragana reading (spelling)
          pron: chosen katakana pronunciation
          accent_raw: str or None (None = keep original)
          source: one of NHK/daijirin/ruby/... or None
          flags: list of uncertainty/audit flags
          detail: str
          alternatives: dict
        """
        u_read_n = norm(u_reading)
        u_pron_n = norm(u_pron)
        nhk_reads, nhk_prons = self._nhk_sets(surface)
        dai_reads = self._dai_set(surface)
        nhk_all = nhk_reads | nhk_prons
        res = {
            "changed": False, "reading": None, "pron": None, "accent_raw": None,
            "source": None, "flags": [], "detail": "",
            "u_reading": u_read_n, "u_pron": u_pron_n,
            "nhk_reads": sorted(nhk_reads), "nhk_prons": sorted(nhk_prons),
            "dai_reads": sorted(dai_reads), "ruby": list(ruby_opts or []),
        }

        def attested(seq, cands):
            return any(eq_read(seq, c) for c in cands if c)

        u_in_nhk = attested(u_pron_n, nhk_all) or attested(u_read_n, nhk_reads)
        u_in_dai = attested(u_pron_n, dai_reads) or attested(u_read_n, dai_reads)

        all_ruby_opts = [r for r in (ruby_opts or []) if r]
        ruby_list = list(all_ruby_opts)
        # If any reconstruction matches UniDic's surface pronunciation, ruby
        # is consistent (no conflict).  Compare against pron, not only the
        # orthographic reading column: e.g. 琴 has UniDic reading コト but
        # pron ゴト, and ruby/NHK require こと.
        u_surface = u_pron_n or u_read_n
        if any(eq_read(c, u_surface) for c in ruby_list):
            ruby_list = []
        # Prefer a compound-confirmed candidate, then dictionary-attested, else dedup/last.
        ruby_primary = None
        if ruby_list:
            for target in (compound_nhk, compound_dai):
                if target:
                    for c in ruby_list:
                        if eq_read(c, target):
                            ruby_primary = c
                            break
                if ruby_primary:
                    break
            if ruby_primary is None:
                for c in reversed(ruby_list):
                    if attested(c, nhk_all) or attested(c, dai_reads):
                        ruby_primary = c
                        break
            if ruby_primary is None:
                ruby_primary = ruby_list[-1]
        ruby_conflict = bool(ruby_list and ruby_primary and not eq_read(ruby_primary, u_surface))

        chosen = None
        source = None
        flags = []
        detail = []

        if ruby_conflict:
            r_in_nhk = attested(ruby_primary, nhk_all) or bool(compound_nhk and eq_read(ruby_primary, compound_nhk))
            r_in_dai = attested(ruby_primary, dai_reads) or bool(compound_dai and eq_read(ruby_primary, compound_dai))
            if r_in_nhk:
                chosen, source = ruby_primary, "ruby+nhk"
                if not attested(ruby_primary, nhk_all):
                    flags.append("ruby_compound_nhk")
            elif r_in_dai:
                chosen, source = ruby_primary, "ruby+daijirin"
                if not attested(ruby_primary, dai_reads):
                    flags.append("ruby_compound_daijirin")
            elif u_in_nhk or u_in_dai:
                # UniDic reading is confirmed by a dictionary; accept ruby only
                # when it is a straightforward sandhi (rendaku/sokuon) variant.
                pos_head = pos.split("*")[0]
                numeral = pos_head == "名詞" and all(ch in "一二十百千万億六七八九零〇０１２３４５６７８９" for ch in surface)
                sandhi_ok = is_voice_related(ruby_primary, u_pron_n or u_read_n) or is_voice_related(ruby_primary, u_read_n)
                if not sandhi_ok and numeral:
                    sandhi_ok = is_sokuon_related(ruby_primary, u_pron_n or u_read_n) or is_sokuon_related(ruby_primary, u_read_n)
                if sandhi_ok:
                    chosen, source = ruby_primary, "ruby+sandhi"
                    flags.append("ruby_sandhi_only")
                else:
                    # dictionary-confirmed UniDic reading wins; record for audit
                    flags.append("ruby_rejected")
                    detail.append("ruby %s 与词典确认读音 %s/%s 不一致且非单纯连浊/促音变，保留 UniDic" % (
                        ruby_primary, u_reading or u_pron, u_pron))
            else:
                if is_voice_related(u_pron_n or u_read_n, ruby_primary) or is_voice_related(u_read_n, ruby_primary):
                    # UniDic has the voiced (rendaku) form and ruby the unvoiced
                    # one; without dictionary support this is usually a ruby
                    # artifact (e.g. 猫好き ねこすき vs ねこずき).
                    flags.append("ruby_devoiced_mismatch")
                    detail.append("ruby %s 与 UniDic %s 呈去浊化关系，保留 UniDic" % (
                        ruby_primary, u_pron_n or u_read_n))
                elif not self._inflection_ok(surface, lemma, ruby_primary, c_type, c_form, pos):
                    flags.append("ruby_inflection_mismatch")
                    detail.append("ruby %s 不是 lemma「%s」的可能活用形，保留 UniDic" % (
                        ruby_primary, lemma))
                else:
                    chosen, source = ruby_primary, "ruby"
                    flags.append("ruby_unconfirmed")
                    detail.append("UniDic 读音在 NHK/大辞林均未命中，采用 ruby=%s" % ruby_primary)
        else:
            # no ruby conflict (or no ruby): fix when UniDic disagrees with a
            # unambiguously authoritative dictionary reading for exact surface.
            if not u_in_nhk and not u_in_dai:
                # Conservative dictionary override: only for uninflected lexical
                # forms where NHK and Daijirin both attest the same reading.
                pos_head = pos.split("*")[0]
                lexical = (standalone and len(surface) >= 2 and lemma == surface and pos_head in (
                    "名詞", "代名詞", "副詞", "連体詞", "感動詞", "接続詞"))
                if lexical and nhk_all and dai_reads:
                    # group readings by phonetic equivalence (preserve spelling form)
                    def classes(items):
                        cls = []
                        for x in items:
                            if not x:
                                continue
                            for c in cls:
                                if eq_read(c[0], x):
                                    c.append(x)
                                    break
                            else:
                                cls.append([x])
                        return cls
                    ncls = classes(list(nhk_reads) + list(nhk_prons))
                    dcls = classes(list(dai_reads))
                    common = []
                    for nc in ncls:
                        for dc in dcls:
                            if eq_read(nc[0], dc[0]):
                                # prefer NHK spelling form
                                common.append(nc[0])
                                break
                    uniq = []
                    for x in common:
                        if not any(eq_read(x, y) for y in uniq):
                            uniq.append(x)
                    if len(uniq) == 1 and not eq_read(uniq[0], u_pron_n) and not eq_read(uniq[0], u_read_n):
                        chosen, source = uniq[0], "nhk+daijirin"
                        flags.append("dict_reading_override")
                        detail.append("UniDic 读音 %s 未命中两词典，NHK/大辞林一致取 %s" % (
                            u_reading or u_pron, chosen))

        if not chosen:
            return res

        # Determine accent / pronunciation for chosen reading
        accent_raw = None
        pron_hira = to_pron(chosen)
        acc = self.find_accent(surface, chosen)
        if acc and acc.get("nucleus") is not None:
            accent_raw = str(acc["nucleus"])
            # prefer authoritative accented kana pronunciation
            if acc.get("kana") and is_kana_text(acc["kana"]):
                pron_hira = acc["kana"]
            flags.extend([])
            if acc.get("variants"):
                flags.append("accent_variants")
                detail.append("读音 %s 存在多调型候选 %s，取首个 %s" % (
                    chosen, [acc["nucleus"]] + acc["variants"], acc["nucleus"]))
        else:
            # no authoritative accent found: keep UniDic aType only if mora
            # count unchanged, else leave unknown and flag
            old_moras = len(split_morae(u_pron_n))
            new_moras = len(split_morae(pron_hira))
            if old_moras == new_moras:
                flags.append("accent_from_unidic_mora_only")
            else:
                accent_raw = None  # caller keeps original UniDic accent_raw
                flags.append("accent_unverified_mora_change")
                detail.append("读音修正后拍数变化且无权威调型，保留 UniDic 原调型并列入审核")

        res.update({
            "changed": True,
            "reading": chosen,
            "pron": to_katakana(pron_hira),
            "accent_raw": accent_raw,
            "source": source,
            "flags": flags,
            "detail": "；".join(detail),
        })
        return res


# ---------------------------------------------------------------------------
# Compound-span ruby validation
# ---------------------------------------------------------------------------
def _token_ruby_primary(t, opts):
    """Pick the ruby reconstruction used for compound validation."""
    if not opts:
        return None
    u_read = norm(t.get("reading") or "")
    u_pron = norm(t.get("morph_reading") or "")
    for c in opts:
        if eq_read(c, u_pron) or eq_read(c, u_read):
            return c
    return opts[-1]


def validate_compounds(text, tokens, spans, token_spans, nhk_index, dai_index, max_len=5):
    """Validate ruby readings against NHK/Daijirin compound entries over token spans.

    Returns {token_index: {"nhk": reading_used, "dai": reading_used}} where the
    compound entry reading matches the concatenated ruby reading of the span.
    """
    ruby_by_idx = {}
    prim_by_idx = {}
    for i, (t, (ts, te)) in enumerate(zip(tokens, token_spans)):
        opts = [x for x in ruby_candidates_for_token(text, spans, ts, te) if x]
        ruby_by_idx[i] = opts
        prim_by_idx[i] = _token_ruby_primary(t, opts)

    confirmed = {}

    def add(i, key, reading):
        rec = confirmed.setdefault(i, {})
        rec.setdefault(key, reading)

    def lookup(orth, reading):
        out = []
        for src_name, idx in (("nhk", nhk_index), ("dai", dai_index)):
            entries = idx.get(orth) or []
            for e in entries:
                cands = []
                if src_name == "nhk":
                    cands.extend(e.get("reads") or [])
                    cands.extend(e.get("prons") or [])
                else:
                    if e.get("reading"):
                        cands.append(e["reading"])
                if any(eq_read(reading, c) for c in cands):
                    out.append(src_name)
                    break
        return out

    n = len(tokens)
    for i in range(n):
        surf = ""
        rd = ""
        has_ruby = False
        for j in range(i, min(n, i + max_len)):
            t = tokens[j]
            s = t.get("morph") or ""
            if not s:
                break
            surf += s
            r = prim_by_idx.get(j)
            if r is None:
                if s and is_kana_text(norm(s)):
                    r = norm(s)
                else:
                    r = norm(t.get("morph_reading") or t.get("reading") or "")
            else:
                has_ruby = True
            rd += r or ""
            if j > i and has_ruby and surf and rd:
                hits = lookup(surf, rd)
                for src_name in hits:
                    for k in range(i, j + 1):
                        if ruby_by_idx.get(k):
                            add(k, "nhk" if src_name == "nhk" else "dai", prim_by_idx[k])
    return confirmed, ruby_by_idx
