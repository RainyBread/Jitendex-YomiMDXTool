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

## 音调标注、振假名拆分与例句词典（2026-12-18 更新）

### 1. 主词典音调版

成品：`fixed/Jitendex.org [2026-08-11] 中文版 全库校订去重版（音调版）/`
（不覆盖基础版；共 572,514 条记录，MDX 头 Title 加“（音调版）”，Description/
署名页补充本版说明）。

- **词头振假名拆分**（`tools/furigana_split.py`）：将原整词
  `<ruby>词形<rt>读音</rt></ruby>` 拆成逐段对齐的振假名，去掉与写法相同的假名。
  - 优先使用 JmdictFurigana 2.3.1+2026-11-25 的精确 `(text, reading)` 位置数据
    （覆盖 225,301 个唯一词头 ruby 中的 213,264 个）；
  - 未覆盖且有汉字的 10,591 个词头用 DP 假名对齐回退（其中 3,442 个产生实际
    拆分变化）；其余 1,446 个纯假名词头保持原样；
  - 例：`ぼりぼり食べる（ぼりぼりたべる）` → `ぼりぼり食（た）べる`；
    `運が良い（うんがいい）` → `運（うん）が良（い）い`（JmdictFurigana 位置）；
    `学生（がくせい）` → `学（がく）生（せい）`。
- **词头音调核序号**（`tools/accent_core.py`、`tools/update_mdx_accent.py`）：
  在词头后加空格并追加 `⓪/①/②/③…`（`<span class="pitch-accent">`，CSS
  `font-weight: normal; font-size/font-family: inherit`，位置由 `style.css`
  与 MDD `\style.css` 提供）；NHK 多单位音调在同一 span 内以 `・` 分隔
  （如 自画自賛 `①・⓪`），全段平板归并为 `⓪`。
  - 第一权威：UniDic（unidic-cwj-202512）单 token 完全匹配（表记形与读音均与
    词条一致）时的 `aType` 首值；
  - 回退：NHK 日本語発音アクセント新辞典 / デジタル大辞泉 的同词条精确检索
    （按读音/表记/同音异义及 Jitendex 词性标签优选条目）；
  - 纯假名词头（无 ruby）检索：对词典中 `orth` 为空的假名词条使用保留假名
    文字种类的 surface 索引，避免把 `とろい` 与 `トロイ` 仅按读音混同；UniDic
    已有的纯假名结果用该索引修正冲突；对未标注词头只补充 **NHK** 的纯假名
    精确条目（不扩增仅大辞泉条目，且人工排除同音异义/词性不符项）；
  - UniDic `aType` 超过读音拍数时，如 UniDic `lemma` 表记（同读音）能精确命中
    NHK 条目则取 NHK（例：`打振る` → NHK「打ち振る」③）；
  - お/ご 前缀漏标：对 UniDic 分词为「お/ご（接頭辞）+ 后部」且读音一致的
    未标注词头，按用户确认/新明解法则92（后部 0 型、お+一拍语→0）与 UniDic
    表11 P1/P2 合成（270 条；`お安い` 按大辞林「お安い」[0] 覆盖）；
  - 词性同形误标清理：对助詞/助動詞等纯功能词条目中由 UniDic 无关同形词
    继承的调号按词条 POS 精确移除（40 个词条；`なさい`② 按 NHK Ⅲ-2 4.1 保留）；
  - 助詞/助動詞规则词条按 NHK Ⅲ-1 1.2 补标（`なら`/`ならば`/`です` → ①）；
  - 本地词典复核覆盖：A 类剩余 5 条按大辞林（`スマ`⓪、`フェデラル`①、`マーシュ`①、
    `ぽおん`⓪、`ぽーん`⓪）；G 类 76 条以 大辞林 + 新明解アクセント + 大辞泉
    复核（13 条改值/拆分、61 条维持、2 条无更高权威维持 UniDic）；
  - 冲突取 NHK 并记入审核明细；无读音的纯词头按表记唯一匹配；
  - 所有 433,088 个唯一词头（660,932 处含假名副本）均走过流程：
    第四轮修复后 **135,455** 个唯一（表记,读音）对带音调（含副本 **244,490** 处），
    其余保持原样。
  - 结构校验：572,514 条检索键集合不变；除 headword 外正文/链接逐字节不变；
    headword 拆分前后的词形文本与读音（平假名归一化）100% 一致，无 `rt==base`
    冗余；MDD 250 个资源（含新 `\style.css`）。
  - **2026-12-22 复核修复（全量）**：以修正鼻浊音解析后的 `accent_sources.py`
    重建 `reports/accent_db.pkl`；完成 A（超拍 7，其中 2 由 NHK、5 由大辞林）、
    B（NHK 纯假名精确冲突 168）、C（词性同形误标 40 词条移除）、D（お/ご规则
    漏标 270+`ごゆっくり`）、E（纯假名 NHK 漏标 3,128；排除 8 条同音异义/词性
    不符项）、F（规则词条 3）、G（大辞泉待核 76 复核）；详见
    `reports/主词典音调修复记录.md`、`reports/主词典音调修复记录.csv` 与 `reports/主词典音调修复记录_第二轮.csv`。
  - **2026-12-22 追加复核**：`まま`（保持原样/状态，儘）按 NHK「まま《×儘》（その〜）」ママ＼② ＋ 大辞林4[2] 由①改②；
    `イクラ`（俄语借词，鲑鱼卵）按 NHK イクラ━⓪ 保持⓪并在 `main_pitch_fixes.py` 显式锁定。相对修复前仅 `まま`
    一条词头变化（①→②）；追加明细见 `reports/主词典音调修复记录_第三轮.csv`。
  - **2026-12-22 第四轮修复（全量）**：依据 `reports/主词典音调第四轮筛查报告.md` 与
    问题清单，新增/修正共 **18,531 处新增、366 处改值、0 处移除**：
    A1 形容词ク/シク活用形误标 20、A2 活用形漏标 6、A3 原形漏标 13（`tools/extract_nhk_adj_forms.py`
    提取 NHK con_table → `--adj-forms` 自动读取）；B 受身形漏标 45（原形平板→平板，
    起伏→总拍数−1，`報われる` 仍按 NHK 整词⓪）；C NHK 多单位 `multi_phrase` 1,081 条
    （missing 831：589 条多单位 `①・⓪` 式 +242 条全段平板⓪；原 166 条多单位已有单值
    按 NHK 首选改写/确认；flat_ok 82 保持；九牛の一毛/首相官邸 2 条改⓪）；D1 数词误配 11、
    D2 漏标 55（其中 `２４時間`/`二十四時間` 与 C 重叠，按 NHK `①・②`）、D3 表记差异
    176 漏标全部补齐（`一着`④ 随 D1、`第１/２次世界大戦` `①・④` 随 C；8 组不一致中
    4 组消解、4 组按词义/NHK 保留）；E `ああ`（感動詞）⓪→①（`もう` 单条仍保留⓪）；
    F 同记录表记变体唯一音调组 8,486 行全部处理（8,443 与建议一致，43 随其他修正同步），
    同组兄弟音调冲突的 116 行（114 个唯一表记/读音）保留待核；G 假名候选未批量套用
    （614 个因 F/A/D 等获得音调，704 个仍留候选）。实现：`accent_core.py` 新增
    `_adjective_form_fallback()` / `_passive_form_fallback()` / `_numeral_fallback()` /
    `_multi_phrase_fallback()`，`main_pitch_fixes.py` 登记 D1/E 覆盖，`update_mdx_accent.py`
    新增多单位渲染 `format_accent()` 与 D3/F 后处理 `fill_variant_accents()`（按
    读音+POS 主类+释义分组传播，冲突组不改）。校验：572,514 记录/660,932 词头出现，
    非词头正文 0 差异，拍数越界 0 条；明细见 `reports/主词典音调第四轮修复报告.md`
    与 `reports/主词典音调第四轮修复记录.csv`。第四轮成品 MDX **52,239,897 字节**，
    SHA-256 `0246054ebd451b20b0ba4d3281f872c8509c23ce6a1e314f42e4d0472c853168`；
    MDD 4,882,036 字节，SHA-256 `ea56c98cdbd06605fb35723f335a53c1cfaf624b5c5a814c1c85fea19b5a2f96`。
- **音调审核明细**（不入库）：`reports/after_accent/音调审核明细.md` 与
  `reports/after_accent/音调审核明细.csv`，仅收录有疑点词条（25,294 条）：
  - 冲突：UniDic vs NHK 583、NHK vs 大辞泉 413、UniDic vs 大辞泉 1,140；
  - 多候选：词典多候选 13,694（含跨条目）；UniDic `aType` 多值 14,714；
  - 模糊读音匹配 1,952；无读音仅表记匹配 1,428；仅許容 5；
  - 第四轮规则：NHK 多单位 1,081、数词权威 55、受身形 45、形容词 con_table 39。
  - CSV 列：表記、读音、判定音调、来源、疑点类型、UniDic、NHK、大辞泉、说明。
  权威顺序：UniDic 完全匹配 + 音调词典精确匹配为第一权威；冲突时显示取 NHK
  （音调辞书），并在明细中给出双方原值。
  注：2026-12-22 重建 `accent_db.pkl` 后，旧鼻浊音 `kana` 解析造成的
  `dict_fuzzy_match` 标记（2,910→1,952）等审核计数同步变化；修复后的
  UniDic/NHK 冲突条目（含已按 NHK 落地的 B 类）仍按流程记录在审核明细中。

### 2. Jitendex例句词典（基础版）

成品：`fixed/Jitendex例句词典/`（`Jitendex例句词典.mdx` 26,077 条含版权页，
3.47 MB；`.mdd` 仅样式）。

- 从源 Yomitan `term_bank_*.json` 抽取 50,804 个 `example-sentence` 节点，按
  Tatoeba 来源编号去重得 **26,076** 条例句；重复条目的关键词高亮/译文取最常见
  变体为正本，并汇总全部标注关键词。
- 每条例句以**日文原文纯文本**（不含振假名）为检索键独立成条；正文保留原
  Jitendex 例句盒结构（`example-sentence-a/b`、`example-keyword`、逐字 ruby、
  中文译文）与来源标注，另加关键词与 Tatoeba 来源链接（`data-sc-source`）。
- 校验：26,076 条全部存在；每条含原文、译文与完整 ruby（与源节点 ruby 数一致）；
  MDD `\style.css` 含例句样式。

### 3. Jitendex例句词典（全句音调版）——Utaer 文档（NHK 规则）校正版

成品：`fixed/Jitendex例句词典（全句音调版）/`（不覆盖基础例句词典；
`Jitendex例句词典（全句音调版）.mdx` 6.96 MB（6,957,117 字节），`.mdd` 仅样式）。

- **引擎与第一权威**：纳入本地 Utaer 项目的确定性规则引擎
  (`tools/utaer_engine/`，MIT，原项目 WSL `~/Utaer`)，以
  Utaer 文档（`third_party/Utaer-Doc`）的 NHK 日本語発音アクセント新辞典 Ⅰ/Ⅱ/Ⅲ
  规则书、UniDic 手册与 UniDic-CWJ 2025.12 的 `aType`/`aConType`/`aModType`
  为第一权威；复合名词/数词+助数词/付属語/活用形/词性用法等按规则书推导，
  不使用统计或调型推测。Windows 下通过 `mecab_compat.py`（fugashi 适配层）
  复现 WSL MeCab 结果。
- **读音/音调权威校正（先于音调推导）**：对每个词先按
  **Utaer 文档（NHK 音调资料）> 大辞林 > 例句自带 ruby** 核对；
  支持 NHK/大辞林同词条多读音用 ruby 消歧、复合词跨词条读音校验、
  连浊/促音变、形容词与动词活用形校验；UniDic 与权威冲突时（如「琴」ごと→こと、
  「下品」げぼん→げひん、「闇夜」あんや→やみよ、「早急」さっきゅう→そうきゅう）
  以权威覆盖并重算音调。共修正 1,308 个 token（ruby+NHK 835、
  ruby+大辞林 226、ruby_authority 129、ruby 93、ruby+连浊/促音变 19、NHK+大辞林 一致 6）。
  全部读音修正记录见 `reports/after_example_tuning/例句读音修正表.csv`。
- **Utaer 文档补正规则**（本次新增/加强，均有规则书或 UnivDic 手册出处）：
  - 付属語连链：助詞之后若再接助詞/助動詞，NHK Ⅲ-1 1.1※ 要求在
    前接助詞末尾插入下降核（例：きみだけ＼は、これから＼は）；若该句节
    已有下降核则不二次下降（例：ま＼えには）。助動詞连链（れる/られる＋
    ない/て/た/ず 等）不在此规则内，而由 NHK Ⅲ-2 各接続规则处理，
    避免把 知られない/知られて 等平板活用错误加核。
  - 「の」特殊处理：NHK Ⅲ-1 2.1 中尾高型/中高型末特殊拍＋の 的平板化
    优先于单词固有调型（例：米の━、花の━、昨日の━、日本の━、
    刺身の━），并保留数詞/順序詞/无声化尾高的下降例外（次の、基地の、
    地下の、よその、一日の、二度の等，按 NHK 列举保持下降位置）。
  - 接頭辞 お/ご 结合：按 UniDic 手册 6.7 表11 P1/P2/P4/P6/P13/P14 公式
    （利用 0→ご利用 0、ふろ 2→おふろ 2、ゆっくり 3→ごゆっくり 4 = LHHHL；
    各利用 カ＼クリヨー、両利用 3、再来月 0、要確認 1 等）；并按新明解アクセント
    辞典 法则92 与用户确认，お/ご 后接 0 型词时保持平板（皿 さら0 → お皿 おさら0、
    お水・お酒 0），お＋一拍語亦平板；NHK/大辞林整词条目优先（お手紙 オテ＼ガミ 2）。
  - 特殊整词结合：对多形态素构成的权威词典整词条目（如 何も ナニモ━ 0、
    今まで イママ＼デ、その場 ソノバ━、一生懸命 イッショーケ＼ンメー、
    一所懸命、図書館 等）按 Utaer 文档 NHK 音调资料整词条目整体定调、
    合并为单一アクセント単位（UniDic 最小切分不再拆散；词典按词性标注
    消歧，如 一日［名詞］/［副詞］）。
  - 句子级 H/L 连续高音：先生成句级 L/H 拍级标记，再决定高音横线与下降位置；
    当下一单位高音起点能接上当前单位高音终点时合并连续高音平台、后移下降线
    （例：この/りろん LHHLL → このり↓ろん，而非 この↓り↓ろん）。
  - 助動詞 ず：按 NHK Ⅲ-2 3.「〜ない」の類与「ない」同型处理
    （知る0・知られる0・知られない0 → 知られず0；知られずに0；
    食べず2、飲まず2、知らず0、行かず0、せず0）。
  - 受身・使役助動詞 れる/られる/せる/させる：按 NHK Ⅲ-2 活用形一覧表
    下一段型活用处理て/た/たら/たり 的核前移与句尾連用形（中止法）核前移：
    魅せられる 4 → 魅せられた／魅せられて 3（魅せら↓れた）；
    守らせる 4 → 守らせて 3、守らせ（句尾連用形）3；守らせない 4；
    食べさせて 3、食べさせ 3、書かせて 2 等。
  - 形式名詞 もの（2型）＋だ：按付属語不干渉保持 ものだ 2型
    （もの┐だ；もの 2 → ものだ 2）。
  - 提示助詞 なら：按 NHK Ⅲ-1 1.2 为 1 型（酒なら サケナ＼ラ；起伏式前部为
    第2単位 ミ＼ソ・ナ＼ラ）；用言＋なら/ならば 按 NHK Ⅲ-2/Ⅲ-3 1.1b 下がり目
    挿入型（行くなら イク＼ナラ、食べるなら タベ＼ルナラ）；単独 なら 1 型。
  - なさい：按 NHK Ⅲ-2 4.1 付属語決定型 〜ナサ＼イ，前接連用形（食べなさい
    タベナサ＼イ = LHHHL、しなさい シナサ＼イ、おやすみなさい オヤスミナサ＼イ、
    運ばせなさい ハコバセナサ＼イ）；なさる連用形（いかがなさいますか）不适用。
  - ない類：按 NHK Ⅲ-2 3.1/3.2・Ⅲ-3 1.2 登录 ない・ないで・なかった・なくて・
    なければ（見ない ミ＼ナイ、見なかった ミ＼ナカッタ、行かなかった
    イカナ＼カッタ、寒くなかった サム＼ク・ナ＼カッタ 等）。
  - 其他 NHK 付属語規則：ましょう 前部核消去（ノミマショ＼ー）、起伏式前部＋
    だろう/でしょう 第二単位、らしい 用言接续（ノ＼ム・ラシ＼イ）、
    にくい/やすい（ノミニク＼イ）、たかった/たくて/たければ（イキタ＼カッタ）、
    そうだ（推量）式保存型（行きそうだ━／飲みソ＼ーダ）、形容詞語幹＋すぎる
    （アマスギ＼ル）；起伏式前部＋です/でし 第二単位（ミ＼ソ・デ＼ス）。
  - 準体助詞「の」＋です：NHK Ⅲ-1 1.2 です［〜デ＼ス］ に従い、起伏前接では
    第2単位 デ＼ス（来ないのですが → 来ないの・デ＼スが；お会いしたかったのですが
    同様）；平板前接は N1+1 合流、尾高前接は合流形。
  - 助詞/助動詞連続の下降と前部単位：与助詞/助動詞連続（反対なの → な↓の）も
    下がり目挿入の対象（前部単位が既に下降済みなら二次下降しない：知られない0・
    守らせない4 を保持）；導出中の前部単位判定が付属語・接頭辞・複合リンクを遡り、
    過ご↓した（2型）のよ・食↓べた（1型）ので 等で助動詞「た」に余計な核を
    置かないよう修正。
- **主词典修复对齐（2026-12-22 二轮）**：将主词典复核修复（B/E/G/A 类）中
  已由本机 NHK/大辞泉/大辞林/新明解确认的单词调型同步到例句引擎
  （`tools/example_pitch_main_fixes.py`，36 个词条级 override + POS 级区分 +
  5 个 D 类整词 override）；同形异义/句法语境不明确者不套用
  （如 ああ 感動詞①/副詞⓪、たった 仅副词⓪；マス・ポール(人名)・
  させる・ロール等保持原规则；追加复核已把 まま② 纳入对齐）。共 131 条例句的音调层发生变化
  （含 6 条源 ruby 读音修正，如 行った→おこなった 等）。
- **2026-12-22 追加复核**：
  - `これら` 按 NHK これら（コレ＼ラ）② ＋ 大辞林 これら[2]；修复 reading-only NHK 查找中
    平假名/片假名同音异形混淆（`これら`② 与 `コレラ［医学］`①），101 条例句均改为②；
    同时阻止 `おんどりゃ` 中 `おん`→`オン`、`パシら…` 中 `らさ`→`ラサ［地名］` 两条误配；
  - 新增接尾辞 `R-SUF-TACHI`：`たち／達` 前部为平板式时插入下降点（わたし↓たち、
    野生の動物↓たち、お客さん↓たち）；前部起伏式保持既有核（丸田さんたち、参加者たち）；
    全量命中 156 token（155 条例句）；规则总数 54 条（含本轮新增 R-AUX-PASSIVE）；
  - **2026-12-22 第三轮追加复核**：新增受身规则 `R-AUX-PASSIVE`（見られる③／見られ②／
    見られて②；原形平板→平板、起伏→非平板）；例句 ruby 与音调读音一致性全库复核
    （130 余条 ruby 读音覆盖、疑问/错误源 ruby 例外表）；数词权威合并与 NHK Ⅱ 读法回退
    （４時→よじ、２人→ふたり、一本→いっぽん、八番→はちばん、六対→ろくつい、一ヶ月→
    いっかげつ、100円→ひゃくえん 等，全量 2,829 个数词 token 覆盖）；形容词ク活用/シク活用
    活用形音调（NHK con_table：つよく①・うまく①・美しく③・なつかしく③・おいしく⓪・
    注意深く④ 等，含复合形容词）；`もう` 语境 0/1（再来/另一个→0、已经/将要→1）；
    假定形 `ば` 前必有下降点（全量 722 例 0 例外）；连续 H 之间无 `↓` 全库不变量
    （26,076 句 0 违例）；`本の`、`すべて＋無`、人名＋職称、NHK 多单位条目（自画自賛）等。
- **规则复查与登录**：复查 NHK Ⅰ/Ⅱ/Ⅲ 规则书、UniDic 手冊 表9–12 与新明解
  アクセント辞典 法则0–99，全部规则对应关系登录于
  `tools/utaer_engine/RULE_REGISTRY.md`（54 条引擎规则 + 100 条新明解法则）；
  自主校验脚本 `reports/_self_check_pitch.py` 生成 `reports/例句音调自主校验.md`
  （208 条代表用例通过、全量 26,076 句 0 异常/0 拍数越界）。
- **全句音调标记**：136,934 个音调单位（平板 49,507、单核 85,829、
  单位内多核 1,598——后者多为 NHK 允许的付属語叠加如「でしょう」，
  全部入审核清单）；645 个标点独立显示；13 个无读音未知文本单位
  （英文/符号）仅保留原文本。
- **`┐` 下降线渲染**：每个句子级音调组输出
  `<span class="pu" data-s data-r data-a data-f data-p>`，拍级
  `<span class="pm l|h">`，最高音高点/下降点后输出 `<span class="pk">┐</span>`；
  样式用伪元素把高拍顶部的 2px 横线与 `pk` 顶边、右边竖线连成连续的一横一竖
  「┐」下降线（字面 ┐ 保留在 DOM 中以 `aria-hidden` 隐藏，保证可访问/可检索），
  支持单位内多个下降核（逐一标注）。
- **无音调开关**：每条例句直接显示句子级音调层（不再包含 `input.pitch-switch`、
  `label.pitch-toggle`、`.pitch-body` 或 `pitch-off` 等开关结构）；样式打入
  `\style.css` 与 `style.css`，MDD 中 CSS 与外部 `style.css` 一致。
- **审核清单**（不入库，本地生成）：`reports/after_example_tuning/例句音调审核清单.md`
  与 `.csv`（3,675 条单位，分类：规则口径待核（用户确认/未载）1,701、单位内多核 1,598、
  读音/调型修正待复核 348、词典调型不一致 23、未知词/语种倾向兜底 22）。
  完整统计与读音修正示例见 `reports/example_pitch_stats.md`。

### 4. 数据来源与许可

- JmdictFurigana 2.3.1+2026-11-25（CC BY-SA，Jitendex 原有署名已包含）。
- UniDic（unidic-cwj-202512，NINJAL，GPL/LGPL/BSD）仅本地读取。
- **Utaer**（MIT，© 2026 RainyBread）规则引擎核心已纳入 `tools/utaer_engine/`
  并保留 `LICENSE`；其参考的 `third_party/Utaer-Doc` 文档文本不随仓库分发。
- NHK 日本語発音アクセント新辞典 / 大辞林 / デジタル大辞泉 仅作本机只读核对，
  不分发原文与资源；成品只包含派生音调/读音信息。

### 5. 复现命令

```bat
cd /d "E:\MyStorage\JapaneseDicts\Jitendex-ZH"

:: 1) 音调词典缓存（NHK + 大辞泉，只读）及 NHK 形容词 con_table 缓存
python -X utf8 tools\accent_sources.py ^
  --nhk "E:\MyStorage\JapaneseDicts\MyDicts\2-音调\NHK 日本語発音アクセント新辞典\NHK 日本語発音アクセント新辞典.mdx" ^
  --daijisen "E:\MyStorage\JapaneseDicts\MyDicts\5-日日\大辞泉_无音频\大辞泉.mdx" ^
  --out reports\accent_db.pkl
python -X utf8 tools\extract_nhk_adj_forms.py ^
  --nhk "E:\MyStorage\JapaneseDicts\MyDicts\2-音调\NHK 日本語発音アクセント新辞典\NHK 日本語発音アクセント新辞典.mdx" ^
  --out reports\nhk_adj_forms.pkl

:: 2) 主词典音调版 + 审核明细
python -X utf8 tools\update_mdx_accent.py ^
  --input-mdx "fixed\Jitendex.org [2026-08-11] 中文版 全库校订去重版\Jitendex.org [2026-08-11] 中文版 全库校订去重版.mdx" ^
  --out-dir "fixed\Jitendex.org [2026-08-11] 中文版 全库校订去重版（音调版）" ^
  --title "Jitendex.org [2026-08-11] 中文版 全库校订去重版（音调版）" ^
  --accent-db reports\accent_db.pkl --adj-forms reports\nhk_adj_forms.pkl ^
  --jf third_party\JmdictFurigana\JmdictFurigana.json ^
  --unidic "E:\MyStorage\JapaneseDicts\unidic-cwj-202512" --mecabrc "E:\MyStorage\JapaneseDicts\Touitsu\data\mecabrc" ^
  --media-root "jitendex-yomitan-zh-full-review-dedup-20260927\jitendex" ^
  --style tools\assets\style.css --attribution tools\assets\ATTRIBUTION.md ^
  --audit-dir reports\after_accent --overwrite

:: 3) 例句词典（基础版）
python -X utf8 tools\build_example_dict.py --source jitendex-yomitan-zh-full-review-dedup-20260927 ^
  --out-dir "fixed\Jitendex例句词典" --title "Jitendex例句词典" ^
  --style tools\assets\style.css --attribution tools\assets\EXAMPLE_ATTRIBUTION.md --overwrite

:: 4) 例句词典（全句音调版·Utaer 文档/NHK 规则校正）
python -X utf8 tools\build_example_pitch_dict.py --source jitendex-yomitan-zh-full-review-dedup-20260927 ^
  --out-dir "fixed\Jitendex例句词典（全句音调版）" --title "Jitendex例句词典（全句音调版）" ^
  --style tools\assets\style.css --attribution tools\assets\EXAMPLE_ATTRIBUTION.md ^
  --accent-db reports\accent_db.pkl ^
  --daijirin "E:\MyStorage\JapaneseDicts\MyDicts\5-日日\大辞林4\大辞林4.mdx" ^
  --daijirin-cache reports\daijirin_readings.pkl ^
  --unidic "E:\MyStorage\JapaneseDicts\unidic-cwj-202512" --mecabrc "E:\MyStorage\JapaneseDicts\Touitsu\data\mecabrc" ^
  --stats-out reports\example_pitch_stats.md ^
  --audit-md reports\after_example_tuning\例句音调审核清单.md ^
  --audit-csv reports\after_example_tuning\例句音调审核清单.csv ^
  --reading-fixes-csv reports\after_example_tuning\例句读音修正表.csv ^
  --overwrite
```


## 例句音调词典维护工作流（固定文档，2026-12-22）

本节固定本轮（Utaer 文档 / NHK 规则校正）例句音调词典的维护流程，后续修改须按此执行。

### 0. 权威资料与约束

- 音调第一权威：**Utaer 文档**（`third_party/Utaer-Doc`，含 NHK 日本語発音アクセント新辞典
  Ⅰ/Ⅱ/Ⅲ 规则书、UniDic 手册、Utaer `docs/unidic_and_f0` 规则说明）；
  同时以本地只读的 **新明解日本語アクセント辞典 第2版**（アクセント習得法則、
  見出しアクセント）复核规则；读音/音调本地对照资料顺序为
  **Utaer 文档（NHK 音调资料）> 大辞林 > 例句自带 ruby**。
  规则逐条登录见 `tools/utaer_engine/RULE_REGISTRY.md`（NHK Ⅰ/Ⅱ/Ⅲ、
  UniDic 表9–12、新明解法则0–99 与引擎 rule_id 对照）。
- UniDic-CWJ 2025.12 的 `aType`/`aConType`/`aModType` 是基线数据；与 Utaer 文档规则
  冲突时按规则书修正，不采用统计/机器学习推测。
- **先找规则依据，再改代码**：每条修复必须能指向规则书章节、UniDic 手册表号，或
  用户明确确认的口径；规则书未载的用户确认项必须在注释/`source_ref`/文档中明确
  标注「用户确认」。不得凭单个例句硬编码单词调型（能由词性/活用/拍数/aConType
  推导的写成规则；只有读音等词典事实才登记例外表）。
- 源词典、本机词典与 `_fixtools` 只读；不修改 `third_party/Utaer-Doc` 原件；
  `tools/utaer_engine` 改动须保持确定性并补充 `source_ref`；审核明细与成品不入库。

### 1. 复现与定位

1. 运行单句探针：打印 `ExamplePitchEngine.analyze()` 的 token（表記/lemma/品詞/
   活用型・形/`aType`/`aConType`/`aModType`/derived_by）、units、规则报告与
   `analyze_sentence_render()` 的 H/L、falls、peaks。
2. 以用户报告用例为中心生成一批相似词（同类助詞/助動詞、同活用、同接头辞、
   同句型）和反例（假名同音、助動詞链、平板动词等），一并探针输出。
3. 定位可参照规则文件：`third_party/Utaer-Doc/NHK/`（按 Ⅰ/Ⅱ/Ⅲ-1/2/3/Ⅲ全般
   章节号）或 `UNIDIC_manual.pdf`（表9/表10/表11/表12）；确认后写进规则
   `source_ref` 与注释。若规则书无明文而来自用户，标注「用户确认」。

### 2. 代码落点

- 规则引擎规则：`tools/utaer_engine/stage2_rules/` 下新增/修改模块，并在
  `stage2_rules/__init__.py` 的 `BUILTIN_RULE_MODULES` 注册；优先级/阶段按
  `DERIVATION`（逐 token 推导，`priority` 越大越先）或 `VALIDATION`（全部推导后
  的整句校验，如 `R-PART-CHAIN-DOWNSTEP`、`R-AUX-RENYO`）选择。
- 读音/词典/词形归一化：`tools/example_pitch_engine.py` 的 `morph_hook` 预处理
  （`reading_authority` 校正、`R-AUTH-WHOLEWORD` 权威整词、`_normalize_prefix_tokens`、
  `_normalize_aux_stems`）。
- 渲染层：`example_pitch_engine.py` 的 `analyze_sentence_render()` /
  `render_pitch_line()` / `render_pitch_panel()`；CSS 在 `tools/example_dict_lib.py`
  的 `PITCH_EXTRA_CSS`（当前无音调开关；`┐` 用 `.pk::before/::after` 与横线连体）。
- 修改后必须执行语法编译检查（`python -m py_compile ...`）。

### 3. 回归测试

1. 运行/更新中心化回归测试脚本，生成 `reports/例句音调规则回归测试.md`
   （不入库）：核心断言 + 反例 + 相似词语输出表。至少覆盖：
   - 助詞连链：きみだけは・これからは（LHHHL）、まえには（HLLL）；
   - の特殊处理：米の/花の/昨日の/日本の/刺身の（平板化）、次の/基地の/
     地下の/よその/一日の/二度の/フタツの（例外保持）；
   - 接頭辞 お/ご：ご利用0、おふろ2、ふろ2、ごゆっくり4（LHHHL）；
     お皿/お水/お酒 0、お手紙2、各利用/両利用/再来月/要確認（UniDic 表11 P4/P6/P13/P14）；
   - 整词：何も/なにも0、今まで3、その場0、一生懸命5、一所懸命4；
   - 句子级高音连接：この理論 → このり↓ろん（LHHLL），标点断句；
   - 助動詞：「ず」与「ない」同型（知られず0 等）；受身/使役て・た・句尾連用形
     （魅せられた3、守らせて3、守らせ（句尾）3、守らせない4）；
   - 形式名詞：もの2、ものだ2；
   - なら/なさい：なら1（酒なら3、米なら2、食べるなら2、行くなら2、甘いなら2）、
     食べなさい4（LHHHL）、しなさい3、おやすみなさい6、運ばせなさい6；
   - ない類：見ない1、見なかった1、行かなかった3、飲まなかった2、
     寒くなかった（第2単位）、甘くなかった4；
   - ましょう/だろう/でしょう/らしい/にくい・やすい/たい/そうだ/すぎる；
   - です・なの・終助詞/助動詞連続：来ないのですが／お会いしたかったのですが
     （で↓す＝デ＼ス）、反対なの（な↓の）、過ご↓したのよ、食↓べたので、
     知られない0・守らせない4 保持；
   - これら/接尾辞たち：これら②・これらは②・わたしたち（わたし↓たち）3・
     野生の動物たちが8・お客さんたちが4；前部起伏式（丸田さんたち）保持既有核；
   - 反例：いた/したい/せいか/アイだ/持って/ことに/ここに/なさいます 等不得误合并。
2. 确认旧用例不回归（琴 ごと→こと、下品 げぼん→げひん、闇夜 あんや→やみよ、
   早急 さっきゅう→そうきゅう 等）且相似词无新增错误；如发现规则书未载的
   惯例，按「用户确认」记录并列入审核清单。当前回归结果为 116 核心断言、
   9 反例、263 相似词，全部通过；自主校验见 `reports/例句音调自主校验.md`
   （规则注册完整性 + 全量例句异常/拍数越界检查 + NHK 单词直照差异候选）。

### 4. 全量重建与产物校验

执行 `### 5. 复现命令` 第 4 步 `build_example_pitch_dict.py`（含 `--daijirin`、
`--accent-db`、`--unidic`、`--mecabrc`、`--stats-out`、`--audit-*`、
`--reading-fixes-csv`、`--overwrite`）。重建后检查：

- `fixed/Jitendex例句词典（全句音调版）/` 的 `.mdx`/`.mdd`/`style.css`/`ATTRIBUTION.md`
  更新成功；例句键集合与基础例句词典一致（26,076 条例句 + 各自版权词条）；
- MDX 中无 `pitch-switch`/`pitch-toggle`/`pitch-body`/`pitch-off`，且每条词条有
  `pitch-panel`/`pitch-line`；MDD 内 `\style.css` 与外部 `style.css` 一致，
  保留 `.pk::before/::after` 连体角线；
- 更新 `reports/example_pitch_stats.md`、`reports/after_example_tuning/`
  审核 MD/CSV 与读音修正 CSV（不入库），核对统计数字写入 `README.md`/
  `MDX_CONVERSION.md`/`tools/build_example_pitch_dict.py` 的说明；
- 抽查目标词条在成品 MDX 中的 `data-s/data-r/data-a/data-f/data-p` 与渲染文本
  （如 魅せられた `みせら┐れた`、知られず `しられず┐` 平板、守らせ、`まもら┐せ、`）。

### 5. 视觉与收尾

- 用 headless Edge 生成小样 HTML 加载成品 `style.css` 截图，确认高拍横线与
  `┐` 顶横/右竖连续成一体，无音调开关残留。
- 同步更新固定文档：`MDX_CONVERSION.md`（规则/统计/本工作流）、`README.md`
  （成品说明与工具表）、`LICENSE.md`（署名与本地只读资料）、
  `tools/utaer_engine/README.md`（本地改动与规则出处）、
  `tools/utaer_engine/RULE_REGISTRY.md`（规则登录表）。
- 审核清单、统计、临时探针与成品资源均不入库；仅按用户要求提交 git。
