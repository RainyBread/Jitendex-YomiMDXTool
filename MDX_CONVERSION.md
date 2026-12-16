# Jitendex-ZH Yomitan → MDX 转换说明

## 结论

- **pangloss 0.1.11 仅适合做可行性验证，原始输出不满足交付要求**：
  595 条词条的 627 处 `<img>` 全部丢失（含 183 处 HanaMinA 异体字字形）、
  19.5 万处 `?query=` 内部链接未转换、假名检索缺失、`attribution` 未写入头部，
  且会把 Yomitan 的 GPLv3 CSS（约 123 KB）拼入 MDD 的 `styles.css`。
- **最终采用自建 Python 转换器**：`tools/yomitan2mdx.py`（使用本机已装
  `mdict-utils` 写 MDX/MDD），参考并使用 `_fixtools` 的跨阅读器 `entry://`
  链接规则、`mdxfix-multi-article-sep` 合并约定、`mdfix.py audit/rename` 和
  EBWin4 无窗口验证流程（详见 `_fixtools/docs/WORKFLOW.md`）。
- 成品：`fixed/Jitendex.org [2026-08-11] 中文版 全库校订去重版/`

## 成品文件

```text
fixed/Jitendex.org [2026-08-11] 中文版 全库校订去重版/
  Jitendex.org [2026-08-11] 中文版 全库校订去重版.mdx   51.9 MB  572,514 条记录
  Jitendex.org [2026-08-11] 中文版 全库校订去重版.mdd    4.9 MB  250 个资源
  style.css                                              10 KB   MDX 正文引用的样式
  Jitendex.org [2026-08-11] 中文版 全库校订去重版.css     10 KB   EBWin4 按词典名加载的镜像
  ATTRIBUTION.md                                         署名与许可说明
  HanaMinA-LICENSE.txt                                   花園フォント许可（Hanazono / SIL OFL 1.1）
```

## 转换细节

| 项目 | 源数据 | 转换后 |
|---|---|---|
| 词条 | 435,448 条（218 个 term bank） | 全部保留 |
| 检索键 | 417,344 个唯一词头键 | 572,514 条唯一键 = 417,344 词头键 + 155,169 新假名键 + 1 版权与署名词条 |
| 同键多记录 | 同一词头最多 16 条 | 用 `<hr class="mdxfix-multi-article-sep"/>` 合并（54,426 键合并了 88,418 条额外记录，`dup=0`） |
| 假名检索键 | 225,483 条 `term≠reading`（非空） | 追加到对应 reading 键；其中 2,151 个 reading 本身已是词头键，直接合并进该键 |
| 图片 | 595 条词条 / 627 处 `<img>`（444 插图 avif + 183 HanaMinA svg） | 全部渲染为 `<img>`，含 alt/尺寸/背景类（含假名副本共 1,117 处） |
| 内部链接 | 194,995 处 `?query=…`（187,089 条） | 改为 `entry://原始Unicode`，目标 100% 存在（含副本共 238,517 处，无缺失、无不安全字符） |
| 外部链接 | 348,943 处 https/http | 原样保留（含副本共 618,211 处） |
| 资源 | 249 个媒体文件（201 avif + 48 svg） | 全部打入 MDD（键 `\jitendex\…`），另加 `\style.css`；与源文件 MD5 逐一一致 |
| 样式 | Jitendex `styles.css`（CC BY-SA 4.0） | 改写为 IE11 兼容（无嵌套、无 CSS 变量、无 `color-mix`），不含 Yomitan GPL-3.0 CSS |
| 页眉 | index.json description / attribution | Title 原样；Description 含原描述 + 完整 attribution + Jiten Global/Kanji alive/JmdictFurigana/中文版仓库说明 |

## 显示优化与汉化

- **胶囊文字与悬浮提示汉化**：对照表见 `reports/胶囊与提示中文对照表.md` 与
  `reports/capsule_translation_table.csv`（正文胶囊 228 种 656,731 次、词头胶囊 8 种
  167,744 次、附加词形表悬浮提示 16 条 + 旧字体模板 1 条）。审核后已应用全部译文
  （含审核改动：`adj-no`→ノ格名词、`vz`→ザ变、`vs-c`→文语サ变），只替换胶囊文字和
  `title` 提示文字，`data-sc-*` 属性、结构、样式与源释义内容不变。审核后的翻译表同时
  收录于 `tools/data/capsule_translation_table.csv` 供仓库复现；`reports/` 下的审核表
  与报告为本地生成物，不入库。
- **英文界面标记与残留清理**：对照表见 `reports/英文标记与残留中文对照表.md` 与
  `reports/english_ui_translation_table.csv`（8 个界面标签、3 个文本模板、80 个语源语言名称；
  审核后的翻译表同时收录于 `tools/data/english_ui_translation_table.csv`）。
  已汉化：See also→参见、Note→注、Language of Origin→语源、Explanation→说明、
  Literally→字面义、Antonym→反义词、Figuratively→比喻义；重定向说明
  `redirected from X`→`重定向自 X`；语源 `English: "..."`→`英语：“...”`、多语言连接符
  ` & `→`；`。按审核决定，1,080 条反义词英文释义（`antonym-glossary`）本轮不汉化；
  图片署名、JMdict/Tatoeba 链接名、引文原词等必要文本保持英文（清单见
  `reports/other_english_remnants.csv`）。
- **Description 换行**：MDX 头部 `Description` 按句分行，英文署名自动折行，区块间空一行。
- **精简正文源码**：移除 `<a>` 的 `class="gloss-link"` 及未使用的包装 class
  （`headword-term`、`gloss-content`、`structured-content`、`entry-body`、
  `definition-item-content`、`redirect-item`），`<a>` 精简为 `<a href="...">JMdict</a>`；
  “版权与署名”页不再出现 `<hr ...>` 源码文字。样式未变，MDX 由 54.8 MB 降至 51.8 MB。

## EBWin4 链接兼容修复

- **单字符目标链接**（1,091 个目标 / 5,528 处）：EBWin4 `Form1.notify` 先对消息
  `Substring(0, 8)`，而 `bword,` + 单字符目标只有 7 个字符，导致点击异常。转换器为
  这类 `<a>` 在 `href` 之前生成 `onclick="window.external.notify('bword,目标 ');"`
  （尾部空格使消息长度为 8，EBWin4 的 `DoSearch` 会 `Trim()` 后再检索；IE 对重复
  `onclick` 取第一个，其他阅读器忽略异常并按 `href="entry://目标"` 跳转）。
- **键块边界前缀缺陷**（7 个目标 / 8 处）：自定义 `CompatMDictWriter` 切分键块时
  禁止块尾键是下一个键的严格前缀，避免 `対策` / `対策チーム` 被分到相邻键块导致
  EBWin4 精确检索返回 0。
- **非 BMP 字符排序差异**（4 个目标 / 4 处）：`CompatMDictWriter` 改用 Unicode 码点
  顺序排序键（不再使用受 Windows UTF-16 码元顺序影响的 `locale.strxfrm`），使含
  增补平面字符（如 𠮟、𰻞）的键可被 EBWin4 正确定位。
- 修复前后名单：`reports/失效链接名单.md`（修复前 1,102 个失效目标）、
  `reports/after_fix/失效链接名单.md`（修复后 0 个）。
- 验收：EBWin4 引擎对全部 102,051 个链接目标精确检索 **0 失败**；IE WebBrowser
  模拟 EBWin4 重写后点击 `うたわく` 的链接收到 8 字符消息 `bword,枠 `；
  自检脚本 31/31 PASS。

## 署名与许可合规措施

1. MDX 头部 `Title` 保持原词典名；`Description` 完整写入 `index.json` 的
   `description` + `attribution`（CC BY-SA 4.0 Stephen Kraus、JMdict/EDRDG、
   Tatoeba CC BY 2.0 FR），并补充 Jiten Global（CC BY-SA 4.0）、Kanji alive（CC BY 4.0）、
   JmdictFurigana（CC BY-SA）、中文版仓库地址及转换说明。
2. 词典内新增可查询词条 **`Jitendex-ZH 版权与署名`**（完整署名、上游列表、改动声明、许可）。
3. 随包文件：`ATTRIBUTION.md`（完整署名与改动说明）、`HanaMinA-LICENSE.txt`
   （花園フォント双重许可全文）、`style.css` 头部版权注释。仓库级版权说明见
   `LICENSE.md`、`tools/assets/ATTRIBUTION.md` 与 `licenses/HanaMinA-LICENSE.txt`。
4. 每条释义末尾原有的 JMdict / Tatoeba 归属链接、图片的 graphic-attribution 链接、
   `jitendex/HanaMinA/LICENSE` 均原样保留。
5. 成品沿用原数据许可 **CC BY-SA 4.0**；未包含 pangloss 生成的任何代码/样式，
   也未包含 Yomitan 扩展的 GPL-3.0 样式表。

## 验收记录

| 检查 | 结果 | 证据文件 |
|---|---|---|
| 自检脚本（对齐源数据计数、320 条文本抽样、595 条含图词条、读音键、MDD MD5、资源引用、署名、胶囊/提示及界面标记/模板/语源汉化、单字符链接兼容） | **31/31 PASS** | `reports/verify_conversion.txt` |
| `mdfix.py audit --strict`（_fixtools） | `records=572514 articles=572514 aliases=0 dup=0 alias_miss=0 href_miss=0 unsafe_href=0 word_href=0 word_miss=0 mk_link=0 mdd_js=0 mdd_hdr=0 res_miss=0`，CSV 0 行 | `reports/audit_after.txt`、`reports/audit_after.csv` |
| `mdfix.py rename`（_fixtools） | `already_named`，计划 0、问题 0 | `reports/rename_run.txt`、`reports/rename_map.csv` |
| EBWin4 EBLibCLR 无窗口精确检索（8 个词：日本語、食べる、たべる、にほんご、どう、アルキメデスの螺線、しめかす、Jitendex-ZH 版权与署名） | **8/8 count=1**，词典名显示正常 | `reports/ebwin4_queries.jsonl` |
| 试跑目录审计（写入 fixed 之前） | 指标同正式输出，0 行报告 | `reports/audit_trial.csv` |

## 已知限制

- **EBWin4 `GetText()`**：本机 EBLibCLR 在检索命中后调用 `GetText()` 会发生原生崩溃
  （退出码 127 / 0xC0000409）。对 `_fixed_all_word` 中既有已修复的 Collins 词典
  （`able` 命中）复测同样崩溃，确认与本次 MDX 无关；故按 WORKFLOW 仅使用
  `-TitlesOnly` 无窗口校验，正文 HTML 由 `mdict_utils` 全量读取 + 自检脚本核验。
- **GoldenDict-ng**：本机安装在 `D:\MySoftware\GoldenDict-ng`，按 WORKFLOW 不启动 GUI；
  静态检查确认 CSS 与图片均已打入 MDD（`\style.css`、`\jitendex\…`），词条引用相对路径
  `style.css` 与 `jitendex/…`，对应 `_fixtools/limitations/10` 中 GoldenDict/MDict 需要
  MDD 内资源的建议。
- **MDict**：本机未安装，未实机验证；MDX 为标准 2.0 / UTF-8 / `entry://` / MDD 资源结构。

## 复现命令

```bat
cd /d "E:\MyStorage\JapaneseDicts\Jitendex-ZH"
python tools\yomitan2mdx.py "jitendex-yomitan-zh-full-review-dedup-20260927" "fixed" --overwrite --translation-table "tools\data\capsule_translation_table.csv" --ui-translation-table "tools\data\english_ui_translation_table.csv"
python tools\verify_conversion.py "jitendex-yomitan-zh-full-review-dedup-20260927" "fixed\Jitendex.org [2026-08-11] 中文版 全库校订去重版" --translation-table "tools\data\capsule_translation_table.csv" --ui-translation-table "tools\data\english_ui_translation_table.csv"

cd /d "E:\MyStorage\JapaneseDicts\moopoint_monokakido\_fixtools"
python mdfix.py audit --strict --report-csv "E:\MyStorage\JapaneseDicts\Jitendex-ZH\reports\audit_after.csv" "E:\MyStorage\JapaneseDicts\Jitendex-ZH\fixed"
python mdfix.py rename --dry-run "E:\MyStorage\JapaneseDicts\Jitendex-ZH\fixed"
```

（注：`_fixtools` 为本地外部参考工具，不属于本仓库；`reports\` 下的输出为本地
生成物，已被 `.gitignore` 排除。）
