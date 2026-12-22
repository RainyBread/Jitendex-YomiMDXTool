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
   P1/P2 per UniDic manual §6.7 table 11 (e.g. ご利用 0, おふろ 2,
   ごゆっくり LHHHL).
4. **`stage2_rules/particle_chain.py`** (new, local rule): NHK Ⅲ-1 1.1※ /
   Ⅲ-2 / Ⅲ-3 note — a particle/auxiliary followed by another particle/auxiliary
   inserts a downstep at the end of the first attached word unless the unit
   already has a downstep (e.g. きみだけ＼は, これから＼は, ま＼えには).
5. **`particles.py`**: `R-PART-NO-ODAKA` now evaluates the whole accent unit
   (multi-token words / merged lexical words), per NHK Ⅲ-1 2.1; new
   `R-PART-NO-EXCEPTION` keeps the drop for NHK Ⅲ-1 2.1 exceptions (numerals,
   ordinal words, devoiced odaka: 次の/基地の/地下の/よその/一日の/二度の).
6. **`stage2_rules/auxiliary.py`** (new, local rules): `R-PART-ZU` treats ず
   like ない (NHK Ⅲ-2 3); `R-AUX-TA-TE` shifts the nucleus one mora earlier
   for passive/causative auxiliaries + た/て/たら/たり; `R-AUX-RENYO` handles
   sentence-final continuative forms (守らせて/守らせ 3, 守らせない 4).
   `conjugation.py` skips M4 handling for auxiliary れる/られる/せる/させる
   (their inflection is handled by F rules + auxiliary rules). `particle_chain.py`
   is limited to particle-headed chains so verb auxiliary conjugations follow
   NHK Ⅲ-2; `ExamplePitchEngine` normalizes 未然形-セ stems before passive
   (魅せられる → ミセラレ＼ル → 魅せられた ミセラ＼レタ).

The rulebook text (`third_party/Utaer-Doc`) and UniDic dictionary data are NOT
redistributed here; they remain local read-only references.
