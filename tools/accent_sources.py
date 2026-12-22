#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Extract pitch-accent nuclei from local accent dictionaries (read-only).

Supported sources (user-owned MDX files, never modified, never bundled):
  * NHK 日本語発音アクセント新辞典 (Monokakido MDX)
        accent_text markup: ``タベ＼ル`` (backslash after the nucleus mora),
        ``ミズ━`` (macron = heiban), ``round_box`` = devoiced-vowel mark.
  * デジタル大辞泉 (Monokakido MDX)
        MAccentAudioG markup: ``たべ↓る`` (down arrow after the nucleus mora),
        ``がくせい○`` (heiban).  ``／`` separates accepted variants;
        ``｛が｝`` is a particle note; ``△`` marks an accent phrase boundary.

The extracted data is a compact, derived accent table:
    {key: {"key", "reading", "orth", "accents": [
        {"raw", "nucleus", "nuclei", "kana", "flags", "head"}]}}

Usage:
    python tools/accent_sources.py --nhk <nhk.mdx> --daijisen <daijisen.mdx> \
        --out reports/accent_db.pkl
"""
import argparse
import collections
import html
import pickle
import re
import sys
import time
import unicodedata

from mdict_utils.base.readmdict import MDX

TAG_RE = re.compile(r"<[^>]+>")
SPAN_RE = re.compile(r"<span\b|</span>")
SOUND_RE = re.compile(r'<span[^>]*data-monokakido-tag="sound"[^>]*>.*?</span>', re.S)
A_RE = re.compile(r"<a\b[^>]*>.*?</a>", re.S)
SMALL = set("ァィゥェォャュョヮぁぃぅぇぉゃゅょゎ")

_NASAL_MAP = {
    "か゚": "が", "き゚": "ぎ", "く゚": "ぐ", "け゚": "げ", "こ゚": "ご",
    "カ゚": "ガ", "キ゚": "ギ", "ク゚": "グ", "ケ゚": "ゲ", "コ゚": "ゴ",
}


def is_kana(ch):
    o = ord(ch)
    return (0x3041 <= o <= 0x3096) or (0x309d <= o <= 0x309f) or (0x30a1 <= o <= 0x30fa) or o == 0x30fc


def kata2hira(text):
    out = []
    for ch in text:
        c = ord(ch)
        if 0x30a1 <= c <= 0x30f6:
            out.append(chr(c - 0x60))
        else:
            out.append(ch)
    return "".join(out)


def norm_kana(text):
    if not text:
        return ""
    text = unicodedata.normalize("NFC", text)
    for a, b in _NASAL_MAP.items():
        text = text.replace(a, b)
    return kata2hira(text)


def mora_count(text):
    return sum(1 for ch in text if ch not in SMALL and is_kana(ch))


def strip_tags(s):
    return html.unescape(TAG_RE.sub("", s))


def span_inner_at(s, attr_pos):
    """Return the inner HTML of the <span> containing ``attr_pos``."""
    i = s.rfind("<span", 0, attr_pos + 5)
    if i < 0:
        return None, attr_pos
    j = s.find(">", i)
    if j < 0:
        return None, attr_pos
    depth = 1
    k = j + 1
    while depth > 0:
        mm = SPAN_RE.search(s, k)
        if not mm:
            return None, len(s)
        if mm.group(0) == "</span>":
            depth -= 1
            if depth == 0:
                return s[j + 1:mm.start()], mm.end()
        else:
            depth += 1
        k = mm.end()
    return None, len(s)


def parse_nhk_accent_text(inner_html):
    raw = strip_tags(SOUND_RE.sub("", inner_html or ""))
    raw = raw.replace(" ", "").replace("　", "")
    if not raw:
        return None
    info = {"raw": raw, "flags": []}
    if "○○○" in raw or "，" in raw or "," in raw:
        info["flags"].append("compound_rule")
    if "・" in raw:
        info["flags"].append("multi_phrase")
    for ch, name in (("（", "round"), ("(", "round"), ("［", "sq"), ("[", "sq"),
                     ("《", "angle"), ("「", "quote"), ("｛", "brace"), ("{", "brace"),
                     ("△", "delta"), ("＊", "star"), ("*", "star")):
        if ch in raw:
            info["flags"].append(name)
    fall = raw.find("＼")
    macr = raw.find("━")
    if fall >= 0:
        before = raw[:fall]
        info["kana_raw"] = before
        info["nucleus"] = mora_count(before)
        info["tail"] = raw[fall + 1:]
    elif macr >= 0:
        before = raw[:macr]
        info["kana_raw"] = before
        info["nucleus"] = 0
        info["tail"] = raw[macr + 1:]
    else:
        info["flags"].append("no_marker")
        info["kana_raw"] = raw
        info["nucleus"] = None
        info["tail"] = ""
    info["nuclei"] = [info["nucleus"]] if info["nucleus"] is not None else []
    # Apply nasal-g map (カ+U+309A → ガ) before filtering non-kana combining
    # marks, otherwise カ゚ would drop the mark and become カ.
    nasal_mapped = raw
    for src, dst in _NASAL_MAP.items():
        nasal_mapped = nasal_mapped.replace(src, dst)
    info["kana"] = norm_kana("".join(ch for ch in nasal_mapped if is_kana(ch)))
    return info


def parse_nhk_entry(key, v):
    i = v.find('data-monokakido-tag="head-g"')
    if i < 0:
        return None
    j = v.find('data-monokakido-tag="head-g"', i + 20)
    block = v[i:j if j >= 0 else len(v)]
    hw_pos = block.find('data-monokakido-tag="headword"')
    if hw_pos < 0:
        return None
    hw_inner, _ = span_inner_at(block, hw_pos)
    reading = strip_tags(hw_inner or "").strip()
    orth = None
    body_pos = block.find('<div class="body">')
    if body_pos < 0:
        body_pos = len(block)
    for tag in ("black_branckets", "d_angle_brackets", "square_box", "black_brackets"):
        pos = block.find('data-monokakido-tag="%s"' % tag)
        if 0 <= pos < body_pos:
            inner, _ = span_inner_at(block, pos)
            orth = strip_tags(inner or "").strip()
            break
    if body_pos >= len(block):
        body = ""
    else:
        bend = block.find("</div>", body_pos)
        body = block[body_pos + len('<div class="body">'):bend if bend >= 0 else len(block)]
    for stop in ('data-monokakido-tag="con_table"', 'data-monokakido-tag="example"'):
        t = body.find(stop)
        if t >= 0:
            body = body[:t]
    accents = []
    pos = 0
    while True:
        ap = body.find("<span", pos)
        if ap < 0:
            break
        gt = body.find(">", ap)
        if gt < 0:
            break
        open_tag = body[ap:gt]
        if 'data-monokakido-tag="accent"' in open_tag:
            inner, end = span_inner_at(body, ap)
            inner = inner or ""
            head = "許容" if "accent_head" in inner else ""
            tp = inner.find('data-monokakido-tag="accent_text"')
            if tp >= 0:
                tinner, _ = span_inner_at(inner, tp)
                parsed = parse_nhk_accent_text(tinner or "")
                if parsed:
                    parsed["head"] = head
                    accents.append(parsed)
            pos = max(end, ap + 1)
        else:
            pos = gt + 1
    return {"key": key, "reading": reading, "orth": orth, "accents": accents}


def parse_daijisen_accents(txt):
    variants = []
    for part in re.split(r"／|/", txt):
        p = part.strip()
        if not p:
            continue
        if p.startswith("【複】") or "～" in p or "~" in p or "【連】" in p or "【文】" in p:
            continue
        variants.append(p)
    parsed = []
    for p in variants:
        flags = []
        for ch, name in (("△", "delta"), ("｛", "brace"), ("（", "round"), ("(", "round"), ("・", "dot")):
            if ch in p:
                flags.append(name)
        p_clean = re.sub(r"｛[^｝]*｝", "", p)
        p_clean = re.sub(r"（[^）]*）", "", p_clean)
        nuclei = []
        segs = p_clean.split("↓")
        for si in range(1, len(segs)):
            before = "".join(ch for ch in "↓".join(segs[:si]) if is_kana(ch) and ch not in "△○")
            nuclei.append(mora_count(before))
        if "○" in p_clean:
            if not nuclei:
                nuclei = [0]
            else:
                nuclei.append(0)
        kana_all = "".join(ch for ch in p_clean if is_kana(ch) and ch not in "△○")
        if not nuclei:
            flags.append("no_marker")
            parsed.append({"raw": p, "nucleus": None, "nuclei": [], "kana": norm_kana(kana_all), "flags": flags})
        else:
            parsed.append({"raw": p, "nucleus": nuclei[0], "nuclei": nuclei, "kana": norm_kana(kana_all), "flags": flags})
    return parsed


def parse_daijisen_entry(key, v):
    pos = 0
    while True:
        i = v.find('data-monokakido-tag="見出G"', pos)
        if i < 0:
            return None
        nxt = len(v)
        for stop in ('data-monokakido-tag="見出G"', 'data-monokakido-tag="解説G"'):
            t = v.find(stop, i + 20)
            if t >= 0:
                nxt = min(nxt, t)
        block = v[i:nxt]
        ap = block.find('data-monokakido-tag="MAccentAudioG"')
        if ap >= 0:
            break
        pos = i + 20
    hw_pos = block.find('data-monokakido-tag="headword"')
    reading_raw = ""
    orth = None
    if hw_pos >= 0:
        inner, _ = span_inner_at(block, hw_pos)
        reading_raw = strip_tags(inner or "").strip()
        h2 = block.find('data-monokakido-tag="headword"', hw_pos + 20)
        if 0 <= h2 < ap:
            inner2, _ = span_inner_at(block, h2)
            orth = strip_tags(inner2 or "").strip()
    ainner, _ = span_inner_at(block, ap)
    ainner = A_RE.sub("", ainner or "")
    txt = re.sub(r"\s+", " ", strip_tags(ainner)).strip()
    return {"key": key, "reading": reading_raw, "orth": orth,
            "accents": parse_daijisen_accents(txt)}


def parse_nhk_mdx(path):
    out = {}
    stats = collections.Counter()
    for kb, vb in MDX(path).items():
        v = vb.decode("utf-8", "replace")
        if 'data-monokakido-tag="accent_text"' not in v or v.startswith("@@@LINK"):
            continue
        if 'data-monokakido-tag="head-g"' not in v:
            continue
        k = kb.decode("utf-8", "replace")
        ent = parse_nhk_entry(k, v)
        if not ent or not ent["accents"]:
            stats["skip"] += 1
            continue
        out[k] = ent
        stats["entries"] += 1
    return out, stats


def parse_daijisen_mdx(path):
    out = {}
    stats = collections.Counter()
    for kb, vb in MDX(path).items():
        v = vb.decode("utf-8", "replace")
        if "MAccentAudioG" not in v or v.startswith("@@@LINK"):
            continue
        k = kb.decode("utf-8", "replace")
        if k.startswith("MONOKAKIDO:"):
            continue
        ent = parse_daijisen_entry(k, v)
        if not ent or not ent["accents"]:
            stats["skip"] += 1
            continue
        out[k] = ent
        stats["entries"] += 1
    return out, stats


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--nhk", default="", help="NHK 日本語発音アクセント新辞典 MDX path")
    ap.add_argument("--daijisen", default="", help="デジタル大辞泉 MDX path")
    ap.add_argument("--out", default="reports/accent_db.pkl", help="output pickle cache")
    ap.add_argument("--nhk-only", action="store_true")
    ap.add_argument("--daijisen-only", action="store_true")
    args = ap.parse_args(argv)
    t0 = time.time()
    db = {"nhk": {}, "dj": {}}
    if args.nhk and not args.daijisen_only:
        nhk, st = parse_nhk_mdx(args.nhk)
        db["nhk"] = nhk
        print("NHK parsed %d entries in %.1fs (%s)" % (len(nhk), time.time() - t0, dict(st)), flush=True)
    if args.daijisen and not args.nhk_only:
        t1 = time.time()
        dj, st = parse_daijisen_mdx(args.daijisen)
        db["dj"] = dj
        print("Daijisen parsed %d entries in %.1fs (%s)" % (len(dj), time.time() - t1, dict(st)), flush=True)
    with open(args.out, "wb") as f:
        pickle.dump(db, f)
    print("wrote %s (nhk=%d dj=%d)" % (args.out, len(db["nhk"]), len(db["dj"])))


if __name__ == "__main__":
    sys.exit(main())
