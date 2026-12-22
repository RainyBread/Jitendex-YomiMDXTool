# 版权与许可说明 / License & Attribution Notice

本仓库是 **Jitendex 中文版（jitendex-yomitan-zh）** Yomitan 词典包到 MDict
（MDX/MDD）格式的转换工具仓库。词典源数据与生成的词典文件体积较大或沿用上游
许可，不纳入 Git，仅保存在本地工作目录（见 `.gitignore` 与 `README.md`）。
无论是否纳入本仓库，词典数据及其转换成品均按下列上游许可与署名要求提供。

## 1. 词典数据与转换成品：CC BY-SA 4.0

- **中文版 Jitendex（jitendex-yomitan-zh）**
  - 仓库：https://github.com/greyindex/jitendex-yomitan-zh/
  - 版本：Jitendex.org [2026-08-11] 中文版 全库校订去重版
  - 来源为 Jitendex / JMdict / Tatoeba，沿用原署名与许可。
  - 历史词频来自 Jiten Global 26-09-19 / CC BY-SA 4.0。
- **Jitendex（原版）**
  - Original Jitendex by Stephen Kraus. Support the original project:
    https://ko-fi.com/jitendex
  - © 2025 Stephen Kraus — Creative Commons Attribution-ShareAlike 4.0
    International (CC BY-SA 4.0), https://creativecommons.org/licenses/by-sa/4.0/
  - You are free to use, modify, and redistribute Jitendex files under the
    terms of the Creative Commons Attribution-ShareAlike License (V4.0).
  - Jitendex includes material from several copyrighted sources in compliance
    with the terms and conditions of those projects.
- **转换成品（`fixed/` 下的 MDX/MDD 等）** 是对上述词典包的格式转换产物，
  沿用 **CC BY-SA 4.0**；包括基础 MDX、音调标注与振假名拆分版 MDX，以及
  `Jitendex例句词典`（及其全句音调版）。成品目录内附 `ATTRIBUTION.md`
  （完整署名与改动说明）、`HanaMinA-LICENSE.txt`，并在 MDX 头部 `Description`
  与词典内版权词条中写入完整署名。
- **音调标注与全句音调数据**：由本项目脚本基于本地 UniDic 及音调词典的
  单条音调核数值核对生成，仅为派生数值与读音对齐信息；音调词典原件不随本仓库
  或成品分发。
- **`tools/assets/style.css`** 改编自 Jitendex 的 `styles.css`
  （Copyright (C) 2025 Stephen Kraus，CC BY-SA 4.0），为跨阅读器兼容去除了
  CSS 嵌套、自定义属性与 `color-mix()`，同样以 CC BY-SA 4.0 提供；文件头保留
  版权与改动声明。未包含 Yomitan 扩展的 GPL-3.0 样式表。
- 完整的逐项署名与转换改动说明见
  [`tools/assets/ATTRIBUTION.md`](tools/assets/ATTRIBUTION.md)。

## 2. 上游数据与第三方组件

- **JMdict（EDICT 等）**：词典数据由 Electronic Dictionaries Research Group
  (EDRDG) 提供，https://www.edrdg.org/ （EDRDG License）。
- **Tatoeba**：例句（含本包的中文翻译）来自 Tatoeba，https://tatoeba.org/ ，
  许可是 CC BY 2.0 FR，https://creativecommons.org/licenses/by/2.0/fr/ 。
- **Kanji alive**：例句发音音频由 Kanji alive 项目提供，CC BY 4.0。
- **JmdictFurigana**：词头注音位置信息来自 JmdictFurigana 项目，CC BY-SA。
  版本 2.3.1+2026-11-25（`third_party/JmdictFurigana/JmdictFurigana.json`，
  本地数据已由 `.gitignore` 排除，可从
  https://github.com/Doublevil/JmdictFurigana/releases 获取）。
- **UniDic（unidic-cwj-202512）**：词头音调 `aType` 与例句分词/读音
  来自国立国語研究所（NINJAL）的 UniDic，按 GPL / LGPL / BSD 三许可发布，
  https://clrd.ninjal.ac.jp/unidic/ 。词典数据不随本仓库分发，脚本通过
  `--unidic` 指向本机目录。
- **NHK 日本語発音アクセント新辞典 / 大辞林 / デジタル大辞泉**：仅作为本地用户
  词典，在 UniDic 未完全匹配或读音/音调校准时只读核对（不修改、不分发原文或资源）。
- **新明解日本語アクセント辞典 第2版**：仅作为本地只读的规则复核资料（アクセント
  習得法則、見出しアクセントの確認），不修改、不复制原文，不随仓库或成品分发。
- **Utaer 文档（`third_party/Utaer-Doc`）**：音调相关的第一权威资料，含
  NHK 日本語発音アクセント新辞典 Ⅰ/Ⅱ/Ⅲ 规则书、UniDic 手册等；参照优先级为
  Utaer 文档（NHK 规则/音调资料）> 大辞林 > 例句自带 ruby。仅本地只读参考，
  不随仓库或成品分发。
- **Utaer**：本地 Utaer 项目（WSL `~/Utaer`，MIT License，© 2026 RainyBread）的
  确定性音调规则引擎（依 Utaer 文档 / `third_party/Utaer-Doc` 的 NHK 规则书与
  UniDic 2025.12）已摘录纳入 `tools/utaer_engine/`，并保留原 `LICENSE` 与改动说明
  （`README.md`）；参考文档文本不随仓库分发。
- **Touitsu**：旧版全句音调核逻辑参考本地 Touitsu 项目 `web/lib/pitch.js`，
  其 Python 移植（`tools/pitch_lib.py`、`tools/pitch_sentence.py`）保留备查；
  调优后的例句音调版已改用 `tools/utaer_engine/` 规则引擎。
- **HanaMinA / 花園フォント**：罕见字字形 SVG 来自 Hanazono Font / HanaMinA
  （GlyphWiki Project），双重许可：Hanazono Font License 与 SIL Open Font
  License 1.1；全文见 [`licenses/HanaMinA-LICENSE.txt`](licenses/HanaMinA-LICENSE.txt)。
- **插图与外部图像**：`jitendex/graphics/*.avif` 的作者与许可保留在各词条的
  图片署名（graphic-attribution）链接中（主要为 Wikimedia Commons 的 CC 作品）。
- **构建依赖**：`mdict-utils`（MIT，https://github.com/liuyug/mdict-utils ），
  仅在运行转换/校验脚本时使用，不随本仓库分发。
- **pangloss**（GPL-3.0，https://github.com/daxida/pangloss ）：仅在前期可行性
  验证中使用，生成的代码/样式未进入本仓库或成品；本地二进制放在
  `third_party/pangloss/`，已由 `.gitignore` 排除。
- **转换规则参考**：跨阅读器 `entry://` 链接规则与 MDX 审计约定参考本地
  `_fixtools`（外部工具，不随本仓库分发）。

- **构建依赖（音调/例句）**：`fugashi`（MIT，https://github.com/polm/fugashi ），
  运行音调核对与例句分词时使用，不随本仓库分发。

## 3. 转换工具代码

`tools/` 下的 Python 脚本（`yomitan2mdx.py`、`verify_conversion.py`、
`audit_broken_links.py`、`extract_capsules.py`、`build_capsule_translation.py`、
`build_english_table.py`，以及音调/例句相关的 `accent_sources.py`、
`accent_core.py`、`furigana_split.py`、`update_mdx_accent.py`、`pitch_lib.py`、
`pitch_sentence.py`、`reading_authority.py`、`example_pitch_engine.py`、
`example_pitch_audit.py`、`example_dict_lib.py`、`build_example_dict.py`、
`build_example_pitch_dict.py`）为本项目编写的转换与校验代码；`tools/utaer_engine/`
为本地 Utaer 项目的 MIT 许可代码摘录（保留其 LICENSE/README）；`tools/data/` 下为
经审核的胶囊/提示与界面标记中文翻译表（转换器的输入数据）；`tools/assets/`
下为样式与署名模板。
