"""阶段一：tdmelodic 组合词典基础分析（离线查表，确切匹配）。

契约（``AGENT.md`` 3.1 / 3.3 接口 1）：

- 使用宿主 ``mecab-python3`` + 组合词典 ``$(mecab-config --dicdir)/tdmelodic``
  做**确切匹配**的词法/声调基础分析；词典路径经 ``mecab-config --dicdir`` 动态拼接，
  禁止硬编码；
- **硬约束：禁止调型推测**——不调用 ``tdmelodic-s2ya`` / ``tdmelodic-sy2a``，
  不使用 ``td_service.py``（已退出分析链路）；
- 产出「资料一」：结构化形态素（表層形/発音/読み/原型/品詞/活用型/活用形/
  調型（数字或未收录标记）/拍数），供阶段二规则引擎（``stage2_rules``）使用；
  另附 UniDic 原生字段 ``goshu``（語種）、``a_con_type``（アクセント結合型 C1–C5/F 系列）、
  ``a_mod_type``（アクセント修飾型 M 系列）——即「资料二」UniDic 手册规则的词典原生依据。

运行期 feature 列序由**词典剖面**（:class:`DictionaryProfile`）声明，不再硬编码。
运行期默认剖面由 ``rules_config.json`` 的 ``dictionary.default`` 决定
（当前 = ``unidic-2025.12``）；``tdmelodic-2.1.2`` 仅是无配置时的**最后兜底**
（实测核对，共 26 个逗号分隔字段）::

    f[0..3]  品詞・品詞細分類1-3      → pos（以 ``-`` 连接、忽略 ``*``）
    f[4]     活用型                   → conj_type
    f[5]     活用形                   → conj_form
    f[6]     読み                     → reading
    f[7]     語彙素（原形）            → lemma
    f[8]     語彙素表記
    f[9]     発音                     → pron / pron_raw
    f[10]    語彙素表記（基底）
    f[11]    発音（基底）
    f[12]    語種（漢/和/固/外…）      → goshu
    f[23]    アクセント型              → accent_raw（数字 / 逗号多调型 / @）
    f[24]    アクセント結合型（C1–C5 等）→ a_con_type
    f[25]    アクセント修飾型（M1@M 等）→ a_mod_type

**列数不唯一（实测）**：该组合词典是「UniDic 2.1.2 基础词条（26 列）」与
「tdmelodic 推断词条（**27 列**：多出 1 个尾部空列）」拼接而成——25 句语料实测
387 个 26 列节点 + 51 个 27 列节点（后者恰为 ``@``+``[]`` 推断条目）。
故剖面以**可接受列数集合**（:attr:`DictionaryProfile.field_counts`）建模；
索引 0–25 的语义对两种行一致（实测：27 列行的 f[23] 仍为 ``@``、f[9] 仍含 ``[]``）。

官方 2025.12 剖面（``unidic-2025.12``）为 **29 列**：f[0..16] 与上完全一致，
iConType/fConType 前移至 f[17]/f[18]、新增語彙素細分類 f[19]、
kana 系后移至 f[20..23]，**aType/aConType/aModType = f[24]/f[25]/f[26]**，无 `@`/`[]` 编码。
详见 ``docs/UNIDIC_ROLE_DESIGN.md`` §1.3。

控制台展示行按契约投影为 8 列：表層形/発音/読み/原型/品詞/活用型/活用形/調型。

「調型」列取值：数字（``0``=平板、``N``=第 N 拍后下降）、逗号分隔多调型（如 ``0,1``）、
``@``（大音调词典未收录）、空串（付属語等无固有调型）。

``@`` 的处理（关键，依据见 :func:`mora_util.decode_bracket_accent`）：
大音调词典推断词条会把声调编码进「発音」字段的 ``[]`` 标记（``]`` 所在拍即声调核）。
「``@`` + ``[]``」的词**不是**无音调——解码后按词典确切匹配直取
（``accent_source="bracket"``，``is_unknown=False``）；
只有「``@`` 且无括号」才是真正未收录（``accent_source="unknown"``），
交由阶段二兜底规则处理（禁止用 s2ya 推测补齐）。

同形語修正表（``homograph_overrides``，位于 ``rules_config.json``）：
对组合词典与项目验收样例不一致的词做**确定性显式覆盖**
（如 米→コメ/2、盛る→0），不引入任何推测；覆盖后 ``accent_source="homograph"``。
"""

from __future__ import annotations

import argparse
import csv
import logging
import os
import re
import subprocess
import sys
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import mora_util

logger = logging.getLogger(__name__)

#: MeCab 节点类型（mecab-python3 常量）
_MECAB_NOR_NODE = 0
_MECAB_UNK_NODE = 1
_MECAB_BOS_NODE = 2
_MECAB_EOS_NODE = 3

#: 剖面 id 的环境变量覆盖（免改配置文件即可 A/B 或回滚）
PROFILE_ENV_VAR = "UTAER_UNIDIC_PROFILE"
#: 词典目录的环境变量覆盖（绝对路径，优先级最高）
DIC_ENV_VAR = "UTAER_UNIDIC_DIC"


@dataclass(frozen=True)
class DictionaryProfile:
    """词典剖面：MeCab feature 的列布局与语义能力（阶段0 引入）。

    一项剖面描述「某一本词典的运行期 feature 长什么样、哪些列是什么」。
    新增词典 = 新增一项剖面（+ ``rules_config.json`` 的 ``dictionary.profiles`` 条目），
    而不是改一串散落的索引常量。设计依据与全量字段对照见
    ``docs/UNIDIC_ROLE_DESIGN.md`` §1.3。

    :param field_counts: **可接受的 feature 列数集合**（组合词典实测存在 26/27 两种行）
    :param anchors: 启动探针锚点 ``(文本, 期望 pos, 期望 読み)``；不符即视为剖面/词典错配
    :param has_bracket_encoding: 是否使用 ``@`` + 発音 `[]` 标记承载「推断调型」
        （仅旧组合词典有此约定；官方 UniDic-CWJ 直接给数字型 aType）
    :param strict_field_count: 列数不符时是否中止（配置 ``dictionary.strict_field_count`` 可覆盖）
    """

    id: str
    default_dir: str
    field_counts: tuple[int, ...]
    pos_indices: tuple[int, ...]
    conj_type: int
    conj_form: int
    reading: int
    lemma: int
    pron: int
    goshu: int
    accent_type: int
    accent_con_type: int
    accent_mod_type: int
    has_bracket_encoding: bool
    anchors: tuple[tuple[str, str, str], ...]
    strict_field_count: bool = True


#: 无配置回退剖面：旧组合词典（UniDic 2.1.2 kana-accent + neologd + tdmelodic 推断拼接）。
#: 运行期默认由 ``rules_config.json`` 的 ``dictionary.default`` 决定（当前 = 官方 2025.12）；
#: 本剖面仅在配置文件缺失/损坏时作为最后兜底。
PROFILE_TDMELODIC_2_1_2 = DictionaryProfile(
    id="tdmelodic-2.1.2",
    default_dir="tdmelodic",
    field_counts=(26, 27),           # 基础词条 26 列 / tdmelodic 推断词条 27 列（尾部多 1 空列）
    pos_indices=(0, 1, 2, 3),
    conj_type=4,
    conj_form=5,
    reading=6,
    lemma=7,
    pron=9,
    goshu=12,
    accent_type=23,
    accent_con_type=24,
    accent_mod_type=25,
    has_bracket_encoding=True,
    anchors=(("猫", "名詞-普通名詞-一般", "ネコ"),),
)

#: 候选剖面：官方 現代書き言葉UniDic ver.2025.12（29 列，自带 aType/aConType/aModType）
PROFILE_UNIDIC_2025_12 = DictionaryProfile(
    id="unidic-2025.12",
    default_dir="unidic-2025.12",
    field_counts=(29,),
    pos_indices=(0, 1, 2, 3),
    conj_type=4,
    conj_form=5,
    reading=6,
    lemma=7,
    pron=9,
    goshu=12,
    accent_type=24,
    accent_con_type=25,
    accent_mod_type=26,
    has_bracket_encoding=False,
    anchors=(("猫", "名詞-普通名詞-一般", "ネコ"), ("走る", "動詞-一般", "ハシル")),
)

#: 已注册剖面：``id -> DictionaryProfile``
PROFILES: dict[str, DictionaryProfile] = {
    p.id: p for p in (PROFILE_TDMELODIC_2_1_2, PROFILE_UNIDIC_2025_12)
}

#: 无配置时的**最后兜底**剖面 id（保持阶段0 之前的行为）。
#: 注意：这不是运行期默认——运行期默认由 ``rules_config.json`` 的
#: ``dictionary.default`` 决定（当前 = ``unidic-2025.12``）。
DEFAULT_PROFILE_ID = PROFILE_TDMELODIC_2_1_2.id

# --- 兼容别名：默认剖面的列索引（既有引用保持有效；新代码请用剖面对象） ---
FEATURE_POS_INDICES = PROFILE_TDMELODIC_2_1_2.pos_indices
FEATURE_CONJ_TYPE = PROFILE_TDMELODIC_2_1_2.conj_type
FEATURE_CONJ_FORM = PROFILE_TDMELODIC_2_1_2.conj_form
FEATURE_READING = PROFILE_TDMELODIC_2_1_2.reading
FEATURE_LEMMA = PROFILE_TDMELODIC_2_1_2.lemma
FEATURE_PRON = PROFILE_TDMELODIC_2_1_2.pron
FEATURE_GOSHU = PROFILE_TDMELODIC_2_1_2.goshu
FEATURE_ACCENT_TYPE = PROFILE_TDMELODIC_2_1_2.accent_type
FEATURE_ACCENT_CON_TYPE = PROFILE_TDMELODIC_2_1_2.accent_con_type
FEATURE_ACCENT_MOD_TYPE = PROFILE_TDMELODIC_2_1_2.accent_mod_type
#: 默认剖面的主列数（组合词典另有 27 列的推断条目行，见 ``field_counts``）
FEATURE_FIELD_COUNT = PROFILE_TDMELODIC_2_1_2.field_counts[0]

#: 声调来源标记（写入 :class:`Morph.accent_source`，供规则报告生成 logic 文案）
ACCENT_SOURCE_ATYPE = "atype"        # 词典 aType 列直接给出数字
ACCENT_SOURCE_BRACKET = "bracket"    # @ 词经「発音」字段 [] 标记解码
ACCENT_SOURCE_HOMOGRAPH = "homograph"  # 同形語修正表覆盖
ACCENT_SOURCE_EMPTY = "empty"        # 词典收录但无固有调型（付属語等）
ACCENT_SOURCE_UNKNOWN = "unknown"    # 真未收录（@ 且无括号）


class Stage1Error(RuntimeError):
    """阶段一错误（词典缺失、MeCab 初始化失败等）。"""


class FeatureLayoutError(Stage1Error):
    """feature 列布局与词典剖面不符（列数/语义域/锚点）。

    这是**必须中止**的错误：错配时 :func:`_split_feature` 只会静默读到错列
    （实测：29 列词典配 26 列剖面 → 调型列读到读音 ``コメ`` → ``parse_accent_value``
    返回 None → 全词退化为兜底平板），不报错就无从察觉。
    """


# ------------------------------------------------ 词典剖面解析 / feature 列校验
def resolve_profile(profile_id: str | None = None) -> DictionaryProfile:
    """按 id 取剖面；``None``/空 → 默认剖面；未知 id → :class:`Stage1Error`。"""
    if not profile_id:
        return PROFILES[DEFAULT_PROFILE_ID]
    try:
        return PROFILES[profile_id]
    except KeyError:
        raise Stage1Error(
            f"未知的词典剖面 id={profile_id!r}；可用：{sorted(PROFILES)}"
            "（见 rules_config.json 的 dictionary 节 / docs/UNIDIC_ROLE_DESIGN.md）"
        ) from None


def profile_from_config(config: dict[str, Any] | None = None) -> DictionaryProfile:
    """由配置解析生效剖面：``UTAER_UNIDIC_PROFILE`` ＞ ``dictionary.default`` ＞ 默认剖面。"""
    section = (config or {}).get("dictionary") or {}
    return resolve_profile(os.environ.get(PROFILE_ENV_VAR) or section.get("default"))


def _strict_field_count_from_config(config: dict[str, Any] | None) -> bool | None:
    """``dictionary.strict_field_count``（未配置时返回 None，沿用剖面默认）。"""
    value = ((config or {}).get("dictionary") or {}).get("strict_field_count")
    return bool(value) if isinstance(value, bool) else None


def _mecab_dic_base() -> Path:
    """``mecab-config --dicdir``（MeCab 词典根目录；禁止硬编码）。"""
    try:
        out = subprocess.check_output(
            ["mecab-config", "--dicdir"], text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.CalledProcessError) as exc:
        raise Stage1Error(
            "无法执行 `mecab-config --dicdir`：请确认宿主已安装 mecab / libmecab-dev"
            "（见《本项目配置教程.md》3.3）"
        ) from exc
    return Path(out)


def dic_path_spec(
    profile: DictionaryProfile, config: dict[str, Any] | None = None
) -> str:
    """返回词典路径的**原始规格**（尚未拼接 ``mecab-config --dicdir``）。

    优先级：``UTAER_UNIDIC_DIC`` ＞ ``rules_config.json`` 的
    ``dictionary.profiles[<剖面 id>].dir`` ＞ 剖面内置默认目录名。
    该函数供 :func:`resolve_dic_path` 与服务层元数据缓存共用，避免重复实现优先级逻辑。
    """
    entry = (((config or {}).get("dictionary") or {}).get("profiles") or {}).get(profile.id) or {}
    return str(os.environ.get(DIC_ENV_VAR) or entry.get("dir") or profile.default_dir)


def resolve_dic_path(
    profile: DictionaryProfile | None = None, config: dict[str, Any] | None = None
) -> Path:
    """解析词典目录（阶段0：路径可配置，默认结果与既往行为完全一致）。

    优先级见 :func:`dic_path_spec`；相对路径拼到 ``$(mecab-config --dicdir)`` 之下。

    :raises Stage1Error: ``mecab-config`` 不可执行或词典目录不存在。
    """
    profile = profile or profile_from_config(config)
    raw = dic_path_spec(profile, config)
    dic_path = Path(raw)
    if not dic_path.is_absolute():
        dic_path = _mecab_dic_base() / dic_path
    if not dic_path.is_dir():
        raise Stage1Error(
            f"词典目录不存在：{dic_path}（剖面 {profile.id}）——"
            "请按《tdmelodic 配置教程.md》3.16 安装词典，"
            f"或用环境变量 {DIC_ENV_VAR} / rules_config.json 的 dictionary.profiles 指定路径"
        )
    return dic_path


def _normalize_value(value: str) -> str:
    """``*`` 归一化为空串（词典的「无值」标记）。"""
    return "" if value == "*" else value


#: aConType 列语义域：``C1``–``C5`` / ``P`` 系列 / ``名詞%F1`` 等 F 规格（可逗号并列）
_CON_TYPE_TOKEN = re.compile(r"^(?:[^,]*%)?[CFP]\d+(?:@-?\d+)?$")
#: aModType 列语义域：``M1@1`` 等 M 系列
_MOD_TYPE_TOKEN = re.compile(r"^M\d+(?:@-?\d+)?$")


def _join_pos(parts: list[str], profile: DictionaryProfile) -> str:
    """品詞取 ``profile.pos_indices``，忽略空值与 ``*``，以 ``-`` 连接。"""
    values = (
        _normalize_value(parts[i] if i < len(parts) else "") for i in profile.pos_indices
    )
    return "-".join(value for value in values if value)


def _check_field_count(
    parts: list[str], profile: DictionaryProfile, surface: str = ""
) -> None:
    """列数校验（热路径）：不符即中止，防静默列错位。"""
    if not profile.strict_field_count:
        return
    if len(parts) not in profile.field_counts:
        raise FeatureLayoutError(
            f"feature 列数与词典剖面不符（表層形={surface!r}）："
            f"剖面 {profile.id} 期望 {profile.field_counts} 列，实际 {len(parts)} 列。"
            "错配会导致静默列错位（如把读音当成调型），已中止。"
            "请核对 rules_config.json 的 dictionary.default / "
            f"{PROFILE_ENV_VAR} / {DIC_ENV_VAR} 是否指向了对应的词典。"
        )


def _check_field_layout(
    parts: list[str], profile: DictionaryProfile, surface: str = ""
) -> None:
    """列数 + 语义域校验（启动探针用；比热路径多查三列调型数据的取值形态）。"""
    _check_field_count(parts, profile, surface)

    def value(index: int) -> str:
        return _normalize_value(parts[index]) if index < len(parts) else ""

    a_type, a_con, a_mod = (
        value(profile.accent_type),
        value(profile.accent_con_type),
        value(profile.accent_mod_type),
    )
    ok_accent = a_type in ("", "@") or all(p.isdigit() for p in a_type.split(",") if p)
    ok_con = not a_con or all(_CON_TYPE_TOKEN.match(p) for p in a_con.split(","))
    ok_mod = not a_mod or bool(_MOD_TYPE_TOKEN.match(a_mod))
    if not (ok_accent and ok_con and ok_mod):
        raise FeatureLayoutError(
            f"词典 feature 的调型列取值不符合剖面 {profile.id}"
            f"（表層形={surface!r}）：aType={a_type!r} aConType={a_con!r} aModType={a_mod!r}；"
            "疑似词典与剖面错配（如把 kana/读音列当成了调型列）。"
        )


def _tagger_dic_dir(tagger: Any) -> str | None:
    """取 tagger 实际加载的词典目录（``dictionary_info().filename`` 的父目录）。"""
    try:
        filename = getattr(tagger.dictionary_info(), "filename", "") or ""
    except Exception:  # MeCab 抛通用异常；探针不应因此中断
        return None
    if not filename:
        return None
    try:
        return str(Path(filename).resolve().parent)
    except OSError:
        return None


def validate_profile(tagger: Any, profile: DictionaryProfile) -> None:
    """启动探针：核对实际加载的词典与剖面声明是否一致；不符即中止。

    检查三项：① 锚点词的 pos/読み（防「同列数不同词典」）；
    ② feature 列数与三列调型数据的语义域（防「列错位」）。
    """
    for text, expect_pos, expect_reading in profile.anchors:
        node = tagger.parseToNode(text)
        while node is not None and not (
            node.stat == _MECAB_NOR_NODE and (node.surface or "").strip()
        ):
            node = node.next
        if node is None:
            raise FeatureLayoutError(
                f"启动探针失败：词典无法解析锚点词 {text!r}（剖面 {profile.id}）"
            )
        parts = next(csv.reader([node.feature or ""]))
        _check_field_layout(parts, profile, node.surface)
        pos = _join_pos(parts, profile)
        reading = parts[profile.reading] if profile.reading < len(parts) else ""
        if pos != expect_pos or reading != expect_reading:
            raise FeatureLayoutError(
                f"启动探针失败：词典与剖面 {profile.id} 的锚点不符——{text!r} 实际 "
                f"pos={pos!r} 読み={reading!r}，剖面期望 pos={expect_pos!r} "
                f"読み={expect_reading!r}。请确认 rules_config.json 的 dictionary 节与所用词典匹配。"
            )


@dataclass(frozen=True)
class Morph:
    """「资料一」形态素（不可变；阶段二拷贝为可变工作状态）。

    ``pron`` 为去括号的干净发音（拍数计算与渲染依据）；
    ``pron_raw`` 为词典原始発音（可能含 ``[]`` 标记，用于阶段一原始解析展示）。
    """

    idx: int
    morph: str          # 表層形
    lemma: str          # 原型
    reading: str        # 読み（注音基础）
    pron: str           # 発音（已去除 [] 标记）
    pron_raw: str       # 词典原始発音（可能含 [] 标记）
    pos: str            # 品詞（``-`` 分隔，如 名詞-普通名詞-一般）
    conj_type: str      # 活用型（无则空串）
    conj_form: str      # 活用形（无则空串）
    accent_raw: str     # 調型：数字 / 逗号分隔多调型 / ""（无固有调型）/ "@"（未收录）
    mora_count: int     # 拍数（モーラ数）
    is_unknown: bool    # 真未收录（@ 且无括号标记）的归一化布尔值
    accent_source: str  # 声调来源（ACCENT_SOURCE_* 之一）
    goshu: str = ""         # 語種（漢/和/固/外…；用于兜底规则的語種倾向表）
    a_con_type: str = ""    # アクセント結合型（资料二 C1–C5 / F 系列；复合词规则依据）
    a_mod_type: str = ""    # アクセント修飾型（资料二 M 系列；活用形规则依据）


@dataclass(frozen=True)
class Stage1Result:
    """阶段一结果：资料一形态素序列 + 原始解析展示行。"""

    input: str
    morphs: tuple[Morph, ...]
    raw_lines: tuple[str, ...]


def _import_mecab() -> Any:
    """延迟导入 MeCab（mecab-python3）；Windows 上回退到 fugashi 适配器。"""
    try:
        import MeCab  # type: ignore[import-not-found]
    except ImportError:
        try:
            import mecab_compat as MeCab  # type: ignore[no-redef]
        except ImportError as exc:  # pragma: no cover - 环境缺失时的兜底
            raise Stage1Error(
                "未安装 mecab-python3 / fugashi：无法初始化 MeCab 兼容层"
            ) from exc
    return MeCab


def get_tdmelodic_dic_path() -> Path:
    """（兼容保留）默认组合词典路径 ``$(mecab-config --dicdir)/tdmelodic``。

    新代码请用 :func:`resolve_dic_path`（支持配置与环境变量）。

    :raises Stage1Error: ``mecab-config`` 不可执行或词典目录不存在。
    """
    return resolve_dic_path(PROFILE_TDMELODIC_2_1_2)


#: Tagger 缓存：(剖面 id, 词典路径) → Tagger（进程内复用，避免重复初始化）
_TAGGER_CACHE: dict[tuple[str, str], Any] = {}
#: Tagger 登记表：id(tagger) → 剖面（缓存持有强引用，id 不会复用）
_TAGGER_PROFILES: dict[int, DictionaryProfile] = {}
#: 词典目录（realpath）→ 剖面（供 build_tagger 之外构造的 tagger 反查）
_PROFILE_BY_DIR: dict[str, DictionaryProfile] = {}


def build_tagger(
    dic_path: Path | str | None = None,
    profile: DictionaryProfile | None = None,
    config: dict[str, Any] | None = None,
) -> Any:
    """构建（并缓存）MeCab Tagger，并执行**启动探针**（剖面/词典错配即中止）。

    同一进程内按 ``(剖面 id, 词典路径)`` 缓存。默认参数下行为与既往一致：
    剖面 = ``tdmelodic-2.1.2``，词典 = ``$(mecab-config --dicdir)/tdmelodic``。

    :raises Stage1Error: 词典缺失 / MeCab 初始化失败。
    :raises FeatureLayoutError: 词典与剖面错配（列数/调型列语义域/锚点）。
    """
    profile = profile or profile_from_config(config)
    strict = _strict_field_count_from_config(config)
    if strict is not None and strict != profile.strict_field_count:
        profile = replace(profile, strict_field_count=strict)
    path = str(dic_path) if dic_path is not None else str(resolve_dic_path(profile, config))
    key = (profile.id, path)
    if key not in _TAGGER_CACHE:
        mecab = _import_mecab()
        try:
            tagger = mecab.Tagger(f"-d {path}")
        except Exception as exc:  # MeCab 抛出的是通用 Exception
            raise Stage1Error(f"MeCab 初始化失败（词典：{path}）：{exc}") from exc
        validate_profile(tagger, profile)
        _TAGGER_CACHE[key] = tagger
        _TAGGER_PROFILES[id(tagger)] = profile
        try:
            _PROFILE_BY_DIR[str(Path(path).resolve())] = profile
        except OSError:
            pass
    return _TAGGER_CACHE[key]


def _profile_for(tagger: Any) -> DictionaryProfile:
    """取 tagger 对应的词典剖面：登记表 → 词典目录反查 → 默认剖面。"""
    profile = _TAGGER_PROFILES.get(id(tagger))
    if profile is not None:
        return profile
    dic_dir = _tagger_dic_dir(tagger)
    if dic_dir is not None:
        profile = _PROFILE_BY_DIR.get(dic_dir)
        if profile is not None:
            return profile
    return PROFILES[DEFAULT_PROFILE_ID]


@dataclass(frozen=True)
class _FeatureFields:
    """从 26 列 feature 中提取的关键字段（``*`` 已归一化为空串）。"""

    pron: str
    reading: str
    lemma: str
    pos: str
    conj_type: str
    conj_form: str
    a_type: str
    goshu: str
    a_con_type: str
    a_mod_type: str


def _split_feature(
    feature: str, profile: DictionaryProfile | None = None, surface: str = ""
) -> _FeatureFields:
    """按**词典剖面**的列布局拆分 MeCab feature；``*`` 归一化为空串。

    品詞取 ``profile.pos_indices``，忽略空值与 ``*``，以 ``-`` 连接（资料一约定，
    如 ``名詞-普通名詞-一般`` / ``助詞-格助詞``）。

    注意：部分字段（如 aConType ``"動詞%F2@0,名詞%F1"``）含逗号并被 MeCab
    以双引号包裹，故用 :mod:`csv` 做引号感知拆分，而非朴素 ``str.split``。
    列数由 :func:`_check_field_count` 校验（不符即中止，防静默列错位）。
    """
    profile = profile or PROFILES[DEFAULT_PROFILE_ID]
    parts = next(csv.reader([feature]))
    _check_field_count(parts, profile, surface)

    def field(index: int) -> str:
        value = parts[index] if index < len(parts) else ""
        return "" if value == "*" else value

    return _FeatureFields(
        pron=field(profile.pron),
        reading=field(profile.reading),
        lemma=field(profile.lemma),
        pos=_join_pos(parts, profile),
        conj_type=field(profile.conj_type),
        conj_form=field(profile.conj_form),
        a_type=field(profile.accent_type),
        goshu=field(profile.goshu),
        a_con_type=field(profile.accent_con_type),
        a_mod_type=field(profile.accent_mod_type),
    )


def _resolve_accent(pron_raw: str, a_type: str) -> tuple[str, str, bool, str]:
    """解析调型，返回 ``(干净发音, accent_raw, is_unknown, accent_source)``。

    规则（与模块 docstring 一致）：

    - ``a_type`` 为数字/逗号多调型 → 直取（``atype``）；
    - ``a_type == "@"`` 且発音含 ``[]`` 标记 → 解码为核位置（``bracket``，非未收录）；
    - ``a_type == "@"`` 且无标记 → 真未收录（``unknown``）；
    - ``a_type`` 为空 → 无固有调型（``empty``，如付属語）。
    """
    if a_type == "@":
        clean, decoded, had_brackets = mora_util.decode_bracket_accent(pron_raw)
        if had_brackets and decoded is not None:
            return clean, str(decoded), False, ACCENT_SOURCE_BRACKET
        return mora_util.strip_brackets(pron_raw), "@", True, ACCENT_SOURCE_UNKNOWN
    if a_type:
        return mora_util.strip_brackets(pron_raw), a_type, False, ACCENT_SOURCE_ATYPE
    return mora_util.strip_brackets(pron_raw), "", False, ACCENT_SOURCE_EMPTY


def _build_morph(
    surface: str,
    fields: _FeatureFields | None,
    idx: int,
    is_mecab_unknown: bool,
    overrides: dict[str, dict[str, Any]],
) -> Morph:
    """由 MeCab 字段组装单个 :class:`Morph`（含调型解析与同形語覆盖）。"""
    if is_mecab_unknown or fields is None:
        # MeCab 分词失败（词典亦未收录）：仅保留表層形；读音仅在可假名化时保留
        kana_surface = surface if all(
            mora_util.is_katakana(ch) or 0x3041 <= ord(ch) <= 0x3096 for ch in surface
        ) else ""
        morph = Morph(
            idx=idx, morph=surface, lemma=surface,
            reading=surface if kana_surface else "",
            pron=kana_surface, pron_raw=kana_surface, pos="未知語",
            conj_type="", conj_form="",
            accent_raw="@", mora_count=mora_util.mora_count(kana_surface),
            is_unknown=True, accent_source=ACCENT_SOURCE_UNKNOWN,
        )
    else:
        pron, accent_raw, is_unknown, accent_source = _resolve_accent(fields.pron, fields.a_type)
        morph = Morph(
            idx=idx, morph=surface, lemma=fields.lemma or surface,
            reading=fields.reading,
            pron=pron, pron_raw=fields.pron, pos=fields.pos,
            conj_type=fields.conj_type, conj_form=fields.conj_form,
            accent_raw=accent_raw, mora_count=mora_util.mora_count(pron),
            is_unknown=is_unknown, accent_source=accent_source,
            goshu=fields.goshu, a_con_type=fields.a_con_type, a_mod_type=fields.a_mod_type,
        )

    # 同形語修正表（确定性显式覆盖，优先级最高）
    override = overrides.get(surface)
    if isinstance(override, dict):
        reading = str(override.get("reading", morph.reading))
        pron_override = override.get("pron")
        pron = str(pron_override) if pron_override else morph.pron
        accent_raw = str(override["accent_raw"]) if "accent_raw" in override else morph.accent_raw
        pos = str(override["pos"]) if "pos" in override else morph.pos
        a_con_type = str(override["a_con_type"]) if "a_con_type" in override else morph.a_con_type
        morph = Morph(
            idx=morph.idx, morph=morph.morph, lemma=morph.lemma, reading=reading,
            pron=pron, pron_raw=str(pron_override) if pron_override else morph.pron_raw,
            pos=pos, conj_type=morph.conj_type, conj_form=morph.conj_form,
            accent_raw=accent_raw, mora_count=mora_util.mora_count(pron),
            is_unknown=False, accent_source=ACCENT_SOURCE_HOMOGRAPH,
            goshu=morph.goshu, a_con_type=a_con_type, a_mod_type=morph.a_mod_type,
        )
    elif override is not None:
        logger.warning("homograph_overrides[%s] 应为对象，已忽略", surface)
    return morph


def render_raw_line(morph: Morph) -> str:
    """渲染阶段一原始解析行（Tab 分隔 8 列，按契约投影，供控制台展示）。

    発音列：括号解码词显示词典原始発音（保留 ``[]``，便于核对来源），
    其余显示干净发音。
    """
    display_pron = morph.pron_raw if morph.accent_source == ACCENT_SOURCE_BRACKET else morph.pron
    return "\t".join([
        morph.morph, display_pron, morph.reading, morph.lemma, morph.pos,
        morph.conj_type, morph.conj_form, morph.accent_raw,
    ])


def parse_nodes(
    text: str,
    tagger: Any,
    overrides: dict[str, dict[str, Any]] | None = None,
) -> tuple[Morph, ...]:
    """单遍遍历 MeCab 节点，组装 :class:`Morph` 序列（idx 从 0 起）。

    跳过 BOS/EOS 与纯空白节点。节点数据在遍历中即时提取（不保留节点引用）。
    """
    overrides = overrides or {}
    profile = _profile_for(tagger)
    morphs: list[Morph] = []
    node = tagger.parseToNode(text)
    while node is not None:
        stat = node.stat
        surface = node.surface or ""
        if stat not in (_MECAB_BOS_NODE, _MECAB_EOS_NODE) and surface.strip():
            fields: _FeatureFields | None = None
            if stat != _MECAB_UNK_NODE:
                feature = node.feature or ""
                if feature and not feature.startswith("BOS/EOS"):
                    fields = _split_feature(feature, profile, surface)
            morphs.append(
                _build_morph(surface, fields, len(morphs), stat == _MECAB_UNK_NODE, overrides)
            )
        node = node.next
    return tuple(morphs)


def analyze(
    text: str,
    tagger: Any | None = None,
    homograph_overrides: dict[str, dict[str, Any]] | None = None,
) -> Stage1Result:
    """阶段一入口：精确查表分析 ``text``，返回「资料一」与展示行。

    :raises ValueError: 文本为空或全空白。
    :raises Stage1Error: 词典缺失或 MeCab 初始化失败。
    """
    if not text or not text.strip():
        raise ValueError("输入文本为空，无法进行阶段一分析")
    if tagger is None:
        tagger = build_tagger()
    morphs = parse_nodes(text, tagger, homograph_overrides)
    raw_lines = tuple(render_raw_line(m) for m in morphs) + ("EOS",)
    return Stage1Result(input=text, morphs=morphs, raw_lines=raw_lines)


def dump_raw_nodes(text: str, tagger: Any | None = None) -> list[str]:
    """调试辅助：逐节点打印 stat/surface/feature，用于人工核对列布局。"""
    if tagger is None:
        tagger = build_tagger()
    lines: list[str] = []
    node = tagger.parseToNode(text)
    while node is not None:
        lines.append(f"stat={node.stat}\tsurface={node.surface!r}\tfeature={node.feature!r}")
        node = node.next
    return lines


def _main(argv: list[str] | None = None) -> int:
    """自检入口：``python3 stage1_analyzer.py "米を盛る" [--dump]``。"""
    parser = argparse.ArgumentParser(
        description="阶段一：tdmelodic 组合词典基础分析（确切匹配，禁止调型推测）"
    )
    parser.add_argument("text", help="待分析文本")
    parser.add_argument("--dump", action="store_true", help="打印 MeCab 原始节点（列布局核对）")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")

    # 局部导入：自检入口读取同形語修正表；核心分析不依赖 env_util
    from env_util import load_rules_config

    config = load_rules_config()
    overrides = config.get("homograph_overrides", {})

    try:
        tagger = build_tagger()
        if args.dump:
            print("===== MeCab 原始节点（列布局核对用）=====")
            for line in dump_raw_nodes(args.text, tagger):
                print(line)
            print()
        result = analyze(args.text, tagger, overrides)
    except (Stage1Error, ValueError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    print("===== 阶段一：词典基础分析（确切匹配，禁止推测）=====")
    for line in result.raw_lines:
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
