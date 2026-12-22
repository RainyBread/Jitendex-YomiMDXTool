"""助動詞「ず」および受身・使役助動詞の活用接続規則。

规则依据：
- **NHK Ⅲ-2 3.「〜ない」の類**（「ない」は平板式動詞に付くと全体平板、起伏式動詞では
  動詞部分の核を保つ）＋ユーザー確認（2026-12-22）：
  「ず的音调型与ない相同，而知る0、知られる0、知られない0，因此知られず0」。
  UniDic が ず に付ける F4@0 は、平板前部の核を付属語へ移してしまうため、
  ない（F3@0 相当）と同じ接続式に補正する。
- **NHK Ⅲ-2 活用形一覧表**（一段動詞 食べる タベ＼ル → タ＼ベ／タ＼ベテ／タ＼ベタ）：
  受身・使役の助動詞 れる・られる・せる・させる は下一段型に活用するため、
  て・た・たら・たり 接続では核を 1 拍前へ移す。例：魅せられる ミセラレ＼ル →
  魅せられた ミセラ＼レタ（ユーザー確認：魅せられたは魅せるの受身＋過去）；
  守らせる マモラセ＼ル → 守らせて マモラ＼セテ／守らせ マモラ＼セ
  （ユーザー確認：まもらせて3、まもらせ3、まもらせない4）。
- 句尾連用形（中止法）の せる/させる/れる/られる は、て形と同じく核を 1 拍前へ
  移す。ただし「ない」が続く場合は NHK Ⅲ-2 3.1 により元のアクセント型を保つ
  （守らせない 4 型）。
"""
from __future__ import annotations

import mora_util
from stage2_rules.base import MorphList, Rule, RulePhase
from stage2_rules.particles import (
    F_RULE_FRONT_POS,
    TA_TE_SHORT,
    TA_TE_TARA,
    _front_unit_stats,
    _place_unit_total,
)

#: 下一段型に活用する助動詞（受身・使役）
AUX_LEMMAS: frozenset[str] = frozenset({"れる", "られる", "せる", "させる"})
TA_TE_ALL: frozenset[str] = TA_TE_SHORT | TA_TE_TARA


def _find_unit(morphs: MorphList, i: int):
    from stage2_rules.multi_unit import compute_units
    for u in compute_units(morphs):
        if u.start <= i <= u.end:
            return u
    return None


def _nucleus(morphs: MorphList, unit, end_idx: int | None = None) -> int:
    """Return 1-based nucleus position in ``unit`` from token accents."""
    if unit is None:
        return 0
    end = unit.end if end_idx is None else min(unit.end, end_idx)
    off = 0
    nuc = 0
    for k in range(unit.start, end + 1):
        t = morphs[k]
        mc = t.mora_count or len(mora_util.split_moras(t.pron or ""))
        acc = t.accent or 0
        if acc > 0 and nuc == 0:
            nuc = off + min(acc, mc)
        off += mc
    return nuc


class PartZuRule(Rule):
    """助動詞「ず」：ない（F3@0）と同じ接続型で核を扱う。"""

    rule_id = "R-PART-ZU"
    name = "助動詞ず・ない類接続"
    source_ref = "NHK Ⅲ-2 3.「〜ない」の類＋ユーザー確認（ず は ない と同型）"
    priority = 206
    phase = RulePhase.DERIVATION

    def match(self, morphs: MorphList, i: int) -> bool:
        if i <= 0:
            return False
        morph = morphs[i]
        if morph.accent is not None or morph.claimed:
            return False
        if morph.pos_head != "助動詞" or morph.lemma != "ず":
            return False
        front = morphs[i - 1]
        if front.accent is None or front.pos_head not in F_RULE_FRONT_POS:
            return False
        return True

    def apply(self, morphs: MorphList, i: int) -> None:
        morph = morphs[i]
        unit_start, n1, nucleus = _front_unit_stats(morphs, i)
        if nucleus == 0:
            morph.accent = 0
            logic = "「ず」は「ない」と同じ接続型：前部 0 型 → 全体保持（平板）"
        elif n1 > 0 and nucleus == n1:
            morph.accent = 0
            logic = "「ず」は「ない」と同じ接続型：尾高前部の核を保持、「ず」は置平"
        else:
            _place_unit_total(morphs, unit_start, i, n1)
            logic = (
                f"「ず」は「ない」と同じ接続型：前部起伏式 → 文節型 = N1 "
                f"（{n1}）で接合部に核を保持"
            )
        morph.derived_by = self.rule_id
        morphs.add_report(self, (unit_start, i), logic,
                          morphs.render_range(unit_start, i))


class AuxTaTeShiftRule(Rule):
    """受身・使役助動詞＋て/た/たら/たり：一段型の核前移（−1 拍）。"""

    rule_id = "R-AUX-TA-TE"
    name = "受身・使役助動詞のて/た接続（核前移）"
    source_ref = "NHK Ⅲ-2 活用形一覧表（一段型 た/て 核前移）＋ユーザー確認"
    priority = 207
    phase = RulePhase.DERIVATION

    def match(self, morphs: MorphList, i: int) -> bool:
        if i <= 0:
            return False
        morph = morphs[i]
        if morph.accent is not None or morph.claimed:
            return False
        if morph.pos_head not in ("助詞", "助動詞"):
            return False
        if mora_util.strip_brackets(morph.pron) not in TA_TE_ALL:
            return False
        front = morphs[i - 1]
        if front.pos_head != "助動詞" or front.lemma not in AUX_LEMMAS:
            return False
        if front.accent is None:
            return False
        unit = _find_unit(morphs, i)
        nuc = _nucleus(morphs, unit, end_idx=i - 1)
        return nuc > 0

    def apply(self, morphs: MorphList, i: int) -> None:
        morph = morphs[i]
        front = morphs[i - 1]
        unit = _find_unit(morphs, i)
        nuc = _nucleus(morphs, unit, end_idx=i - 1)
        new_nuc = max(1, nuc - 1)
        start = unit.start if unit is not None else i - 1
        _place_unit_total(morphs, start, i - 1, new_nuc)
        morph.accent = 0
        morph.derived_by = self.rule_id
        front.derived_by = self.rule_id
        logic = (
            f"助動詞「{front.lemma}」＋「{morph.morph}」：下一段型のた/て接続により"
            f"核を1拍前へ（{nuc}→{new_nuc}）"
        )
        morphs.add_report(self, (start, i), logic, morphs.render_range(start, i))


class AuxContinuativeShiftRule(Rule):
    """句尾連用形（中止法）の受身・使役助動詞：核を 1 拍前へ移す。

    例：守らせる 4 型 → 守らせ 3 型、魅せられる 4 型 → 魅せられ 3 型。
    句尾（文末/読点・句点等の記号直前）の形のみを対象とし、
    「ない」等が続く場合は NHK Ⅲ-2 3.1 の保護（元の型）に委ねる。
    """

    rule_id = "R-AUX-RENYO"
    name = "句尾連用形・受身/使役助動詞の核前移"
    source_ref = "NHK Ⅲ-2 活用形一覧表（中止法 タ＼ベ）＋ユーザー確認（まもらせ3）"
    priority = 970
    phase = RulePhase.VALIDATION

    def match(self, morphs: MorphList, i: int) -> bool:
        morph = morphs[i]
        if morph.derived_by == self.rule_id:
            return False
        if morph.pos_head != "助動詞" or morph.lemma not in AUX_LEMMAS:
            return False
        if "連用形" not in (morph.conj_form or ""):
            return False
        nxt = morphs[i + 1] if i + 1 < len(morphs) else None
        if nxt is not None and not (nxt.is_symbol or nxt.is_boundary):
            return False
        if morph.accent is None:
            return False
        unit = _find_unit(morphs, i)
        nuc = _nucleus(morphs, unit, end_idx=i)
        return nuc > 1

    def apply(self, morphs: MorphList, i: int) -> None:
        morph = morphs[i]
        unit = _find_unit(morphs, i)
        nuc = _nucleus(morphs, unit, end_idx=i)
        new_nuc = nuc - 1
        start = unit.start if unit is not None else i
        _place_unit_total(morphs, start, i, new_nuc)
        morph.derived_by = self.rule_id
        logic = (
            f"句尾連用形の助動詞「{morph.lemma}」：中止法の一段型アクセントにより"
            f"核を1拍前へ（{nuc}→{new_nuc}；例 マモラセ＼ル→マモラ＼セ）"
        )
        morphs.add_report(self, (start, i), logic, morphs.render_range(start, i))
