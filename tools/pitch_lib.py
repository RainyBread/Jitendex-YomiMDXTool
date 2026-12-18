#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Python port of Touitsu's pitch-nucleus logic (web/lib/pitch.js).

Used by build_example_pitch_dict.py to derive the surface accent nucleus of
each pitch unit (content word + following particles/auxiliaries) in a
sentence.  Morpheme dicts use the same field names as Touitsu's
``/api/pitch`` JSON:

    surface, lemma, pos1, pos2, c_type, c_form, kana, kana_base, pron,
    pron_base, accent (UniDic aType string or None), nucleus (int or None)

The port is validated against the original JavaScript implementation.
"""

SMALL = "ァィゥェォャュョヮぁぃぅぇぉゃゅょゎ"
CONTENT_POS = ("名詞", "代名詞", "動詞", "形容詞", "形状詞", "副詞",
               "連体詞", "接続詞", "感動詞", "接頭辞", "接尾辞")
GODAN_IMPERATIVE = {"う": "え", "く": "け", "ぐ": "げ", "す": "せ", "つ": "て",
                    "ぬ": "ね", "ぶ": "べ", "む": "め", "る": "れ"}
ICHIDAN_STEM_END = "いきぎしじちぢにひびぴみりえけげせぜてでねへべぺめれ"
VOWEL_ONLY = "あいうえおアイウエオ"


def clean(value):
    if value is None:
        return ""
    s = str(value)
    return "" if s == "*" else s


def to_hiragana(text):
    out = []
    for ch in text or "":
        code = ord(ch)
        if 0x30a1 <= code <= 0x30f6:
            out.append(chr(code - 0x60))
        else:
            out.append(ch)
    return "".join(out)


def split_morae(pron):
    morae = []
    for ch in (pron or ""):
        if ch in SMALL and morae:
            morae[-1] += ch
        else:
            morae.append(ch)
    return morae


def accent_number(accent):
    if accent is None:
        return None
    first = str(accent).split(",")[0].strip()
    if first == "":
        return None
    if not first.isdigit():
        return None
    return int(first)


def accent_nucleus(accent):
    n = accent_number(accent)
    return n if (n is not None and n > 0) else None


def pitch_pattern(n, nucleus):
    if nucleus is None or n <= 0:
        return []
    k = min(nucleus, n)
    out = []
    if k == 0:
        out.append("L")
        out.extend(["H"] * (n - 1))
    elif k == 1:
        out.append("H")
        out.extend(["L"] * (n - 1))
    else:
        out.append("L")
        out.extend(["H"] * (k - 1))
        out.extend(["L"] * (n - k))
    return out


def type_label(n, nucleus):
    if nucleus is None:
        return "？"
    if nucleus == 0:
        return "平板"
    if nucleus == 1:
        return "頭高"
    if nucleus >= n:
        return "尾高"
    return "中高"


def accent_segments(reading, accent):
    morae = split_morae(reading)
    n = accent_nucleus(accent)
    hit = n - 1 if (n is not None and n <= len(morae)) else -1
    return [{"text": m, "hit": i == hit} for i, m in enumerate(morae)]


def is_content(m):
    return bool(m) and clean(m.get("pos1")) in CONTENT_POS


def is_content_head(m):
    if not is_content(m):
        return False
    return not (clean(m.get("pos1")) == "形容詞" and clean(m.get("pos2")) == "非自立可能")


def is_punct(m):
    return bool(m) and clean(m.get("pos1")) == "補助記号"


def surface_reading(m):
    return to_hiragana(
        clean(m.get("kana")) or clean(m.get("kana_base")) or
        clean(m.get("pron_base")) or clean(m.get("pron")) or
        clean(m.get("surface")))


def lemma_reading(m):
    return to_hiragana(
        clean(m.get("kana_base")) or clean(m.get("kana")) or
        clean(m.get("pron_base")) or clean(m.get("pron")) or
        clean(m.get("surface")))


def verb_class(c_type):
    t = clean(c_type)
    if "五段" in t:
        return "godan"
    if "一段" in t:
        return "ichidan"
    if "サ行変格" in t:
        return "sahen"
    if "カ行変格" in t:
        return "kahen"
    return ""


def te_accent(accent, cls, lemma_morae):
    if accent is None:
        return None
    if accent == 0:
        return 0
    if cls == "godan":
        return accent
    if (cls == "ichidan" or cls == "sahen") and lemma_morae >= 3:
        return max(1, accent - 1)
    return accent


def imperative_accent(head, reading, cls, lemma_morae):
    n = len(split_morae(reading))
    if not n or n > lemma_morae:
        return None
    lemma = clean(head.get("lemma"))
    if cls == "sahen":
        if lemma not in ("する", "為る"):
            return None
        if reading == "しろ":
            return n
        if reading == "せよ":
            return max(1, n - 1)
        return None
    if cls not in ("godan", "ichidan"):
        return None
    base = lemma_reading(head)
    if not base or n != lemma_morae:
        return None
    if cls == "ichidan":
        if base[-1] != "る":
            return None
        regular = base[:-1] + "ろ"
    else:
        tail = base[-1]
        e_row = GODAN_IMPERATIVE.get(tail)
        if not e_row:
            return None
        regular = base[:-1] + e_row
    return n if reading == regular else None


def potential_standalone(head, reading):
    if clean(head.get("pos1")) != "動詞":
        return False
    if verb_class(head.get("c_type")) != "ichidan":
        return False
    surface = clean(head.get("surface"))
    lemma = clean(head.get("lemma"))
    if not surface or not lemma or surface + "る" == lemma:
        return False
    e_row = GODAN_IMPERATIVE.get(lemma[-1])
    if not e_row:
        return False
    if len(lemma) >= 2 and lemma[-1] == "る" and lemma[-2] in ICHIDAN_STEM_END:
        return False
    morae = split_morae(reading)
    if not morae or morae[-1] != e_row:
        return False
    base = lemma_reading(head)
    if not base or len(split_morae(base)) != len(morae) + 1:
        return False
    return True


def single_token_form(head, reading):
    cf = clean(head.get("c_form"))
    pos1 = clean(head.get("pos1"))
    if "意志推量形" in cf:
        return "volitional"
    if "命令形" in cf:
        return "imperative"
    if "連用形" in cf and pos1 in ("動詞", "形容詞"):
        if pos1 == "動詞" and potential_standalone(head, reading):
            return "potential-or-imperative"
        return "continuative"
    return "plain"


def is_vowel_only_mora(mora):
    return len(mora) == 1 and mora in VOWEL_ONLY


def is_unaccentable_mora(mora):
    return mora in ("ん", "っ", "ー", "ン", "ッ")


def adjust_te_accent(accent, morae):
    if accent is None or accent <= 0 or not morae:
        return accent
    idx = min(accent, len(morae)) - 1
    while idx > 0 and is_unaccentable_mora(morae[idx]):
        idx -= 1
    if idx > 0 and is_vowel_only_mora(morae[idx]):
        start = idx
        while start > 0 and is_vowel_only_mora(morae[start - 1]):
            start -= 1
        idx = max(0, start - 1)
        while idx > 0 and is_unaccentable_mora(morae[idx]):
            idx -= 1
    return idx + 1


def continuative_accent(accent, cls, lemma_morae, reading):
    return adjust_te_accent(te_accent(accent, cls, lemma_morae), split_morae(reading))


def suffix_kind(t):
    if not t:
        return ""
    pos1 = clean(t.get("pos1"))
    pos2 = clean(t.get("pos2"))
    ct = clean(t.get("c_type"))
    s = clean(t.get("surface"))
    lemma = clean(t.get("lemma"))
    if pos1 == "助詞":
        if s in ("て", "で"):
            return "te"
        if s == "ば":
            return "ba"
        if s == "ながら":
            return "nagara"
        return ""
    if pos1 == "助動詞":
        if "意志推量形" in clean(t.get("c_form")):
            return "volitional"
        if "レル" in ct:
            return "valency"
        if "下一段-サ行" in ct and (s.startswith("させ") or s.startswith("せる") or s.startswith("せ")):
            return "valency"
        if "助動詞-タ" in ct and "助動詞-タイ" not in ct:
            if s in ("たら", "だら"):
                return "tara"
            if s in ("たり", "だり"):
                return "tari"
            return "past"
        if "助動詞-ナイ" in ct:
            return "negative_past" if s.startswith("なかっ") else "negative"
        if "助動詞-ヌ" in ct:
            return "zu"
        if "助動詞-マス" in ct:
            return "masu"
        if "助動詞-タイ" in ct:
            return "tai"
        if "デス" in ct or "助動詞-ダ" in ct:
            return "copula"
        return "other"
    if pos1 == "動詞" and pos2 == "非自立可能":
        if s == "さす" or lemma == "さす":
            return "valency"
        return "dependent"
    if pos1 == "形容詞" and pos2 == "非自立可能":
        return "dependent"
    return ""


def build_pitch_units(morphemes):
    lst = morphemes if isinstance(morphemes, list) else []
    units = []
    i = 0
    while i < len(lst):
        m = lst[i]
        if not m:
            i += 1
            continue
        if not is_content_head(m):
            units.append({"kind": "punct" if is_punct(m) else "connector",
                          "tokens": [m], "head": None})
            i += 1
            continue
        tokens = [m]
        j = i + 1
        while j < len(lst):
            t = lst[j]
            if not t or is_punct(t) or is_content_head(t):
                break
            tokens.append(t)
            j += 1
        units.append({"kind": "pitch", "tokens": tokens, "head": m})
        i = j
    return units


def unit_accent(unit):
    head = unit.get("head") if unit else None
    if not head:
        return None
    tokens = unit.get("tokens") or [head]
    readings = [surface_reading(m) for m in tokens]
    reading = readings[0] if readings else ""
    accent = accent_number(head.get("accent"))
    if accent is None and head.get("nucleus") is not None:
        accent = int(head["nucleus"])
    cls = verb_class(head.get("c_type"))
    pos1 = clean(head.get("pos1"))
    if not cls and pos1 in ("形容詞", "形状詞"):
        cls = "adj"
    lemma_morae = len(split_morae(lemma_reading(head)))
    class_now = cls
    derived = False
    skip_next = ""

    def morae_count(text):
        return len(split_morae(text))

    if len(tokens) == 1:
        form = single_token_form(head, reading)
        n = morae_count(reading)
        if form == "volitional":
            accent = n - 1 if n > 0 else None
        elif form == "imperative":
            imperative_lemma = clean(head.get("lemma"))
            if imperative_lemma in ("する", "為る") and (clean(head.get("surface")) == "せよ" or reading == "せよ"):
                accent = n - 1 if n > 0 else accent
            elif accent == 0:
                imp = imperative_accent(head, reading, class_now, lemma_morae)
                if imp is not None:
                    accent = imp
        elif form == "potential-or-imperative":
            if accent == 0:
                accent = n if n > 0 else accent
            else:
                accent = continuative_accent(accent, class_now, lemma_morae, reading)
        elif form == "continuative":
            accent = continuative_accent(accent, class_now, lemma_morae, reading)
        return {"reading": reading, "accent": accent}

    if "意志推量形" in clean(head.get("c_form")):
        head_morae = morae_count(reading)
        if head_morae > 0:
            accent = head_morae - 1

    for k in range(1, len(tokens)):
        t = tokens[k]
        s = readings[k] if k < len(readings) else ""
        n_total = morae_count(reading + s)
        kind = suffix_kind(t)
        t_form = clean(t.get("c_form"))
        if skip_next:
            skip = skip_next
            skip_next = ""
            if ((skip == "masen" and s == "ん") or (skip == "mashita" and s == "た") or
                    (skip == "nakatta" and s == "た") or (skip == "takatta" and s == "た")):
                reading += s
                continue
        if kind == "valency":
            if accent is not None and accent > 0:
                stem_form = "未然形" in t_form or "連用形" in t_form
                katei = "仮定形" in t_form
                accent = n_total if (stem_form and not katei) else n_total - 1
            elif accent == 0:
                accent = 0
            derived = True
            class_now = "godan" if (s == "さす" or clean(t.get("lemma")) == "さす") else "ichidan"
            lemma_morae = n_total
        elif kind in ("past", "te", "tara", "tari"):
            if accent is not None and accent > 0:
                if (class_now in ("ichidan", "sahen")) and lemma_morae >= 3:
                    accent = max(1, accent - 1)
                accent = adjust_te_accent(accent, split_morae(reading + s))
            elif accent == 0:
                accent = n_total - 1 if kind in ("tara", "tari") else 0
        elif kind == "negative":
            if derived:
                pass
            elif accent is not None and accent > 0:
                accent = n_total - 2
            elif accent == 0:
                accent = 0
            derived = True
            class_now = "adj"
            lemma_morae = n_total
        elif kind == "negative_past":
            if derived:
                pass
            elif accent is not None and accent > 0:
                accent = n_total - 3
            elif accent == 0:
                accent = n_total - 2
            derived = True
            class_now = "adj"
            lemma_morae = n_total
            skip_next = "nakatta"
        elif kind == "zu":
            if derived:
                pass
            elif accent is not None and accent > 0:
                accent = n_total - 1
            elif accent == 0:
                head_lemma = clean(head.get("lemma"))
                if head_lemma in ("する", "為る") and clean(head.get("surface")) == "せ":
                    accent = n_total - 1
                else:
                    accent = 0
            derived = True
            class_now = "adj"
            lemma_morae = n_total
        elif kind == "masu":
            if s.startswith("ませ"):
                accent = n_total
                skip_next = "masen"
            elif s.startswith("ましょ"):
                accent = n_total - 1
            elif s.startswith("まし"):
                accent = n_total - 1
                skip_next = "mashita"
            else:
                accent = n_total - 1
            derived = True
            class_now = "aux"
            lemma_morae = n_total
        elif kind == "tai":
            if s.startswith("たかっ"):
                if accent is not None and accent > 0:
                    accent = n_total - 2
                elif accent == 0:
                    accent = 0
                skip_next = "takatta"
            elif accent is not None and accent > 0:
                accent = n_total - 1
            elif accent == 0:
                accent = 0
            derived = True
            class_now = "adj"
            lemma_morae = n_total
        elif kind == "nagara":
            if accent is not None and accent > 0:
                accent = n_total - 2
            elif accent == 0:
                accent = 0
            derived = True
            lemma_morae = n_total
        elif kind == "ba":
            if accent is not None and accent > 0:
                pass
            elif accent == 0:
                accent = n_total - 1
            derived = True
        elif kind == "volitional":
            accent = n_total - 1
            derived = True
        elif kind == "dependent":
            derived = True
            class_now = "aux"
        elif kind in ("copula", "other", ""):
            pass
        reading += s
    return {"reading": reading, "accent": accent}
