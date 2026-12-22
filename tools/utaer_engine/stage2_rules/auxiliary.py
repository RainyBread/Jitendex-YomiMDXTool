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
from stage2_rules.base import MorphList, Rule, RulePhase, parse_accent_value
from stage2_rules.particles import (
    F_RULE_FRONT_POS,
    TA_TE_SHORT,
    TA_TE_TARA,
    _front_unit_start,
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
        if unit is None or nuc <= 0:
            return False
        n1 = sum(morphs[k].mora_count for k in range(unit.start, i))
        return nuc == n1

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
        if unit is None or nuc <= 1:
            return False
        n1 = sum(morphs[k].mora_count for k in range(unit.start, i + 1))
        return nuc == n1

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


class NaiFamilyRule(Rule):
    """動詞・形容詞＋ない類（ない／ないで／なかった／なくて／なければ）。

    规则书依据：NHK Ⅲ-2 3.1「〜ない」（終止形）・3.2「〜ないで」「〜なかった」など、
    NHK Ⅲ-3 1.2（形容詞＋ない類）。

    - 動詞＋ない（終止形・連体形）：
      平板式動詞 → 全体平板（モラナイ━）；起伏式動詞 → 接合部に下降核（ノマ＼ナイ）。
      UniDic の 一段 M4@1（見る→見 を 0 型化）と F3@0 の組み合わせでは
      見ない・来ない が平板化するため、本规则が元のアクセント型で上書きする。
    - 動詞＋ないで／なかった／なくて／なければ：
      平板式動詞 → 付属語の第 1 拍に核（モラナ＼イデ・モラナ＼カッタ・モラナ＼クテ・
      モラナ＼ケレバ）；起伏式動詞 → 接合部に核（ノマ＼ナイデ・ノマ＼ナカッタ・
      ノマ＼ナクテ・ノマ＼ナケレバ）。
    - 形容詞＋ない類：
      平板式形容詞 → 接合部から 1 拍目（ナ）に核（アマクナ＼イ・アマクナ＼カッタ…）；
      起伏式形容詞 → 前部核を保持し、ない類を第 2 アクセント単位（ウ＼マク・ナ＼イ）。

    注意：前接が助動詞（〜させない・〜られない・〜たくない 等）の場合は従来の
    F 规则／助動詞规则に委ねる（用户确认済みの 知られない0・守らせない4 等を保存）。
    """

    rule_id = "R-AUX-NAI-FAMILY"
    name = "ない類接続（ない・ないで・なかった・なくて・なければ）"
    source_ref = ("NHK Ⅲ-2 3.1/3.2（ない／ないで・なかった・なくて・なければ）"
                  "＋NHK Ⅲ-3 1.2（形容詞＋ない類）")
    priority = 290
    phase = RulePhase.DERIVATION

    @staticmethod
    def _is_rising(token) -> bool:
        main, _ = parse_accent_value(token.accent_raw)
        if main is not None:
            return main > 0
        return bool(token.accent and token.accent > 0)

    @staticmethod
    def _tail_index(morphs: MorphList, i: int, surface: str) -> int | None:
        if i + 1 >= len(morphs):
            return None
        nxt = morphs[i + 1]
        if nxt.claimed or nxt.accent is not None:
            return None
        if surface == "なかっ":
            if nxt.morph in ("た", "だ") and nxt.pos_head == "助動詞":
                return i + 1
        elif surface == "なけれ":
            if nxt.morph == "ば" and nxt.pos_head == "助詞":
                return i + 1
        elif surface == "なく":
            if nxt.morph in ("て", "で") and nxt.pos_head in ("助詞", "助動詞"):
                return i + 1
        elif surface in ("ない", "無い"):
            if nxt.morph == "で" and nxt.pos_head in ("助詞", "助動詞"):
                return i + 1
        return None

    def match(self, morphs: MorphList, i: int) -> bool:
        if i <= 0:
            return False
        morph = morphs[i]
        if morph.claimed or morph.accent is not None:
            return False
        if morph.lemma not in ("ない", "無い"):
            return False
        if morph.pos_head not in ("助動詞", "形容詞"):
            return False
        prev = morphs[i - 1]
        if prev.pos_head not in ("動詞", "形容詞"):
            return False
        if prev.accent is None:
            return False
        if morph.morph in ("なかっ", "なけれ", "なく"):
            return self._tail_index(morphs, i, morph.morph) is not None
        return morph.morph in ("ない", "無い")

    def apply(self, morphs: MorphList, i: int) -> None:
        morph = morphs[i]
        surface = morph.morph
        tail_i = self._tail_index(morphs, i, surface)
        end = tail_i if tail_i is not None else i
        prev = morphs[i - 1]
        unit_start = _front_unit_start(morphs, i)
        front_morae = sum(morphs[k].mora_count for k in range(unit_start, i))
        rising = self._is_rising(prev)
        is_adj = prev.pos_head == "形容詞"
        terminal_only = surface in ("ない", "無い") and tail_i is None

        if is_adj and rising:
            # 起伏式形容詞：前部核保持、ない類は第2単位（第1拍に核）
            morph.accent = 1
            morph.new_unit = True
            morph.derived_by = self.rule_id
            if tail_i is not None:
                tail = morphs[tail_i]
                tail.accent = 0
                tail.claimed = True
                tail.derived_by = self.rule_id
            logic = (
                f"起伏式形容詞「{prev.morph}」＋「{morph.morph}」：前部核保持、"
                "ない類を第2アクセント単位（NHK Ⅲ-3 1.2 ウ＼マク・ナ＼イ）"
            )
            result = (
                morphs.render_range(unit_start, i - 1)
                + "・" + morphs.render_range(i, end)
            )
            morphs.add_report(self, (unit_start, end), logic, result)
            return

        if not rising:
            total = 0 if (terminal_only and not is_adj) else front_morae + 1
            form = "全体平板（モラナイ━）" if total == 0 else (
                f"N1 + 1（{front_morae} + 1 = {total}；付属語第1拍に核）"
            )
        else:
            total = front_morae
            form = f"N1（{total}；接合部に核）"
        _place_unit_total(morphs, unit_start, end, total)
        for k in range(unit_start, end):
            morphs[k].join_next = True
        if tail_i is not None:
            morphs[tail_i].claimed = True
        for k in range(unit_start, end + 1):
            morphs[k].derived_by = self.rule_id
        logic = (
            f"{'起伏式' if rising else '平板式'}{'形容詞' if is_adj else '動詞'}"
            f"「{prev.morph}」＋「{morph.morph}」→ NHK Ⅲ-2 3.1/3.2・Ⅲ-3 1.2："
            f"文節型 = {form}"
        )
        morphs.add_report(self, (unit_start, end), logic,
                          morphs.render_range(unit_start, end))


class NasaiRule(Rule):
    """なさい（動詞連用形接続）＝付属語決定型 〜ナサ＼イ。

    规则书依据：NHK Ⅲ-2 4.1 付属語決定型「なさい［〜ナサ＼イ］」、Ⅲ-2 1.
    活用形一覧表（動詞の連用形に付く）；新明解アクセント辞典 第2版
    法則92 注③（お帰りなさい オカエリナサ＼イ）および見出し
    御休みなさい オヤスミナサ＼イ／ごめんなさい ゴメンナサ＼イ。
    用户确认（2026-12-22）：食べなさい は LHHHL。

    UniDic は なさい を「為さる・命令形」の動詞 token として切り出すため、
    通常の F 规则では別単位・別核になっていた。連用形（または お/ご＋連用形、
    定型化した ごめん／ご覧 など）に後接する場合は、前部のアクセントを消し、
    なさい 自身の核（〜ナサ＼イ）のみを残して 1 アクセント単位にまとめる。
    """

    rule_id = "R-AUX-NASAI"
    name = "なさい接続（付属語決定型 〜ナサ＼イ）"
    source_ref = ("NHK Ⅲ-2 4.1 付属語決定型（なさい［〜ナサ＼イ］）"
                  "＋新明解アクセント辞典 法則92 注③・見出し 御休みなさい/ごめんなさい"
                  "＋用户确认（食べなさい LHHHL）")
    priority = 290
    phase = RulePhase.DERIVATION

    def match(self, morphs: MorphList, i: int) -> bool:
        if i <= 0:
            return False
        morph = morphs[i]
        if morph.claimed or morph.accent is not None:
            return False
        if morph.morph != "なさい":
            return False
        if morph.pos_head not in ("動詞", "助動詞"):
            return False
        # 命令形の「なさい」のみ。なさる連用形（なさい＋ます：いかがなさいますか）は除外。
        if morph.conj_form != "命令形":
            return False
        prev = morphs[i - 1]
        if prev.is_symbol or prev.is_boundary or prev.accent is None:
            return False
        if prev.pos_head in ("補助記号", "記号", "空白"):
            return False
        return True

    def apply(self, morphs: MorphList, i: int) -> None:
        morph = morphs[i]
        unit_start = _front_unit_start(morphs, i)
        # 使役・受身助動詞などの連用形（運ばせ＋なさい・食べさせ＋なさい）は
        # さらに前の動詞・形容詞までを前部単位に含める。
        while (unit_start > 0
               and morphs[unit_start].pos_head == "助動詞"):
            prev_idx = unit_start - 1
            prev_tok = morphs[prev_idx]
            if (prev_tok.is_symbol or prev_tok.is_boundary
                    or prev_tok.pos_head not in ("動詞", "形容詞", "形状詞", "助動詞", "名詞")):
                break
            unit_start = prev_idx
            while unit_start > 0 and morphs[unit_start - 1].join_next:
                unit_start -= 1
        # 助詞・助動詞単独（誤品詞の「しなさい」「でなさい」等）は前の単位から切り離す。
        if unit_start == i - 1 and morphs[unit_start].pos_head in ("助詞", "助動詞"):
            morphs[unit_start].new_unit = True
        stem_morae = sum(morphs[k].mora_count for k in range(unit_start, i))
        total = stem_morae + 2          # なさい 内在アクセント 2（ナサ＼イ）
        _place_unit_total(morphs, unit_start, i, total)
        for k in range(unit_start, i):
            morphs[k].join_next = True
        morph.claimed = True
        for k in range(unit_start, i + 1):
            morphs[k].derived_by = self.rule_id
        logic = (
            f"連用形「{morphs[i - 1].morph}」＋なさい → NHK Ⅲ-2 4.1 付属語決定型"
            f"（〜ナサ＼イ）：前部核消失、文節型 = 前部 {stem_morae} 拍 + 2 = {total}"
        )
        morphs.add_report(self, (unit_start, i), logic,
                          morphs.render_range(unit_start, i))


class NikuiYasuiRule(Rule):
    """接尾辞 にくい・やすい（動詞連用形接続）＝付属語決定型。

    NHK Ⅲ-2 4.1 付属語決定型「にくい［〜ニク＼イ］」「やすい［〜ヤス＼イ］」。
    前部動詞の核を消し、接尾辞自身の核（2 拍目）を残して 1 単位にする
    （食べにくい タベニク＼イ、飲みやすい ノミヤス＼イ）。
    """

    rule_id = "R-AUX-NIKUI-YASUI"
    name = "にくい・やすい接続（付属語決定型）"
    source_ref = "NHK Ⅲ-2 4.1 付属語決定型（にくい［〜ニク＼イ］・やすい［〜ヤス＼イ］）"
    priority = 210
    phase = RulePhase.DERIVATION

    def match(self, morphs: MorphList, i: int) -> bool:
        if i <= 0:
            return False
        morph = morphs[i]
        if morph.claimed or morph.accent is not None:
            return False
        if morph.pos_head != "接尾辞":
            return False
        if mora_util.strip_brackets(morph.pron) not in ("ニクイ", "ヤスイ"):
            return False
        prev = morphs[i - 1]
        if prev.pos_head != "動詞" or prev.accent is None:
            return False
        return "連用形" in (prev.conj_form or "")

    def apply(self, morphs: MorphList, i: int) -> None:
        morph = morphs[i]
        unit_start = _front_unit_start(morphs, i)
        front_morae = sum(morphs[k].mora_count for k in range(unit_start, i))
        main, _ = parse_accent_value(morph.accent_raw)
        suffix_accent = int(main) if main and main > 0 else 2
        total = front_morae + suffix_accent
        _place_unit_total(morphs, unit_start, i, total)
        for k in range(unit_start, i):
            morphs[k].join_next = True
        for k in range(unit_start, i + 1):
            morphs[k].derived_by = self.rule_id
        logic = (
            f"動詞連用形「{morphs[i - 1].morph}」＋「{morph.morph}」→ "
            f"NHK Ⅲ-2 4.1 付属語決定型：前部核消失、文節型 = {front_morae} + "
            f"{suffix_accent} = {total}"
        )
        morphs.add_report(self, (unit_start, i), logic,
                          morphs.render_range(unit_start, i))


class SouDaConjectureRule(Rule):
    """そうだ（推量）＝式保存型（〜ソーダ）。

    NHK Ⅲ-2 2.・Ⅲ-3 2.：平板式前部 → 全体平板（モリソーダ━／アマソーダ━）、
    起伏式前部 → 前部核を消し、付属語の第 1 拍（そ）の直後に下降核
    （ノミソ＼ーダ／ウマソ＼ーダ）。

    UniDic は 推量 そう を 形状詞-助動詞語幹（lemma そう-様態）として独立単位
    扱いにするため、伝聞 そうだ（ソ＼ーダ）と同じ位置に核が残っていた。
    推量は前接が動詞連用形・形容詞語幹（・形状詞語幹）の場合に限られる。
    """

    rule_id = "R-AUX-SOUYOU"
    name = "そうだ（推量）・式保存型"
    source_ref = ("NHK Ⅲ-2 2. 式保存型（そうだ（推量）［〜ソーダ］）"
                  "＋NHK Ⅲ-3 2.（形容詞＋そうだ（推量））")
    priority = 290
    phase = RulePhase.DERIVATION

    def match(self, morphs: MorphList, i: int) -> bool:
        if i <= 0:
            return False
        morph = morphs[i]
        if morph.claimed or morph.accent is not None:
            return False
        if morph.morph != "そう" or "そう-様態" not in (morph.lemma or ""):
            return False
        prev = morphs[i - 1]
        if prev.accent is None:
            return False
        # 伝聞 そうだ は前接が終止形・連体形；推量は連用形・語幹
        if "連用形" in (prev.conj_form or "") or "語幹" in (prev.conj_form or ""):
            return True
        if prev.pos_head == "形状詞":
            return True
        if prev.pos_head == "名詞" and "形状詞可能" in (prev.pos or ""):
            return True
        return False

    def apply(self, morphs: MorphList, i: int) -> None:
        morph = morphs[i]
        prev = morphs[i - 1]
        unit_start = _front_unit_start(morphs, i)
        front_morae = sum(morphs[k].mora_count for k in range(unit_start, i))
        main, _ = parse_accent_value(prev.accent_raw)
        rising = (main > 0) if main is not None else bool(prev.accent and prev.accent > 0)
        total = (front_morae + 1) if rising else 0
        _place_unit_total(morphs, unit_start, i, total)
        for k in range(unit_start, i):
            morphs[k].join_next = True
        for k in range(unit_start, i + 1):
            morphs[k].derived_by = self.rule_id
        logic = (
            f"{'起伏式' if rising else '平板式'}前部「{prev.morph}」＋そうだ（推量）→ "
            f"NHK 式保存型：文節型 = {total}"
            + ("（ソ＼ー；前部核消失）" if rising else "（全体平板 ソーダ━）")
        )
        morphs.add_report(self, (unit_start, i), logic,
                          morphs.render_range(unit_start, i))


class TaFamilyRule(Rule):
    """たい活用形（たかった・たくて・たければ）＝付属語決定型。

    NHK Ⅲ-2 4.1 付属語決定型：
      たかった［〜タ＼カッタ］・たくて［〜タ＼クテ］・たければ［〜タ＼ケレバ］。
    前部（動詞連用形）の核を消し、付属語の第 1 拍「た」の直後に核を置く
    （文節型 = 前部モーラ数 + 1）。UniDic の M2@2（たかっ・たけれ）が
    平板式動詞・見る等で核を落としていたのを NHK 表に合わせて上書きする。
    なお 食べたくない 等の「たく＋ない」は別規則（形容詞型ない類）に委ね、
    ここでは たく＋て のみを扱う。
    """

    rule_id = "R-AUX-TA-FAMILY"
    name = "たい活用形（たかった・たくて・たければ）"
    source_ref = ("NHK Ⅲ-2 4.1 付属語決定型（たかった［〜タ＼カッタ］・"
                  "たくて［〜タ＼クテ］・たければ［〜タ＼ケレバ］）")
    priority = 290
    phase = RulePhase.DERIVATION

    @staticmethod
    def _tail_index(morphs: MorphList, i: int, surface: str) -> int | None:
        if i + 1 >= len(morphs):
            return None
        nxt = morphs[i + 1]
        if nxt.claimed or nxt.accent is not None:
            return None
        if surface == "たかっ":
            if nxt.morph in ("た", "だ") and nxt.pos_head == "助動詞":
                return i + 1
        elif surface == "たけれ":
            if nxt.morph == "ば" and nxt.pos_head == "助詞":
                return i + 1
        elif surface == "たく":
            if nxt.morph in ("て", "で") and nxt.pos_head in ("助詞", "助動詞"):
                return i + 1
        return None

    def match(self, morphs: MorphList, i: int) -> bool:
        if i <= 0:
            return False
        morph = morphs[i]
        if morph.claimed or morph.accent is not None:
            return False
        if morph.lemma != "たい" or morph.pos_head != "助動詞":
            return False
        if morph.morph not in ("たかっ", "たけれ", "たく"):
            return False
        prev = morphs[i - 1]
        if prev.pos_head not in ("動詞", "形容詞", "形状詞") or prev.accent is None:
            return False
        return self._tail_index(morphs, i, morph.morph) is not None

    def apply(self, morphs: MorphList, i: int) -> None:
        morph = morphs[i]
        tail_i = self._tail_index(morphs, i, morph.morph)
        end = tail_i if tail_i is not None else i
        unit_start = _front_unit_start(morphs, i)
        front_morae = sum(morphs[k].mora_count for k in range(unit_start, i))
        total = front_morae + 1
        _place_unit_total(morphs, unit_start, end, total)
        for k in range(unit_start, end):
            morphs[k].join_next = True
        if tail_i is not None:
            morphs[tail_i].claimed = True
        for k in range(unit_start, end + 1):
            morphs[k].derived_by = self.rule_id
        logic = (
            f"連用形「{morphs[i - 1].morph}」＋「{morph.morph}{morphs[tail_i].morph if tail_i is not None else ''}」"
            f"→ NHK Ⅲ-2 4.1 付属語決定型：前部核消失、文節型 = "
            f"{front_morae} + 1 = {total}"
        )
        morphs.add_report(self, (unit_start, end), logic,
                          morphs.render_range(unit_start, end))


class SugiruRule(Rule):
    """形容詞語幹＋すぎる（付属語決定型 〜スギ＼ル）。

    NHK Ⅲ-3 3.：形容詞部分のアクセントが消え、すぎる自身のアクセント
    （〜スギ＼ル：結合全体で前部モーラ数 + 2）が生きる。
    例：甘すぎる アマスギ＼ル、うますぎる ウマスギ＼ル、高すぎる タカスギ＼ル。
    """

    rule_id = "R-AUX-SUGIRU"
    name = "形容詞語幹＋すぎる（付属語決定型）"
    source_ref = "NHK Ⅲ-3 3. 付属語決定型（すぎる［〜スギ＼ル］）"
    priority = 290
    phase = RulePhase.DERIVATION

    def match(self, morphs: MorphList, i: int) -> bool:
        if i <= 0:
            return False
        morph = morphs[i]
        if morph.claimed or morph.accent is not None:
            return False
        if morph.morph != "すぎる" or morph.lemma != "過ぎる":
            return False
        if morph.pos_head != "動詞":
            return False
        prev = morphs[i - 1]
        if prev.pos_head != "形容詞" or prev.accent is None:
            return False
        return "語幹" in (prev.conj_form or "")

    def apply(self, morphs: MorphList, i: int) -> None:
        morph = morphs[i]
        unit_start = _front_unit_start(morphs, i)
        front_morae = sum(morphs[k].mora_count for k in range(unit_start, i))
        total = front_morae + 2
        _place_unit_total(morphs, unit_start, i, total)
        for k in range(unit_start, i):
            morphs[k].join_next = True
        for k in range(unit_start, i + 1):
            morphs[k].derived_by = self.rule_id
        logic = (
            f"形容詞語幹「{morphs[i - 1].morph}」＋すぎる → NHK Ⅲ-3 3. 付属語決定型"
            f"（〜スギ＼ル）：前部核消失、文節型 = {front_morae} + 2 = {total}"
        )
        morphs.add_report(self, (unit_start, i), logic,
                          morphs.render_range(unit_start, i))

class SuffixTachiRule(Rule):
    """接尾辞「たち／達」：前部が平板式なら接合部（前部末）に下降点を挿入。

    用户确认（2026-12-22）：「たち」が接尾辞のとき、前部が平板語なら
    わたし↓たち のように下降点を立てる（NHK わたしたち ワタシ＼タチ[3]、
    こどもたち コドモ＼タチ[3] と同型）。前部が起伏式なら前部の核を保持し、
    新たな核は追加しない（丸田さんたち → マルタ＼サンタチ 等）。

    UniDic は「たち」を接尾辞 C3 とし、単純な名詞＋たちは R-COMPOUND-C3 で
    前部末核が入るが、代名詞（わたし／あなた等）や連体詞修飾・既に accent が
    確定した前部では C 規則が働かず、平板のまま残ることがある。本規則は
    それらを補完する。
    """

    rule_id = "R-SUF-TACHI"
    name = "接尾辞たち・前部平板時の下降点"
    source_ref = ("用户确认（2026-12-22：たち接尾辞、前部平板なら わたし↓たち）"
                  "＋NHK わたしたち ワタシ＼タチ[3]／こどもたち コドモ＼タチ[3]")
    priority = 240
    phase = RulePhase.DERIVATION

    def match(self, morphs: MorphList, i: int) -> bool:
        if i <= 0:
            return False
        morph = morphs[i]
        if morph.claimed or morph.accent is not None:
            return False
        if morph.pos_head != "接尾辞":
            return False
        if morph.lemma != "達" and morph.morph not in ("たち", "達"):
            return False
        if mora_util.strip_brackets(morph.pron) != "タチ":
            return False
        prev = morphs[i - 1]
        if prev.is_symbol or prev.pos_head not in ("名詞", "代名詞", "接尾辞"):
            return False
        if prev.mora_count <= 0 or prev.accent is None:
            return False
        _start, n1, nucleus = _front_unit_stats(morphs, i)
        if nucleus != 0:
            return False
        return n1 > 0

    def apply(self, morphs: MorphList, i: int) -> None:
        morph = morphs[i]
        prev = morphs[i - 1]
        start, n1, _nucleus = _front_unit_stats(morphs, i)
        prev.accent = prev.mora_count
        morph.accent = 0
        prev.derived_by = morph.derived_by = self.rule_id
        logic = (
            f"接尾辞「{morph.morph}」（〜タチ）の前部（{n1}拍）が平板式 → "
            "用户确认（2026-12-22）により前部末尾に下降点を挿入"
            "（例 わたし↓たち；前部が起伏式なら既存核を保持）"
        )
        morphs.add_report(self, (start, i), logic,
                          morphs.render_range(start, i))

class AuxPassiveRule(Rule):
    """受身（れる・られる）：原形の平板/起伏を保存し、起伏式は総拍数−1へ。

    用户确认（2026-12-22）：動詞受身形は原形が平板なら平板、起伏式なら非平板。
    例：見る① → 見られる みられ＼る③（4拍−1）、見られ みら＼れ②（3拍−1）、
    見られて みら＼れて②。食べる② → 食べられる④・食べられ③・食べられて③。
    来る① → 来られる③・来られ②・来られて②。着る⓪ → 着られる━（平板）。

    UniDic F3 は前部1拍語（見る 等）で M4 により前部核が消えると平板化し、
    カ変 来る は前部尾高として核を保持するため誤る。本规则在 R-PART-KIFUKU
    より前に受身形を直接定式化する。連用形（られ/れ）は既存の
    R-AUX-RENYO / R-AUX-TA-TE の核前移に合わせ、あらかじめ「語幹末＝総拍数」に
    置く（これらの规则が −1 する）。サ変名詞＋さ＋れる は R-PART-KIFUKU の
    F3 分岐で名詞核保持するため対象外。
    """

    rule_id = "R-AUX-PASSIVE"
    name = "受身形れる・られる（原形の平板/起伏保存）"
    source_ref = ("用户确认（2026-12-22：見られる3・見られ2・見られて2）"
                  "＋NHK Ⅲ-2 2. 式保存型（れる・られる）")
    priority = 215
    phase = RulePhase.DERIVATION

    def match(self, morphs: MorphList, i: int) -> bool:
        if i <= 0:
            return False
        morph = morphs[i]
        if morph.claimed or morph.accent is not None:
            return False
        if morph.pos_head != "助動詞" or morph.lemma not in ("れる", "られる"):
            return False
        prev = morphs[i - 1]
        if prev.pos_head != "動詞" or prev.accent is None:
            return False
        # サ変名詞＋さ＋れる/られる は F3 の名詞核保持分岐へ
        if (i >= 2 and mora_util.strip_brackets(prev.pron) == "サ"
                and morphs[i - 2].pos_head == "名詞"):
            return False
        main, _ = parse_accent_value(prev.accent_raw)
        if main is None:
            return False
        return True

    def apply(self, morphs: MorphList, i: int) -> None:
        morph = morphs[i]
        prev = morphs[i - 1]
        unit_start, n_front, _nuc = _front_unit_stats(morphs, i)
        base_main, _ = parse_accent_value(prev.accent_raw)
        pron = mora_util.strip_brackets(morph.pron)
        aux_m = morph.mora_count
        full_form = pron.endswith("ル")
        if base_main == 0:
            total = 0
            why = "原形が平板式 → 全体平板（式保存）"
        else:
            if full_form:
                total = n_front + aux_m - 1
                why = f"原形が起伏式 → 終止/連体形 総拍数−1（{n_front}+{aux_m}−1={total}）"
            else:
                total = n_front + aux_m
                why = (f"原形が起伏式 → 連用形は語幹末＝総拍数（{n_front}+{aux_m}）"
                       "に置き、て/た・句尾規則で−1")
        _place_unit_total(morphs, unit_start, i, total)
        prev.derived_by = morph.derived_by = self.rule_id
        logic = (
            f"動詞「{prev.morph}」＋受身「{morph.morph}」：{why}"
            "（用户确认：見られる3・見られ2・見られて2）"
        )
        morphs.add_report(self, (unit_start, i), logic,
                          morphs.render_range(unit_start, i))

