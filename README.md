# Jitendex 中文版 Yomitan → MDX 转换工具

本仓库包含将 **Jitendex.org [2026-08-11] 中文版 全库校订去重版**
（`jitendex-yomitan-zh` Yomitan 词典包）转换为 MDict **MDX/MDD** 格式的处理代码、
样式资源与翻译表。

> 词典源数据（约 470 MB）与生成的词典成品（约 55 MB）因体积与上游许可原因
> 不纳入 Git，仅保留在本地目录，详见 `.gitignore` 与 [LICENSE.md](LICENSE.md)。

## 成品（本地生成，不入库）

- `fixed/Jitendex.org [2026-08-11] 中文版 全库校订去重版/`
  - 基础版：`.mdx`（51.9 MB，572,514 条记录）、`.mdd`（4.9 MB，250 个资源）
- `fixed/Jitendex.org [2026-08-11] 中文版 全库校订去重版（音调版）/`
  - 在基础版上优化词头振假名拆分（按 JmdictFurigana 及对齐规则），
    并为词头追加音调核序号（⓪/①/②/③…；NHK 多单位音调以 `①・⓪` 同一 span 显示）；
    所有词头均走过一遍追加流程并完成第四轮全量修复（形容词 con_table、受身形、
    数词・助数词、NHK 多单位、表记变体传播）。135,455 个唯一（表记,读音）对带音调。
  - 音调审核明细（仅收录有疑点词条）本地生成于
    `reports/after_accent/音调审核明细.md` 与 `.csv`（不入库）。
- `fixed/Jitendex例句词典/`
  - 从源词典抽取全部 26,076 条唯一例句（按 Tatoeba 编号去重），每条例句独立成条，
    保留原 Jitendex 样式、逐字 ruby、关键词高亮与中文译文。
- `fixed/Jitendex例句词典（全句音调版）/`
  - 例句词典的全量音调版（不覆盖上一步）：以 Utaer 文档（`third_party/Utaer-Doc` 的 NHK 日本語発音アクセント新辞典
    Ⅰ/Ⅱ/Ⅲ 规则书与 UniDic 手册；规则引擎纳入 `tools/utaer_engine/`）与
    UniDic-CWJ 2025.12 推导全句音调；读音/音调先按 **Utaer 文档音调资料 > 大辞林 >
    例句自带 ruby** 校正后重算；按句子级 H/L 标记决定高音与下降位置，最高点以与
    前接横线连体的 `┐` 下降线表示；不设音调开关（始终显示）。维护工作流见
    [MDX_CONVERSION.md](MDX_CONVERSION.md) 的“例句音调词典维护工作流”。
    规则依据（NHK Ⅰ/Ⅱ/Ⅲ、UniDic 手冊 表9–12、新明解アクセント辞典 法则0–99）
    与全部引擎规则的对应关系见
    [tools/utaer_engine/RULE_REGISTRY.md](tools/utaer_engine/RULE_REGISTRY.md)。
    审核清单本地生成于 `reports/after_example_tuning/例句音调审核清单.md/.csv`
    （读音修正表 `例句读音修正表.csv`，均不入库）；自主校验见
    `reports/例句音调自主校验.md`、回归测试见 `reports/例句音调规则回归测试.md`（均不入库）。
- 详细转换说明、优化、汉化与 EBWin4 链接兼容修复见
  [MDX_CONVERSION.md](MDX_CONVERSION.md)。

## 仓库内容

| 路径 | 说明 |
|---|---|
| `tools/yomitan2mdx.py` | Yomitan → MDX/MDD 主转换器（合并同键记录、追加假名检索键、渲染图片、`entry://` 链接、`CompatMDictWriter` 键排序/分块兼容、汉化与 EBWin4 单字符链接兼容） |
| `tools/verify_conversion.py` | 对照源数据自检脚本（31 项检查） |
| `tools/audit_broken_links.py` | EBWin4 失效链接审计脚本 |
| `tools/extract_capsules.py` | 从源词典提取胶囊文字与悬浮提示 |
| `tools/build_capsule_translation.py` | 生成胶囊/提示中文翻译审核表 |
| `tools/build_english_table.py` | 生成英文界面标记/残留英文审核表 |
| `tools/accent_sources.py` | 只读解析 NHK 日本語発音アクセント新辞典 / デジタル大辞泉 MDX，导出音调核表缓存 |
| `tools/extract_nhk_adj_forms.py` | 只读提取 NHK 形容词 con_table 活用形音调缓存（`reports/nhk_adj_forms.pkl`） |
| `tools/accent_core.py` | 音调判定引擎：UniDic 单 token 完全匹配优先，回退音调词典精确检索；含纯假名 NHK 检索、お/ご 前缀、形容词 con_table、受身形规则、数词权威与 NHK 多单位音调（`①・⓪`）；冲突/多候选标记 |
| `tools/main_pitch_fixes.py` | 主词典音调复核覆盖表（A/C/D/E/F/G 与第四轮 D1/E 的逐条词典/规则依据与 POS 级覆盖） |
| `tools/furigana_split.py` | 词头振假名拆分（JmdictFurigana 位置数据 + DP 对齐回退） |
| `tools/update_mdx_accent.py` | 音调标注与振假名拆分版 MDX/MDD 生成 + 审核明细 + D3/F 表记变体传播输出 |
| `tools/reading_authority.py` | 例句读音/音调权威校正（Utaer 文档 NHK 音调资料 > 大辞林 > 例句 ruby）、复合词 ruby 校验、复合词/活用形校验 |
| `tools/numeral_authority.py` | 数词读音/アクセント权威索引（NHK/大辞林 数词条目规范化）＋ NHK Ⅱ 数词・助数词读法回退（含 億/兆、日期/时刻、促音/连浊、分=分钟/分数区分） |
| `tools/example_pitch_engine.py` | 接入 `tools/utaer_engine/` 的全句音调引擎（读音/整词校正 hook、数词权威合并、主词典修复词条调型对齐、NHK 形容词活用形 con_table（ク/シク活用）、`もう` 语境、假定形ば下降点、连续 H 无下降点、假名文字种判别（これら/コレラ）、句子级 H/L、多下降核/┐ 连体 HTML 渲染，无音调开关） |
| `tools/example_pitch_main_fixes.py` | 例句音调词典与已修复主词典对齐的精选词条/词性/整词覆盖表（2026-12-22 二轮＋追加复核，含 まま②） |
| `tools/example_pitch_audit.py` | 例句不确定音调条目审核分类（未知词/读音修正/多核/规则口径/词典冲突） |
| `tools/utaer_engine/` | 从本地 Utaer 项目（MIT）纳入的 NHK 规则引擎；含 Windows fugashi 适配、读音 hook、接頭辞 P1/P2/P4/P6/P13/P14、付属語连链、の例外、なら/なさい/ない類/ましょう/らしい/にくい・やすい/そうだ推量/すぎる/接尾辞たち（R-SUF-TACHI）/受身（R-AUX-PASSIVE） 等规则；规则登录见 `RULE_REGISTRY.md`，详见其 README/LICENSE |
| `tools/pitch_lib.py` | （旧版）Touitsu 音调核逻辑的 Python 移植，保留备查 |
| `tools/pitch_sentence.py` | （旧版）例句全句音调分析/渲染，已由 `example_pitch_engine.py` 取代 |
| `tools/example_dict_lib.py` | 例句抽取、去重与样式渲染公共库 |
| `tools/build_example_dict.py` | 构建 `Jitendex例句词典` |
| `tools/build_example_pitch_dict.py` | 构建调优后的 `Jitendex例句词典（全句音调版）` 与审核清单 |
| `tools/assets/style.css` | 自写 IE11 兼容样式表（改编自 Jitendex `styles.css`，CC BY-SA 4.0） |
| `tools/assets/ATTRIBUTION.md` | 写入成品与 MDX 头部/版权词条的完整署名与改动说明 |
| `tools/assets/EXAMPLE_ATTRIBUTION.md` | 例句词典署名与许可说明 |
| `tools/data/*.csv` | 经审核的胶囊/提示与界面标记中文翻译表（转换器输入） |
| `licenses/HanaMinA-LICENSE.txt` | 花園フォント许可全文 |
| `MDX_CONVERSION.md` | 转换细节、验收记录与复现命令 |
| `LICENSE.md` | 版权与许可说明 |

## 环境与复现

需要 Python 3.10+、`mdict-utils>=1.3.14` 与 `fugashi>=1.3`（音调/例句相关脚本）：

```bat
python -m pip install -r requirements.txt
```

音调核对与例句分词还需本机准备：

- UniDic（默认 `..\unidic-cwj-202512`），通过 `--unidic` / `--mecabrc` 指定
- NHK 日本語発音アクセント新辞典 / 大辞泉 MDX（通过 `--nhk` / `--daijisen` 传给
  `tools\accent_sources.py`；仅只读解析并生成 `reports\accent_db.pkl` 缓存）
- 大辞林 MDX（例句读音权威校正用，通过 `--daijirin` 传给 `build_example_pitch_dict.py`，
  仅只读、不分发；默认缓存 `reports/daijirin_readings.pkl`）
- Utaer 项目（WSL `~/Utaer`，MIT）及 Utaer 文档（`third_party/Utaer-Doc`）
  仅作本地参考；规则引擎源码已纳入 `tools/utaer_engine/`，参考文档、NHK 规则书与词典原件不入库
- JmdictFurigana 2.3.1+2026-11-25 的 `JmdictFurigana.json`（放在
  `third_party\JmdictFurigana\`，已 gitignore；可从
  https://github.com/Doublevil/JmdictFurigana/releases 获取）

将源 Yomitan 词典包放在
`jitendex-yomitan-zh-full-review-dedup-20260927/`（目录名可用参数指定），然后：

```bat
python tools\yomitan2mdx.py "jitendex-yomitan-zh-full-review-dedup-20260927" "fixed" --overwrite --translation-table "tools\data\capsule_translation_table.csv" --ui-translation-table "tools\data\english_ui_translation_table.csv"
python tools\verify_conversion.py "jitendex-yomitan-zh-full-review-dedup-20260927" "fixed\Jitendex.org [2026-08-11] 中文版 全库校订去重版" --translation-table "tools\data\capsule_translation_table.csv" --ui-translation-table "tools\data\english_ui_translation_table.csv"
```

音调标注与例句词典的完整复现命令见
[MDX_CONVERSION.md](MDX_CONVERSION.md) 的“音调标注与例句词典”章节；
各脚本用法亦见脚本头部注释。

## 许可与版权

- 词典数据及转换成品沿用上游 **CC BY-SA 4.0**（© Stephen Kraus 2023–2026；
  中文版仓库 greyindex/jitendex-yomitan-zh），并包含 JMdict/EDRDG、Tatoeba
  （CC BY 2.0 FR）、Kanji alive（CC BY 4.0）、JmdictFurigana（CC BY-SA）、
  Jiten Global（CC BY-SA 4.0）、HanaMinA（Hanazono Font License / SIL OFL 1.1）
  等来源成果。
- `tools/utaer_engine/` 为本地 Utaer 项目的 MIT 许可代码摘录（© 2026 RainyBread），
  保留其 `LICENSE` 与 `README.md`；NHK 日本語発音アクセント新辞典规则书/词典与
  大辞林、大辞泉仅作本机只读参考，不随仓库或成品分发。
- `tools/assets/style.css` 改编自 Jitendex `styles.css`（CC BY-SA 4.0），
  未使用 Yomitan 扩展的 GPL-3.0 CSS。
- 成品目录随附 `ATTRIBUTION.md` 与 `HanaMinA-LICENSE.txt`，MDX 头部 `Description`
  与词典内“Jitendex-ZH 版权与署名”词条均写入完整署名。
- 完整声明见 [LICENSE.md](LICENSE.md) 与
  [tools/assets/ATTRIBUTION.md](tools/assets/ATTRIBUTION.md)。

## 不入库的本地资源

以下目录/文件已写入 `.gitignore`，不随仓库提交：

- `jitendex-yomitan-zh-full-review-dedup-20260927/`：源 Yomitan 词典包（只读）
- `fixed/`、`output/`、`*.mdx`、`*.mdd`：生成的词典成品与试跑产物
- `reports/`：审核表、自检/审计/批量检索报告及诊断临时文件
- `third_party/pangloss/`：仅用于可行性验证的第三方 pangloss 二进制及其
  GPL-3.0 许可文件（未包含在本仓库中）
- `third_party/JmdictFurigana/`：JmdictFurigana 位置数据（CC BY-SA，约 35 MB，
  仅本地使用，不入库）
