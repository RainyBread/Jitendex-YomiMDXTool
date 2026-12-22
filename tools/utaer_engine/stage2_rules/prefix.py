"""接頭辞のアクセント結合規則（资料二 UniDic 手冊 6.7 表11 P1/P2）。

规则书依据：
- **资料二 UniDic 手冊 6.7 表11「アクセント結合型分類（接頭辞）」**:
  P1（御（ゴ））: 後部 0 型・N2 型（尾高）→ 0、それ以外 → N1 + M2
  P2（総（ソウ）等）: 後部 0 型・N2 型（尾高）→ N1 + 1、それ以外 → N1 + M2
  P4（両（リョウ））: 後部 0 型・N2 型 → N1 + 1、それ以外 → M1
  P6（再来（サライ））: 常に 0
  P13（現（ゲン）等）: 常に M1
  P14（要（ヨウ））: 後部 0 型・N2 型 → M1、それ以外 → N1 + M2
  N1: 接頭辞のモーラ数、N2/M2: 後部のモーラ数／アクセント型、M1: 接頭辞のアクセント型。
  UniDic の結合型接頭辞は aType が空（`*`）のため、M1 は同型接頭辞の
  辞書例（全国 ゼ＼ンコク・各地 カ＼クチ＝1 型）に従い 1 を既定とする。
- **新明解日本語アクセント辞典 第2版 アクセント習得法則 92**（お/ご）：
  ・「お」+ 一拍語はもとのアクセントにかかわらず平板型（オコ・オメ・オユ）。
  ・二拍語が平板型のものは「お」を付けても平板型（サケ￣→オサケ￣）。
    これは UniDic 表11 P2 の「0 型→N1+1」と食い違うため、用户确认
    （2026-12-22：「お/ご接词：后部为 0 则接后仍为 0，皿 さら0 → お皿 おさら0」）を
    優先し、御（お/ご）+ 後部 0 型は全体 0 とする。
  ・「ご」+ 漢語名詞：もとの語が平板式なら全体も平板式（法则92 IV）。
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
    name = "接頭辞 P1/P2/P4/P6/P13/P14 アクセント結合"
    source_ref = ("UniDic 手冊 6.7 表11（接頭辞 P1/P2/P4/P6/P13/P14）"
                  "＋新明解アクセント辞典 法則92（お/ご）＋用户确认（後部0型→平板）")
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
        if p_type not in ("P1", "P2", "P4", "P6", "P13", "P14"):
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
        # 接頭辞自身のアクセント型 M1（aType 空の結合型接頭辞は 1 を既定とする）
        own_main, _ = parse_accent_value(prefix.accent_raw)
        m1 = int(own_main) if own_main is not None else 1
        is_o_go = prefix.morph in ("お", "ご") or prefix.lemma == "御"
        zero_by_rule92 = is_o_go and (m2 == 0 or (prefix.morph == "お" and n2 == 1))
        if zero_by_rule92:
            total = 0
        elif p_type == "P1":
            total = 0 if tail_like else n1 + m2
        elif p_type == "P2":
            total = (n1 + 1) if tail_like else (n1 + m2)
        elif p_type == "P4":
            total = (n1 + 1) if tail_like else m1
        elif p_type == "P6":
            total = 0
        elif p_type == "P13":
            total = m1
        else:  # P14
            total = m1 if tail_like else (n1 + m2)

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
        if zero_by_rule92:
            why = ("新明解アクセント辞典 法則92（お/ご＋平板型・一拍語）"
                   if m2 == 0 else "新明解アクセント辞典 法則92 I(1)(イ)（お＋一拍語）")
            logic = (
                f"接頭辞「{prefix.morph}」＋後部「{rear.morph}」"
                f"（{m2} 型 / {n2} 拍）→ {why}＋用户确认（後部 0 型は全体平板）"
                f" → 全体 0 型"
            )
        else:
            logic = (
                f"接頭辞「{prefix.morph}」{p_type}＋後部「{rear.morph}」"
                f"（{m2} 型 / {n2} 拍，{'0型・尾高' if tail_like else 'その他'}）→ "
                f"表11 公式により全体 {total} 型（{n1} 拍接頭辞込み）"
            )
        morphs.add_report(self, (i, i + 1), logic, morphs.render_range(i, i + 1))
