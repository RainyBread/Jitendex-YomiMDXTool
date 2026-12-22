"""付属語連続による下がり目の挿入（NHK Ⅲ-1 1.1※／Ⅲ-2※／Ⅲ-3※）。

规则书依据（Utaer-Doc/NHK）：
- **NHK Ⅲ-1 1.1 注記**：「一般に，付属語にさらに付属語が連なるときには，
  『下がり目』をはさむ。」例：サケダケ━ ⇒ サケダケ＼ダ（酒だけだ）、
  サケカラ━ ⇒ サケカラ＼ワ（酒からは）。
- 同趣旨を NHK Ⅲ-2 / Ⅲ-3 の注記も明記（モルダケ━ ⇒ モルダケ＼ダ 等）。
- ただし、既に下がり目を持つ句節では二次的な下がり目を追加しない
  （ユーザー指示「すでに下降した句節は再下降しない」；例：マ＼エ＋ニ＋ハ →
  マ＼エニハ。NHK Ⅲ全般 4. の「1 単位内の下がり目は 1 か所」とも整合）。

対象は同一アクセント単位内で、前接付属語（助詞・助動詞）の直後にさらに
付属語（助詞・助動詞）が続く位置。付属語連鎖の先頭付属語（P1）の末尾に
下がり目を置く。単位内の既存核（内容語の核、P1/P2 の核、尾高核など）が
ある場合は挿入しない。
"""

from __future__ import annotations

from stage2_rules.base import MorphList, Rule, RulePhase
from stage2_rules.multi_unit import compute_units


def _is_particle_or_aux(morph) -> bool:
    return (morph.pos_head in ("助詞", "助動詞"))


class ParticleChainDownstepRule(Rule):
    """助詞・助動詞連鎖の下がり目挿入（NHK Ⅲ-1 1.1※）。"""

    rule_id = "R-PART-CHAIN-DOWNSTEP"
    name = "付属語連鎖の下がり目挿入"
    source_ref = "NHK Ⅲ-1 1.1※（付属語にさらに付属語が連なるとき下がり目をはさむ）"
    priority = 960                       # 校验遍；低于核合法性(1000)
    phase = RulePhase.VALIDATION

    def match(self, morphs: MorphList, i: int) -> bool:
        if i <= 0:
            return False
        cur = morphs[i]
        prev = morphs[i - 1]
        # NHK Ⅲ-1 1.1※ 的对象是「付属語にさらに付属語」中的助詞连链；
        # 動詞活用語尾としての助動詞链（れる/られる＋ない/て/た/ず、せる＋ない 等）は
        # NHK Ⅲ-2 の各接続規則（R-PART-KIFUKU / R-AUX-TA-TE / R-AUX-RENYO /
        # R-PART-ZU）が扱うため、ここでは前接が助詞の場合に限定する。
        if not _is_particle_or_aux(cur):
            return False
        if prev.pos_head == "助詞":
            pass
        elif (prev.pos_head == "助動詞"
              and prev.lemma == "だ"
              and cur.pos_head == "助詞"):
            # 助動詞「だ」連体形「な」＋の（終助詞/準体助詞）等：
            # 用户确认 2026-12-22「反対なの → な↓の（助詞/助動詞连续则中间下降）」
            pass
        else:
            return False
        if "終助詞" in cur.pos:
            # ユーザー確認（2026-12-22）：助動詞だ＋終助詞の（反対なの→な↓の）は
            # 助詞/助動詞連続として下降を挿入する。それ以外の文末終助詞は従来どおり対象外。
            if not (prev.pos_head == "助動詞" and prev.lemma == "だ"
                    and cur.pos_head == "助詞" and cur.morph == "の"):
                return False
        # 注：prev/cur が R-AUTH-WHOLEWORD 等で claimed でも、付属語にさらに
        # 付属語が付く場合は NHK Ⅲ-1 1.1※ の下がり目挿入を適用する
        # （例：これから[0]＋は → コレカラ＼ワ）。
        # 同一アクセント単位に属すること（compute_units は flags のみを参照）
        units = compute_units(morphs)
        unit = None
        for u in units:
            if u.start <= i <= u.end:
                unit = u
                break
        if unit is None or unit.start > i - 1:
            return False
        # 既にこの単位内で下がり目が立っているなら二次下降しない
        for k in range(unit.start, i + 1):
            if (morphs[k].accent or 0) > 0:
                return False
        return prev.mora_count > 0

    def apply(self, morphs: MorphList, i: int) -> None:
        prev = morphs[i - 1]
        cur = morphs[i]
        # 単位の開始位置を再計算して報告対象を広く取る
        units = compute_units(morphs)
        unit_start = i - 1
        for u in units:
            if u.start <= i <= u.end:
                unit_start = u.start
                break
        prev.accent = prev.mora_count      # P1 の末尾で下降
        prev.derived_by = self.rule_id
        cur.accent = 0
        logic = (
            f"付属語「{prev.morph}」の直後にさらに付属語「{cur.morph}」が連なる → "
            "NHK Ⅲ-1 1.1※ により P1 末尾に下がり目を挿入"
            "（すでに下降済みの単位には追加しない）"
        )
        morphs.add_report(self, (unit_start, i), logic, morphs.render_range(unit_start, i))
