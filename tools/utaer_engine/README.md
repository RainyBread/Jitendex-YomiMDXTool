# tools/utaer_engine — vendored Utaer pitch-accent rule engine

This directory is a vendored copy of the pitch-accent engine from the local
**Utaer** project (WSL: `~/Utaer/functions/unidic`, HEAD `fd390b3`
"登录了16例句并进行了匹配" for these files; MIT License, see `LICENSE`).

Utaer implements deterministic Tokyo pitch-accent derivation following the
NHK 日本語発音アクセント新辞典 rulebooks (`Utaer-Doc/NHK`: Ⅰ 複合名詞,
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
   corrections (NHK accent dictionary > 大辞林 > example ruby) before the
   rules run.  All other rule behaviour is unchanged and the upstream Utaer
   self-check (279 assertions) passes unchanged.

The NHK rulebook text (`Utaer-Doc/NHK`) and UniDic dictionary data are NOT
redistributed here; they remain local read-only references.
