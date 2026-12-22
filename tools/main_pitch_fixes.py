# -*- coding: utf-8 -*-
"""Curated main-dictionary pitch fixes from the 2026-12-22 review.

Sources: read-only local NHK/Daijisen/Daijirin/Shinmeikai accent data;
NHK III-1 1.2 for function-word entries; user-confirmed お/ご rule for D.
Each override records an explicit authority or review decision.
"""

# (term, reading-empty-or-ruby) -> (nucleus, source, detail)
ACCENT_OVERRIDES = {
    ('スマ', ''): (0, 'daijirin', '大辞林4「すま【須万】」[0]（鱼类；Jitendex 词义一致）'),
    ('フェデラル', ''): (1, 'daijirin', '大辞林4「フェデラル」[1]'),
    ('マーシュ', ''): (1, 'daijirin', '大辞林4「マーシュ」[1]'),
    ('ぽおん', ''): (0, 'daijirin', '大辞林4「ぽおん」[0]（擬態語）'),
    ('ぽーん', ''): (0, 'daijirin', '大辞林4「ぽおん」[0]（同词异表记；Jitendex 词形共用）'),
    ('お安い', 'おやすい'): (0, 'daijirin', '大辞林4「お安い」[0]（覆盖表11 P2 计算的③）'),
    ('ごゆっくり', ''): (4, 'prefix_rule', 'UniDic表11 P1：ご＋ゆっくり③→1+3=4（LHHHL）；NHK规则说明代表例'),
    ('なら', ''): (1, 'nhk', 'NHK III-1 1.2 なら［〜ナ＼ラ］'),
    ('ならば', ''): (1, 'nhk', 'NHK III-1 1.2 ならば［〜ナ＼ラバ］'),
    ('です', ''): (1, 'nhk', 'NHK III-1 1.2 です［〜デ＼ス］'),
    ('がり', ''): (1, 'daijirin', '大辞林4「がり」[1]；新明解アクセント ガ＼リ'),
    ('ざく', ''): (1, 'daijirin', '大辞林4「ざく」[1]；大辞泉 ①；新明解アクセント ザ＼ク'),
    ('づら', ''): (0, 'daijirin', '大辞林4「づら」[0]；大辞泉 ⓪'),
    ('なんちゃって', ''): (0, 'daijirin', '大辞林4「なんちゃって」[0]；大辞泉 ⓪'),
    ('ふける', ''): (2, 'daijirin', '大辞林4「ふける」[2]；大辞泉 ②；新明解アクセント フケ＼ル'),
    ('へたれ', ''): (0, 'daijirin', '大辞林4「へたれ」[0]；大辞泉 ⓪'),
    ('べろ', ''): (1, 'daijirin', '大辞林4「べろ」[1]；大辞泉 ①；新明解アクセント ベ＼ロ'),
    ('ぽっち', ''): (0, 'daijirin', '大辞林4「ぽっち」[0]；大辞泉 ⓪'),
    ('むざむざ', ''): (1, 'daijirin', '大辞林4「むざむざ」[1]；大辞泉 ①；新明解アクセント ム＼ザムザ'),
    ('るんるん', ''): (1, 'daijirin', '大辞林4「るんるん」[1]；大辞泉 ①'),
    ('ブル', ''): (1, 'daijirin', '大辞林4「ブル」[1]；大辞泉 ①'),
    ('リーマン', ''): (0, 'daijirin', '大辞林4「リーマン」[0]（サラリーマンの略）；大辞泉 ⓪'),
}

# (term, reading, full Jitendex POS-code tuple) -> (nucleus, source, detail)
POS_ACCENT_OVERRIDES = {
    ('こん', '', ('adv-to', 'adv', 'on-mim')): (1, 'daijirin', '大辞林4「こん」[1]（副詞）＋大辞泉「こん［副］」①；连体词条目保持原 0'),
}

# Remove accents wrongly inherited from UniDic content-word homographs (C category).
C_SUPPRESS = {
    ('い', ('prt', 'fam')): True,  # い 助词 亲昵 加强疑问、断言等的语气 参见 かい 是吗？；
    ('う', ('aux-v',)): True,  # う 助动词 表示推测 注 在特定动词和形容词的未完成形之后 
    ('うず', ('aux-v', 'arch')): True,  # うず 助动词 古语 将会（大概） 注 表示推测 打算（做） 
    ('かて', ('prt', 'conj', 'ksb', 'prt', 'adv', 'ksb')): True,  # かて 助词 接续词 关西 即使 注 由「か」＋「とて」构成 
    ('がし', ('prt',)): True,  # がし 助词 仿佛要说 仿佛 注 用于动词命令形之后 JMdi
    ('がー', ('prt', 'sl')): True,  # がー 助词 俚语 （那么）……呢？ （那么）那些……呢？ 注
    ('け', ('prt',)): True,  # け 助词 让我想起 我忘了 是吗？ 是那样吗？ 私 わたし 
    ('けん', ('prt',)): True,  # けん 助词 因为 由于 注 方言 参见 から ③ 因为；由于
    ('こと', ('prt', 'fem')): True,  # こと 助词 表示命令的助词 注 总是用于句末的助词 女性用语
    ('ごわす', ('aux-v', 'kyu')): True,  # ごわす 助动词 九州 是 注 鹿儿岛方言 参见 ございます 
    ('さけ', ('prt', 'ksb')): True,  # さけ 助词 关西 因为 由于 参见 ので ① 因为；由于；既
    ('ざり', ('aux-v', 'vr', 'arch')): True,  # ざり 助动词 ラ变 古语 不 注 接在“-ない”词干之后 J
    ('ざる', ('aux', 'form')): True,  # ざる 辅助词 书面语 不 注 接在“-ない”词干之后；“〜ざ
    ('しか', ('prt',)): True,  # しか ★ 助词 只有 除了 不超过 注 与否定动词或否定形容
    ('しがな', ('prt', 'arch')): True,  # しがな 助词 古语 想要…… 注 置于句末，通常作〜てしがな
    ('じ', ('aux', 'arch')): True,  # じ 辅助词 古语 大概不会（不会、不会等） 不会 不可 无意
    ('じゃ', ('cop', 'exp', 'abbr', 'col')): True,  # じゃ 系词 是 注 关西方；在动画和外语配音中也常用来表示人
    ('そう', ('aux', 'adj-na')): True,  # そう ★ 辅助词 形容动词 看起来那样 似乎那样 好像那样 
    ('だり', ('prt', 'cop', 'aux-v', 'vr', 'arch', 'aux-v', 'vr', 'arch')): True,  # だり ★ 助词 ……和……（例如“来来去去”） 注 作为……
    ('つつ', ('prt',)): True,  # つつ ★ 助词 一边……一边 注 接在动词连用形之后 そうや
    ('て', ('prt',)): True,  # て 优先词形 ★ 助词 你说 他说 她说 他们说 注 口语中
    ('とく', ('aux-v', 'v5k')): True,  # とく 优先词形 ★ 助动词 五段 为……做好准备 完成（所需
    ('ど', ('prt', 'arch')): True,  # ど 助词 古语 但是 然而 注 动词“ば”形之后 即使 纵然
    ('どく', ('aux-v', 'v5k')): True,  # どく ★ 助动词 五段 为……做好准备 完成（所需）之事 注
    ('ない', ('aux-adj', 'suf')): True,  # ない ★ 补助形容词 后缀 不 注 动词否定后缀；在升调时可
    ('なり', ('prt',)): True,  # なり ★ 助词 ……之类 例如……（虽然还有其他合适的选项）
    ('のう', ('prt', 'col')): True,  # のう 助词 口语 强调语气助词 注 用于句末；在动画和外语配
    ('は', ('prt',)): True,  # は ★ 助词 表示句子主题 注 在现代日语中读作わ あの 犬
    ('ばい', ('prt', 'kyu')): True,  # ばい 助词 九州 说明 表示强调 注 用于句末 JMdict
    ('へ', ('prt',)): True,  # へ 优先词形 ★ 助词 到 向 为了 注 表示方向或目标；在
    ('まじい', ('aux-v', 'arch')): True,  # まじい 助动词 古语 不应 不可 参见 まじ 不能；不应；不
    ('みそ', ('aux', 'col')): True,  # みそ 辅助词 口语 试试看 不妨试试 注 用于て形动词之后 
    ('む', ('aux-v', 'arch')): True,  # む 废弃读音 助动词 古语 大概，或许 注 接在“-ない”词
    ('むず', ('aux-v', 'arch')): True,  # むず 助动词 古语 将会（大概） 注 表示推测 打算（做） 
    ('もの', ('prt', 'fem')): True,  # もの 优先词形 ★ 助词 表示理由或借口 注 用作连词或置于
    ('もん', ('prt', 'fem')): True,  # もん ★ 助词 表示理由或借口 注 用作连词或置于句末，常作
    ('よう', ('aux-v',)): True,  # よう 助动词 （我）将要……；我会…… （我）将……；我会…
    ('よる', ('aux-v', 'v5r', 'derog', 'ksb')): True,  # よる 助动词 五段 贬义 关西 竟敢 注 接在动词连用形之后
    ('ガ', ('prt', 'sl')): True,  # ガ 助词 俚语 （那么）……呢？ （那么）那些……呢？ 注 
    ('ガー', ('prt', 'sl')): True,  # ガー 助词 俚语 （那么）……呢？ （那么）那些……呢？ 注
}

# Terms whose NHK orth-None match is a different homograph / not Jitendex sense (E category).
E_SKIP_TERMS = {'かな', 'から', 'たって', 'ませ', 'けり', 'パンク', 'あ〜あ', 'ゟ'}


def apply_overrides(dec, term, reading, pos_codes):
    """Apply curated per-entry fixes after accent_core.decide()."""
    dec = dict(dec)
    dec["flags"] = list(dec.get("flags") or [])
    dec["detail"] = list(dec.get("detail") or [])
    key = (term, reading or "")
    pkey = (term, reading or "", tuple(pos_codes or ()))
    if pkey in POS_ACCENT_OVERRIDES:
        n, src, detail = POS_ACCENT_OVERRIDES[pkey]
        dec["atype"] = n; dec["source"] = src; dec["flags"] = []
        dec["detail"] = [detail]
        return dec
    if key in ACCENT_OVERRIDES:
        n, src, detail = ACCENT_OVERRIDES[key]
        dec["atype"] = n; dec["source"] = src; dec["flags"] = []
        dec["detail"] = [detail]
        return dec
    if (term, tuple(pos_codes or ())) in C_SUPPRESS:
        dec["atype"] = None; dec["source"] = None; dec["flags"] = []
        dec["detail"] = ["C类词性同形误标：移除由 UniDic 内容词同形词继承的调号"]
        return dec
    if term in E_SKIP_TERMS and not reading and dec.get("source") in ("nhk", "dj", "daijisen"):
        dec["atype"] = None; dec["source"] = None; dec["flags"] = []
        dec["detail"] = ["E类：NHK orth为空条目与 Jitendex 词义/词性不符，跳过"]
        return dec
    return dec
