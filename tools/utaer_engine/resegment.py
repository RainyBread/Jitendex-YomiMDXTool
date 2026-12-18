"""整词再切分（确定性词典分解）——M3 里程碑新增的管线预步骤。

两类触发（见 :func:`resegment_unknowns`）：

1. **真未收录整词**（``is_unknown``）→ 贪心最左最长分解（``R-DECOMP-LEX``）；
2. **``word_splits`` 修正表**（用户确认制）→ 按显式清单分解（``R-SPLIT-LEX``）。
   词典层噪声的典型：neologd 把「この道」收成 ``名詞-固有名詞-一般`` + ``@``
   整词条目，导致 この/道 不分开、调型也被推断值（コノ＼ミチ）夺走；
   而同一批的 その道/あの道/どの道 在词典里本就是两个词。
   **不做通用的「連体詞开头就拆」规则**——实测 この世/この頃 是正经词条
   （有真实调型 0/0,3），通用规则会误伤；故按最小修正原则逐条登记。

背景（实测）：组合词典对大音调词典未收录（``@`` 且无 ``[]`` 标注）的整词
（如「住民税」在某些形态下、生造词、罕见复合词）可能只给出一个无调型的形态素；
此时若直接走兜底规则，会丢失复合词规则（资料二 C1–C5 / 资料三 NHK Ⅰ複合名詞）
可推导的调型。

本模块以**确定性词典分解**弥补：把整词按组合词典条目切分为已知成分
（成分调型全部来自确切查表，逐层递归直至可用），再交由阶段二规则引擎处理
（复合词规则 → 核合法性校验）。**不引入任何推测**（禁用 s2ya/sy2a 的约束同样适用）。

算法（贪心最左最长，确定性）：

1. 对每个「真未收录」（``is_unknown``）且表層形长度 ≥ 2 的形态素尝试分解；
2. 在切分点自右向左枚举（等价于最左最长），左右两段分别用组合词典解析；
   解析结果中若含新的未收录成分 → 递归分解该成分；任一单字未收录成分
   → 该切分失败，继续尝试更短的左段；
3. 全部分解成功 → 以成分形态素替换原形态素（idx 连续重编号），
   并登记 ``R-DECOMP-LEX`` 报告条目（六字段，供 rule_report.json）。

分解产物随后进入阶段二：例如 住民税 → ［住民（C3 后部「税」）］，
由 ``R-COMPOUND-C3`` 得 ジューミン＼ゼイ，再由 ``R-NUCLEUS-SPECIAL``
前移为 ジューミ＼ンゼイ（与 NHK 辞典用例一致）。
"""

from __future__ import annotations

import logging
from typing import Any

import mora_util
import stage1_analyzer
from stage2_rules.base import MorphList, MorphState

logger = logging.getLogger(__name__)

#: 分解递归深度上限（确定性保护；表層形为短词，正常深度 ≤ 2）
MAX_DEPTH = 4

#: 报告条目（六字段契约）
_RULE_ID = "R-DECOMP-LEX"
_RULE_NAME = "未知词再切分（确定性词典分解）"
_SOURCE_REF = "总 AGENTS.md §9＋AGENT.md 3.1（词典确切匹配；禁止调型推测）"

#: 整词分解修正表（``word_splits``）命中的报告条目——与「未收录再切分」区分：
#: 触发者是**用户确认**（词典层噪声：整词条目的分词与调型都不合验收样例），
#: 而非「未收录」。依据 CLAUDE.md §3.4「最小修正原则：优先修正表＞预处理＞规则」。
_SPLIT_RULE_ID = "R-SPLIT-LEX"
_SPLIT_RULE_NAME = "整词分解修正表（用户确认的确定性分解）"
_SPLIT_SOURCE_REF = "用户确认（同形語修正表的分解维度；见 CLAUDE.md §3.4）"

#: 整词合并修正表（``word_merges``）命中的报告条目——``word_splits`` 的对称机制。
_MERGE_RULE_ID = "R-MERGE-LEX"
_MERGE_RULE_NAME = "整词合并修正表（用户确认的确定性合并）"
_MERGE_SOURCE_REF = "用户确认（整词修正表的合并维度；见 CLAUDE.md §3.4）"


def _resolve_term(
    term: str,
    tagger: Any,
    overrides: dict[str, dict[str, Any]],
    depth: int = 0,
) -> tuple[Any, ...] | None:
    """解析单个词段；含未收录成分时递归分解。全部分量可用才返回形态素元组。"""
    if not term or depth > MAX_DEPTH:
        return None
    morphs = stage1_analyzer.parse_nodes(term, tagger, overrides)
    if not morphs:
        return None
    resolved: list[Any] = []
    for morph in morphs:
        if not morph.is_unknown:
            resolved.append(morph)
            continue
        if len(morph.morph) < 2:          # 单字未收录：无法再分
            return None
        sub = _decompose(morph.morph, tagger, overrides, depth + 1)
        if sub is None:
            return None
        resolved.extend(sub)
    return tuple(resolved)


def _decompose(
    surface: str,
    tagger: Any,
    overrides: dict[str, dict[str, Any]],
    depth: int = 0,
) -> tuple[Any, ...] | None:
    """贪心最左最长分解：返回成分形态素元组；无法分解返回 None。"""
    if len(surface) < 2 or depth > MAX_DEPTH:
        return None
    for split in range(len(surface) - 1, 0, -1):
        left = _resolve_term(surface[:split], tagger, overrides, depth + 1)
        if left is None:
            continue
        right = _resolve_term(surface[split:], tagger, overrides, depth + 1)
        if right is None:
            continue
        return left + right
    return None


def decompose(
    surface: str,
    tagger: Any | None = None,
    overrides: dict[str, dict[str, Any]] | None = None,
) -> tuple[Any, ...] | None:
    """对外入口：确定性分解 ``surface``（供自检与调试使用）。"""
    if tagger is None:
        tagger = stage1_analyzer.build_tagger()
    return _decompose(surface, tagger, overrides or {}, depth=0)


def _resolve_explicit(
    surface: str,
    pieces: list[str],
    tagger: Any,
    overrides: dict[str, dict[str, Any]],
) -> tuple[Any, ...] | None:
    """按 ``word_splits`` 的显式清单解析整词：每段都须为**单一且已收录**的形态素。

    与 :func:`_decompose` 的区别：切分点由用户裁定而非贪心搜索（修正表语义），
    但成分的读音/调型仍**全部来自词典确切查表**（不引入推测）。
    """
    if len(pieces) < 2 or "".join(pieces) != surface:
        logger.warning("word_splits[%s] 成分拼接不等于原词（%s），已忽略",
                       surface, "＋".join(pieces))
        return None
    resolved: list[Any] = []
    for piece in pieces:
        morphs = stage1_analyzer.parse_nodes(piece, tagger, overrides)
        if len(morphs) != 1 or morphs[0].is_unknown:
            logger.warning("word_splits[%s] 的成分「%s」非单一已收录形态素，已忽略",
                           surface, piece)
            return None
        resolved.append(morphs[0])
    return tuple(resolved)


def apply_word_merges(
    ctx: MorphList, word_merges: dict[str, dict[str, Any]]
) -> int:
    """按 ``word_merges`` 把连续 token 合并为单一合成形态素；返回合并组数。

    用途（2026-10-19）：官方 UniDic-CWJ 2025.12 把字母串拆成单字母条目
    （``TV`` → ``T``＋``V``，读 ティー＋ブイ），而日语惯例读 ``TV``＝テレビ。
    配置示例::

        "word_merges": {"TVアニメ": {"reading": "テレビアニメ",
                                    "pron": "テレビアニメ",
                                    "pos": "名詞-普通名詞-一般",
                                    "accent_raw": "4"}}

    合并后的读音/调型**由修正表指定**（用户确认值）；这是 ``word_splits`` 的
    对称机制（一个拆、一个并），同属「修正表 > 预处理 > 规则」的最小修正层。
    """
    if not word_merges:
        return 0
    new_morphs: list[MorphState] = []
    reports: list[dict[str, Any]] = []
    i = 0
    while i < len(ctx):
        hit: tuple[str, dict[str, Any], int] | None = None
        for surface, spec in word_merges.items():
            joined, j = "", i
            while j < len(ctx) and len(joined) < len(surface):
                joined += ctx[j].morph
                j += 1
            # 仅在词典**确实拆开**时合并（≥2 token）；单词已等于表層形则不动
            # （避免干扰旧词典的整词条目——修正表只补词典拆碎的场景）
            if joined == surface and j - i >= 2:
                hit = (surface, spec, j)
                break
        if hit is None:
            new_morphs.append(ctx[i])
            i += 1
            continue

        surface, spec, j = hit
        pron = str(spec.get("pron") or spec.get("reading") or surface)
        start = len(new_morphs)
        merged = MorphState(
            idx=0,                                  # 稍后统一重编
            morph=surface,
            lemma=surface,
            reading=str(spec.get("reading") or pron),
            pron=pron,
            pos=str(spec.get("pos") or "名詞-普通名詞-一般"),
            conj_type="",
            conj_form="",
            accent_raw=str(spec.get("accent_raw") or "0"),
            mora_count=mora_util.mora_count(pron),
            is_unknown=False,
            accent_source="homograph",              # 用户确认的修正值
            derived_by=_MERGE_RULE_ID,
        )
        new_morphs.append(merged)
        parts = [ctx[k].morph for k in range(i, j)]
        reports.append({
            "rule_id": _MERGE_RULE_ID,
            "name": _MERGE_RULE_NAME,
            "source_ref": _MERGE_SOURCE_REF,
            "target": [start, start],
            "logic": (
                f"词表合并「{'＋'.join(parts)}」→「{surface}」"
                f"（读音/调型按用户确认值 {pron} / {merged.accent_raw}）"
            ),
            "result": mora_util.render_accent(pron, int(merged.accent_raw)),
        })
        i = j

    if not reports:
        return 0
    ctx.clear()
    ctx.extend(new_morphs)
    for k, morph in enumerate(ctx):
        morph.idx = k
    ctx.report[:0] = reports
    logger.info("整词合并：%d 组", len(reports))
    return len(reports)


def resegment_unknowns(
    ctx: MorphList,
    tagger: Any,
    overrides: dict[str, dict[str, Any]],
    word_splits: dict[str, list[str]] | None = None,
) -> int:
    """对上下文中的整词执行**确定性分解**；返回成功分解的词数。

    两类触发（同一机制，报告 rule_id 不同）：

    1. 真未收录整词（``is_unknown``）→ 贪心最左最长分解 → ``R-DECOMP-LEX``；
    2. ``word_splits`` 修正表命中的整词（用户确认：词典整词条目的分词与调型
       均不合验收样例，如「この道」被 neologd 收成固有名詞整词）→ 按清单分解
       → ``R-SPLIT-LEX``。成分照旧全部来自词典确切查表。

    成功分解时：以成分形态素（:class:`MorphState`）替换原形态素并重编号 idx，
    且在 ``ctx.report`` 头部插入对应条目（先于后续规则触发顺序）。
    """
    word_splits = word_splits or {}
    new_morphs: list[MorphState] = []
    reports: list[dict[str, Any]] = []

    for morph in ctx:
        forced = word_splits.get(morph.morph)
        if forced is not None:
            parts = _resolve_explicit(morph.morph, list(forced), tagger, overrides)
            rule_id, rule_name, source_ref = _SPLIT_RULE_ID, _SPLIT_RULE_NAME, _SPLIT_SOURCE_REF
            reason = "整词分解修正表（用户确认）"
        elif morph.is_unknown and len(morph.morph) >= 2:
            parts = _decompose(morph.morph, tagger, overrides, depth=0)
            rule_id, rule_name, source_ref = _RULE_ID, _RULE_NAME, _SOURCE_REF
            reason = "整词未收录（@ 且无 [] 标注）"
        else:
            new_morphs.append(morph)
            continue
        if parts is None or len(parts) < 2:
            new_morphs.append(morph)
            continue

        start = len(new_morphs)
        for part in parts:
            new_morphs.append(MorphState.from_morph(part))
        reports.append({
            "rule_id": rule_id,
            "name": rule_name,
            "source_ref": source_ref,
            "target": [start, len(new_morphs) - 1],
            "logic": (
                f"「{morph.morph}」{reason} → "
                f"按组合词典条目确定性切分为 " + "＋".join(p.morph for p in parts)
            ),
            "result": "".join(p.pron for p in parts),
        })

    if not reports:
        return 0

    ctx.clear()
    ctx.extend(new_morphs)
    for i, morph in enumerate(ctx):
        morph.idx = i
    ctx.report[:0] = reports
    logger.info("再切分：%d 个整词被确定性分解", len(reports))
    return len(reports)
