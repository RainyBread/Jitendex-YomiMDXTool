# -*- coding: utf-8 -*-
"""Curated lexical pitch corrections for the example dictionary.

Derived from the fixed Jitendex main pitch edition and the 2026-12-22
main-dictionary review fix record, cross-checked against local NHK /
Daijisen / Daijirin / Shinmeikai accent data.  Only entries whose correction
is valid for the token sense are listed here; homograph or context-rule
entries (e.g. マス, ポール(name), させる, compound-bound ロール etc.)
are deliberately excluded so the Utaer sentence rules keep their context
handling.  まま (「儘」, NHK ②) was fixed in the main-dictionary follow-up
and is explicitly aligned here as well.

Each token override is applied to ``MorphState.accent_raw`` before stage2
rules; whole-word overrides are consulted by ``_lookup_wholeword`` and are
subject to the normal whole-word span matching / unit construction.
"""

# term -> (reading_hira_ish, accent, note)
TOKEN_OVERRIDES = {
    "いくら": ("いくら", 1, "NHK 幾ら①；主词典 B 类修复"),
    "おいおい": ("おいおい", 1, "主词典 E 类修复（NHK）"),
    "かりかり": ("かりかり", 0, "NHK カリカリ━；主词典 B 类修复"),
    "がりがり": ("がりがり", 1, "NHK ガ＼リガリ/ガリガリ━；主词典 B 类取①"),
    "たった": ("たった", 0, "NHK たった（〜それだけ）⓪；仅副词用法（动词立った等语境跳过）"),
    "とっても": ("とっても", 0, "NHK トッテモ━；主词典 B 类修复"),
    "なんちゃって": ("なんちゃって", 0, "大辞林4/大辞泉 ⓪；主词典 G 类复核"),
    "ひそひそ": ("ひそひそ", 1, "NHK ヒ＼ソヒソ；主词典 B 类修复"),
    "まま": ("まま", 2, "NHK まま《×儘》（その〜）＝ママ＼②＋大辞林4[2]；主词典追加修复（例句均为「儘」义，非「間々」）"),
    "ふける": ("ふける", 2, "大辞林4「ふける」[2]；主词典 G 类复核（耽る/老ける等）"),
    "ぼんぼん": ("ぼんぼん", 3, "NHK ボンボ＼ン；主词典 B 类修复"),
    "よっぽど": ("よっぽど", 0, "NHK ヨッポド━；主词典 B 类修复"),
    "イエス": ("イエス", 2, "NHK イエス（yes）②；大辞泉 Jesus/yes 均列②；主词典 B 类修复"),
    "エクササイズ": ("エクササイズ", 1, "NHK エ＼クササイズ；主词典 B 类修复"),
    "オンライン": ("オンライン", 3, "NHK オンラ＼イン；主词典 E 类修复"),
    "キーワード": ("キーワード", 3, "NHK キーワ＼ード；主词典 E 类修复"),
    "クスクス": ("クスクス", 0, "NHK クスクス━；主词典 B 类修复"),
    "クロス": ("クロス", 1, "NHK クロス①；主词典 B 类修复"),
    "コンセプト": ("コンセプト", 1, "NHK コ＼ンセプト；主词典 B 类修复"),
    "シミュレーション": ("シミュレーション", 3, "NHK シミュレ＼ーション；主词典 B 类修复"),
    "スター": ("スター", 2, "NHK スタ＼ー；主词典 B 类修复"),
    "ストーキング": ("ストーキング", 0, "NHK ストーキンク゚━；主词典 B 类修复"),
    "ハロウィーン": ("ハロウィーン", 3, "NHK ハロウィ＼ーン；主词典 B 类修复"),
    "バンド": ("バンド", 0, "NHK バンド━；主词典 B 类修复"),
    "ヒス": ("ヒス", 1, "NHK ヒス①；主词典 E 类修复"),
    "フリーズ": ("フリーズ", 0, "NHK フリーズ━；主词典 B 类修复"),
    "フローリング": ("フローリング", 0, "NHK フローリンク゚━；主词典 B 类修复"),
    "プリンター": ("プリンター", 0, "NHK プリンター━；主词典 B 类修复"),
    "マーケティング": ("マーケティング", 0, "NHK マーケティンク゚━；主词典 B 类修复"),
    "メール": ("メール", 0, "NHK メール━；主词典 B 类修复"),
    "リンク": ("リンク", 1, "NHK リ＼ンク①；主词典 B 类修复"),
    "ルックス": ("ルックス", 0, "NHK ルックス━；主词典 B 类修复"),
    "ロッド": ("ロッド", 0, "NHK ロッド━；主词典 B 类修复"),
    "ロビイスト": ("ロビイスト", 3, "NHK ロビイ＼スト；主词典 B 类修复"),
    "ワイヤー": ("ワイヤー", 1, "NHK ワイヤー①；主词典 E 类修复"),
    "フェデラル": ("フェデラル", 1, "大辞林4「フェデラル」[1]；主词典 A 类修复"),
}

# ああ: NHK 感動詞「ああ」①, 副詞「ああ（〜言う）」⓪.
# The main dictionary B-round value ⓪ applies to the adverb; keep ① for interjection.
POS_OVERRIDES = {
    "ああ": {
        "感動詞": ("ああ", 1, "NHK ああ［感動詞］＝ア＼ー①；保留（主词典 B 类未区分同形词性）"),
        "副詞": ("ああ", 0, "NHK ああ（〜言う）＝アー━⓪；主词典 B 类修复"),
    },
}

# Multi-token / whole-word corrections whose main value is supported by local
# dictionaries (or main-prefix rule without conflicting local evidence).
# term -> (reading, accent, note)
SPAN_OVERRIDES = {
    "ご用": ("ごよう", 2, "NHK「御用」ゴヨ＼ー②＋大辞泉②（主词典 D 类修复）"),
    "お安い": ("おやすい", 0, "大辞林4/大辞泉「お安い」⓪（主词典 D 类修复；覆盖表11计算③）"),
    "ご兄弟": ("ごきょうだい", 2, "主词典 D 类修复：UniDic表11 P1（ご＋兄弟 aType1 → 2）"),
    "ご両親": ("ごりょうしん", 2, "主词典 D 类修复：UniDic表11 P1（ご＋両親 aType1 → 2）"),
    "お悔み": ("おくやみ", 0, "NHK「お悔やみ」オクヤミ━⓪（主词典 D 类规则值③与 NHK 冲突，按 NHK）"),
}
