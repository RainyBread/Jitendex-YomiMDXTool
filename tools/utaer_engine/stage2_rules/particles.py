"""付属語接続规则（资料二 UniDic 表12 F 系列 ＋ 资料三 NHK Ⅲ-1/Ⅲ-2）。

依据（四合一，已逐项核对）：

- **资料三 NHK Ⅲ-1 总原则『付属語不干渉』**（名词）/ **NHK Ⅲ-2**（动词）：
  绝大多数付属語不影响前接词部分的声调；
- **资料二 UniDic 手册 6.3–6.7 表12「アクセント結合型分類（助詞・助動詞）」**
  ——付属語的词典原生字段 ``a_con_type`` 携带**按前部品詞区分的 F 系列规格**
  （实测：を=``名詞%F1``、まで=``名詞%F2@1``、ぐらい=``名詞%F4@1``、
  が=``動詞%F2@0,名詞%F1``、ます=``動詞%F4@1``、た=``動詞%F2@1``），
  按前部品詞选中条目后按公式计算文節アクセント型::

      F1      → M1（前部要素のアクセント型保持＝付属語不干渉）
      F2@M    → 前部 0 型: N1 + M；それ以外: M1
                （M≥1 时付属語核作为第 2 単位存活＝NHK Ⅲ-2 1.2a / Ⅲ-1 1.2b；
                 M=0 时无第 2 下降＝直接連続＝NHK Ⅲ-2 1.1b「そのまま連なる」）
      F3@M    → 前部 0 型: M1；それ以外: N1 + M
      F4@M    → N1 + M（付属語決定型；NHK Ⅲ-2 4.1 ます・Ⅲ-1 2.2 ぐらい 的原生实现）
      F5      → 0
      F6@M, L → 前部 0 型: N1 + M；それ以外: N1 + L
      N1: 前部要素のモーラ数, M1: 前部要素のアクセント型, M/M,L: 付属語の核位置参数

- **资料三 NHK Ⅲ-1 例外 2.1**：「の」接尾高型名词 → 名词核消失、整体平板化
  （コメ＼＋ノ → コメノ━；数詞（日時・回数等）与无声化致尾高的词除外）——
  由 ``R-PART-NO-ODAKA``（优先级高于 F1 默认）实现；
- **资料三 NHK Ⅲ-2 た形・て形家族**（た・だ・て・で・たら・だら・たり・だり，
  1.1a/1.2a ＋ 活用形一覧表）：平板动词保持；五段（起伏）核保持；
  一段・カ変・サ変核前移 1 拍（食べた タ＼ベタ、食べたら タ＼ベタラ、来た キ＼タ；
  供する キョ＼ーシ 由核合法性级联处理）——由 ``R-PART-TA-TE`` 实现
  （词典 F2@1 数据与 NHK 活用形表冲突时，以资料三 NHK 表为准）；
- 付属語无 F 数据时（如 ほど=空、`[]` 解码词、`に` 无動詞%条目）回落手工表
  （平板式表 / 起伏式表 / 决定型表），逻辑与 F 系列同构。

规则清单：

- ``R-PART-FLAT``：平板式付属語・基本接続（F1 / NHK 表兜底；验收样例 1 依据）；
- ``R-PART-KIFUKU``：起伏式付属語（F2/F3/F5/F6 / NHK 表兜底；前部核与付属語核并存）；
- ``R-PART-TA-TE``：た形・て形接続（NHK Ⅲ-2；一段/カ変/サ変核前移）；
- ``R-PART-NO-ODAKA``：「の」接尾高型平板化（NHK Ⅲ-1 2.1 例外）；
- ``R-PART-DECIDING``：付属語決定型（F4 / NHK Ⅲ-2 4.1・Ⅲ-1 2.2）；
- ``R-PART-RASHII``：接尾辞「らしい」（**后处理校验型**）——前件定稿核位为 0 调时
  走 ``らし＼い``，非 0 调时前件核保持（用户确认；句5。助動詞らしい仍归 ``R-PART-DECIDING``）。

范围说明：前部支持**名词/代名词（NHK Ⅲ-1）、动词（NHK Ⅲ-2）与形容词（NHK Ⅲ-3）**；
形状詞（ナ形容词，如 きれいです）尚未纳入（数据仅含 名詞%/動詞%/形容詞% 三类规格）。
NHK Ⅲ-3 的活用形接续由同一 F 机制精确复现（实测：甘かっ+た 的 ``形容詞%F4@-2``
→ アマ＼カッタ、冷たかっ→ツメタ＼カッタ、甘く+て 的 ``F2@-1`` → アマ＼クテ，
均与 NHK 一览表一致）；ない/なる（非自立）按 NHK Ⅲ-3 1.2 走 KIFUKU 兜底表。
"""

from __future__ import annotations

import logging

import mora_util
from stage2_rules.base import (
    MorphList, MorphState, QUASI_PARTICLE_SURFACES, Rule, RulePhase,
)

logger = logging.getLogger(__name__)

#: F 系列型名
F1, F2, F3, F4, F5, F6 = "F1", "F2", "F3", "F4", "F5", "F6"

#: 平板式付属語（1 拍全部；NHK Ⅲ-1 1.1）——无 F 数据时的兜底（按**発音**匹配）
FLAT_PARTICLES_1MORA: frozenset[str] = frozenset({
    "カ", "ガ", "ダ", "デ", "ト", "ニ", "ノ", "ワ", "エ", "モ", "ヤ", "オ",
})

#: 平板式付属語（2 拍以上的一部分；NHK Ⅲ-1 1.1）——兜底表
FLAT_PARTICLES_MULTI: frozenset[str] = frozenset({
    "カラ", "ダケ", "ッテ", "トシテ", "ホド",
})

#: 起伏式付属語（NHK Ⅲ-1 1.2 / Ⅲ-3 1.2；值=付属語自身核位置）——无 F 数据时的兜底
KIFUKU_FALLBACK: dict[str, int] = {
    "カモ": 1, "コソ": 1, "サエ": 1, "シカ": 1, "スラ": 1,
    "ダッタ": 1, "ダッテ": 1, "ダト": 1, "ダロー": 2,
    "デシタ": 1, "デショー": 2, "デス": 1, "デワ": 1, "デモ": 1,
    "トカ": 1, "トワ": 1, "トモ": 1,
    "ナド": 1, "ナノダ": 1, "ナノデ": 1, "ナノニ": 1,
    "ナラ": 1, "ナラバ": 1, "ナンカ": 1, "ナンテ": 1,
    "ニワ": 1, "ニモ": 1, "ノミ": 1, "バカリ": 1, "バッカ": 1, "エワ": 1, "エモ": 1,
    "マデ": 1, "ミタイダ": 1, "ヨリ": 1,
    # NHK Ⅲ-3 1.2（形容词接续）：ない（アマクナ＼イ）・なる（アマクナ＼ル）
    # なかった/ないで/なければ も同节 1.2 所列；**なく** 只在与 て 连用时按
    # 该节处理（由 PartKifukuRule.match 的 なく＋て 分支负责），否则「じゃなく」等
    # 裸的連用形会被误并入前部単位。
    "ナイ": 1, "ナル": 1,
    "ナカッタ": 1, "ナイデ": 1, "ナケレバ": 1,
}

#: 付属語決定型（NHK Ⅲ-1 2.2；值=付属語自身核位置）——无 F 数据时的兜底
DECIDING_FALLBACK: dict[str, int] = {
    "グライ": 1, "クライ": 1, "ラシイ": 2,
}

#: た形・て形家族（NHK Ⅲ-2 1.1a/1.2a；按発音匹配）
TA_TE_SHORT: frozenset[str] = frozenset({"タ", "ダ", "テ", "デ"})
TA_TE_TARA: frozenset[str] = frozenset({"タラ", "ダラ", "タリ", "ダリ"})

#: 用户确认的**平板式**付属語。
#:
#: 规则书依据（NHK Ⅲ-1 1.2）：など 列为起伏式［〜ナ＼ド］；同 1.2a 给出
#: 「前部が平板 → 核移入付属語」的処理（サケ━＋マ＼デ＝サケマ＼デ）。
#: 本工程按用户确认取：**前部 0 型 → 1.2a 型（核移入 など 第 1 拍）**；
#: **前部非 0 型 → 平板式・不干渉**（イ＼ミナド＝1 调；用户指摘，较 1.2b 的
#: 2 単位形更贴合本项目验收口径）。判定集中在 `R-PART-NADO`（校验遍）。
USER_FLAT_PARTICLES: frozenset[str] = frozenset({"ナド"})

#: 尾高型前部＋起伏式付属語で付属語核が消える条件の核位置（NHK Ⅲ-1 1.2 c）
ODAKA_MERGE_TAIL_ACCENT: int = 1

#: 「だった」の促音便連用形（NHK Ⅲ-1 1.2 〜ダ＼ッタ の構成要素）
DATTA_STEM: frozenset[str] = frozenset({"だっ", "ダッ"})
DATTA_TAIL: frozenset[str] = frozenset({"た", "タ"})

#: 「の」平板化例外的词表（NHK Ⅲ-1 2.1：顺序词等；数詞另按 pos 判定）
NO_ODAKA_EXCEPTION_WORDS: frozenset[str] = frozenset({
    "次", "よそ", "基地", "地下", "ヒ素", "一日",
})


#: 前部品詞 → F 规格前缀（表12 按品詞区分；未列出的品詞不适用 F 规则）
_FRONT_POS_PREFIX: dict[str, str] = {
    "名詞": "名詞%",
    "代名詞": "名詞%",   # 代名詞 使用 名詞% 规格
    "動詞": "動詞%",
    "形容詞": "形容詞%",  # i-形容词（NHK Ⅲ-3）
    "形状詞": "名詞%",   # ナ形容词（大変+でし→タイヘンデ＼シ 等，用例对照）
    "助動詞": "動詞%",   # 付属語链尾（〜ていた+けど→イッテイタ＼ケド 等，用例对照）
}

#: F 系列规则适用的前部品詞（NHK Ⅲ-1/Ⅲ-2/Ⅲ-3 ＋ 形状詞・付属語链尾的用例对照）
F_RULE_FRONT_POS: frozenset[str] = frozenset(
    {"名詞", "代名詞", "動詞", "形容詞", "形状詞", "助動詞"}
)

#: F2@M（M≥1）不拆第 2 単位、与 M1 合并保持的付属語（です/でし：用例对照
#: 港町です→ミナト＼マチデス、大変でした→タイヘンデ＼シタ）
_MERGED_AUX: frozenset[str] = frozenset({"デス", "デシ"})

#: 名词性前部（R-PART-NO-ODAKA 等 NHK Ⅲ-1 专属规则）
NOMINAL_FRONT_POS: frozenset[str] = frozenset({"名詞", "代名詞"})


def _parse_f_spec(a_con_type: str, front_pos_head: str) -> tuple[str, list[int]] | None:
    """按**前部品詞**从 ``a_con_type`` 解析 F 规格（表12 按品詞区分条目）。

    例：``"動詞%F2@0,名詞%F1"`` 在前部为动词时返回 ``("F2", [0])``、
    为名词时返回 ``("F1", [])``。前部品詞无对应前缀条目或格式异常时返回 None
    （调用方回落手工表或跳过，即「付属語不干渉」的保持行为）。
    ``F6@M, L`` 的双参数以续接数字项合并（``F6@1`` + ``2`` → ``F6@1,2``）。
    """
    prefix = _FRONT_POS_PREFIX.get(front_pos_head)
    if prefix is None:
        return None
    items: list[str] = []
    for raw in a_con_type.split(","):
        item = raw.strip()
        if not item:
            continue
        if item.replace("-", "").isdigit() and items:   # 续接参数（如 F6@M, L）
            items[-1] += "," + item
        else:
            items.append(item)
    for item in items:
        if item.startswith(prefix):
            spec = item[len(prefix):]
            f_type, _, params = spec.partition("@")
            numbers = [
                int(p) for p in params.split(",") if p.strip().lstrip("-").isdigit()
            ]
            return f_type.strip().upper(), numbers
    return None


def _place_total(front: MorphState, morph: MorphState, total: int) -> None:
    """把「文節型 = total（下降核位于文節第 total 拍之后）」编码到前后两个形态素。

    - ``total`` ≤ 0 → 整体平板；
    - ``total`` ≤ 前部拍数 → 核在前部内部（前部接管核位置）；
    - 否则 → 前部平板、核位于付属語内部（``total - N1`` 拍之后）。
    """
    total = max(0, total)
    n1 = front.mora_count
    if total == 0:
        front.accent = 0
        morph.accent = 0
    elif total <= n1:
        front.accent = total
        morph.accent = 0
    else:
        front.accent = 0
        morph.accent = total - n1


def _token_attaches_to_prev(morphs: MorphList, idx: int) -> bool:
    """Whether token ``idx`` belongs to the same accent unit as ``idx - 1``.

    Mirrors the attachment conditions in ``multi_unit.compute_units`` so that
    ``_front_unit_start`` sees the whole front unit during DERIVATION (before
    ``R-MULTI-UNIT`` has run).  In particular, particles/auxiliaries and
    prefixes/compound links are included even when no rule has set
    ``join_next`` explicitly (e.g. 過ごし＋た＋の, 来ない＋の＋です).
    """
    if idx <= 0:
        return False
    cur = morphs[idx]
    prev = morphs[idx - 1]
    if cur.new_unit or prev.is_boundary:
        return False
    if cur.is_particle_like:
        return True
    if cur.morph in QUASI_PARTICLE_SURFACES:
        return True
    if cur.is_symbol and not cur.pron:
        return True
    if prev.join_next:
        return True
    if prev.pos_head == "接頭辞" and not prev.accent_raw:
        return True
    try:
        from stage2_rules.multi_unit import GIVING_AUX_VERBS
    except Exception:
        GIVING_AUX_VERBS = frozenset()
    if (cur.pos_head == "動詞" and "非自立" in cur.pos
            and cur.conj_form != "命令形"
            and cur.morph not in GIVING_AUX_VERBS
            and (prev.pos_head == "名詞"
                 or (prev.pos_head == "助詞"
                     and mora_util.strip_brackets(prev.pron) in ("テ", "デ")))):
        return True
    if ("非自立" in cur.pos and cur.pos_head in ("形容詞", "動詞")
            and cur.morph not in GIVING_AUX_VERBS
            and mora_util.strip_brackets(cur.pron) in KIFUKU_FALLBACK
            and not (prev.pos_head == "助詞" and "副助詞" in prev.pos)):
        return True
    return False


def _front_unit_start(morphs: MorphList, i: int) -> int:
    """idx ``i`` 的前部形态素所属アクセント単位的起始 idx。

    Walks back through tokens that attach to their predecessor (particles,
    auxiliaries, prefixes, join_next links, ...) using the same criteria as
    ``compute_units``.
    """
    start = i - 1
    while start > 0 and _token_attaches_to_prev(morphs, start):
        start -= 1
    return start


def _front_unit_stats(morphs: MorphList, i: int) -> tuple[int, int, int]:
    """前部アクセント単位の ``(起始 idx, 拍数, 核位)``。核位 0 = 平板。

    复合前部（C 规则合并的 東京＋駅 等）必须按**整个单位**判断，否则 F 规则的
    「前部 0 型」会误读最后一个词素的 accent（实测：東京駅まで 在官方 2025.12
    拆词后，駅 的 accent=0 被当成平板 → まで 被错误合流）。
    """
    start = _front_unit_start(morphs, i)
    morae = 0
    nucleus = 0
    for k in range(start, i):
        accent = morphs[k].accent or 0
        if accent > 0 and nucleus == 0:
            nucleus = morae + accent
        morae += morphs[k].mora_count
    return start, morae, nucleus


def _place_unit_total(morphs: MorphList, start: int, end: int, total: int) -> None:
    """把「単位 = total 拍」的核位置编码到 ``[start, end]`` 的各形态素（含复合前部）。"""
    total = max(0, total)
    pos = 0
    for k in range(start, end + 1):
        morph = morphs[k]
        # 核が既に前の形態素内にある場合（total <= pos）は、この形態素以降を置平。
        # 以前は total - pos が負値になり、analyze_text の accent に -2 等が漏れた。
        if total <= 0 or total <= pos:
            morph.accent = 0
        elif total <= pos + morph.mora_count:
            morph.accent = total - pos
        else:
            morph.accent = 0
        pos += morph.mora_count


def _is_auxiliary_like(morph: MorphState) -> bool:
    """付属語或须按付属語处理的自立語形判定。

    - 助詞・助動詞 → True；
    - 非自立の ない/なる（NHK Ⅲ-3 1.2 的 形容词接续对象，pos 为
      形容詞/動詞-非自立可能）→ 仅当其发音在 ``KIFUKU_FALLBACK`` 表内时 True
      （避免把 ある/いる 等其它非自立词卷入 F 规则）。
    """
    if morph.pos_head in ("助詞", "助動詞"):
        return True
    if "非自立" in morph.pos and morph.pos_head in ("形容詞", "動詞"):
        return mora_util.strip_brackets(morph.pron) in KIFUKU_FALLBACK
    return False


def _eligible(morphs: MorphList, i: int, front_pos_heads: frozenset[str]) -> bool:
    """付属語规则的公共前置条件：前部（指定品詞）已推导、本形态素未推导未占用。

    文末终助词（な・ね・よ・ぞ・ぜ・わ等）不在 NHK 接续表内（Ⅲ-1 明示排除
    文末终助词）——不参与 F 规则推导，走兜底平板（用例对照：〜ケタナッテ）。
    """
    if i <= 0:
        return False
    morph = morphs[i]
    if morph.accent is not None or morph.claimed:
        return False
    if "終助詞" in morph.pos:
        return False
    if not _is_auxiliary_like(morph):
        return False
    prev = morphs[i - 1]
    if prev.accent is None or prev.pos_head not in front_pos_heads:
        return False
    return True


def _result_and_target(morphs: MorphList, i: int, morph: MorphState) -> tuple[str, tuple[int, int]]:
    """渲染报告 result：前部为平板且付属語核生效等情形由调用方选择单/双单位。

    单单位：render_range(i-1, i)；双单位（付属語核作为第 2 アクセント単位）：
    ``前部・付属語``。
    """
    if morph.new_unit:
        return (
            morphs.render_range(i - 1, i - 1) + "・" + morphs.render_range(i, i),
            (i - 1, i),
        )
    return morphs.render_range(i - 1, i), (i - 1, i)


class PartFlatRule(Rule):
    """平板式付属語・基本接続（F1＝付属語不干渉；验收样例 1 的 R-PART-FLAT）。"""

    rule_id = "R-PART-FLAT"
    name = "平板式付属語・基本接続"
    source_ref = "NHK Ⅲ-1 1.1（『付属語不干渉』）"
    priority = 200
    phase = RulePhase.DERIVATION

    def match(self, morphs: MorphList, i: int) -> bool:
        if not _eligible(morphs, i, F_RULE_FRONT_POS):
            return False
        morph = morphs[i]
        pron = mora_util.strip_brackets(morph.pron)
        if pron in USER_FLAT_PARTICLES:
            return True                   # 用户确认的平板式（优先于词典 F 规格）
        f_spec = _parse_f_spec(morph.a_con_type, morphs[i - 1].pos_head)
        if f_spec is not None:
            return f_spec[0] == F1        # 词典 F 数据：F1 = 付属語不干渉
        return pron in FLAT_PARTICLES_1MORA or pron in FLAT_PARTICLES_MULTI

    def apply(self, morphs: MorphList, i: int) -> None:
        morph = morphs[i]
        morph.accent = 0
        morph.derived_by = self.rule_id
        logic = (
            f"「{morph.morph}」为平板式付属語（无自身下がり目）→ "
            "名詞部分调型保持，直接连读"
        )
        morphs.add_report(self, (i - 1, i), logic, morphs.render_range(i - 1, i))


class PartNadoRule(Rule):
    """「など」・前部核位依存（校验遍；用户确认 2026-10-19）。

    - 前部が **0 型**（平板）→ NHK Ⅲ-1 1.2a「さけまで」型：核移入「など」第 1 拍
      （文節型 = N1 + 1）——用例：さけなどを → サケナ＼ドオ（3 调）；
    - 前部が**非 0 型** → 平板式・不干渉（前部核保持、など置平）——
      用例：いみなど → イ＼ミナド（1 调）；コメ＼など → コメ＼ナド（尾高合流）。

    **为什么放校验遍**：判定必须读**前部定稿核位**；推导遍的付属語规则（priority 200）
    早于 R-LEX-DICT(100)，此时前部 accent 尚未写入，会把所有前部误判成 0 型。
    """

    rule_id = "R-PART-NADO"
    name = "「など」・前部核位依存（校验遍）"
    source_ref = "用户确认（2026-10-19）＋ NHK Ⅲ-1 1.2a（さけまで＝サケマ＼デ）"
    priority = 264                        # 低于 R-NUCLEUS-SPECIAL(1000)・R-PART-RASHII(265)
    phase = RulePhase.VALIDATION

    def match(self, morphs: MorphList, i: int) -> bool:
        if i <= 0:
            return False
        morph = morphs[i]
        if morph.derived_by == self.rule_id:
            return False                  # 重入保护
        if mora_util.strip_brackets(morph.pron) != "ナド":
            return False
        front = morphs[i - 1]
        if front.pos_head not in F_RULE_FRONT_POS:
            return False
        if front.accent is None:
            return False                  # 前部核位须已定稿
        _, _, nucleus = _front_unit_stats(morphs, i)
        return nucleus == 0               # 仅 0 型前部需要改写

    def apply(self, morphs: MorphList, i: int) -> None:
        morph = morphs[i]
        unit_start, n1, _nucleus = _front_unit_stats(morphs, i)
        _place_unit_total(morphs, unit_start, i, n1 + 1)
        morph.derived_by = self.rule_id
        logic = (
            "「など」前部为 0 型 → 参照 NHK Ⅲ-1 1.2a（さけまで）把核移入"
            f"「など」第 1 拍（文節型 = N1 + 1 = {n1} + 1）"
        )
        morphs.add_report(self, (i - 1, i), logic, morphs.render_range(i - 1, i))


class PartKifukuRule(Rule):
    """起伏式付属語・基本接続（F2/F3/F5/F6 或 NHK 1.2 表兜底）。

    - F2：前部平板 → 核进付属語（窓口 サケマ＼デ）；前部起伏 → 前部核保持
      ＋付属語核作为第 2 アクセント単位（ミ＼ソ・マ＼デ，NHK 1.2b）；
    - F3/F5/F6：按表12 公式；无 F 数据时按 NHK 表：前部平板→付属語核；
      否则前部核保持＋付属語第 2 単位。
    """

    rule_id = "R-PART-KIFUKU"
    name = "起伏式付属語・基本接続"
    source_ref = "NHK Ⅲ-1 1.2＋ 资料二 UniDic 表12 F2/F3/F5/F6"
    priority = 200
    phase = RulePhase.DERIVATION

    def match(self, morphs: MorphList, i: int) -> bool:
        morph = morphs[i]
        # 形容詞-非自立可能の「なく」は C3 で KIFUKU_FALLBACK に無いが、
        # 直後に「て」が来る アマクナ＼クテ は NHK Ⅲ-3 1.2 の対象。
        # 裸の「じゃなく」等（て が続かない）は対象外＝従来どおり別単位。
        if (
            i + 1 < len(morphs)
            and mora_util.strip_brackets(morph.pron) == "ナク"
            and morphs[i + 1].morph in ("て", "で")
            and i > 0
            and morphs[i - 1].pos_head in ("動詞", "形容詞")
            and morphs[i - 1].accent is not None
            and morph.accent is None and not morph.claimed
        ):
            return True
        if not _eligible(morphs, i, F_RULE_FRONT_POS):
            return False
        if mora_util.strip_brackets(morph.pron) in USER_FLAT_PARTICLES:
            return False                  # 用户确认的平板式 → 归 R-PART-FLAT
        f_spec = _parse_f_spec(morph.a_con_type, morphs[i - 1].pos_head)
        if f_spec is not None:
            return f_spec[0] in (F2, F3, F5, F6)
        return mora_util.strip_brackets(morph.pron) in KIFUKU_FALLBACK

    def apply(self, morphs: MorphList, i: int) -> None:
        front, morph = morphs[i - 1], morphs[i]
        # 前部按**アクセント単位**判断（复合前部 東京＋駅 等；见 _front_unit_stats）
        unit_start, n1, nucleus = _front_unit_stats(morphs, i)
        # 「た/だ＋です」では、た（助動詞）自身は無核で、核はその前一拍
        # （美味しかっ）にある。前部単位の統計を た の前から取り直す。
        if (
            front.pos_head == "助動詞"
            and mora_util.strip_brackets(front.pron) in ("タ", "ダ")
            and mora_util.strip_brackets(morph.pron) in ("デス", "デシ")
        ):
            unit_start, n1, nucleus = _front_unit_stats(morphs, i - 1)
        f_spec = _parse_f_spec(morph.a_con_type, front.pos_head)

        # 特殊交互 2：平板式動詞/形容詞＋なくて・ないで・なかった・なければ
        # は付属語部分の核が生きる（NHK Ⅲ-2 3.2：モラナ＼クテ／アマクナ＼イ）。
        # 词典 aConType F3@0（または なく の C3）与 NHK 冲突 → 按 NHK 覆盖为 N1 + 1。
        # 注意：此分支必须在 f_spec is None 的兜底查表**之前**（なく 不在 KIFUKU_FALLBACK）。
        if (
            mora_util.strip_brackets(morph.pron) in ("ナク", "ナイデ", "ナカッタ", "ナケレバ")
            and nucleus == 0
            and front.pos_head in ("動詞", "形容詞")
        ):
            _place_unit_total(morphs, unit_start, i, n1 + 1)
            front.join_next = True           # 形容詞-非自立可能の なく も前部単位へ接合
            front.derived_by = morph.derived_by = self.rule_id
            logic = (
                f"前部为平板式{front.pos_head}，「{morph.morph}」按 NHK Ⅲ-2 3.2 "
                f"付属語部分の核が生きる → 文節型 = N1 + 1（{n1} + 1）"
            )
            morphs.add_report(self, (unit_start, i), logic, morphs.render_range(unit_start, i))
            return

        if f_spec is None:
            pron_now = mora_util.strip_brackets(morph.pron)
            if pron_now == "ナク":
                # 動詞・形容詞の「なくて」：平板前部なら付属語核、起伏前部は第2単位
                # （NHK Ⅲ-3 1.2 アマクナ＼クテ／ウマク・ナ＼クテ）。主経路は
                # R-AUX-NAI-FAMILY；这里是安全兜底，避免 KIFUKU_FALLBACK 无键。
                if nucleus == 0:
                    _place_unit_total(morphs, unit_start, i, n1 + 1)
                else:
                    morph.accent = 1
                    morph.new_unit = True
                front.derived_by = morph.derived_by = self.rule_id
                self._report(
                    morphs, i, morph,
                    "「なく」はない類接続（NHK Ⅲ-3 1.2）→ 平板前部は N1+1、"
                    "起伏前部は第2単位 ナ＼ク"
                )
                return
            # NHK Ⅲ-1 1.2 兜底：付属語自身核位置来自手工表
            particle_accent = KIFUKU_FALLBACK.get(pron_now)
            if particle_accent is None:
                morph.accent = 0
                morph.derived_by = self.rule_id
                self._report(morphs, i, morph,
                             f"「{morph.morph}」结合型データなし → 置平")
                return
            if nucleus == 0:
                _place_unit_total(morphs, unit_start, i, n1 + particle_accent)
                logic = (
                    f"「{morph.morph}」为起伏式付属語（NHK Ⅲ-1 1.2）→ 前部为平板型，"
                    f"付属語核生效：文節型 = N1 + M（{n1} + {particle_accent}）"
                )
            else:
                morph.accent = particle_accent
                morph.new_unit = True
                logic = (
                    f"「{morph.morph}」为起伏式付属語（NHK Ⅲ-1 1.2 b）→ 前部核保持，"
                    "付属語核作为第 2 アクセント単位（・分隔）"
                )
            self._report(morphs, i, morph, logic)
            return

        # 特殊交互 1：F4 決定型の「た」に核が立った後の「です」は置平
        # （NHK Ⅲ-3：オイシ＼イデス——です自体は平板。二重核にしない）。
        if (
            front.pos_head == "助動詞"
            and mora_util.strip_brackets(front.pron) in ("タ", "ダ")
            and mora_util.strip_brackets(morph.pron) in ("デス", "デシ")
            and nucleus > 0          # 前部**単位**已定核（核可能在 た 的前一形态素）
        ):
            morph.accent = 0
            morph.claimed = True
            morph.derived_by = self.rule_id
            logic = (
                "「た」已由付属語決定型（F4）定核；「です」直接置平，"
                "不再追加下降（NHK Ⅲ-3 オイシ＼イデス）"
            )
            self._report(morphs, i, morph, logic)
            return

        f_type, params = f_spec
        m1_param = params[0] if params else 1
        m2_param = params[1] if len(params) > 1 else m1_param

        if f_type == F2:
            # 助動詞链尾且 M≥1（如 〜れ+た 的 た）：合并保持不插入
            # （用例对照：エガカ＼レタ）；M=0 型（けど等下がり目插入型）不受此限
            # （用例对照：イッテイタ＼ケド）
            #
            # 「だった」の後続付属語は不干渉（用户确认・句9）：R-PART-DATTA が既に
            # 文節全体（ダ＼ッタ）を定調・占用済みのため、後続の の/に が改めて
            # 文節型 = N1 + M を張り直すと核が二重化する
            # （ハズダ＼ッタ＼ノニ ✗ → ハズダ＼ッタノニ ✓）
            if (
                nucleus == 0
                and not (front.pos_head == "助動詞" and m1_param >= 1)
                and front.derived_by != "R-PART-DATTA"
            ):
                _place_unit_total(morphs, unit_start, i, n1 + m1_param)
                logic = (
                    f"「{morph.morph}」结合型 {f_type}@{m1_param}（资料二 表12）→ "
                    f"前部为 0 型：文節型 = N1 + M（{n1} + {m1_param}），付属語内に核"
                )
            elif (
                m1_param >= 1
                and front.pos_head != "助動詞"                       # 付属語链尾不拆単位
                # 尾高型前部かつ付属語の核が 1 拍目直後（M=1）→ 付属語核が消えて合流
                # （NHK Ⅲ-1 1.2 c：コメ＼＋マ＼デ ＝ コメ＼マデ。用户确认・句8：
                #  尾高前部＋まで は合流形を採る → 米まで も コメ＼マデ に統一）
                # なお です／でし も起伏式前部では第2単位（NHK Ⅲ-1 表：ミ＼ソ・デ＼ス）。
                # 平板前部は上記 nucleus==0 分岐で文節型 N1+M として合流する。
                and not (front.accent == n1 and m1_param == ODAKA_MERGE_TAIL_ACCENT)
            ):
                morph.accent = m1_param
                morph.new_unit = True
                logic = (
                    f"「{morph.morph}」结合型 {f_type}@{m1_param}（资料二 表12）→ "
                    "前部起伏：文節型 = M1（前部核保持），付属語核作为第 2 アクセント単位"
                    "（NHK Ⅲ-1 1.2 b／Ⅲ-2 1.2a）"
                )
            else:
                # M=0（直接連続）／です・でし（合并保持）／付属語链尾／尾高前部＋M=1 合流：
                # 前部核保持、付属語置平
                morph.accent = 0
                if nucleus == n1 and n1 > 0 and m1_param == ODAKA_MERGE_TAIL_ACCENT:
                    logic = (
                        f"「{morph.morph}」结合型 {f_type}@{m1_param}（资料二 表12）→ "
                        "前部为尾高型且付属語核位于 1 拍目直后：付属語核消失、"
                        "尾高核保持不变（NHK Ⅲ-1 1.2 c コメ＼＋マ＼デ＝コメ＼マデ）"
                    )
                else:
                    logic = (
                        f"「{morph.morph}」结合型 {f_type}@{m1_param}（资料二 表12）→ "
                        "前部核保持、付属語直接連続（M=0／です・でし／付属語链尾）"
                    )
        elif f_type == F3:
            sahen_noun_front = (
                front.pos_head == "動詞"
                and mora_util.strip_brackets(front.pron) == "サ"
                and unit_start < i - 1
                and any(morphs[k].pos_head == "名詞"
                        for k in range(unit_start, i - 1))
            )
            if sahen_noun_front:
                # サ変名詞＋さ＋れる/られる（用意される 等）：名詞の固有アクセントを保持。
                # UniDic は さ を動詞-非自立可能として前部単位に含めるため、F3 の
                # N1+M 公式で名詞核を消してしまう。用户确认（2026-12-22）：
                # 用意（ようい①）は 用意されている でも 1 型を保持。
                morph.accent = 0
                logic = (
                    f"「{morph.morph}」结合型 F3@{m1_param}（资料二 表12）→ "
                    "サ変名詞＋さ＋れる/られる：前部名詞の固有核を保持し、"
                    "付属語は置平（用户确认 用意されている＝用意①保持）"
                )
            elif nucleus == 0:
                morph.accent = 0
                logic = (
                    f"「{morph.morph}」结合型 F3@{m1_param}（资料二 表12）→ "
                    "前部为 0 型：文節型 = M1（=0，整体保持）"
                )
            elif nucleus == n1 and n1 > 0:
                # 前部为尾高型：核在接合部、付属語不干渉（如 描か＼+れ 保持 → エガカ＼レタ）
                morph.accent = 0
                logic = (
                    f"「{morph.morph}」结合型 F3@{m1_param}（资料二 表12）→ "
                    "前部为尾高型：核保持在接合部，付属語置平（不干渉）"
                )
            else:
                _place_unit_total(morphs, unit_start, i, n1 + m1_param)
                logic = (
                    f"「{morph.morph}」结合型 F3@{m1_param}（资料二 表12）→ "
                    f"前部起伏：文節型 = N1 + M（{n1} + {m1_param}）"
                )
        elif f_type == F4:
            _place_unit_total(morphs, unit_start, i, n1 + m1_param)
            logic = (
                f"「{morph.morph}」结合型 F4@{m1_param}（付属語決定型）→ "
                f"文節型 = N1 + M（{n1} + {m1_param}）"
            )
        elif f_type == F5:
            front.accent = 0
            morph.accent = 0
            logic = f"「{morph.morph}」结合型 F5（资料二 表12）→ 文節型 = 0（平板）"
        else:  # F6@M, L
            total = n1 + (m1_param if nucleus == 0 else m2_param)
            _place_unit_total(morphs, unit_start, i, total)
            logic = (
                f"「{morph.morph}」结合型 F6@{m1_param},{m2_param}（资料二 表12）→ "
                f"文節型 = N1 + {'M' if nucleus == 0 else 'L'}（{total}）"
            )
        self._report(morphs, i, morph, logic)

    def _report(self, morphs: MorphList, i: int, morph: MorphState, logic: str) -> None:
        morph.derived_by = self.rule_id
        result, target = _result_and_target(morphs, i, morph)
        morphs.add_report(self, target, logic, result)


class PartNoOdakaRule(Rule):
    """「の」接续的平板化例外（NHK Ⅲ-1 2.1）。

    - **尾高型** ＋ の → 整体平板化（コメ＼＋ノ → コメノ━）；
    - **中高型且末拍为特殊拍（二重母音副音含む）** ＋ の → 平板化倾向
      （キノ＼ー＋ノ → キノーノ━、オトト＼イ＋ノ → オトトイノ━、
      ニホ＼ン＋ノ → ニホンノ━——NHK 2.1 所列倾向，本引擎取该首列形）。

    除外：数詞（日時・回数等，``数詞`` 出现在品詞中）与顺序词/无声化致尾高的
    词表（``NO_ODAKA_EXCEPTION_WORDS``——NHK 列举为部分枚举，后续可扩充）。
    """

    rule_id = "R-PART-NO-ODAKA"
    name = "「の」接尾高型・平板化例外"
    source_ref = "NHK Ⅲ-1 2.1（尾高型/中高特定末拍＋の → 平板型）"
    priority = 210
    phase = RulePhase.DERIVATION

    def match(self, morphs: MorphList, i: int) -> bool:
        if i <= 0:
            return False
        morph = morphs[i]
        if morph.accent is not None or morph.claimed:
            return False
        if "終助詞" in morph.pos:
            return False
        if mora_util.strip_brackets(morph.pron) != "ノ":
            return False
        prev = morphs[i - 1]
        if prev.accent is None:
            return False
        # 前部はアクセント単位全体で判定（連体詞＋名詞や词典整词合并等）
        unit_start, n1, nucleus = _front_unit_stats(morphs, i)
        if n1 <= 0 or nucleus <= 0:
            return False
        front_pos = morphs[unit_start].pos_head
        if (front_pos not in NOMINAL_FRONT_POS
                and prev.pos_head not in NOMINAL_FRONT_POS):
            return False
        moras = []
        for k in range(unit_start, i):
            moras.extend(mora_util.split_moras(morphs[k].pron))
        if not moras:
            return False

        # 1 拍語のアクセント 1 は**頭高**（尾高と区別しない）→ の 接続で核を保持
        # （用例：絵＼の＝エ＼ノ。NHK Ⅲ-1 2.1 の「頭高型は保持」に従う）。
        is_odaka = n1 > 1 and nucleus == n1  # 尾高型
        last_index = len(moras) - 1
        last_specialish = (
            mora_util.is_special_mora(moras[last_index])
            or mora_util.is_diphthong_glide(moras, last_index)          # 二重母音副音
        )
        # 中高型（核が2拍目以降）のみが对象。頭高型（核=1拍目）は の 接续で保持
        # （用例对照：今回→コ＼ンカイノ、廈門→ア＼モイノ、ミソ→ミ＼ソノ）
        is_mid_high_special = (1 < nucleus < n1) and last_specialish
        if not (is_odaka or is_mid_high_special):
            return False
        if any("数詞" in morphs[k].pos for k in range(unit_start, i)):
            return False                      # 数詞（日時・回数等）保留
        if any(morphs[k].morph in NO_ODAKA_EXCEPTION_WORDS
               for k in range(unit_start, i)):
            return False                      # 顺序词/无声化致尾高等例外表
        return True

    def apply(self, morphs: MorphList, i: int) -> None:
        morph = morphs[i]
        unit_start, n1, nucleus = _front_unit_stats(morphs, i)
        kind = "尾高型" if nucleus == n1 else "中高型（末拍为特殊拍/二重母音副音）"
        for k in range(unit_start, i):
            morphs[k].accent = 0
            morphs[k].derived_by = self.rule_id
        morph.accent = 0
        morph.derived_by = self.rule_id
        surface_front = "".join(morphs[k].morph for k in range(unit_start, i))
        logic = (
            f"前部「{surface_front}」为{kind}，「の」接续时名词部分下がり目消失 → "
            "整体平板化（NHK Ⅲ-1 2.1；优先于单词固有调型）"
        )
        morphs.add_report(self, (unit_start, i), logic, morphs.render_range(unit_start, i))


class PartNoExceptionRule(Rule):
    """NHK Ⅲ-1 2.1 の接続例外：下がり目を保持し、尾高変体があれば尾高を取る。

    NHK Ⅲ-1 2.1 は、尾高型＋の の平板化に対する例外として、数詞・順序を表す
    ことば（イチニチ＼ノ、ツギ＼ノ、ヒャク＼ノ、ニド＼ノ、フタツ＼ノ、ヨソ＼ノ）
    および無声化で尾高化した語（キチ＼ノ、チカ＼ノ、ヒソ＼ノ）を挙げる。
    これらの語は「の」接続で下降を保持する。UniDic が頭高/中高を第1候補・
    尾高を第2候補として持つ場合（基地 1,2 / 地下 1,2 / よそ 1,2）、
    名詞部分の下降位置を NHK 例の尾高（末尾拍の後）に合わせる。
    """

    rule_id = "R-PART-NO-EXCEPTION"
    name = "「の」接続例外・下降保持（尾高変体優先）"
    source_ref = "NHK Ⅲ-1 2.1 例外（数詞・順序詞・無声化尾高は下降保持）"
    priority = 211
    phase = RulePhase.DERIVATION

    def match(self, morphs: MorphList, i: int) -> bool:
        if i <= 0:
            return False
        morph = morphs[i]
        if morph.accent is not None or morph.claimed:
            return False
        if "終助詞" in morph.pos:
            return False
        if mora_util.strip_brackets(morph.pron) != "ノ":
            return False
        prev = morphs[i - 1]
        if prev.accent is None or prev.accent <= 0 or prev.mora_count <= 0:
            return False
        unit_start, n1, nucleus = _front_unit_stats(morphs, i)
        if unit_start != i - 1:
            return False
        if not any("数詞" in morphs[k].pos for k in range(unit_start, i)) \
                and prev.morph not in NO_ODAKA_EXCEPTION_WORDS:
            return False
        # 既に尾高なら通常の付属語不干渉でよい
        if nucleus >= n1:
            return False
        if n1 not in (prev.variants or []):
            return False
        return True

    def apply(self, morphs: MorphList, i: int) -> None:
        front, morph = morphs[i - 1], morphs[i]
        unit_start, n1, _ = _front_unit_stats(morphs, i)
        before = front.accent
        front.accent = n1
        front.derived_by = self.rule_id
        morph.accent = 0
        morph.derived_by = self.rule_id
        logic = (
            f"前部「{front.morph}」为 NHK Ⅲ-1 2.1 的「の」接続例外（数詞・順序詞・"
            f"無声化尾高）→ 保留下降；同词条尾高变体 {n1} 型优先（{before}→{n1}），"
            "「の」不干渉"
        )
        morphs.add_report(self, (unit_start, i), logic,
                          morphs.render_range(unit_start, i))


class NaraConnectionRule(Rule):
    """なら／ならば 接続（提示助詞・下がり目挿入型）。

    NHK Ⅲ-1 1.2：名詞接続の なら［〜ナ＼ラ］・ならば［〜ナ＼ラバ］ は起伏式付属語。
      - 前部が平板式 → 付属語核が生きて文節型 N1+1（サケナ＼ラ）。
      - 前部が尾高型 → コメ＼・ナ＼ラ／コメ＼ナラ の両様（本引擎は既存の
        尾高＋核 1 拍目方針に合わせ合流形を採用）。
      - 前部が頭高・中高 → 前部核を保持し、ならは第 2 アクセント単位（ミ＼ソ・ナ＼ラ）。
    NHK Ⅲ-2 1.1b／Ⅲ-3 1.1b：動詞・形容詞接続の なら［〜ナラ］ は平板式付属語の
    「下がり目」挿入型。
      - 前部が平板式 → 前部末拍に下がり目を挿入（モル＼ナラ、アマイ＼ナラ）。
      - 前部が起伏式 → 前部核を保持し、ならは置平（ノ＼ムナラ、タベ＼ルナラ）。
    単独（文頭・区切り記号直後）は 1 型（ナ＼ラ／ナ＼ラバ）。

    旧 R-CONJ-MOD は UniDic の なら に付く M2@1 をそのまま適用して前部を
    置平／核移動していたため、NHK 接続表と食い違っていた（用户確認 2026-12-22：
    「提示助词なら为1调」）。本规则在 R-CONJ-MOD(280) 之前接管所有 なら token。
    """

    rule_id = "R-PART-NARA"
    name = "なら・ならば接続（提示助詞・下がり目挿入型）"
    source_ref = ("NHK Ⅲ-1 1.2（なら［〜ナ＼ラ］・ならば［〜ナ＼ラバ］）"
                  "／Ⅲ-2 1.1b・Ⅲ-3 1.1b（下がり目挿入型）"
                  "＋新明解アクセント辞典 法則71/72/74")
    priority = 290
    phase = RulePhase.DERIVATION

    @staticmethod
    def _ba_tail(morphs: MorphList, i: int) -> int | None:
        if i + 1 >= len(morphs):
            return None
        nxt = morphs[i + 1]
        if (
            not nxt.claimed and nxt.accent is None
            and nxt.morph == "ば" and nxt.pos_head == "助詞"
        ):
            return i + 1
        return None

    def match(self, morphs: MorphList, i: int) -> bool:
        morph = morphs[i]
        if morph.claimed or morph.accent is not None:
            return False
        if morph.lemma != "だ" or morph.pos_head != "助動詞":
            return False
        pron = mora_util.strip_brackets(morph.pron)
        if pron not in ("ナラ", "ナラバ"):
            return False
        if i > 0 and not morphs[i - 1].is_boundary:
            if morphs[i - 1].accent is None:
                return False
            if self._ba_tail(morphs, i) is not None:
                return True
        return True

    def apply(self, morphs: MorphList, i: int) -> None:
        morph = morphs[i]
        pron = mora_util.strip_brackets(morph.pron)
        tail_i = None if pron == "ナラバ" else self._ba_tail(morphs, i)
        end = tail_i if tail_i is not None else i
        if tail_i is not None:
            tail = morphs[tail_i]
            tail.accent = 0
            tail.claimed = True
            tail.derived_by = self.rule_id

        # 単独用法（文頭・句読点直後）
        if i == 0 or morphs[i - 1].is_boundary:
            morph.accent = 1
            morph.derived_by = self.rule_id
            where = "文頭" if i == 0 else f"「{morphs[i - 1].morph}」直後"
            logic = (
                f"{where}に単独で現れる「{morph.morph}」→ 前部が存在しないため、"
                "NHK Ⅲ-1 1.2 の起伏式 なら［〜ナ＼ラ］／ならば［〜ナ＼ラバ］ に従い 调型=1"
            )
            morphs.add_report(self, (i, end), logic, morphs.render_range(i, end))
            return

        prev = morphs[i - 1]
        unit_start, n1, nucleus = _front_unit_stats(morphs, i)
        start_pos = morphs[unit_start].pos_head
        nominal = (
            prev.pos_head in NOMINAL_FRONT_POS
            or start_pos in NOMINAL_FRONT_POS
        )
        verbal = (
            prev.pos_head in ("動詞", "形容詞", "形状詞", "助動詞")
            or start_pos in ("動詞", "形容詞", "形状詞", "助動詞")
        )

        if nominal:
            if nucleus == 0:
                _place_unit_total(morphs, unit_start, end, n1 + 1)
                branch = (
                    "前部平板式＋起伏式付属語なら（アクセント1）→ "
                    f"文節型 = N1 + 1（{n1} + 1；サケナ＼ラ／サケナ＼ラバ）"
                )
                target = (unit_start, end)
            elif nucleus == n1 and n1 > 0:
                _place_unit_total(morphs, unit_start, end, n1)
                branch = (
                    "前部尾高型：NHK Ⅲ-1 表の コメ＼・ナ＼ラ と コメ＼ナラ の両様のうち、"
                    "尾高＋M=1 合流方針に合わせ合流形を採用（前部核保持・なら置平）"
                )
                target = (unit_start, end)
            else:
                morph.accent = 1
                morph.new_unit = True
                branch = (
                    "前部起伏式（頭高・中高）：前部核保持、ならは第2アクセント単位"
                    "（ミ＼ソ・ナ＼ラ；ならのアクセント1）"
                )
                target = (unit_start, end)
            if target[0] == unit_start and (nucleus == 0 or (nucleus == n1 and n1 > 0)):
                for k in range(unit_start, end + 1):
                    morphs[k].derived_by = self.rule_id
            else:
                morph.derived_by = self.rule_id
            logic = f"「{prev.morph}」＋「{morph.morph}」：{branch}"
            result = morphs.render_range(unit_start, end)
            morphs.add_report(self, target, logic, result)
            return

        if verbal:
            if nucleus == 0:
                _place_unit_total(morphs, unit_start, end, n1)
                for k in range(unit_start, end + 1):
                    morphs[k].derived_by = self.rule_id
                branch = (
                    "前部平板式用言＋平板式付属語なら（下がり目挿入型）→ "
                    f"前部末拍に核（文節型 = N1 = {n1}；モル＼ナラ／アマイ＼ナラ）"
                )
            else:
                morph.accent = 0
                morph.derived_by = self.rule_id
                branch = (
                    "前部起伏式用言：前部核保持、ならは置平"
                    "（ノ＼ムナラ／タベ＼ルナラ／ウマ＼イナラ）"
                )
            logic = f"「{prev.morph}」＋「{morph.morph}」：{branch}"
            morphs.add_report(self, (unit_start, end), logic,
                              morphs.render_range(unit_start, end))
            return

        # 連体詞・副詞など名詞・用言以外の前部：起伏式付属語 1 型として扱う
        if nucleus == 0:
            _place_unit_total(morphs, unit_start, end, n1 + 1)
            for k in range(unit_start, end + 1):
                morphs[k].derived_by = self.rule_id
            branch = f"前部平板式 → 付属語核 1 拍目（N1+1 = {n1} + 1）"
        else:
            morph.accent = 1
            morph.new_unit = True
            morph.derived_by = self.rule_id
            branch = "前部起伏式 → 前部核保持・ならを第2アクセント単位（アクセント1）"
        logic = (
            f"「{prev.morph}」（{prev.pos_head}）＋「{morph.morph}」→ "
            f"NHK Ⅲ-1 1.2 の起伏式付属語に準拠：{branch}"
        )
        morphs.add_report(self, (unit_start, end), logic,
                          morphs.render_range(unit_start, end))


class DesuAfterNoRule(Rule):
    """準体助詞「の」＋です（NHK Ⅲ-1 1.2 です［〜デ＼ス］）。

    「来ないのですが」「お会いしたかったのですが」のように、準体助詞「の」の
    後ろに続く「です」は、UniDic 上では前接が助詞のため F 规则の対象外になり、
    默认平板／後続「が」の F2@0 で誤って「デ ス＼」とされていた。
    NHK Ⅲ-1 1.2 の です［〜デ＼ス］（起伏式付属語・アクセント1）に従い：
      - 前部単位が平板 → 文節型 N1+1 で合流（デ＼ス）；
      - 前部が尾高 → 既存の尾高＋M=1 合流方針に合わせ前部核のみ；
      - 前部が起伏（頭高・中高）→ 前部核を保持し、ですを第2単位 デ＼ス に。
    後続の「が」などは通常の F 规则で平板として接続する。
    """

    rule_id = "R-PART-DESU"
    name = "準体助詞の＋です接続（です［〜デ＼ス］）"
    source_ref = "NHK Ⅲ-1 1.2（です［〜デ＼ス］）＋ NHK Ⅲ-1 表"
    priority = 210
    phase = RulePhase.DERIVATION

    def match(self, morphs: MorphList, i: int) -> bool:
        if i <= 0:
            return False
        morph = morphs[i]
        if morph.claimed or morph.accent is not None:
            return False
        if morph.morph != "です" or morph.pos_head != "助動詞":
            return False
        prev = morphs[i - 1]
        if prev.morph != "の" or prev.pos_head != "助詞":
            return False
        if "準体助詞" not in (prev.pos or ""):
            return False
        return prev.accent is not None

    def apply(self, morphs: MorphList, i: int) -> None:
        morph = morphs[i]
        unit_start, n1, nucleus = _front_unit_stats(morphs, i)
        if nucleus == 0:
            _place_unit_total(morphs, unit_start, i, n1 + 1)
            for k in range(unit_start, i + 1):
                morphs[k].derived_by = self.rule_id
            branch = (
                f"前部平板式＋起伏式付属語です（アクセント1）→ 文節型 = N1+1"
                f"（{n1} + 1；デ＼ス）"
            )
            result = morphs.render_range(unit_start, i)
        elif nucleus == n1 and n1 > 0:
            _place_unit_total(morphs, unit_start, i, n1)
            for k in range(unit_start, i + 1):
                morphs[k].derived_by = self.rule_id
            branch = "前部尾高型：合流形（前部核保持・です置平）"
            result = morphs.render_range(unit_start, i)
        else:
            morph.accent = 1
            morph.new_unit = True
            morph.derived_by = self.rule_id
            branch = (
                "前部起伏式：前部核保持、ですを第2単位（デ＼ス，アクセント1）"
            )
            result = morphs.render_range(unit_start, i - 1) + "・" + morphs.render_range(i, i)
        logic = f"「{morphs[i - 1].morph}」＋「です」：{branch}"
        morphs.add_report(self, (unit_start, i), logic, result)


class PartDecidingRule(Rule):
    """付属語決定型（F4 / NHK Ⅲ-1 2.2）：名词核消失、付属語核生效。

    （ぐらい サケグ＼ライ、らしい ミソラシ＼イ——NHK 2.2 所列第 1 形式。）
    """

    rule_id = "R-PART-DECIDING"
    name = "付属語決定型（ぐらい・らしい 等）"
    source_ref = "NHK Ⅲ-1 2.2（付属語決定型）＋ 资料二 UniDic 表12 F4"
    priority = 200
    phase = RulePhase.DERIVATION

    def match(self, morphs: MorphList, i: int) -> bool:
        if not _eligible(morphs, i, F_RULE_FRONT_POS):
            return False
        morph = morphs[i]
        # 「らしい」的分派（2026-10-19，见 docs/UNIDIC_ADJUDICATION.md）：
        # **推量（助動詞）らしい** 只对词表内前件成立（米/酒/みそ/雨/子供 → F4）；
        # 其余前件（人間/学生/プロ/事実/完璧主義…）走核位依存（R-PART-RASHII）。
        # 旧组合词典靠 MeCab 的 助動詞/接尾辞 标注区分两类；官方 2025.12 把
        # **全部** らしい 都标为 助動詞（实测 8 例），品詞轴失效——
        # 故用用户已确认的词表恢复二分（ミソとプロは形態が同一で、他に判別材料がない）。
        if mora_util.strip_brackets(morph.pron) in (RASHII_PRON, "ラシイ"):
            return morphs[i - 1].morph in RASHII_AUX_NOUNS
        f_spec = _parse_f_spec(morph.a_con_type, morphs[i - 1].pos_head)
        if f_spec is not None:
            return f_spec[0] == F4
        return mora_util.strip_brackets(morph.pron) in DECIDING_FALLBACK

    def apply(self, morphs: MorphList, i: int) -> None:
        front, morph = morphs[i - 1], morphs[i]
        unit_start, n1, _nucleus = _front_unit_stats(morphs, i)
        f_spec = _parse_f_spec(morph.a_con_type, front.pos_head)
        if f_spec is not None:
            particle_accent = (f_spec[1] or [1])[0]
            source = f"资料二 表12 F4@{particle_accent}"
        else:
            particle_accent = DECIDING_FALLBACK[mora_util.strip_brackets(morph.pron)]
            source = "NHK Ⅲ-1 2.2"
        # 付属語決定型：按文節型 = N1 + M 配置核，仅清零**紧邻前部**（如 います 的 い）；
        # 更早的动词核保留（用例对照：飲んでいます → ノ＼ンデイマ＼ス，双下降）
        _place_unit_total(morphs, unit_start, i, n1 + particle_accent)
        front.derived_by = morph.derived_by = self.rule_id
        logic = (
            f"「{morph.morph}」为付属語決定型（{source}）→ 名词部分核消失，"
            f"文節型 = N1 + M（{n1} + {particle_accent}），付属語核生效"
        )
        morphs.add_report(self, (i - 1, i), logic, morphs.render_range(i - 1, i))


class PartTaTeRule(Rule):
    """た形・て形（含 たら・たり 系）接续（NHK Ⅲ-2 1.1a/1.2a ＋ 活用形一覧表）。

    规则（前部=動詞）：

    - **平板动词**：た/だ/て/で → 直接連続保持平板（モッタ━）；
      たら/だら/たり/だり → 付属語内に下がり目を挿入（モッタ＼ラ）；
    - **五段（起伏）动词**：动词核保持、付属語直接連続（ノ＼ンダ，ノ＼ンダラ）；
    - **一段・カ変・サ変动词**：核**前移 1 拍**（食べた タ＼ベタ、食べて タ＼ベテ、
      食べたら タ＼ベタラ、来た キ＼タ；供する キョ＼ーシ 的音位由 R-NUCLEUS-SPECIAL
      级联处理）——NHK 活用形一覧表「中止法」列（食べる→``タ＼ベ``）与用户确认。

    冲突说明：词典 ``た`` 的 F 数据（``動詞%F2@1``）对平板动词/一段动词给出与 NHK
    活用形表不同的结果；本规则（资料三 NHK）优先级 205 高于通用 F 规则，按 NHK 表实现。
    """

    rule_id = "R-PART-TA-TE"
    name = "た形・て形接続（一段・カ変・サ変 核前移）"
    source_ref = "NHK Ⅲ-2 1.1a/1.2a（活用形一覧表 食べる→タ＼ベ）"
    priority = 205
    phase = RulePhase.DERIVATION

    def match(self, morphs: MorphList, i: int) -> bool:
        if i <= 0:
            return False
        morph = morphs[i]
        if morph.accent is not None or morph.claimed:
            return False
        if morph.pos_head not in ("助詞", "助動詞"):
            return False
        pron = mora_util.strip_brackets(morph.pron)
        if pron not in TA_TE_SHORT and pron not in TA_TE_TARA:
            return False
        front = morphs[i - 1]
        return front.accent is not None and front.pos_head == "動詞"

    def apply(self, morphs: MorphList, i: int) -> None:
        front, morph = morphs[i - 1], morphs[i]
        pron = mora_util.strip_brackets(morph.pron)
        base = front.accent or 0
        shifted_class = ("一段" in front.conj_type) or ("変格" in front.conj_type)

        if base == 0:
            if pron in TA_TE_TARA:
                _place_total(front, morph, front.mora_count + 1)
                logic = (
                    "前部为平板动词 → たら/たり 接続时于付属語内插入下降核"
                    "（モッタ＼ラ；NHK Ⅲ-2 1.2a）"
                )
            else:
                morph.accent = 0
                logic = "前部为平板动词 → た/て 直接連続，保持平板（モッタ━；NHK Ⅲ-2 1.1a）"
        elif shifted_class:
            before = base
            front.accent = max(1, base - 1)
            morph.accent = 0
            logic = (
                f"前部为一段/カ変/サ変活用（{front.conj_type or '活用型未知'}）→ "
                f"核前移1拍（调型 {before}→{front.accent}；NHK Ⅲ-2 活用形一覧表）"
            )
        else:
            morph.accent = 0
            logic = (
                "前部为五段（起伏）动词 → 动词核保持，付属語直接連続"
                "（ノ＼ンダ；NHK Ⅲ-2 1.1a）"
            )
        front.derived_by = morph.derived_by = self.rule_id
        morphs.add_report(self, (i - 1, i), logic, morphs.render_range(i - 1, i))


class PartDattaRule(Rule):
    """助動詞「だっ（促音便連用形）＋た」→ 〜ダ＼ッタ（NHK Ⅲ-1 1.2）。

    NHK Ⅲ-1 起伏式付属語表原文：「だった［〜ダ＼ッタ］・だって［〜ダ＼ッテ］」——
    核は**促音便連用形「だっ」の 1 拍目（ダ）の直後**にあり、「た」は置平。

    词典把「だった」拆为 ``だっ``（无调型）＋``た``（无调型）两 token，若不介入，
    ``だっ`` 走兜底平板（0）、``た`` 再按文節型取核 → ハズダッタ＼（核が末尾）。
    本规则在「だっ」位置一次定调两个形态素（用例对照・句9：
    はずだったのに → ハズダ＼ッタノニ）。
    """

    rule_id = "R-PART-DATTA"
    name = "助動詞だった・促音便連用形"
    source_ref = "NHK Ⅲ-1 1.2（だった［〜ダ＼ッタ］）"
    priority = 285                        # 让位对象：R-CONJ-MOD(280) 的 M2@1 数据
    phase = RulePhase.DERIVATION          # 与该 NHK 表冲突（资料三优先）

    def match(self, morphs: MorphList, i: int) -> bool:
        if i + 1 >= len(morphs):
            return False
        stem, tail = morphs[i], morphs[i + 1]
        if stem.claimed or tail.claimed:
            return False
        if stem.accent is not None or tail.accent is not None:
            return False
        if stem.morph not in DATTA_STEM or "助動詞" not in stem.pos:
            return False
        if "促音便" not in (stem.conj_form or ""):
            return False
        return tail.morph in DATTA_TAIL and "助動詞" in tail.pos

    def apply(self, morphs: MorphList, i: int) -> None:
        stem, tail = morphs[i], morphs[i + 1]
        stem.accent = 1                   # ダ＼ッ
        tail.accent = 0
        tail.claimed = True
        stem.derived_by = tail.derived_by = self.rule_id
        logic = (
            "助動詞「だっ（促音便連用形）＋た」→ NHK Ⅲ-1 1.2 〜ダ＼ッタ："
            "核は「だっ」の 1 拍目直後、「た」は置平（词典无调型的兜底拆分を上書き）"
        )
        morphs.add_report(self, (i, i + 1), logic, morphs.render_range(i, i + 1))


#: 接尾辞「らしい」的读音与「らし＼い」下降位置（シ の直後＝接尾辞内 2 拍目）
RASHII_PRON: str = "ラシー"

#: **推量（助動詞）らしい** 的前件词表。
#:
#: 规则书依据：NHK Ⅲ-1 2.2）的 サケ／ミソ／コメ 例（酒らしい・みそらしい・米らしい），
#: 以及同节「あしたは雨らしい」推量例；**子供は规则书未载，用户确认 2026-10-19**。
#:
#: 旧组合词典由 MeCab 直接把这几个名词后的 らしい 标成助動詞（aConType 带 名詞%F4@2），
#: 其余标成接尾辞。官方 UniDic-CWJ 2025.12 把**全部** らしい 都标为助動詞（实测 8 例），
#: 于是「ミソラシ＼ー（F4）」与「プ＼ロラシー（核保持）」——两者形态完全相同——
#: 失去了判别材料。故以本表恢复旧的二分为确定性规则：
#: 表内前件 → F4 決定型（R-PART-DECIDING）；表外 → 核位依存（R-PART-RASHII）。
RASHII_AUX_NOUNS: frozenset[str] = frozenset({"米", "酒", "みそ", "雨", "子供"})
RASHII_TAIL_ACCENT: int = 2

#: 接尾辞「らしい」的合法前部品詞（NHK Ⅲ-1 名词接续）
RASHII_FRONT_POS: frozenset[str] = frozenset({"名詞", "代名詞"})
#: 用言（動詞・形容詞・形状詞・助動詞）接続：NHK Ⅲ-2/Ⅲ-3 1.2a の単純型
RASHII_VERBAL_FRONT_POS: frozenset[str] = frozenset(
    {"動詞", "形容詞", "形状詞", "助動詞"}
)


class PartRashiiRule(Rule):
    """接尾辞「らしい」：按**前件定稿核位**二分为替（用户确认；句5）。

    MeCab 把「らしい」分成两类（实测）：

    - **助動詞**（米らしい・酒らしい・雨らしい／``a_con_type`` 带 ``名詞%F4@2``）
      → 由 ``R-PART-DECIDING``（F4 付属語決定型）担当 → コメラシ＼イ；
    - **接尾辞-形容詞的**（完璧主義らしい・人間らしい／``accent_raw``=2・``C1``）
      → 本规则担当。此前被 ``R-COMPOUND-C1`` 在 i=0 消费并把前件置平。

    本规则为**后处理校验型**（``phase=VALIDATION``）：在推导遍（含核合法性移位）
    全部结束之后执行，此时前件的 ``accent`` 已是**定稿值**——

    - 前件为**平板型**（核なし）**または尾高型**（核が最終拍）→ 前件核消失、
      ``らし＼い`` 生效（NHK Ⅲ-1 187「彼はとても［ニンゲンラシ＼イ］」、
      同 1489 米＝尾高 → コメラシ＼イ）；
    - 前件が**起伏式で核が語中**（頭高・中高）→ **前件の核を保持**し、
      ``らしい`` は下降しない（完璧主義らしい → カンペキシュ＼ギラシー）。

    ※ **「平板＋尾高」で二分するのが要点**（用户指摘）：NHK Ⅲ-1 一覧表で中高型
    として掲げられる 卵（タマゴ）が本質性らしい で 〜ラシ＼イ となるのは、
    タマゴに**尾高の音調**があり、尾高は平板と同様に らしい へ直結するため。
    従って判定は「核が語中か」であり、「0 调か否か」ではない——
    言葉（コトバ＝尾高）らしい → コトバラシ＼ー（核保持の コトバ＼ラシー は誤り）。

    ※ 校验型实现要点：``match`` **不得**因 ``accent is not None`` 而回避——接尾辞
    らしい在推导遍已由 ``R-LEX-DICT`` 取到词典值 2，本规则必须能覆盖之；代以
    ``derived_by`` 作**重入保护**（否则 ``run_engine`` 的 ``while`` 循环空转至 guard=16）。
    """

    rule_id = "R-PART-RASHII"
    name = "らしい（接尾辞／助動詞）・前件核位依存（校验遍）"
    source_ref = ("用户确认（句5・平板／尾高 → らし＼い）＋ NHK Ⅲ-1 2.2／187・1489"
                  "＋ NHK Ⅲ-2/Ⅲ-3 1.2a（用言＋らし＼い：単純型）")
    priority = 265                        # 低于 R-NUCLEUS-SPECIAL(1000)，故在其后执行
    phase = RulePhase.VALIDATION

    def match(self, morphs: MorphList, i: int) -> bool:
        if i <= 0:
            return False
        morph = morphs[i]
        if morph.derived_by == self.rule_id:
            return False                   # 重入保护
        # 接尾辞／助動詞の**両方**を受け持つ（判定軸は品詞ではなく「核が語中か」）：
        # 官方 UniDic-CWJ 2025.12 の らしい は多くが 助動詞 だが、
        # 完璧主義らしい のような「前件核保持」は 助動詞 でも成立する必要がある。
        if morph.pos_head not in ("接尾辞", "助動詞"):
            return False
        if mora_util.strip_brackets(morph.pron) not in (RASHII_PRON, "ラシイ"):
            return False
        if morphs[i - 1].morph in RASHII_AUX_NOUNS:
            return False                   # 推量らしい（F4）→ R-PART-DECIDING
        front = morphs[i - 1]
        if (front.pos_head not in RASHII_FRONT_POS
                and front.pos_head not in RASHII_VERBAL_FRONT_POS):
            return False
        return front.accent is not None    # 前件核位须已定稿

    def apply(self, morphs: MorphList, i: int) -> None:
        front, morph = morphs[i - 1], morphs[i]
        # 前部は**アクセント単位**で見る（完璧＋主義 等の複合前部に対応）
        unit_start, n1, nucleus = _front_unit_stats(morphs, i)
        if front.pos_head in RASHII_VERBAL_FRONT_POS:
            if nucleus == 0:
                _place_unit_total(morphs, unit_start, i, n1 + RASHII_TAIL_ACCENT)
                for k in range(unit_start, i + 1):
                    morphs[k].derived_by = self.rule_id
                branch = (
                    "前部が平板式用言 → らし＼い（〜ラシ＼イ）が付属語核として成立"
                    "（NHK Ⅲ-2/Ⅲ-3 1.2a 単純型）"
                )
                target = (unit_start, i)
                result = morphs.render_range(unit_start, i)
            else:
                morph.accent = RASHII_TAIL_ACCENT
                morph.new_unit = True
                morph.derived_by = self.rule_id
                branch = (
                    "前部が起伏式用言 → 前部核保持、らし＼いを第2アクセント単位"
                    "（NHK Ⅲ-2/Ⅲ-3 1.2a ノ＼ム・ラシ＼イ）"
                )
                target = (unit_start, i)
                result = (morphs.render_range(unit_start, i - 1)
                          + "・" + morphs.render_range(i, i))
            logic = f"「{front.morph}」＋「{morph.morph}」：{branch}"
            morphs.add_report(self, target, logic, result)
            return
        # 核が語中にある場合のみ「前件核保持」。平板（核なし）と尾高（核が最終拍）は
        # 前件側に語中の下がり目が無いため、らしい へ直結して「らし＼い」が立つ。
        mid_nucleus = 0 < nucleus < n1
        if not mid_nucleus:
            _place_unit_total(morphs, unit_start, i, n1 + RASHII_TAIL_ACCENT)
            shape = "平板型" if nucleus == 0 else "尾高型"
            branch = f"前件为{shape} → 前件核消失，「らし＼い」直結（与付属語決定型同型）"
        else:
            morph.accent = 0
            front.derived_by = self.rule_id
            branch = (
                f"前件为起伏式且核在语中（核 {front.accent}／{front.mora_count} 拍）→ "
                "前件の核を保持し、「らしい」は下降しない"
            )
        morph.derived_by = self.rule_id
        logic = f"「{front.morph}」＋接尾辞「らしい」：{branch}"
        morphs.add_report(self, (i - 1, i), logic, morphs.render_range(i - 1, i))
