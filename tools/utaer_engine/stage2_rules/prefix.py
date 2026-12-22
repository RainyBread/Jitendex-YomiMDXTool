"""接頭辞のアクセント結合規則（资料二 UniDic 手冊 6.7 表11 P1/P2）。

规则书依据：
- **资料二 UniDic 手冊 6.7 表11「アクセント結合型分類（接頭辞）」**：
  P1（御（ゴ））: 後部要素が 0 型・N2 型（尾高）→ 0、それ以外 → N1 + M2
  P2（総（ソウ）等）: 後部要素が 0 型・N2 型（尾高）→ N1 + 1、それ以外 → N1 + M2
  ここで N1 は接頭辞のモーラ数、N2/M2 は後部要素のモーラ数／アクセント型。
- 辞書側の確認例：おふろ（オフ＼ロ，2 型）＝ お（P2）+ ふろ（2 型・尾高）→ N1 + 1 = 2。
  ご利用 ＝ ご（P1）+ 利用（0 型）→ 0。ごゆっくり ＝ ご（P1）+ ゆっくり（3 型）
  → N1 + M2 = 1 + 3 = 4（LHHHL）。
- UniDic の実際の ``aConType`` は 御（お）=P2、御（ご）=P1 を運ぶ。
  接頭辞が既に辞書調型を持つ場合（例：第）は既存の単位分離規則に委ね、
  この規則では扱わない（``accent_raw`` が空の接頭辞のみ対象）。

実装上は接頭辞＋後続語の 2 形態素を 1 アクセント単位にまとめ、合成後の核位置を
接頭辞側から数えた「単位先頭からの拍数」として各形態素へ配分する。
"""

from __future__ import annotations

import mora_util
from stage2_rules.base import MorphList, Rule, RulePhase, parse_accent_value


class PrefixCombinationRule(Rule):
    """接頭辞 P1/P2 のアクセント結合（UniDic 手冊 表11）。"""

    rule_id = "R-PREFIX-P"
    name = "接頭辞 P1/P2 アクセント結合"
    source_ref = "UniDic 手冊 6.7 表11（接頭辞 P1/P2）"
    priority = 230
    phase = RulePhase.DERIVATION

    def match(self, morphs: MorphList, i: int) -> bool:
        if i + 1 >= len(morphs):
            return False
        prefix, rear = morphs[i], morphs[i + 1]
        if prefix.claimed or rear.claimed or prefix.accent is not None or rear.accent is not None:
            return False
        if prefix.pos_head != "接頭辞":
            return False
        if prefix.accent_raw:          # 自前の調型を持つ接頭辞（第 等）は独立単位
            return False
        p_type = (prefix.a_con_type or "").strip().upper()
        if p_type not in ("P1", "P2"):
            return False
        if rear.is_symbol or rear.is_boundary:
            return False
        if prefix.mora_count <= 0 or rear.mora_count <= 0:
            return False
        main, _ = parse_accent_value(rear.accent_raw)
        if main is None:
            return False                # 後部の調型不明時は通常規則へ
        return True

    def apply(self, morphs: MorphList, i: int) -> None:
        prefix, rear = morphs[i], morphs[i + 1]
        p_type = (prefix.a_con_type or "").strip().upper()
        main, _ = parse_accent_value(rear.accent_raw)
        n1 = prefix.mora_count
        n2 = rear.mora_count
        m2 = int(main or 0)
        tail_like = (m2 == 0) or (n2 > 0 and m2 == n2)   # 0 型・N2 型（尾高）
        if p_type == "P1":
            total = 0 if tail_like else n1 + m2
        else:  # P2
            total = (n1 + 1) if tail_like else (n1 + m2)

        # 合成核位置 total を「接頭辞先頭からの拍数」として 2 形態素へ配分
        prefix.accent = 0
        rear.accent = 0
        if total <= 0:
            pass
        elif total <= n1:
            prefix.accent = total
        else:
            rear.accent = total - n1
            if rear.accent > rear.mora_count:
                rear.accent = rear.mora_count

        prefix.join_next = True
        prefix.claimed = rear.claimed = True
        prefix.derived_by = rear.derived_by = self.rule_id
        logic = (
            f"接頭辞「{prefix.morph}」{p_type}＋後部「{rear.morph}」"
            f"（{m2} 型 / {n2} 拍，{'0型・尾高' if tail_like else 'その他'}）→ "
            f"表11 公式により全体 {total} 型（{n1} 拍接頭辞込み）"
        )
        morphs.add_report(self, (i, i + 1), logic, morphs.render_range(i, i + 1))
