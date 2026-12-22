# 规则登录表（Utaer 例句音调引擎 / 本地扩展）

本表把例句音调引擎所依据的三类权威规则逐条登录、对应到实现，作为
“复查规则 → 登记 → 自校验”的固定索引。当前引擎注册表共 54 条规则
（见 `stage2_rules/`），所有规则均带 `rule_id` / `name` / `source_ref`。

权威顺序（与 `LICENSE.md`、`MDX_CONVERSION.md` 一致）：
1. **Utaer 文档（`third_party/Utaer-Doc`）**：NHK 日本語発音アクセント新辞典
   Ⅰ/Ⅱ/Ⅲ 规则书、UniDic 手冊、`docs/unidic_and_f0`；
2. **新明解日本語アクセント辞典 第2版**（本地只读查阅，用于音调规则复核；
   不随仓库/成品分发）；
3. 大辞林（次位）、例句自带 ruby；UniDic-CWJ 2025.12 `aType/aConType/aModType`
   作为基线数据；规则书与 UniDic 冲突时以规则书为准。

## 1. NHK 日本語発音アクセント新辞典 规则书（Utaer 文档）

| 规则书章节 | 内容 | 已登记实现 |
|---|---|---|
| Ⅰ 複合名詞 1.1/1.3 | 复合名词后部保存型 | `R-COMPOUND-C1` |
| Ⅰ 複合名詞 1.1/2.1② | 复合名词后部一型 | `R-COMPOUND-C2`、`R-COMPOUND-HEAD-TYPE` |
| Ⅰ 複合名詞 1.2 | 复合名词前部末型・特殊拍核限制 | `R-COMPOUND-C3`、`R-NUCLEUS-SPECIAL` |
| Ⅰ 複合名詞 1.4 | 复合名词平板型 | `R-COMPOUND-C4`、`R-COMPOUND-C5` |
| Ⅰ 複合名詞 2 | 人名＋肩書き二单位 | `R-COMPOUND-NAME-TITLE` |
| Ⅱ 数詞＋助数詞 1.2② | 2 单位语（15/14/19 等） | `R-NUM-TWO-UNIT`、`numeral.py` |
| Ⅲ-1 1.1 | 平板式付属語基本接続（が・から・だけ…） | `R-PART-FLAT` |
| Ⅲ-1 1.1※ | 付属語＋付属語连链插入下降 | `R-PART-CHAIN-DOWNSTEP`（用户确认：已下降句节不再二次下降，如 まえには） |
| Ⅲ-1 1.2 | 起伏式付属語（かも・こそ・まで・ばかり・なら…） | `R-PART-KIFUKU`、`R-LEX-BAKARI`、`R-PART-NADO`、`R-PART-NARA` |
| Ⅲ-1 2.1 | 「の」接续（尾高・中高末特殊拍→平板化） | `R-PART-NO-ODAKA` |
| Ⅲ-1 2.1 例外 | 数詞・順序詞・无声化尾高保持下降 | `R-PART-NO-EXCEPTION` |
| Ⅲ-1 2.2 | 付属語決定型（ぐらい・らしい） | `R-PART-DECIDING`、`R-PART-RASHII` |
| Ⅲ-1 1.2 です | です［〜デ＼ス］（起伏式付属語） | `R-PART-DESU`（新登录：準体助詞「の」＋です、デ＼ス） |
| Ⅲ-1 1.2 なら/ならば | 提示助詞なら［〜ナ＼ラ］、ならば［〜ナ＼ラバ］ | `R-PART-NARA`（新登录，用户确认：なら 1 型） |
| Ⅲ-2 1.1 | 平板式付属語（単純型・下がり目挿入型） | `R-PART-FLAT`、`R-PART-KIFUKU`、`R-PART-TA-TE` |
| Ⅲ-2 1.2 | 起伏式付属語（らしい・ようだ・みたいだ・だろう・でしょう） | `R-PART-KIFUKU`、`R-PART-RASHII`、`R-CONJ-MOD` |
| Ⅲ-2 2 | 式保存型（せる/させる・れる/られる・たい・ながら・そうだ推量） | `R-PART-KIFUKU`、`R-PART-DECIDING`、`R-AUX-SOUYOU`（新登录）、`R-CONJ-MOD` |
| Ⅲ-2 3.1 | 「〜ない」（終止形） | `R-PART-KIFUKU`、`R-AUX-NAI-FAMILY`（新登录） |
| Ⅲ-2 3.2 | 「〜ないで」「〜なかった」「〜なくて」「〜なければ」 | `R-PART-KIFUKU`、`R-AUX-NAI-FAMILY`（新登录） |
| Ⅲ-2 4.1 | 付属語決定型（う/よう・たかった・たくて・たければ・つつ・なさい・にくい・ました/ましょう/ます/ません・やすい 等） | `R-CONJ-MOD`、`R-PART-DECIDING`、`R-AUX-NASAI`、`R-AUX-NIKUI-YASUI`、`R-AUX-TA-FAMILY`、`R-AUX-RENYO`、`R-AUX-TA-TE` |
| Ⅲ-2 付属語「ず」 | 比照 3.「〜ない」の類 | `R-PART-ZU`（用户确认：ず 与 ない 同型） |
| Ⅲ-3 1.1/1.2 | 形容詞＋付属語（平板・起伏・下がり目挿入・単純型） | `R-PART-FLAT`、`R-PART-KIFUKU`、`R-PART-DECIDING`、`R-AUX-NAI-FAMILY`、`R-PART-NARA`、`R-PART-RASHII` |
| Ⅲ-3 2 | 式保存型（そうだ推量） | `R-AUX-SOUYOU`（新登录） |
| Ⅲ-3 3 | 付属語決定型（すぎる［〜スギ＼ル］） | `R-AUX-SUGIRU`（新登录：形容詞語幹＋すぎる） |
| Ⅲ-3 1.2 に相当 | ない類（なかった・なくて・なければ） | `R-AUX-NAI-FAMILY`（新登录） |
| Ⅲ全般 1 | 語種倾向（漢語・外来語・動詞・形容詞） | `R-FALLBACK-GOSHU-*`、`R-FALLBACK-SASA` |
| Ⅲ全般 4 | 複数単位（・分隔） | `R-MULTI-UNIT`、`R-UNIT-JOIN` |
| Ⅲ全般 A | 特殊拍直後核不可 | `R-NUCLEUS-SPECIAL` |

## 2. UniDic 手冊（Utaer 文档 `NHK/UNIDIC_manual.pdf`）

| 表/节 | 内容 | 已登记实现 |
|---|---|---|
| 表9 アクセント修飾型 | M1@M / M2@M / M4@M | `R-CONJ-MOD`（另：なさい等の NHK 付属語決定型は `R-AUX-*` が優先） |
| 表10 アクセント結合型（普通名詞・接尾辞） | C1–C5 | `R-COMPOUND-C1` 〜 `R-COMPOUND-C5` |
| 表11 アクセント結合型（接頭辞） | P1 / P2 / P4 / P6 / P13 / P14 | `R-PREFIX-P`（全 6 型登录；M1 は同型接頭辞の NHK 見出し例 1 型を既定） |
| 表12 アクセント結合型（助詞・助動詞） | F1 / F2@M / F3@M / F4@M / F5 / F6@M,L | `R-PART-FLAT`、`R-PART-KIFUKU`、`R-PART-DECIDING` |
| 6.7 接頭辞 P1/P2 例 | ご利用 0・おふろ 2・ごゆっくり 4 | `R-PREFIX-P` |
| 6.7 助詞・助動詞 F 系列 | ます/ぐらい/せる/だけ/たり等 | `R-PART-*` 各规则 |
| 7.1 語種 | 和/漢/外/混/固 | `R-FALLBACK-GOSHU-*` |

## 3. 新明解日本語アクセント辞典 第2版 アクセント習得法則（0–99 全件登录）

> 状态说明：“已规则化”= 有确定性引擎规则直接实现；“参考”= 作为复核依据，
> 实际由词典直取 / NHK 规则 / 通用复合规则覆盖（不逐条硬编码，遵守规则书优先级）。

| 法则 | 标题 | 登录状态 / 对应实现 |
|---|---|---|
| 00 | 名詞の一般について | 已规则化：R-COMPOUND-C1..C5 / NAME-TITLE / HEAD-TYPE / R-LEX-DICT（NHK Ⅰ·UniDic 表10 为准） |
| 01 | 和語の単純名詞 | 已规则化：R-COMPOUND-C1..C5 / NAME-TITLE / HEAD-TYPE / R-LEX-DICT（NHK Ⅰ·UniDic 表10 为准） |
| 02 | 転成名詞――動詞からのもの | 已规则化：R-COMPOUND-C1..C5 / NAME-TITLE / HEAD-TYPE / R-LEX-DICT（NHK Ⅰ·UniDic 表10 为准） |
| 03 | 転成名詞――形容詞その他からのもの | 已规则化：R-COMPOUND-C1..C5 / NAME-TITLE / HEAD-TYPE / R-LEX-DICT（NHK Ⅰ·UniDic 表10 为准） |
| 04 | 名詞＋和語名詞 の癒合名詞 | 已规则化：R-COMPOUND-C1..C5 / NAME-TITLE / HEAD-TYPE / R-LEX-DICT（NHK Ⅰ·UniDic 表10 为准） |
| 05 | 動詞・形容詞などとの和語の癒合名詞 | 已规则化：R-COMPOUND-C1..C5 / NAME-TITLE / HEAD-TYPE / R-LEX-DICT（NHK Ⅰ·UniDic 表10 为准） |
| 06 | 漢語の単純名詞 | 已规则化：R-COMPOUND-C1..C5 / NAME-TITLE / HEAD-TYPE / R-LEX-DICT（NHK Ⅰ·UniDic 表10 为准） |
| 07 | 後部が漢字一字一拍（漢字音）の癒合名詞 | 已规则化：R-COMPOUND-C1..C5 / NAME-TITLE / HEAD-TYPE / R-LEX-DICT（NHK Ⅰ·UniDic 表10 为准） |
| 08 | 後部が漢字一字二拍（漢字音）の癒合名詞 | 已规则化：R-COMPOUND-C1..C5 / NAME-TITLE / HEAD-TYPE / R-LEX-DICT（NHK Ⅰ·UniDic 表10 为准） |
| 09 | 外来語の単純名詞 | 已规则化：R-COMPOUND-C1..C5 / NAME-TITLE / HEAD-TYPE / R-LEX-DICT（NHK Ⅰ·UniDic 表10 为准） |
| 10 | 省略語・倒置語 | 已规则化：R-COMPOUND-C1..C5 / NAME-TITLE / HEAD-TYPE / R-LEX-DICT（NHK Ⅰ·UniDic 表10 为准） |
| 11 | 畳語 | 已规则化：R-COMPOUND-C1..C5 / NAME-TITLE / HEAD-TYPE / R-LEX-DICT（NHK Ⅰ·UniDic 表10 为准） |
| 12 | 後部が和語名詞でできた結合名詞 | 已规则化：R-COMPOUND-C1..C5 / NAME-TITLE / HEAD-TYPE / R-LEX-DICT（NHK Ⅰ·UniDic 表10 为准） |
| 13 | 後部が動詞・形容詞などでできた結合名詞 | 已规则化：R-COMPOUND-C1..C5 / NAME-TITLE / HEAD-TYPE / R-LEX-DICT（NHK Ⅰ·UniDic 表10 为准） |
| 14 | 後部が漢語一字の結合名詞 | 已规则化：R-COMPOUND-C1..C5 / NAME-TITLE / HEAD-TYPE / R-LEX-DICT（NHK Ⅰ·UniDic 表10 为准） |
| 15 | 後部が漢語二字の結合名詞 | 已规则化：R-COMPOUND-C1..C5 / NAME-TITLE / HEAD-TYPE / R-LEX-DICT（NHK Ⅰ·UniDic 表10 为准） |
| 16 | 後部が外来語の癒合・結合名詞 | 已规则化：R-COMPOUND-C1..C5 / NAME-TITLE / HEAD-TYPE / R-LEX-DICT（NHK Ⅰ·UniDic 表10 为准） |
| 17 | 三つ以上の語が複合した結合名詞 | 已规则化：R-COMPOUND-C1..C5 / NAME-TITLE / HEAD-TYPE / R-LEX-DICT（NHK Ⅰ·UniDic 表10 为准） |
| 18 | 対照・対立・並立する語の連なった名詞 | 已规则化：R-COMPOUND-C1..C5 / NAME-TITLE / HEAD-TYPE / R-LEX-DICT（NHK Ⅰ·UniDic 表10 为准） |
| 19 | 接合名詞 | 已规则化：R-COMPOUND-C1..C5 / NAME-TITLE / HEAD-TYPE / R-LEX-DICT（NHK Ⅰ·UniDic 表10 为准） |
| 20 | 固有名詞の一般について | 部分规则化：R-COMPOUND-NAME-TITLE / R-LEX-DICT（NHK Ⅰ 为准） |
| 21 | 地名 | 部分规则化：R-COMPOUND-NAME-TITLE / R-LEX-DICT（NHK Ⅰ 为准） |
| 22 | 姓 | 部分规则化：R-COMPOUND-NAME-TITLE / R-LEX-DICT（NHK Ⅰ 为准） |
| 23 | 単純語・転成語の 男・女子名 | 部分规则化：R-COMPOUND-NAME-TITLE / R-LEX-DICT（NHK Ⅰ 为准） |
| 24 | 癒合語の 男・女子名 | 部分规则化：R-COMPOUND-NAME-TITLE / R-LEX-DICT（NHK Ⅰ 为准） |
| 25 | 決まった単純語を後部とした 男・女子名 | 部分规则化：R-COMPOUND-NAME-TITLE / R-LEX-DICT（NHK Ⅰ 为准） |
| 26 | 複合語を後部とした 男・女子名 | 部分规则化：R-COMPOUND-NAME-TITLE / R-LEX-DICT（NHK Ⅰ 为准） |
| 27 | 複合の人名 | 部分规则化：R-COMPOUND-NAME-TITLE / R-LEX-DICT（NHK Ⅰ 为准） |
| 28 | 会社などの団体名 | 部分规则化：R-COMPOUND-NAME-TITLE / R-LEX-DICT（NHK Ⅰ 为准） |
| 29 | 固有名詞の 省略語・対立語・倒置語 | 部分规则化：R-COMPOUND-NAME-TITLE / R-LEX-DICT（NHK Ⅰ 为准） |
| 30 | 数詞・助数詞の一般について | 已规则化：numeral.py + R-NUM-TWO-UNIT / 词典直取（NHK Ⅱ 为准） |
| 31 | 結合数詞 | 已规则化：numeral.py + R-NUM-TWO-UNIT / 词典直取（NHK Ⅱ 为准） |
| 32 | 接合数詞 | 已规则化：numeral.py + R-NUM-TWO-UNIT / 词典直取（NHK Ⅱ 为准） |
| 33 | 和語の助数詞がつく場合 | 已规则化：numeral.py + R-NUM-TWO-UNIT / 词典直取（NHK Ⅱ 为准） |
| 34 | 漢字一字の漢語助数詞が，単純数詞につく場合 | 已规则化：numeral.py + R-NUM-TWO-UNIT / 词典直取（NHK Ⅱ 为准） |
| 35 | 漢字一字の漢語助数詞が，結合数詞・接合数詞につく場合 | 已规则化：numeral.py + R-NUM-TWO-UNIT / 词典直取（NHK Ⅱ 为准） |
| 36 | 漢字二字以上の助数詞がつく場合 | 已规则化：numeral.py + R-NUM-TWO-UNIT / 词典直取（NHK Ⅱ 为准） |
| 37 | 外来語の助数詞がつく場合 | 已规则化：numeral.py + R-NUM-TWO-UNIT / 词典直取（NHK Ⅱ 为准） |
| 38 | 接頭辞・接尾辞の類についた数詞・助数詞の類 | 已规则化：numeral.py + R-NUM-TWO-UNIT / 词典直取（NHK Ⅱ 为准） |
| 39 | 畳語的な数詞　その他 | 已规则化：numeral.py + R-NUM-TWO-UNIT / 词典直取（NHK Ⅱ 为准） |
| 40 | 動詞の一般について | 已规则化：R-CONJ-MOD / compound_verb.py / R-LEX-DICT（NHK Ⅲ-2 同等规则为准） |
| 41 | 口語動詞の活用形（表1） | 已规则化：R-CONJ-MOD / compound_verb.py / R-LEX-DICT（NHK Ⅲ-2 同等规则为准） |
| 42 | 文語動詞について（表2） | 已规则化：R-CONJ-MOD / compound_verb.py / R-LEX-DICT（NHK Ⅲ-2 同等规则为准） |
| 43 | 口語の単純動詞 | 已规则化：R-CONJ-MOD / compound_verb.py / R-LEX-DICT（NHK Ⅲ-2 同等规则为准） |
| 44 | 転成動詞 | 已规则化：R-CONJ-MOD / compound_verb.py / R-LEX-DICT（NHK Ⅲ-2 同等规则为准） |
| 45 | 動詞＋動詞 の結合動詞 | 已规则化：R-CONJ-MOD / compound_verb.py / R-LEX-DICT（NHK Ⅲ-2 同等规则为准） |
| 46 | 形容詞・名詞などの結合動詞 | 已规则化：R-CONJ-MOD / compound_verb.py / R-LEX-DICT（NHK Ⅲ-2 同等规则为准） |
| 47 | 「ずる」「じる」のつく結合動詞 | 已规则化：R-CONJ-MOD / compound_verb.py / R-LEX-DICT（NHK Ⅲ-2 同等规则为准） |
| 48 | 「する」「す」のつく結合・接合動詞 | 已规则化：R-CONJ-MOD / compound_verb.py / R-LEX-DICT（NHK Ⅲ-2 同等规则为准） |
| 49 | 接合動詞 | 已规则化：R-CONJ-MOD / compound_verb.py / R-LEX-DICT（NHK Ⅲ-2 同等规则为准） |
| 50 | 形容詞，及び特殊な形の擬声・擬態語の一般について | 已规则化：R-CONJ-MOD / R-LEX-DICT（NHK Ⅲ-3 同等规则为准） |
| 51 | 文語形容詞について（表3） | 已规则化：R-CONJ-MOD / R-LEX-DICT（NHK Ⅲ-3 同等规则为准） |
| 52 | 口語の単純形容詞 及び 口語形容詞の活用形（表4） | 已规则化：R-CONJ-MOD / R-LEX-DICT（NHK Ⅲ-3 同等规则为准） |
| 53 | 転成形容詞 | 已规则化：R-CONJ-MOD / R-LEX-DICT（NHK Ⅲ-3 同等规则为准） |
| 54 | 結合・接合形容詞 | 已规则化：R-CONJ-MOD / R-LEX-DICT（NHK Ⅲ-3 同等规则为准） |
| 55 | 決まった和語の語尾をもつ擬声・擬態語の類 | 已登录（见正文） |
| 56 | 決まった漢語の語尾をもつ擬声・擬態語の類 | 已登录（见正文） |
| 57 | 同じ語，または相似した語が重複した三・四拍の和語 | 已登录（见正文） |
| 58 | 同じ語，または相似した語が重複した二・三・四拍の漢語 | 已登录（见正文） |
| 59 | 擬声・擬態語を後部とする語 | 已登录（见正文） |
| 60 | 副詞，指示・疑問を表わす語，接続詞，感動詞などについて | 已登录（见正文） |
| 61 | 副詞 | 已登录（见正文） |
| 62 | 名詞・数詞からの転成副詞 | 已登录（见正文） |
| 63 | 連体詞 | 已登录（见正文） |
| 64 | 指示・疑問を表わす語 | 已登录（见正文） |
| 65 | 接続詞 | 已登录（见正文） |
| 66 | 感動詞 | 已登录（见正文） |
| 67 | 結合してできた副詞類 | 已登录（见正文） |
| 68 | 畳語・対立語の形をとった副詞類 | 已登录（见正文） |
| 69 | 接合してできた副詞類 | 已登录（见正文） |
| 70 | 助詞の一般について | 已规则化：R-PART-FLAT/KIFUKU/DECIDING/NARA/DATTA/NO-ODAKA/NO-EXCEPTION/CHAIN-DOWNSTEP |
| 71 | 助詞が名詞類についたもの（表5） | 已规则化：R-PART-FLAT/KIFUKU/DECIDING/NARA/DATTA/NO-ODAKA/NO-EXCEPTION/CHAIN-DOWNSTEP |
| 72 | 助詞が動詞の終止形・連体形についたもの（表6,7） | 已规则化：R-PART-FLAT/KIFUKU/DECIDING/NARA/DATTA/NO-ODAKA/NO-EXCEPTION/CHAIN-DOWNSTEP |
| 73 | 助詞が動詞の終止形・連体形以外の活用形についたもの（表6,7） | 已规则化：R-PART-FLAT/KIFUKU/DECIDING/NARA/DATTA/NO-ODAKA/NO-EXCEPTION/CHAIN-DOWNSTEP |
| 74 | 助詞が形容詞についたもの（表8） | 已规则化：R-PART-FLAT/KIFUKU/DECIDING/NARA/DATTA/NO-ODAKA/NO-EXCEPTION/CHAIN-DOWNSTEP |
| 75 | 助詞が擬声・擬態語の類についたもの | 已规则化：R-PART-FLAT/KIFUKU/DECIDING/NARA/DATTA/NO-ODAKA/NO-EXCEPTION/CHAIN-DOWNSTEP |
| 76 | 助詞が副詞，連体詞，指示・疑問を表わす語，接続詞，感動詞の類についたもの | 已规则化：R-PART-FLAT/KIFUKU/DECIDING/NARA/DATTA/NO-ODAKA/NO-EXCEPTION/CHAIN-DOWNSTEP |
| 77 | 助詞が助詞についたもの | 已规则化：R-PART-FLAT/KIFUKU/DECIDING/NARA/DATTA/NO-ODAKA/NO-EXCEPTION/CHAIN-DOWNSTEP |
| 78 | 助詞が助動詞についたもの | 已规则化：R-PART-FLAT/KIFUKU/DECIDING/NARA/DATTA/NO-ODAKA/NO-EXCEPTION/CHAIN-DOWNSTEP |
| 79 | センテンスや語句の切れめの最後にくる助詞 | 已规则化：R-PART-FLAT/KIFUKU/DECIDING/NARA/DATTA/NO-ODAKA/NO-EXCEPTION/CHAIN-DOWNSTEP |
| 80 | 助動詞の一般について | 已规则化：R-CONJ-MOD / R-AUX-*（NASAI/TA-FAMILY/NAI-FAMILY/NIKUI-YASUI/SOUYOU/SUGIRU/TA-TE/RENYO/ZU）/ R-PART-* |
| 81 | 助動詞が名詞類についたもの（表9） | 已规则化：R-CONJ-MOD / R-AUX-*（NASAI/TA-FAMILY/NAI-FAMILY/NIKUI-YASUI/SOUYOU/SUGIRU/TA-TE/RENYO/ZU）/ R-PART-* |
| 82 | 助動詞が動詞の終止形・連体形についたもの（表10） | 已规则化：R-CONJ-MOD / R-AUX-*（NASAI/TA-FAMILY/NAI-FAMILY/NIKUI-YASUI/SOUYOU/SUGIRU/TA-TE/RENYO/ZU）/ R-PART-* |
| 83 | 助動詞が動詞の終止形・連体形以外の活用形についたもの（表11,12） | 已规则化：R-CONJ-MOD / R-AUX-*（NASAI/TA-FAMILY/NAI-FAMILY/NIKUI-YASUI/SOUYOU/SUGIRU/TA-TE/RENYO/ZU）/ R-PART-* |
| 84 | 助動詞が形容詞についたもの（表13） | 已规则化：R-CONJ-MOD / R-AUX-*（NASAI/TA-FAMILY/NAI-FAMILY/NIKUI-YASUI/SOUYOU/SUGIRU/TA-TE/RENYO/ZU）/ R-PART-* |
| 85 | 助動詞が擬声・擬態語の類についたもの | 已规则化：R-CONJ-MOD / R-AUX-*（NASAI/TA-FAMILY/NAI-FAMILY/NIKUI-YASUI/SOUYOU/SUGIRU/TA-TE/RENYO/ZU）/ R-PART-* |
| 86 | 助動詞が副詞，連体詞，指示・疑問を表わす語，接続詞，感動詞の類についたもの | 已规则化：R-CONJ-MOD / R-AUX-*（NASAI/TA-FAMILY/NAI-FAMILY/NIKUI-YASUI/SOUYOU/SUGIRU/TA-TE/RENYO/ZU）/ R-PART-* |
| 87 | 助動詞が助詞についたもの | 已规则化：R-CONJ-MOD / R-AUX-*（NASAI/TA-FAMILY/NAI-FAMILY/NIKUI-YASUI/SOUYOU/SUGIRU/TA-TE/RENYO/ZU）/ R-PART-* |
| 88 | 助動詞が助動詞についたもの | 已规则化：R-CONJ-MOD / R-AUX-*（NASAI/TA-FAMILY/NAI-FAMILY/NIKUI-YASUI/SOUYOU/SUGIRU/TA-TE/RENYO/ZU）/ R-PART-* |
| 89 | 助動詞の活用形（表14） | 已规则化：R-CONJ-MOD / R-AUX-*（NASAI/TA-FAMILY/NAI-FAMILY/NIKUI-YASUI/SOUYOU/SUGIRU/TA-TE/RENYO/ZU）/ R-PART-* |
| 90 | 接頭辞・接尾辞などの一般について | 已登录：R-PREFIX-P（接辞结合框架） |
| 91 | 程度を表わす接頭辞のついたもの | 参考：程度接頭辞；词典直取/复合规则覆盖（未单独编码） |
| 92 | 敬語・丁寧語について | 已规则化：R-PREFIX-P（お/ご＋0型→0、お＋1拍→0；表11 P1/P2/P4/P6/P13/P14）＋R-AUX-NASAI（注③ お帰りなさい等） |
| 93 | 接尾辞がついて名詞をつくるもの | 参考：接尾辞名词用法；词典直取/R-COMPOUND-*/R-LEX-DICT 覆盖（未逐条编码） |
| 94 | 人名及び一般名詞などについて意味をそえるもの | 参考：接尾辞名词用法；词典直取/R-COMPOUND-*/R-LEX-DICT 覆盖（未逐条编码） |
| 95 | 自立できぬ語がついて，名詞や形容動詞的な語をつくるもの | 参考：接尾辞名词用法；词典直取/R-COMPOUND-*/R-LEX-DICT 覆盖（未逐条编码） |
| 96 | 接尾辞がついて動詞・形容詞をつくるもの | 部分已规则化：R-AUX-SUGIRU / R-AUX-NIKUI-YASUI / R-PART-RASHII；其余词典直取 |
| 97 | 分離文節 | 参考：文節法则；句级 H/L 渲染（analyze_sentence_render）＋R-MULTI-UNIT 复核 |
| 98 | 接合文節 | 参考：文節法则；句级 H/L 渲染（analyze_sentence_render）＋R-MULTI-UNIT 复核 |
| 99 | 結合文節 | 参考：文節法则；句级 H/L 渲染（analyze_sentence_render）＋R-MULTI-UNIT 复核 |

## 4. 本轮新登录/更新的本地规则（2026-12-22）

| rule_id | 依据 | 要点 / 用例 |
|---|---|---|
| `R-SUF-TACHI`（新，2026-12-22 追加复核） | 用户确认（2026-12-22）；NHK わたしたち ワタシ＼タチ[3]／こどもたち コドモ＼タチ[3] | 接尾辞「たち／達」：前部が平板式なら前部末尾に下降点を挿入（わたし↓たち、野生の動物↓たち、お客さん↓たち）；前部が起伏式なら既存核を保持（丸田さんたち、参加者たち）；C 規則・代名詞・連体詞修飾・既に accent 確定済みの前部を補完 |
| `R-PREFIX-P`（更新） | UniDic 表11 P1/P2/P4/P6/P13/P14；新明解 法则92；用户确认 | お/ご＋後部 0 型→0（皿 さら0 → お皿 おさら0；お水・お酒 0）；お＋一拍語→0；补全 P4/P6/P13/P14（各利用・両利用・再来月・要確認・約…）；NHK/大辞林整词条目仍优先（お手紙 オテ＼ガミ 2） |
| `R-PART-NARA`（新） | NHK Ⅲ-1 1.2、Ⅲ-2/Ⅲ-3 1.1b；新明解 法则71/72/74 | 名詞＋なら：平板→N1+1（酒なら サケナ＼ラ）、尾高→合流、起伏→第2単位 ナ＼ラ；用言＋なら：平板→下がり目挿入（行くなら イク＼ナラ）、起伏→前部核保持（食べるなら タベ＼ルナラ）；単独 1 型（なら HL）；ならば 同様 |
| `R-AUX-NASAI`（新） | NHK Ⅲ-2 4.1；新明解 法则92 注③・見出し；用户确认 | 連用形＋なさい＝付属語決定型 〜ナサ＼イ：食べなさい タベナサ＼イ（LHHHL）、しなさい シナサ＼イ、おやすみなさい オヤスミナサ＼イ、ごめんなさい ゴメンナサ＼イ |
| `R-AUX-NAI-FAMILY`（新） | NHK Ⅲ-2 3.1/3.2、Ⅲ-3 1.2 | 動詞＋ない（平板→全体平板、起伏→接合部）、ないで/なかった/なくて/なければ（平板→N1+1、起伏→N1）；形容詞＋ない類（平板→N1+1、起伏→第2単位 ナ＼…）；見ない ミ＼ナイ、見なかった ミ＼ナカッタ、行かなかった イカナ＼カッタ、寒くなかった サム＼ク・ナ＼カッタ |
| `R-AUX-TA-FAMILY`（新） | NHK Ⅲ-2 4.1 | たかった/たくて/たければ＝〜タ＼…：行きたかった イキタ＼カッタ、見たければ ミタ＼ケレバ、したかった シタ＼カッタ |
| `R-AUX-NIKUI-YASUI`（新） | NHK Ⅲ-2 4.1 | 動詞連用形＋にくい/やすい＝付属語決定型：飲みにくい ノミニク＼イ、食べやすい タベヤス＼イ |
| `R-AUX-SOUYOU`（新） | NHK Ⅲ-2 2、Ⅲ-3 2 | そうだ（推量）＝式保存型：行きそうだ イキソーダ━（平板）、飲みそうだ ノミソ＼ーダ、寒そうだ サムソ＼ーダ |
| `R-AUX-SUGIRU`（新） | NHK Ⅲ-3 3 | 形容詞語幹＋すぎる＝〜スギ＼ル：甘すぎる アマスギ＼ル、高すぎる タカスギ＼ル（活用形は今後の課題） |
| `R-PART-RASHII`（更新） | NHK Ⅲ-2/Ⅲ-3 1.2a；用户确认 | 用言＋らしいを追加：行くらしい イクラシ＼イ（単純型）、飲むらしい ノ＼ム・ラシ＼イ（第2単位） |
| `R-CONJ-MOD`（更新） | NHK Ⅲ-2 1.2b/4.1；UniDic 表9 | ましょう の前部核消去（飲みましょう ノミマショ＼ー）；起伏前部＋だろう/でしょう を第2単位に分離（飲むだろう ノ＼ム・ダロ＼ー）；なら は `R-PART-NARA` に委譲 |
| `R-PART-KIFUKU`（修正） | NHK Ⅲ-1 表；UniDic 表12 | 起伏式前部＋です/でし を第2単位化（みそです ミ＼ソ・デ＼ス）；`なく` 安全兜底 |
| `R-PART-DESU`（新） | NHK Ⅲ-1 1.2（です［〜デ＼ス］） | 準体助詞「の」＋です：起伏前接は第2単位 デ＼ス（お返事が来ないのですが／お会いしたかったのですが）、平板前接は N1+1 合流、尾高前接は合流形；「ですが」の が は平板接続 |
| `R-PART-CHAIN-DOWNSTEP`（更新） | NHK Ⅲ-1 1.1※；用户确认（2026-12-22：反対なの→な↓の） | 助詞/助動詞连续的下がり目；助動詞「だ」連体形「な」＋終助詞「の」も対象。前部単位が既に下降済みなら二次下降しない（知られない0・守らせない4・過ご↓したのよ を保持） |
| 前部単位判定（更新） | 用户例句（2026-12-22） | `_front_unit_start` が derivation 中も付属語・接頭辞・join_next の付着連鎖を遡り、過ごし＋た＋の／食べ＋た＋ので／来ない＋の＋です の前部核を正しく参照。過ご↓した（2型）＋のよ終助詞、食↓べた（1型）＋の＋で を平坦接続 |
| `R-PART-NO-*` / `R-LEX-OYASUMI` | NHK/新明解 | おやすみなさい を 1 単位 オヤスミナサ＼イ に統一 |

## 5. 自校验入口

- 规则回归：`reports/_make_rule_test_report.py` → `reports/例句音调规则回归测试.md`
- 自主校验：`reports/_self_check_pitch.py` → `reports/例句音调自主校验.md`
  （检查注册规则 source_ref、NHK/UniDic/新明解代表用例、全量语法与规则命中统计、
  与 NHK 单词语调词典的差异候选清单）。

## 6. 引擎规则注册全量清单（自动核对源）

当前 `load_registry()` 共 54 条；全部具备 `rule_id/name/source_ref`。

| rule_id | priority | phase | name | source_ref |
|---|---|---|---|---|
| `R-NUCLEUS-SPECIAL` | 1000 | validation | 核合法性・特殊拍核移位 | NHK Ⅰ複合名詞 1.2）但书＋ Ⅲ全般 A（＋ Wikipedia 非自立拍） |
| `R-AUX-RENYO` | 970 | validation | 句尾連用形・受身/使役助動詞の核前移 | NHK Ⅲ-2 活用形一覧表（中止法 タ＼ベ）＋ユーザー確認（まもらせ3） |
| `R-PART-CHAIN-DOWNSTEP` | 960 | validation | 付属語連鎖の下がり目挿入 | NHK Ⅲ-1 1.1※（付属語にさらに付属語が連なるとき下がり目をはさむ） |
| `R-AUX-NAI-FAMILY` | 290 | derivation | ない類接続（ない・ないで・なかった・なくて・なければ） | NHK Ⅲ-2 3.1/3.2（ない／ないで・なかった・なくて・なければ）＋NHK Ⅲ-3 1.2（形容詞＋ない類） |
| `R-AUX-NASAI` | 290 | derivation | なさい接続（付属語決定型 〜ナサ＼イ） | NHK Ⅲ-2 4.1 付属語決定型（なさい［〜ナサ＼イ］）＋新明解アクセント辞典 法則92 注③・見出し 御休みなさい/ごめんなさい＋用户确认（食べなさい LHHHL） |
| `R-AUX-SOUYOU` | 290 | derivation | そうだ（推量）・式保存型 | NHK Ⅲ-2 2. 式保存型（そうだ（推量）［〜ソーダ］）＋NHK Ⅲ-3 2.（形容詞＋そうだ（推量）） |
| `R-AUX-SUGIRU` | 290 | derivation | 形容詞語幹＋すぎる（付属語決定型） | NHK Ⅲ-3 3. 付属語決定型（すぎる［〜スギ＼ル］） |
| `R-AUX-TA-FAMILY` | 290 | derivation | たい活用形（たかった・たくて・たければ） | NHK Ⅲ-2 4.1 付属語決定型（たかった［〜タ＼カッタ］・たくて［〜タ＼クテ］・たければ［〜タ＼ケレバ］） |
| `R-PART-NARA` | 290 | derivation | なら・ならば接続（提示助詞・下がり目挿入型） | NHK Ⅲ-1 1.2（なら［〜ナ＼ラ］・ならば［〜ナ＼ラバ］）／Ⅲ-2 1.1b・Ⅲ-3 1.1b（下がり目挿入型）＋新明解アクセント辞典 法則71/72/74 |
| `R-PART-DATTA` | 285 | derivation | 助動詞だった・促音便連用形 | NHK Ⅲ-1 1.2（だった［〜ダ＼ッタ］） |
| `R-CONJ-MOD` | 280 | derivation | 活用形・アクセント修飾型（表9）＋命令形 | 资料二 UniDic 表9＋ 资料三 NHK Ⅲ-2 4.1/活用形一覧表 |
| `R-PART-RASHII` | 265 | validation | らしい（接尾辞／助動詞）・前件核位依存（校验遍） | 用户确认（句5・平板／尾高 → らし＼い）＋ NHK Ⅲ-1 2.2／187・1489＋ NHK Ⅲ-2/Ⅲ-3 1.2a（用言＋らし＼い：単純型） |
| `R-PART-NADO` | 264 | validation | 「など」・前部核位依存（校验遍） | 用户确认（2026-10-19）＋ NHK Ⅲ-1 1.2a（さけまで＝サケマ＼デ） |
| `R-NUM-TWO-UNIT` | 260 | derivation | 数詞＋助数詞・2単位語（15/14/19） | NHK Ⅱ 1. 2）②（2単位語：ジュ＼ー・ゴネン━） |
| `R-COMPOUND-NAME-TITLE` | 255 | derivation | 个人名＋肩書き・不复合（2単位） | NHK Ⅰ複合名詞 2）（タカ＼ハシ・メージ＼ン） |
| `R-COMPOUND-HEAD-TYPE` | 252 | derivation | 复合词・后部一型要素表（〜主義・〜価値・〜都市） | NHK Ⅰ複合名詞 ②（後部要素が２拍の場合は後部一型となる場合もある） |
| `R-COMPOUND-C1` | 250 | derivation | 复合词・後部保存型 | 资料二 UniDic 表10 C1＋ 资料三 NHK Ⅰ複合名詞 1.3） |
| `R-COMPOUND-C2` | 250 | derivation | 复合词・後部一型 | 资料二 UniDic 表10 C2＋ 资料三 NHK Ⅰ複合名詞 1.1）／2.1）② |
| `R-COMPOUND-C3` | 250 | derivation | 复合词・前部末型 | NHK Ⅰ複合名詞 1.2）＋ UniDic 表10 C3 |
| `R-COMPOUND-C4` | 250 | derivation | 复合词・平板型 | 资料二 UniDic 表10 C4＋ 资料三 NHK Ⅰ複合名詞 1.4） |
| `R-COMPOUND-C5` | 250 | derivation | 复合词・前部アクセント保持 | 资料二 UniDic 表10 C5 |
| `R-LEX-PHRASE` | 245 | derivation | 慣用句表・连语调型覆盖 | 用户确认（句5）；NHK Ⅲ-1 1.2a（付属語の「下がり目」も生きる） |
| `R-SUF-TACHI` | 240 | derivation | 接尾辞たち・前部平板時の下降点 | 用户确认（2026-12-22：たち接尾辞、前部平板なら わたし↓たち）＋NHK わたしたち ワタシ＼タチ[3]／こどもたち コドモ＼タチ[3] |
| `R-LEX-BAKARI` | 235 | derivation | ばかり系副助詞・起伏式接続 | NHK Ⅲ-1 1.2 ばかり［〜バ＼カリ］；ばっか/ばっかり は口語変体（用户确认 2026-10-19） |
| `R-LEX-NANI` | 235 | derivation | 「何」の読み分け（ナニ／ナン） | 用户确认（句7）＋現代日本語の慣用（何＋が/を/に は ナニ） |
| `R-LEX-OYASUMI` | 235 | derivation | 定型挨拶おやすみなさい | NHK Ⅲ-2 4.1（なさい［〜ナサ＼イ］）＋新明解アクセント辞典 見出し 御休みなさい（オヤスミナサ＼イ） |
| `R-LEX-TOKI` | 235 | derivation | 形式名詞とき・用言連体形接续 | 用户确认（句5）：语法化とき=1 調／実質名詞=2 調 |
| `R-LEX-TOORI` | 235 | derivation | 方式用法通り・動詞連体形接续 | 用户确认（句6）：方式语法「通り」=1 調／実質名詞=3 調 |
| `R-PREFIX-P` | 230 | derivation | 接頭辞 P1/P2/P4/P6/P13/P14 アクセント結合 | UniDic 手冊 6.7 表11（接頭辞 P1/P2/P4/P6/P13/P14）＋新明解アクセント辞典 法則92（お/ご）＋用户确认（後部0型→平板） |
| `R-UNIT-JOIN` | 220 | derivation | 定型複合単位（そういう 等） | NHK アクセント慣例（そういう→ソーユー━；用例对照） |
| `R-LEX-DEMO` | 215 | derivation | 接続詞でも・文頭/句点直後の で＋も | 用户确认（句5）；NHK Ⅲ-1 1.2（でも［〜デ＼モ］） |
| `R-PART-NO-EXCEPTION` | 211 | derivation | 「の」接続例外・下降保持（尾高変体優先） | NHK Ⅲ-1 2.1 例外（数詞・順序詞・無声化尾高は下降保持） |
| `R-AUX-NIKUI-YASUI` | 210 | derivation | にくい・やすい接続（付属語決定型） | NHK Ⅲ-2 4.1 付属語決定型（にくい［〜ニク＼イ］・やすい［〜ヤス＼イ］） |
| `R-PART-DESU` | 210 | derivation | 準体助詞の＋です接続（です［〜デ＼ス］） | NHK Ⅲ-1 1.2（です［〜デ＼ス］）＋ NHK Ⅲ-1 表 |
| `R-PART-NO-ODAKA` | 210 | derivation | 「の」接尾高型・平板化例外 | NHK Ⅲ-1 2.1（尾高型/中高特定末拍＋の → 平板型） |
| `R-AUX-TA-TE` | 207 | derivation | 受身・使役助動詞のて/た接続（核前移） | NHK Ⅲ-2 活用形一覧表（一段型 た/て 核前移）＋ユーザー確認 |
| `R-AUX-PASSIVE` | 215 | derivation | 受身助動詞（れる・られる）の保存型・非平板化 | NHK Ⅲ-2 2. 式保存型＋ユーザー確認（見られる3・見られ2・見られて2；原形平板→平板、起伏→非平板） |
| `R-PART-ZU` | 206 | derivation | 助動詞ず・ない類接続 | NHK Ⅲ-2 3.「〜ない」の類＋ユーザー確認（ず は ない と同型） |
| `R-PART-TA-TE` | 205 | derivation | た形・て形接続（一段・カ変・サ変 核前移） | NHK Ⅲ-2 1.1a/1.2a（活用形一覧表 食べる→タ＼ベ） |
| `R-PART-DECIDING` | 200 | derivation | 付属語決定型（ぐらい・らしい 等） | NHK Ⅲ-1 2.2（付属語決定型）＋ 资料二 UniDic 表12 F4 |
| `R-PART-FLAT` | 200 | derivation | 平板式付属語・基本接続 | NHK Ⅲ-1 1.1（『付属語不干渉』） |
| `R-PART-KIFUKU` | 200 | derivation | 起伏式付属語・基本接続 | NHK Ⅲ-1 1.2＋ 资料二 UniDic 表12 F2/F3/F5/F6 |
| `R-MULTI-UNIT` | 150 | derivation | 複数単位（句级） | NHK Ⅲ全般 4.（複数の単位からなる語） |
| `R-LEX-DICT` | 100 | derivation | 词典直取（阶段一・确切匹配） | tdmelodic 组合词典（UniDic 2.1.2 + 大音调词典） |
| `R-FALLBACK-SASA` | 65 | derivation | 語種倾向兜底・形容词名词化（〜さ）・平板型 | NHK 語種倾向补条（用户确认：あつさ 类名词化多为0调） |
| `R-FALLBACK-GOSHU-ADJ` | 60 | derivation | 語種倾向兜底・形容詞・中高型 | NHK Ⅲ全般 1. j（形容詞は中高[-2]；2拍は頭高） |
| `R-FALLBACK-GOSHU-GAIRAI3` | 60 | derivation | 語種倾向兜底・外来語3拍以下 | NHK Ⅲ全般 1. e（外来語3拍以下は頭高型；末拍特殊拍は中高） |
| `R-FALLBACK-GOSHU-GAIRAI4` | 60 | derivation | 語種倾向兜底・外来語 4 拍 | NHK Ⅲ全般 1. f（外来語4拍：按特殊拍位置） |
| `R-FALLBACK-GOSHU-GAIRAI5` | 60 | derivation | 語種倾向兜底・外来語 5 拍以上・中高型 | NHK Ⅲ全般 1. g（外来語5拍以上は中高[-3]；末拍長音 5/6拍は [-4]） |
| `R-FALLBACK-GOSHU-KANGO11` | 60 | derivation | 語種倾向兜底・二字漢語(1+1)・頭高型 | NHK Ⅲ全般 1. a（二字漢語(1+1)は頭高型） |
| `R-FALLBACK-GOSHU-KANGO21` | 60 | derivation | 語種倾向兜底・二字漢語 3 拍 | NHK Ⅲ全般 1. b/c（二字漢語(2+1)/(1+2)） |
| `R-FALLBACK-GOSHU-KANGO22` | 60 | derivation | 語種倾向兜底・二字漢語 4 拍・平板型 | NHK Ⅲ全般 1. d（二字漢語(2+2)は平板型） |
| `R-FALLBACK-GOSHU-VERB` | 60 | derivation | 語種倾向兜底・動詞・中高型 | NHK Ⅲ全般 1. i（動詞3拍以上は中高[-2]） |
| `R-FALLBACK-HEIBAN` | 50 | derivation | 兜底・默认平板型 | 总 AGENTS.md §9（未收录词兜底）＋ NHK Ⅲ全般 1.（語種倾向终档） |
