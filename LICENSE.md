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
  沿用 **CC BY-SA 4.0**；成品目录内附 `ATTRIBUTION.md`（完整署名与改动说明）、
  `HanaMinA-LICENSE.txt`，并在 MDX 头部 `Description` 与词典内
  “Jitendex-ZH 版权与署名”词条中写入完整署名。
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

## 3. 转换工具代码

`tools/` 下的 Python 脚本（`yomitan2mdx.py`、`verify_conversion.py`、
`audit_broken_links.py`、`extract_capsules.py`、`build_capsule_translation.py`、
`build_english_table.py`）为本项目编写的转换与校验代码；`tools/data/` 下为经审核
的胶囊/提示与界面标记中文翻译表（转换器的输入数据）。
