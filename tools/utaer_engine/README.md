# tools/utaer_engine — vendored Utaer pitch-accent rule engine

This directory is a vendored copy of the pitch-accent engine from the local
**Utaer** project (WSL: `~/Utaer/functions/unidic`, HEAD `fd390b3`
"登录了16例句并进行了匹配" for these files; MIT License, see `LICENSE`).

Utaer implements deterministic Tokyo pitch-accent derivation following the
NHK 日本語発音アクセント新辞典 rulebooks (`third_party/Utaer-Doc/NHK`: Ⅰ 複合名詞,
Ⅱ 数詞＋助数詞, Ⅲ 動詞/形容詞/名詞付属語 and Ⅲ 発音・アクセント全般) on
top of official UniDic-CWJ 2025.12 (`aType`/`aConType`/`aModType`).

## Files copied

- `pipeline.py`, `stage1_analyzer.py`, `env_util.py`, `mora_util.py`,
  `ruby_util.py`, `resegment.py`, `numeral.py`, `numeral_util.py`,
  `compound_verb.py`, `no_compound.py`
- `stage2_rules/` (`__init__`, `base`, `compound`, `conjugation`, `fallback`,
  `lexical`, `multi_unit`, `nucleus_legality`, `particles`)
- `rules_config.json` (Utaer defaults; the dictionary profile directory is
  overridden at runtime by `ExamplePitchEngine`)

Excluded: `selfcheck.py`, `init.py`, `td_service.py`, `tdmelodic/`,
`unidic-latest/`, `NHK/`, `docs/`, and `tools/`.

## Local changes made for Jitendex-ZH

1. **`mecab_compat.py`** (new): minimal `MeCab.Tagger`-compatible adapter over
   `fugashi` (bundled MeCab runtime on Windows).  The mecabrc path comes from
   the `UTAER_MECABRC` environment variable.  `stage1_analyzer._import_mecab()`
   falls back to this adapter when `mecab-python3` is unavailable.  Tokenization
   output was verified byte-for-byte against the original WSL MeCab engine on
   the full example corpus in spot checks.
2. **`pipeline.py`**: `_run_context()` accepts an optional `morph_hook(ctx,
   stage1_result)` called after stage 1 and before preprocessing.  The
   Jitendex-ZH example builder uses it to apply authoritative reading
   corrections (Utaer 文档 / NHK pitch data > 大辞林 > example ruby) and
   authoritative whole-word lexical units before the rules run.
3. **`stage2_rules/prefix.py`** (new, local rule): prefix accent combination
   P1/P2/P4/P6/P13/P14 per UniDic manual §6.7 table 11 (e.g. ご利用 0,
   おふろ 2, ごゆっくり LHHHL, 各利用 カ＼クリヨー, 再来月 0).  For お/ご
   prefixes, a 0-type rear stays 0 (お皿 おさら 0; Shinmeikai accent law 92 +
   user confirmation); NHK/Daijirin whole-word entries still take precedence
   (お手紙 オテ＼ガミ 2).
4. **`stage2_rules/particle_chain.py`** (new, local rule): NHK Ⅲ-1 1.1※ /
   Ⅲ-2 / Ⅲ-3 note — a particle/auxiliary followed by another particle/auxiliary
   inserts a downstep at the end of the first attached word unless the unit
   already has a downstep (e.g. きみだけ＼は, これから＼は, ま＼えには).
5. **`particles.py`**: `R-PART-NO-ODAKA` now evaluates the whole accent unit
   (multi-token words / merged lexical words), per NHK Ⅲ-1 2.1; new
   `R-PART-NO-EXCEPTION` keeps the drop for NHK Ⅲ-1 2.1 exceptions (numerals,
   ordinal words, devoiced odaka: 次の/基地の/地下の/よその/一日の/二度の).
6. **`stage2_rules/auxiliary.py`** (new, local rules):
   - `R-PART-ZU` treats ず like ない (NHK Ⅲ-2 3);
   - `R-AUX-TA-TE` shifts the nucleus one mora earlier for passive/causative
     auxiliaries + た/て/たら/たり; `R-AUX-RENYO` handles sentence-final
     continuative forms (守らせて/守らせ 3, 守らせない 4);
   - `R-AUX-NAI-FAMILY` implements NHK Ⅲ-2 3.1/3.2 and Ⅲ-3 1.2 for
     ない/ないで/なかった/なくて/なければ (見ない ミ＼ナイ, 見なかった ミ＼ナカッタ,
     行かなかった イカナ＼カッタ, 寒くなかった サム＼ク・ナ＼カッタ);
   - `R-AUX-NASAI` implements NHK Ⅲ-2 4.1 付属語決定型 〜ナサ＼イ for 命令形
     なさい (食べなさい タベナサ＼イ LHHHL, 運ばせなさい ハコバセナサ＼イ);
     `なさる` 連用形（いかがなさいますか）は対象外;
   - `R-AUX-NIKUI-YASUI`, `R-AUX-TA-FAMILY`, `R-AUX-SOUYOU`, `R-AUX-SUGIRU`
     implement にくい/やすい, たかった/たくて/たければ, そうだ（推量）,
     形容詞語幹＋すぎる (all NHK Ⅲ-2/Ⅲ-3);
   - `conjugation.py`: M4 is skipped for auxiliary れる/られる/せる/させる;
     M1 ましょう elides the preceding nucleus (NHK 4.1), while 起伏前部＋だろう/
     でしょう becomes a second accent unit (NHK Ⅲ-2 1.2b); なら is delegated to
     `R-PART-NARA`.
   - `particles.py`: new `R-PART-NARA` handles なら/ならば for nouns (accent 1)
     and verbs/adjectives (下がり目挿入型); `R-PART-RASHII` also covers
     verb/adjective + らしい; `R-PART-KIFUKU` splits 起伏前部＋です/でし into
     two units (みそです ミ＼ソ・デ＼ス); new `R-PART-DESU` handles
     準体助詞の＋です per NHK Ⅲ-1 1.2 (来ないのですが → 来ないの・デ＼スが);
     `_front_unit_start` follows particle/auxiliary/prefix attachment so front
     unit nucleus is computed correctly during derivation (過ご↓したのよ、
     食べたので, 来ないのですが).
   - `particle_chain.py`: chain downstep also covers 助動詞だ＋終助詞の
     (反対なの → な↓の, user confirmation 2026-12-22) unless the unit already
     has a nucleus; 知られない0・守らせない4 を維持.
   - `R-AUX-PASSIVE` (new, 2026-12-22): passive れる/られる 保存型 — citation heiban stays heiban; accented citation becomes non-heiban (見られる 3, 見られ 2, 見られて 2, 来られる 3; 着られる 0). サ変名詞＋さ＋れる keeps the noun nucleus (用意されている 1) via F3 `sahen_noun_front`.
   - `AuxTaTeShiftRule`/`AuxContinuativeShiftRule` only shift when the current nucleus sits at the auxiliary boundary, avoiding overwriting a noun nucleus.
   - `ExamplePitchEngine` normalizes 未然形-セ stems before passive
     (魅せられる → ミセラレ＼ル → 魅せられた ミセラ＼レタ).
   - Engine-side post passes (outside stage2): NHK con_table adjective ク/シク活用音调（つよく1・うまく1 等，含复合形容词）; 数词权威合并（NHK/大辞林 + NHK Ⅱ 回退）; `もう` 语境 0/1; 假定形ば下降点; 连续 H 无下降点; example ruby 读音一致性复核; NHK multi-phrase（自画自賛 1+0）; 人名＋職称独立; 副詞可能名詞の非複合化（すべて＋無）.

The rulebook text (`third_party/Utaer-Doc`), UniDic dictionary data and the
locally consulted 新明解日本語アクセント辞典 第2版 are NOT redistributed here;
they remain local read-only references.  A full rule registry (NHK Ⅰ/Ⅱ/Ⅲ,
UniDic tables 9–12 and Shinmeikai accent laws 0–99) is in
[`RULE_REGISTRY.md`](RULE_REGISTRY.md).
