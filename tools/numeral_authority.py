# -*- coding: utf-8 -*-
"""Authoritative numeral reading/accent lookup (local NHK / Daijirin).

The local NHK accent dictionary contains several hundred numeric entries
(１本, １冊, ４時, ２日, ２０日, 二十歳, １００パーセント ...).  This module
normalises the orthographic variants (full-width / kanji numerals, counter
aliases) into (integer value, counter surface) keys and exposes lookup with
context-sensitive reading/accent selection.  Entries without an authoritative
record fall through to the deterministic NHK II reading rules.
"""
from __future__ import annotations

import collections
import re
import unicodedata

from accent_core import orth_variants

_KD = {"〇": 0, "零": 0, "一": 1, "二": 2, "三": 3, "四": 4,
       "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
_KU = {"十": 10, "百": 100, "千": 1000, "万": 10000,
       "億": 10 ** 8, "兆": 10 ** 12}
_ALIAS = {
    "ヶ月": "か月", "ケ月": "か月", "カ月": "か月", "ヵ月": "か月", "箇月": "か月",
    "%": "パーセント", "％": "パーセント",
}
_NUM_RE = re.compile(r"^([0-9０-９〇零一二三四五六七八九十百千万億兆]+)(.*)$")


def to_hira(s):
    return "".join(chr(ord(c) - 0x60) if 0x30a1 <= ord(c) <= 0x30f6 else c
                   for c in (s or ""))


def parse_jp_number(s):
    """Parse pure or mixed (1万/100万/5千/二十) Japanese/Arabic numerals."""
    if not s:
        return None
    if s.isdigit():
        return int(s)
    total = section = digit = 0
    seen = False
    i = 0
    n = len(s)
    while i < n:
        ch = s[i]
        if ch.isdigit():
            j = i
            while j < n and s[j].isdigit():
                j += 1
            digit = int(s[i:j])
            seen = True
            i = j
            continue
        if ch in _KD:
            digit = _KD[ch]
            seen = True
        elif ch in _KU:
            u = _KU[ch]
            seen = True
            if u >= 10000:
                section += digit
                if section == 0:
                    section = 1
                total += section * u
                section = digit = 0
            else:
                if digit == 0:
                    digit = 1
                section += digit * u
                digit = 0
        else:
            return None
        i += 1
    if not seen:
        return None
    return total + section + digit


def canon_suffix(s):
    s = unicodedata.normalize("NFKC", s).strip()
    return _ALIAS.get(s, s)


def parse_surface(s):
    s = unicodedata.normalize("NFKC", s or "")
    s = s.replace(",", "").replace("，", "").strip()
    m = _NUM_RE.match(s)
    if not m:
        return None
    n = parse_jp_number(m.group(1))
    if n is None:
        return None
    return n, canon_suffix(m.group(2))


def _clean_orth_variants(raw_key, orth):
    out = []
    for src in (orth or "", raw_key or ""):
        variants = orth_variants(src)
        for v in variants:
            if not v or "×" in v or "《" in v:
                continue
            for piece in re.split(r"[，,]", v):
                piece = piece.strip()
                if piece:
                    out.append(piece)
    return out


def build_index(db):
    idx = collections.defaultdict(list)
    for src in ("nhk", "dj"):
        for key, e in (db.get(src) or {}).items():
            if "×" in key:
                continue
            reading_raw = unicodedata.normalize("NFKC", e.get("reading") or "")
            reading_raw = reading_raw.replace("‐", "").replace("-", "")
            reading = to_hira(reading_raw)
            if not reading:
                continue
            accents = []
            for a in e.get("accents") or []:
                if isinstance(a, dict):
                    if a.get("segments"):
                        continue
                    if a.get("nucleus") is not None:
                        accents.append(int(a["nucleus"]))
                elif isinstance(a, int):
                    accents.append(a)
            if not accents:
                continue
            tags = re.findall(r"［(.*?)］", key)
            ok = False
            for v in _clean_orth_variants(key, e.get("orth") or ""):
                ps = parse_surface(v)
                if not ps:
                    continue
                val, suf = ps
                if not suf and val > 10:
                    # bare 万/億 entries are not quantity readings
                    continue
                has_digit = bool(re.search(r"[0-9]", unicodedata.normalize("NFKC", v)))
                rec = {
                    "src": src, "key": key, "reading": reading,
                    "accents": accents, "tags": tags,
                    "has_digit": has_digit, "orth": v,
                }
                idx[(val, suf)].append(rec)
                ok = True
            if not ok:
                continue
    # dedupe identical records
    for k, recs in list(idx.items()):
        seen = set()
        uniq = []
        for r in recs:
            sig = (r["src"], r["key"], r["reading"], tuple(r["accents"]))
            if sig in seen:
                continue
            seen.add(sig)
            uniq.append(r)
        idx[k] = uniq
    return dict(idx)


def lookup(index, surface, read_hint="", next_pos="", next_morph=""):
    """Return {'reading','accent','accents','source','key','tags'} or None."""
    ps = parse_surface(surface)
    if not ps:
        return None
    val, suf = ps
    recs = index.get(ps)
    if not recs:
        return None
    by_reading = collections.defaultdict(list)
    for r in recs:
        by_reading[r["reading"]].append(r)
    # Reject archaic / rare dictionary readings for ordinary quantity forms.
    for rd in list(by_reading):
        bad = False
        if suf == "人":
            bad = not (rd in ("ひとり", "ふたり") or rd.endswith("にん"))
        elif suf in ("年", "年間", "年代", "年生", "年次", "年級", "周年", "光年"):
            bad = ("とせ" in rd) or not (("ねん" in rd) or ("とし" in rd) or rd == "はたち")
        elif suf in ("歳", "才"):
            bad = ("とせ" in rd)
        elif suf == "個":
            bad = not rd.endswith("こ")
        if bad:
            del by_reading[rd]
    if not by_reading:
        return None

    surf_norm = unicodedata.normalize("NFKC", surface or "")
    surface_has_digit = bool(re.search(r"[0-9]", surf_norm))

    def score_reading(rd, rs):
        score = 0
        if any(r["src"] == "nhk" for r in rs):
            score += 100
        if any(r["has_digit"] for r in rs):
            score += (100 if surface_has_digit else 30)
        if read_hint:
            hint = to_hira(unicodedata.normalize("NFKC", read_hint))
            if hint == rd:
                score += 60
            elif hint.replace("ー", "") == rd.replace("ー", ""):
                score += 55
            elif hint.startswith(rd) or rd.startswith(hint):
                score += 15
        # quantity readings should not pick literary/idiomatic readings
        if "［古語］" in " ".join(t for r in rs for t in r.get("tags") or []):
            score -= 80
        # DJ-only archaic distributive readings (e.g. 四人 よったり) are not
        # the ordinary quantity reading when the NHK entry is absent.
        if any(r["src"] == "nhk" for r in rs) is False and suf == "人" and rd.endswith("たり"):
            score -= 200
        return score

    rd, rs = max(by_reading.items(), key=lambda kv: score_reading(kv[0], kv[1]))
    # Choose noun/adverb sense record for accent
    noun_ctx = (not next_pos or any(
        p in next_pos for p in ("助詞", "助動詞", "補助記号", "記号"))
        or (next_pos.startswith("名詞") and next_morph not in ("ため",)))
    # next noun can still modify; default noun for particles/end, adverb for verbs/adjectives
    if next_pos.startswith(("動詞", "形容詞", "形状詞", "副詞")):
        noun_ctx = False
    def sense_score(r):
        sc = 0
        tags = r.get("tags") or []
        if noun_ctx:
            if "名詞" in tags:
                sc += 20
            if "副詞" in tags:
                sc -= 20
        else:
            if "副詞" in tags:
                sc += 20
            if "名詞" in tags:
                sc -= 20
        if r["src"] == "nhk":
            sc += 10
        if r["has_digit"]:
            sc += 2
        return sc
    rs_sorted = sorted(rs, key=sense_score, reverse=True)
    chosen = rs_sorted[0]
    accents = chosen["accents"]
    return {
        "reading": rd,
        "accent": accents[0],
        "accents": accents,
        "source": chosen["src"],
        "key": chosen["key"],
        "tags": chosen["tags"],
        "all_accents": sorted({a for r in rs for a in r["accents"]}),
    }


# ---------------------------------------------------------------------------
# Deterministic fallback (NHK II reading rules + curated counter profiles)
# ---------------------------------------------------------------------------
_KDIG = {1: "いち", 2: "に", 3: "さん", 4: "よん", 5: "ご",
         6: "ろく", 7: "なな", 8: "はち", 9: "きゅう"}
_HYAKU = {1: "ひゃく", 2: "にひゃく", 3: "さんびゃく", 4: "よんひゃく",
          5: "ごひゃく", 6: "ろっぴゃく", 7: "ななひゃく", 8: "はっぴゃく",
          9: "きゅうひゃく"}
_SEN = {1: "せん", 2: "にせん", 3: "さんぜん", 4: "よんせん",
        5: "ごせん", 6: "ろくせん", 7: "ななせん", 8: "はっせん",
        9: "きゅうせん"}

_DAYS = {1: "ついたち", 2: "ふつか", 3: "みっか", 4: "よっか", 5: "いつか",
         6: "むいか", 7: "なのか", 8: "ようか", 9: "ここのか", 10: "とおか",
         11: "じゅういちにち", 12: "じゅうににち", 13: "じゅうさんにち",
         14: "じゅうよっか", 15: "じゅうごにち", 16: "じゅうろくにち",
         17: "じゅうしちにち", 18: "じゅうはちにち", 19: "じゅうくにち",
         20: "はつか", 21: "にじゅういちにち", 22: "にじゅうににち",
         23: "にじゅうさんにち", 24: "にじゅうよっか", 25: "にじゅうごにち",
         26: "にじゅうろくにち", 27: "にじゅうしちにち",
         28: "にじゅうはちにち", 29: "にじゅうくにち",
         30: "さんじゅうにち", 31: "さんじゅういちにち"}
_MONTHS = {1: "いちがつ", 2: "にがつ", 3: "さんがつ", 4: "しがつ",
           5: "ごがつ", 6: "ろくがつ", 7: "しちがつ", 8: "はちがつ",
           9: "くがつ", 10: "じゅうがつ", 11: "じゅういちがつ",
           12: "じゅうにがつ"}

_NO_SOKUON = {
    "時", "時間", "年", "年間", "年代", "年生", "年次", "年級", "周年", "光年",
    "円", "ドル", "ユーロ", "ポンド", "セント", "ペニー", "ペンス", "番", "枚",
    "名", "ページ", "倍", "割", "秒", "度", "日", "日間", "週", "週間",
    "キロ", "キロメートル", "メートル", "マイル", "フィート", "グラム",
    "リットル", "ミリ", "センチ", "インチ", "ヤード", "ガロン", "トン",
    "パーセント", "名", "歳", "才", "人", "等分",
}
_H_RENDAKU = {"本", "匹", "杯", "品", "票", "俵", "遍", "篇"}
_G_RENDAKU = {"階", "軒"}
# counters whose p/b rendaku is lexical
_NUMBER_FINAL_OVERRIDES = {
    "年": {4: "よ", 7: "しち", 9: "く"},
    "年間": {4: "よ", 7: "しち", 9: "く"},
    "年代": {4: "よ", 7: "しち", 9: "く"},
    "年生": {4: "よ", 7: "しち", 9: "く"},
    "年次": {4: "よ", 7: "しち", 9: "く"},
    "年級": {4: "よ", 7: "しち", 9: "く"},
    "周年": {4: "よ", 7: "しち", 9: "く"},
    "光年": {4: "よ", 7: "しち", 9: "く"},
    "円": {4: "よ"},
    "人": {4: "よ", 7: "しち"},
}


def _read_number(value, final_map=None):
    """Integer 1..999999999999 -> hiragana reading (final_map overrides 1s digit)."""
    if value <= 0:
        return ""
    parts = []
    rem = value
    for unit_val, unit_name in ((10 ** 12, "ちょう"), (10 ** 8, "おく")):
        cnt, rem = divmod(rem, unit_val)
        if cnt:
            parts.append(_read_number(cnt) + unit_name)
    man, rem = divmod(rem, 10000)
    if man:
        parts.append(_read_number(man) + "まん")
    sen, rem = divmod(rem, 1000)
    if sen:
        parts.append(_SEN[sen])
    hy, rem = divmod(rem, 100)
    if hy:
        parts.append(_HYAKU[hy])
    ju, one = divmod(rem, 10)
    if ju:
        parts.append("じゅう" if ju == 1 else _KDIG[ju] + "じゅう")
    if one:
        if final_map and one in final_map:
            parts.append(final_map[one])
        else:
            parts.append(_KDIG[one])
    return "".join(parts)


def _mora_len(s):
    small = set("ゃゅょぁぃぅぇぉゎ")
    return sum(1 for c in s if c not in small and (
        "\u3041" <= c <= "\u3096" or c == "ー" or "\u30a1" <= c <= "\u30fa"))


def _sokuon_reading(r):
    if r.endswith("いち"):
        return r[:-2] + "いっ"
    if r.endswith("はち"):
        return r[:-2] + "はっ"
    if r.endswith("ろく"):
        return r[:-2] + "ろっ"
    if r.endswith("じゅう"):
        return r[:-3] + "じっ"
    return r


def _apply_counter_sound(reading, counter_reading, suffix, value):
    """Apply sokuon / rendaku to a composed number reading + counter."""
    if not counter_reading:
        return reading + counter_reading
    if suffix == "階" and value % 10 == 8 and value % 100 == 8:
        # NHK II: 8階 ハチカイ━ (first; 許容 ハッカイ━)
        return reading + counter_reading
    if suffix in _NO_SOKUON:
        # G-rendaku for 階/軒 still after 3
        if suffix in _G_RENDAKU and value % 100 == 3 and counter_reading[0] in "かきくけこ":
            return reading + {"か": "が", "き": "ぎ", "く": "ぐ", "け": "げ", "こ": "ご"}[counter_reading[0]] + counter_reading[1:]
        return reading + counter_reading
    last = value % 10
    if last in (1, 6, 8) or (value % 10 == 0 and value >= 10):
        if last == 1 and value % 100 != 1:
            pass
        # sokuon triggered only when the composed reading ends in the
        # corresponding digit/tens
        if reading.endswith(("いち", "はち", "ろく", "じゅう")):
            c0 = counter_reading[0]
            if c0 in "かきくけこさしすせそたちつてとはひふへほ":
                r = _sokuon_reading(reading)
                if c0 in "はひふへほ" and suffix in _H_RENDAKU:
                    c0p = {"は": "ぱ", "ひ": "ぴ", "ふ": "ぷ", "へ": "ぺ", "ほ": "ぽ"}[c0]
                    return r + c0p + counter_reading[1:]
                if c0 in "はひふへほ" and suffix not in _H_RENDAKU:
                    return r + counter_reading
                return r + counter_reading
    if suffix in _H_RENDAKU and value % 100 == 3:
        c0 = counter_reading[0]
        if c0 in "はひふへほ":
            b = {"は": "ば", "ひ": "び", "ふ": "ぶ", "へ": "べ", "ほ": "ぼ"}[c0]
            return reading + b + counter_reading[1:]
    if suffix in _G_RENDAKU and value % 100 == 3 and counter_reading[0] in "かきくけこ":
        return reading + {"か": "が", "き": "ぎ", "く": "ぐ", "け": "げ", "こ": "ご"}[counter_reading[0]] + counter_reading[1:]
    return reading + counter_reading


def _minute_reading(value):
    if value <= 0:
        return ""
    last = value % 10
    base_final = _read_number(value, None)
    # prefix for compound numbers
    if value < 10:
        pre = ""
    else:
        pre = _read_number(value - last, None) if last else ""
    if last in (1, 6, 8):
        d = {1: "いっ", 6: "ろっ", 8: "はっ"}[last]
        return pre + d + "ぷん"
    if last in (3, 4):
        return pre + _KDIG[last] + "ぷん"
    if last in (2, 5, 7, 9):
        return pre + _KDIG[last] + "ふん"
    # multiples of 10
    if value % 10 == 0:
        if value == 10:
            return "じゅっぷん"
        return base_final.replace("じゅう", "じっ") + "ぷん"
    return base_final + "ふん"


def fallback_numeral(surface, counter_reading="", next_pos=""):
    """Fallback reading/accent for a numeric surface not in the dictionaries.

    Returns {'reading','accent','source'} or None.  Reading follows NHK II
    numeral+counter rules; accent is a conservative heuristic (marked
    'fallback' so audits can list it separately).
    """
    ps = parse_surface(surface)
    if not ps:
        return None
    value, suffix = ps
    if value <= 0:
        return None
    cr = to_hira(unicodedata.normalize("NFKC", counter_reading or "")).strip("‐-")
    r = None
    if suffix == "":
        r = _read_number(value)
    elif suffix == "時":
        r = ("れい" if value == 0 else _read_number(value, {4: "よ", 7: "しち", 9: "く"})) + "じ"
    elif suffix in ("時間", "時限", "時間目"):
        r = ("れい" if value == 0 else _read_number(value, {4: "よ", 7: "しち", 9: "く"})) + "じかん"
        if suffix != "時間":
            r = ("れい" if value == 0 else _read_number(value, {4: "よ", 7: "しち", 9: "く"})) + "じ" + ("かんめ" if suffix == "時間目" else "")
            if suffix == "時限":
                r = ("れい" if value == 0 else _read_number(value, {4: "よ", 7: "しち", 9: "く"})) + "じげん"
    elif suffix == "月":
        r = _MONTHS.get(value) or (_read_number(value) + "がつ")
    elif suffix == "日":
        r = _DAYS.get(value) or (_read_number(value) + "にち")
    elif suffix == "日間":
        base = _DAYS.get(value) or (_read_number(value) + "にち")
        r = (base[:-2] + "かん") if base.endswith("にち") and base not in ("いちにち",) else base + "かん"
        # 一日間 is rare; 二日間 ふつかかん, ３日間 みっかかん
        if value in _DAYS:
            r = _DAYS[value] + "かん"
    elif suffix in ("ヶ月", "か月"):
        pre_map = None
        if value == 1 or value % 10 == 1:
            r = _read_number(value - 1, None) if value > 1 else ""
            r = r + "いっかげつ" if not r.endswith("じゅう") else r[:-2] + "いっかげつ"
        elif value in (6, 8) or value % 10 in (6, 8) or value == 10:
            # 6/8/10 take sokuon: ろっかげつ/はちかげつ/じっかげつ
            if value in (6, 8, 10):
                r = {6: "ろっかげつ", 8: "はちかげつ", 10: "じっかげつ"}[value]
            else:
                last = value % 10
                pre = _read_number(value - last) if value > 10 else ""
                if last == 6:
                    r = pre + "ろっかげつ"
                elif last == 8:
                    r = pre + "はちかげつ"
                else:
                    r = _read_number(value, None) + "かげつ"
        else:
            r = _read_number(value, {4: "よん"}) + "かげつ"
    elif suffix in ("週", "週間"):
        # 1週間 いっしゅうかん, 8週間 はっしゅうかん, 10週間 じっしゅうかん
        n = _read_number(value, None)
        last = value % 10
        if last == 1 and value % 100 != 11:
            n = n[:-2] + "いっ"
        elif last == 8 and value % 100 != 18:
            n = n[:-2] + "はっ"
        elif value == 10:
            n = "じっ"
        r = n + ("しゅう" if suffix == "週" else "しゅうかん")
    elif suffix == "分":
        if cr.startswith("ぶ"):
            r = _read_number(value) + "ぶん"
        else:
            r = _minute_reading(value)
    elif suffix in ("分間",):
        r = _minute_reading(value) + "かん"
    elif suffix == "秒":
        r = _read_number(value) + "びょう"
    elif suffix == "年" or suffix in ("年間", "年代", "年生", "年次", "年級", "周年", "光年"):
        fmap = {4: "よ", 7: "しち", 9: "く"}
        base = _read_number(value, fmap)
        tail = {"年": "ねん", "年間": "ねんかん", "年代": "ねんだい",
                "年生": "ねんせい", "年次": "ねんじ", "年級": "ねんきゅう",
                "周年": "しゅうねん", "光年": "こうねん"}[suffix]
        r = base + tail
    elif suffix == "人":
        if value == 1:
            r = "ひとり"
        elif value == 2:
            r = "ふたり"
        else:
            r = _read_number(value, {4: "よ", 7: "しち"}) + "にん"
    elif suffix == "名":
        r = _read_number(value, None) + "めい"
    elif suffix in ("歳", "才"):
        fmap = {4: "よん", 7: "なな", 9: "きゅう"}
        base = _read_number(value, fmap)
        last = value % 10
        if value == 20:
            r = "はたち"
        elif last == 1 and value % 100 != 11:
            r = base[:-2] + "いっさい"
        elif last == 8 and value % 100 != 18:
            r = base[:-2] + "はっさい"
        elif value == 10:
            r = "じっさい"
        else:
            r = base + "さい"
    elif suffix == "円":
        r = _read_number(value, {4: "よ"}) + "えん"
    elif suffix in ("％", "パーセント"):
        n = _read_number(value, None)
        last = value % 10
        if last in (1, 6, 8) and not (value % 100 == 11):
            n = {"1": "いっ", "6": "ろっ", "8": "はっ"}[str(last)] if value < 10 else n[:-2] + {"1": "いっ", "6": "ろっ", "8": "はっ"}[str(last)]
        elif value % 10 == 0 and value >= 10:
            if value == 10:
                n = "じっ"
            elif n.endswith("じゅう"):
                n = n[:-3] + "じっ"
        r = n + "ぱーせんと"
    elif suffix in ("割", "厘"):
        unit = "わり" if suffix == "割" else "りん"
        r = _read_number(value, None) + unit
    else:
        # generic counter: use the classifier token's own reading
        if not cr:
            cr = suffix if all("\u3041" <= c <= "\u3096" for c in suffix) else ""
        if not cr:
            return None
        r = _apply_counter_sound(_read_number(value, _NUMBER_FINAL_OVERRIDES.get(suffix)),
                                 cr, suffix, value)
    # heuristic accent
    total = _mora_len(r)
    if suffix in ("時", "時間", "時限", "時間目"):
        nr = _read_number(value, {4: "よ", 7: "しち", 9: "く"})
    else:
        nr = _read_number(value, _NUMBER_FINAL_OVERRIDES.get(suffix))
    num_m = _mora_len(nr)
    if suffix in ("円", "％", "パーセント"):
        acc = 0
    elif suffix in ("時",):
        acc = 2 if (value % 10 in (1, 6, 7, 8)) else 1
        if value == 0: acc = 1
    elif suffix in ("時間", "時限", "時間目", "週", "週間", "ヶ月", "か月", "分間"):
        acc = min(total, num_m + 1)
    elif suffix in ("本", "匹", "杯"):
        acc = 1
    elif suffix in ("階", "軒"):
        acc = 0
    elif suffix == "人":
        acc = min(total, num_m + 1)
    elif suffix == "日":
        acc = 0 if value in _DAYS else min(total, num_m + 1)
    else:
        acc = min(total, num_m + 1)
    if acc < 0 or acc > total:
        acc = 0
    if total > 8:
        acc = 0
    return {"reading": r, "accent": acc, "source": "fallback"}
