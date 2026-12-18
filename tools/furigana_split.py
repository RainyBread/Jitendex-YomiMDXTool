#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Split whole-headword ruby into aligned furigana segments.

Problem: the MDX headword is emitted as one ``<ruby>TERM<rt>READING</rt></ruby>``
bracket; when READING contains the kana that is also written in TERM
(okurigana/particles), that kana is redundantly annotated over the whole word.

Fix: remove base/reading parts that are identical, then align the remaining
reading to the corresponding base characters.

Priority:
  1. JmdictFurigana positional data (the same data Jitendex credits): exact
     (text, reading) lookup -> pieces such as [運(うん), が, 良(い), い].
  2. For entries not covered by JmdictFurigana, a small DP alignment that
     strips exactly matching kana and assigns the remaining reading to the
     remaining base chunks (only when the base contains kanji; pure-kana or
     katakana headwords are left unchanged).

Usage:
    python tools/furigana_split.py --demo
"""
import argparse
import html
import json
import re
import sys

KANJI_RE = re.compile(r"[㐀-䶿一-鿿豈-﫿]")
SYM = set("・･-－‐—–―〜~「」『』（）()［］[]【】、。，．.！？!?：:；;／/＼\\ 　")


def esc(s):
    return html.escape(s, quote=False)


def _to_hira(s):
    return "".join(chr(ord(c) - 0x60) if 0x30a1 <= ord(c) <= 0x30f6 else c for c in (s or ""))


class FuriganaSplitter:
    def __init__(self, jf_json_path=None):
        self.jf = {}
        if jf_json_path:
            with open(jf_json_path, encoding="utf-8-sig") as f:
                data = json.load(f)
            for e in data:
                text, reading, furs = e.get("text"), e.get("reading"), e.get("furigana")
                if not text or not reading or not isinstance(furs, list) or not furs:
                    continue
                # validate: pieces reconstruct text and the reading
                try:
                    t = "".join(p["ruby"] for p in furs)
                    r = "".join(p.get("rt", p["ruby"]) for p in furs)
                except (KeyError, TypeError):
                    continue
                if t != text:
                    continue
                if _to_hira(r) != _to_hira(reading):
                    continue
                self.jf.setdefault((text, reading), furs)

    # ------------------------------------------------------------------
    @staticmethod
    def render_pieces(pieces):
        parts = []
        for p in pieces:
            base = p["ruby"]
            rt = p.get("rt")
            if rt and rt != base:
                parts.append("<ruby>%s<rt>%s</rt></ruby>" % (esc(base), esc(rt)))
            else:
                parts.append(esc(base))
        return "".join(parts)

    def jf_pieces(self, base, reading):
        furs = self.jf.get((base, reading))
        if not furs:
            return None
        out = []
        for p in furs:
            base_p = p["ruby"]
            rt = p.get("rt")
            if rt and rt == base_p:
                rt = None
            out.append({"ruby": base_p, "rt": rt} if rt else {"ruby": base_p})
        return out

    # ------------------------------------------------------------------
    @staticmethod
    def dp_pieces(base, reading):
        """DP alignment stripped of exact-matching kana."""
        n, m = len(base), len(reading)
        NEG = -1e18
        dp = [[NEG] * (m + 1) for _ in range(n + 1)]
        dp[0][0] = 0.0
        prev = [[None] * (m + 1) for _ in range(n + 1)]
        for i in range(n + 1):
            for j in range(m + 1):
                cur = dp[i][j]
                if cur == NEG:
                    continue
                if i < n and j < m and base[i] == reading[j]:
                    sc = cur + 4 - 0.0001 * j
                    if sc > dp[i + 1][j + 1]:
                        dp[i + 1][j + 1] = sc
                        prev[i + 1][j + 1] = (i, j, "plain")
                if i < n and base[i] in SYM and base[i] != (reading[j] if j < m else None):
                    sc = cur + 0.5 - 0.0001 * j
                    if sc > dp[i + 1][j]:
                        dp[i + 1][j] = sc
                        prev[i + 1][j] = (i, j, "skip")
                if i < n:
                    for i2 in range(i + 1, n + 1):
                        for j2 in range(j + 1, m + 1):
                            sc = cur - 2.0 - 0.01 * ((i2 - i) + (j2 - j))
                            if sc > dp[i2][j2]:
                                dp[i2][j2] = sc
                                prev[i2][j2] = (i, j, "ruby")
        if dp[n][m] == NEG:
            return None
        ops = []
        i, j = n, m
        while (i, j) != (0, 0):
            pi, pj, act = prev[i][j]
            ops.append((act, base[pi:i], reading[pj:j]))
            i, j = pi, pj
        ops.reverse()
        pieces = []
        for act, b, r in ops:
            if act == "ruby":
                if r and b != r:
                    pieces.append({"ruby": b, "rt": r})
                else:
                    pieces.append({"ruby": b})
            else:
                # merge plain pieces
                if pieces and "rt" not in pieces[-1]:
                    pieces[-1]["ruby"] += b
                else:
                    pieces.append({"ruby": b})
        # merge adjacent plain pieces (ruby chunks stay separate)
        merged = []
        for p in pieces:
            if "rt" not in p and merged and "rt" not in merged[-1]:
                merged[-1]["ruby"] += p["ruby"]
            else:
                merged.append(dict(p))
        return merged

    def split(self, base, reading):
        """Return list of pieces [{ruby, rt?}] or None to keep original ruby."""
        if not base or not reading or base == reading:
            return None
        pieces = self.jf_pieces(base, reading)
        if pieces is not None:
            return pieces
        if not KANJI_RE.search(base):
            return None
        pieces = self.dp_pieces(base, reading)
        if pieces is None:
            return None
        # invariant check
        if "".join(p["ruby"] for p in pieces) != base:
            return None
        if _to_hira("".join(p.get("rt", p["ruby"]) for p in pieces)) != _to_hira(reading):
            return None
        return pieces

    def render(self, base, reading):
        """Return split HTML, or None when the original whole ruby should stay."""
        pieces = self.split(base, reading)
        if pieces is None:
            return None
        return self.render_pieces(pieces)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--jf", default="", help="JmdictFurigana.json path (optional)")
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args(argv)
    sp = FuriganaSplitter(args.jf or None)
    if args.demo:
        for base, reading in [
            ("ぼりぼり食べる", "ぼりぼりたべる"), ("運が良い", "うんがいい"),
            ("学生", "がくせい"), ("食べる", "たべる"), ("合い印", "あいいん"),
            ("相合い傘", "あいあいがさ"), ("高タンパク", "こうタンパク"),
            ("近所トラブル", "きんじょトラブル"), ("気を付ける", "きをつける"),
        ]:
            print(base, reading, "=>", sp.render(base, reading))
    return 0


if __name__ == "__main__":
    sys.exit(main())
