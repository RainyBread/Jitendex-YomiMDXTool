# 署名与许可说明 / Attribution and License Notice

本词典（**Jitendex 例句词典**）是从 **Jitendex.org [2026-08-11] 中文版 全库校订去重版**
（Yomitan 格式词典包）中抽取全部例句构建的独立词典。例句的日文原文、振假名、
关键词高亮、中文译文与来源标注均来自原词典包，未作语义改动。

## 上游成果与署名（Upstream works and attribution）

- **Jitendex（原版）**
  - Original Jitendex by Stephen Kraus. Support the original project: https://ko-fi.com/jitendex
  - © CC BY-SA 4.0 Stephen Kraus 2023-2026
  - You are free to use, modify, and redistribute Jitendex files under the terms of the
    Creative Commons Attribution-ShareAlike License (V4.0).
  - Jitendex includes material from several copyrighted sources in compliance with the
    terms and conditions of those projects.

- **中文版 Jitendex（jitendex-yomitan-zh）**
  - 仓库：https://github.com/greyindex/jitendex-yomitan-zh/
  - 版本：Jitendex.org [2026-08-11] 中文版 全库校订去重版
    （revision: 2026.08.11.0.zh-common5-luna-20260921.zh-common20-gpt6luna-20260923.zh-fullreview-20260927.dedup-20260927）
  - 许可：Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0)
    https://creativecommons.org/licenses/by-sa/4.0/

- **Tatoeba（例句）**
  - Example sentences (Japanese and Chinese translations) are provided by Tatoeba
    (https://tatoeba.org/). This data is licensed CC BY 2.0 FR
    (https://creativecommons.org/licenses/by/2.0/fr/).
  - 每条例句保留其 Tatoeba 来源编号（`data-sc-source`）与来源链接。

- **JMdict（EDICT, etc.）**
  - Jitendex 词条释义数据来自 Electronic Dictionaries Research Group (EDRDG)。
  - https://www.edrdg.org/

- **JmdictFurigana（注音位置信息）**
  - Positional information for the furigana displayed in Jitendex material is provided by
    the JmdictFurigana project (Creative Commons Attribution-ShareAlike License).

## 本词典的改动（Changes in this conversion）

- 从 Jitendex 词条库中抽取全部 `example-sentence` 例句节点，按 Tatoeba 来源编号去重，
  相同例句只保留一条独立词条；多条仅关键词高亮或译文措辞不同的重复例句，取出现次数
  最多的变体作为正本，并汇总其全部标注关键词。
- 每个例句以**日文原文纯文本**（不含振假名）为检索键独立成条，词条正文保留原
  Jitendex 例句样式（原文、逐字 ruby、关键词高亮、中文译文）及 Tatoeba 来源标注。
- 样式表沿用上一版 MDX 转换的跨阅读器 Jitendex 样式（CC BY-SA 4.0 改编），并补充
  例句词典的元信息样式。

本词典沿用原词典许可：**CC BY-SA 4.0**（例句文本另依 Tatoeba CC BY 2.0 FR）。
