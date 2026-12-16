# Jitendex 中文版 Yomitan → MDX 转换工具

本仓库包含将 **Jitendex.org [2026-08-11] 中文版 全库校订去重版**
（`jitendex-yomitan-zh` Yomitan 词典包）转换为 MDict **MDX/MDD** 格式的处理代码、
样式资源与翻译表。

> 词典源数据（约 470 MB）与生成的词典成品（约 55 MB）因体积与上游许可原因
> 不纳入 Git，仅保留在本地目录，详见 `.gitignore` 与 [LICENSE.md](LICENSE.md)。

## 成品（本地生成，不入库）

- `fixed/Jitendex.org [2026-08-11] 中文版 全库校订去重版/`
  - `.mdx`（51.9 MB，572,514 条记录）
  - `.mdd`（4.9 MB，250 个资源：样式 + 249 个媒体文件）
  - `style.css`、`<词典名>.css`、`ATTRIBUTION.md`、`HanaMinA-LICENSE.txt`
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
| `tools/assets/style.css` | 自写 IE11 兼容样式表（改编自 Jitendex `styles.css`，CC BY-SA 4.0） |
| `tools/assets/ATTRIBUTION.md` | 写入成品与 MDX 头部/版权词条的完整署名与改动说明 |
| `tools/data/*.csv` | 经审核的胶囊/提示与界面标记中文翻译表（转换器输入） |
| `licenses/HanaMinA-LICENSE.txt` | 花園フォント许可全文 |
| `MDX_CONVERSION.md` | 转换细节、验收记录与复现命令 |
| `LICENSE.md` | 版权与许可说明 |

## 环境与复现

需要 Python 3.10+ 与 `mdict-utils>=1.3.14`：

```bat
python -m pip install -r requirements.txt
```

将源 Yomitan 词典包放在
`jitendex-yomitan-zh-full-review-dedup-20260927/`（目录名可用参数指定），然后：

```bat
python tools\yomitan2mdx.py "jitendex-yomitan-zh-full-review-dedup-20260927" "fixed" --overwrite --translation-table "tools\data\capsule_translation_table.csv" --ui-translation-table "tools\data\english_ui_translation_table.csv"
python tools\verify_conversion.py "jitendex-yomitan-zh-full-review-dedup-20260927" "fixed\Jitendex.org [2026-08-11] 中文版 全库校订去重版" --translation-table "tools\data\capsule_translation_table.csv" --ui-translation-table "tools\data\english_ui_translation_table.csv"
```

审计与翻译表提取/生成脚本的用法见各脚本头部注释与
[MDX_CONVERSION.md](MDX_CONVERSION.md)。

## 许可与版权

- 词典数据及转换成品沿用上游 **CC BY-SA 4.0**（© Stephen Kraus 2023–2026；
  中文版仓库 greyindex/jitendex-yomitan-zh），并包含 JMdict/EDRDG、Tatoeba
  （CC BY 2.0 FR）、Kanji alive（CC BY 4.0）、JmdictFurigana（CC BY-SA）、
  Jiten Global（CC BY-SA 4.0）、HanaMinA（Hanazono Font License / SIL OFL 1.1）
  等来源成果。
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
