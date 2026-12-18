"""語彙用法規則（句5–7 帰納；用户确认）。

词典（tdmelodic 组合词典）给出的是**词条单読時の调型**，而实际句中用法会改变
读音与调型。本模块收录由参照例句（``selfcheck`` 句5/句6/句7）归纳、并逐条经用户确认的
**用法依赖型**规则——每条都只用确定性条件判断（前接品詞・活用形・後接助詞・文境界），
不含任何字符串整句匹配。

依据：

- **惯用句表**（``R-LEX-PHRASE``）：「しょうがない」＝「しようがない」の口语缩略形。
  该连语自身无核（0 調）→ 前部「しょう」を平板化する。付属語「ない」固有の
  下がり目は生きる（NHK Ⅲ-1 1.2a「名詞部分が平板式の場合 ⇒ 付属語の「下がり目」も
  生きる」）→ ショーガナ＼イッテ（しょう[0]＋が[平板式]＋ない[ナ＼イ]＋って[〜ッテ 平板式]）。
- **形式名詞「とき」**（``R-LEX-TOKI``）：用言の連体形に接する用法では语法化し 1 調
  （ト＼キモ）；実質名詞の「時（とき）」は 2 調。
- **方式用法「通り」**（``R-LEX-TOORI``）：動詞連体形に接する「〜通り」は表方式の
  语法用法で 1 調（ト＼ーリノ）；実質名詞の「通り」は 3 調。
- **「何」の読み分け**（``R-LEX-NANI``）：後接が格助詞・係助詞「が・を・に・も・と・は・へ」
  のとき ナニ（ナ＼ニガ）；「の・だ・です・助数詞」に接するとき ナン。
- **接続詞「でも」**（``R-LEX-DEMO``）：文頭・句点直後の「で（格助詞）＋も（係助詞）」は
  一語の接続詞「でも」［〜デ＼モ］（NHK Ⅲ-1 1.2 起伏式付属語表）。格助詞「で」は
  前部名詞を要求するため、前部を持たない文頭位置は接続詞と确定性判定できる。

规则清单：

- ``R-LEX-PHRASE``（慣用句表）、``R-LEX-TOKI``（形式名詞とき）、
  ``R-LEX-TOORI``（方式用法通り）、``R-LEX-NANI``（何→ナニ）、
  ``R-LEX-DEMO``（接続詞でも）。
"""

from __future__ import annotations

import logging

import mora_util
from stage2_rules.base import MorphList, MorphState, QUASI_PARTICLE_SURFACES, Rule, RulePhase

logger = logging.getLogger(__name__)

#: 惯用句表：表層形连语 → {该连语内的形態素表層形: 覆盖后的調型}
#: **NHK 规则书未载，用户确认（句5）**；词典无对应的整句调型条目。
#: 命中时**只改写表内列出的形态素**，其余形态素照常走既有规则
#: （如 しょうがない 的 が/ない/って 仍由 R-PART-FLAT・R-LEX-DICT 推导）。
#: 可在 rules_config.json 的 ``lexical.phrase_overrides`` 覆盖/扩充。
PHRASE_OVERRIDES: dict[str, dict[str, int]] = {
    "しょうがない": {"しょう": 0},
    # NHK Ⅲ-1 1.2：です［〜デ＼ス］；の・で は平板 → デ＼スノデ。
    "ですので": {"です": 1, "の": 0, "で": 0},
}

#: 形式名詞「とき」的读音与语法化调型（実質名詞は词典值 2）
TOKI_PRON: str = "トキ"
TOKI_FORMAL_ACCENT: int = 1

#: 方式用法「通り」的读音与调型（実質名詞は词典值 3）
TOORI_PRON: str = "トーリ"
TOORI_MANNER_ACCENT: int = 1

#: 「何」の読み分け：ナニ を取る後接（格助詞・係助詞・副助詞の発音）
#:
#: 「か」＝ナニ（なにか）——副助詞の か のみ。「何か？」の文末終助詞 か は
#: ``_match`` 側で「終助詞」を除外済みのため混入しない。
#: 「に」「と」は**ナン**（なんにしますか／なんと言う）——用户指摘（句7 補正）。
#: 従って「の・だ・です・助数詞」に加え「に・と」も ナン 側。
NANI_FOLLOWERS: frozenset[str] = frozenset({"ガ", "オ", "モ", "ワ", "エ", "カ"})

#: 用言の連体形判定（活用形の表記に「連体形」を含む）
RENTAIKEI = "連体形"


def _is_rentaikei(morph: MorphState) -> bool:
    """形态素が連体形か（活用形标注に「連体形」を含む）。"""
    return RENTAIKEI in (morph.conj_form or "")


def _match_phrase(
    morphs: MorphList, i: int, table: dict[str, dict[str, int]]
) -> tuple[str, dict[str, int], int] | None:
    """从 i 起贪心拼接表層形，返回 ``(连语键, 覆盖表, 结束 idx)``；不匹配则 None。"""
    if not table:
        return None
    acc = ""
    for j in range(i, len(morphs)):
        acc += morphs[j].morph
        if acc in table:
            return acc, table[acc], j
        if not any(k.startswith(acc) for k in table):
            return None
    return None


class PhraseOverrideRule(Rule):
    """慣用句表：连语单位内指定形態素の調型を上書き（用户确认；句5）。

    连语自身为平板（0 調）时，只需把该连语内被词典赋予核的形态素置平即可——
    付属語固有の下がり目（ない → ナ＼イ）は NHK Ⅲ-1 1.2a により生き残る。
    """

    rule_id = "R-LEX-PHRASE"
    name = "慣用句表・连语调型覆盖"
    source_ref = "用户确认（句5）；NHK Ⅲ-1 1.2a（付属語の「下がり目」も生きる）"
    priority = 245
    phase = RulePhase.DERIVATION
    config_section = "lexical"

    def _table(self) -> dict[str, dict[str, int]]:
        raw = self.options.get("phrase_overrides")
        if isinstance(raw, dict) and raw:
            table: dict[str, dict[str, int]] = {}
            for phrase, overrides in raw.items():
                if isinstance(overrides, dict) and overrides:
                    try:
                        table[str(phrase)] = {
                            str(k): int(v) for k, v in overrides.items()
                        }
                    except (TypeError, ValueError):
                        continue
            if table:
                return table
        return PHRASE_OVERRIDES

    def match(self, morphs: MorphList, i: int) -> bool:
        morph = morphs[i]
        if morph.claimed or morph.accent is not None:
            return False
        hit = _match_phrase(morphs, i, self._table())
        if hit is None:
            return False
        _, overrides, end = hit
        span = range(i, end + 1)
        if not all(morphs[k].accent is None and not morphs[k].claimed for k in span):
            return False
        return any(morphs[k].morph in overrides for k in span)

    def apply(self, morphs: MorphList, i: int) -> None:
        phrase, overrides, end = _match_phrase(morphs, i, self._table())
        applied: list[MorphState] = []
        for k in range(i, end + 1):
            target = overrides.get(morphs[k].morph)
            if target is None:
                continue
            morphs[k].accent = int(target)
            morphs[k].derived_by = self.rule_id
            applied.append(morphs[k])
        applied_desc = "・".join(f"{m.morph}={overrides[m.morph]}" for m in applied)
        logic = (
            f"「{phrase}」为慣用連語 → 表内形態素の調型を上書き（{applied_desc}）；"
            "其余形態素は既存規則で推导"
        )
        morphs.add_report(self, (i, end), logic, morphs.render_range(i, end))


class TokiFormalNounRule(Rule):
    """形式名詞「とき」：用言の連体形に接する用法 → 1 調（用户确认；句5）。

    実質名詞の「時（とき）」（〜の時、時を告げる 等）は词典値 2 調のまま；
    連体形に直接接する「〜するとき／〜したとき」は语法化した形式名詞で 1 調
    （思うときもあります → オモ＼ウ・ト＼キモ）。
    """

    rule_id = "R-LEX-TOKI"
    name = "形式名詞とき・用言連体形接续"
    source_ref = "用户确认（句5）：语法化とき=1 調／実質名詞=2 調"
    priority = 235
    phase = RulePhase.DERIVATION

    def match(self, morphs: MorphList, i: int) -> bool:
        if i <= 0:
            return False
        morph = morphs[i]
        if morph.claimed or morph.accent is not None:
            return False
        if morph.pos_head != "名詞":
            return False
        if mora_util.strip_brackets(morph.pron) != TOKI_PRON:
            return False
        prev = morphs[i - 1]
        if prev.pos_head in ("動詞", "形容詞") and _is_rentaikei(prev):
            return True
        # 助動詞「た/だ」接在動詞・形容詞連用形之后时，整体相当于連体形
        # （用例：イギリスにいたとき → ト＼キ；NHK Ⅲ-1 形式名詞とき）。
        if prev.pos_head == "助動詞" and prev.morph in ("た", "だ") and i >= 2:
            prev2 = morphs[i - 2]
            return prev2.pos_head in ("動詞", "形容詞") and (
                _is_rentaikei(prev2) or "連用形" in (prev2.conj_form or "")
            )
        return False

    def apply(self, morphs: MorphList, i: int) -> None:
        morph = morphs[i]
        prev = morphs[i - 1]
        morph.accent = TOKI_FORMAL_ACCENT
        morph.derived_by = self.rule_id
        logic = (
            f"「{morph.morph}」接在用言「{prev.morph}」的連体形之后 → 语法化的形式名詞，"
            f"取 调型={TOKI_FORMAL_ACCENT}（実質名詞は 2 調）"
        )
        morphs.add_report(self, (i, i), logic, morphs.render_range(i, i))


class TooriMannerRule(Rule):
    """方式用法「通り」：動詞の連体形に接する用法 → 1 調（用户确认；句6）。

    実質名詞の「通り」（道路・街路；単独 3 調）は词典値のまま；
    「〜する通り（に）」の表方式语法用法は 1 調（君が望む通りの私はどう？
    → ノゾム━・ト＼ーリノ）。
    """

    rule_id = "R-LEX-TOORI"
    name = "方式用法通り・動詞連体形接续"
    source_ref = "用户确认（句6）：方式语法「通り」=1 調／実質名詞=3 調"
    priority = 235
    phase = RulePhase.DERIVATION

    def match(self, morphs: MorphList, i: int) -> bool:
        if i <= 0:
            return False
        morph = morphs[i]
        if morph.claimed or morph.accent is not None:
            return False
        if morph.pos_head != "名詞":
            return False
        if mora_util.strip_brackets(morph.pron) != TOORI_PRON:
            return False
        prev = morphs[i - 1]
        return prev.pos_head == "動詞" and _is_rentaikei(prev)

    def apply(self, morphs: MorphList, i: int) -> None:
        morph = morphs[i]
        prev = morphs[i - 1]
        morph.accent = TOORI_MANNER_ACCENT
        morph.derived_by = self.rule_id
        logic = (
            f"「{morph.morph}」接在动词「{prev.morph}」的連体形之后 → 表方式的语法用法，"
            f"取 调型={TOORI_MANNER_ACCENT}（実質名詞は 3 調）"
        )
        morphs.add_report(self, (i, i), logic, morphs.render_range(i, i))


class StandaloneNaraRule(Rule):
    """区切り記号の直後に**単独で**現れる「なら／ならば」→ 1 調（用户确认；句8）。

    NHK Ⅲ-1 1.2 は なら［〜ナ＼ラ］・ならば［〜ナ＼ラバ］ を起伏式付属語として
    掲げるが、词典（助動詞-ダ・仮定形）の ``a_con_type`` は ``名詞%F1``——前部名詞に
    接する用法では「付属語不干渉」が働く。ところが文頭・読点/句点直後では前部が
    存在せず（＝単独用法）、F 规则の適用対象外となって兜底平板に落ちてしまう。

    用户指示（2026-10-13）：「なら单独出现时，应该为1调」→ 本规则只覆盖**単独用法**，
    前部名詞に接する用法は従来どおり F1（不干渉）に委ねる。
    """

    rule_id = "R-LEX-NARA"
    name = "単独用法のなら・ならば（区切り記号直後）"
    source_ref = "用户确认（句8）；NHK Ⅲ-1 1.2（なら［〜ナ＼ラ］）"
    priority = 285                        # 让位对象：R-CONJ-MOD(280) 的 M2@1 数据
    phase = RulePhase.DERIVATION          # （基本形 0 型分支）与该 NHK 表冲突（资料三优先）

    def match(self, morphs: MorphList, i: int) -> bool:
        morph = morphs[i]
        if morph.claimed or morph.accent is not None:
            return False
        if "助動詞" not in morph.pos:
            return False
        if mora_util.strip_brackets(morph.pron) not in ("ナラ", "ナラバ"):
            return False
        if i == 0:
            return True                   # 文頭
        return morphs[i - 1].is_boundary  # 読点/句点の直後

    def apply(self, morphs: MorphList, i: int) -> None:
        morph = morphs[i]
        morph.accent = 1                  # ナ＼ラ
        morph.derived_by = self.rule_id
        where = "文頭" if i == 0 else f"「{morphs[i - 1].morph}」直後"
        logic = (
            f"{where}に単独で現れる「{morph.morph}」→ 前部が存在しないため F 规则の"
            "対象外、NHK Ⅲ-1 1.2 の起伏式 なら［〜ナ＼ラ］ に従い 调型=1"
        )
        morphs.add_report(self, (i, i), logic, morphs.render_range(i, i))


class NaniReadingRule(Rule):
    """「何」の読み分け：後接の助詞により ナニ／ナン（用户确认；句7）。

    「何」は後接語によって読みが交替する（ナニ／ナン は**同じ 2 拍**なので、
    拍数・調型は不変で読みだけが変わる）：

    - 後接が「が・を・も・は・へ・か（副助詞）」→ **ナニ**
      （ナ＼ニガ・なにか）；
    - 後接が「に・と・の・だ・です・助数詞」等 → **ナン**——
      「に」「と」は ナン（なんにしますか／なんと言う）であり、用户指摘により
      ナニ 側から除外した（文末終助詞の か も ``pos`` 判定で除外）。

    ※ 2026-10-19：旧词典の既定読みが ナン だったため実装は「→ナニ」方向だけを
    書き換えていたが、官方 UniDic 2025.12 の既定読みは ナニ。両方向を明示的に
    設定するよう修正（何に→ナ＼ンニ 等）。
    """

    rule_id = "R-LEX-NANI"
    name = "「何」の読み分け（ナニ／ナン）"
    source_ref = "用户确认（句7）＋現代日本語の慣用（何＋が/を/に は ナニ）"
    priority = 235
    phase = RulePhase.DERIVATION

    def match(self, morphs: MorphList, i: int) -> bool:
        if i + 1 >= len(morphs):
            return False
        morph = morphs[i]
        if morph.claimed or morph.accent is not None:
            return False
        if morph.morph != "何":
            return False
        nxt = morphs[i + 1]
        if nxt.pos_head != "助詞":
            return False
        # 文末の疑問「か」は 助詞-終助詞——付属語規則の対象外だが、**読み**は本規則が
        # 明示設定する（旧词典は既定 ナン だったため素通りしていた）。
        # 何＋助詞：**两个方向都显式处理**（2026-10-19）——
        # 旧词典默认读 ナン，故原实现只处理「→ナニ」方向；官方 2025.12 的默认读音是
        # ナニ，若不显式改写，に/と/の 等会错误保留 ナニ（何に→ナニニ━ ✗）。
        return True

    def apply(self, morphs: MorphList, i: int) -> None:
        morph = morphs[i]
        nxt = morphs[i + 1]
        before = morph.pron
        nani = (
            "終助詞" not in nxt.pos
            and mora_util.strip_brackets(nxt.pron) in NANI_FOLLOWERS
        )
        target = "ナニ" if nani else "ナン"
        morph.pron = target
        morph.reading = target
        morph.accent = 1
        morph.derived_by = self.rule_id
        branch = (
            "後接が が/を/も/は/へ/か（副助詞）→ ナニ"
            if nani
            else "後接が に/と/の 等 → ナン（词典既定読みに依らず明示）"
        )
        logic = (
            f"「何」後接「{nxt.morph}」：{branch}（{before} → {target}）；"
            f"拍数不変（2 拍）のため调型も 1 のまま"
        )
        morphs.add_report(self, (i, i), logic, morphs.render_range(i, i))


class ConjunctionDemoRule(Rule):
    """接続詞「でも」：文頭・句点直後の「で＋も」を一語扱い（用户确认；句5）。

    格助詞「で」は前部名詞を要求する。文頭（または句点の直後）に現れる「で」には
    その前部が存在しないため、〔で＋も〕は一語の接続詞「でも」［〜デ＼モ］と
    确定性判定できる（NHK Ⅲ-1 1.2 起伏式付属語表の でも）。

    用例对照：〜あります。でも自分は → アリマ＼ス・デ＼モ（句点＝文境界により
    第 2 単位が開く。文境界判定は ``MorphState.is_sentence_end``）。
    """

    rule_id = "R-LEX-DEMO"
    name = "接続詞でも・文頭/句点直後の で＋も"
    source_ref = "用户确认（句5）；NHK Ⅲ-1 1.2（でも［〜デ＼モ］）"
    priority = 215
    phase = RulePhase.DERIVATION

    def match(self, morphs: MorphList, i: int) -> bool:
        if i + 1 >= len(morphs):
            return False
        morph, nxt = morphs[i], morphs[i + 1]
        if morph.claimed or nxt.claimed:
            return False
        if morph.accent is not None or nxt.accent is not None:
            return False
        if morph.morph != "で" or "格助詞" not in morph.pos:
            return False
        if nxt.morph != "も" or "係助詞" not in nxt.pos:
            return False
        # 前部が存在しない位置（文頭、または文末記号の直後）に限る
        if i == 0:
            return True
        return morphs[i - 1].is_sentence_end

    def apply(self, morphs: MorphList, i: int) -> None:
        morph, nxt = morphs[i], morphs[i + 1]
        morph.accent = 1                      # デ＼モ
        nxt.accent = 0
        nxt.claimed = True
        morph.derived_by = nxt.derived_by = self.rule_id
        where = "文頭" if i == 0 else "句点直後"
        logic = (
            f"{where}の「で」には格助詞の前部が存在しない → "
            "〔で＋も〕を一語の接続詞「でも」と判定（NHK Ⅲ-1 1.2 〜デ＼モ）"
        )
        morphs.add_report(self, (i, i + 1), logic, morphs.render_range(i, i + 1))


class BakariParticleRule(Rule):
    """ばかり系副助詞：前部単位へ接合し、付属語核を 1 拍目に置く。

    NHK Ⅲ-1 1.2 は **ばかり［〜バ＼カリ］** を起伏式付属語として挙げる。
    ばっか/ばっかり はその口語変体（用户确认 2026-10-19）。词典有时把
    ばっか 标成副詞（同形异品詞），故不能只靠 pos；按語形集合识别，
    并在 :func:`compute_units` 中作为副助詞接合前部単位。
    """

    rule_id = "R-LEX-BAKARI"
    name = "ばかり系副助詞・起伏式接続"
    source_ref = "NHK Ⅲ-1 1.2 ばかり［〜バ＼カリ］；ばっか/ばっかり は口語変体（用户确认 2026-10-19）"
    priority = 235
    phase = RulePhase.DERIVATION

    def match(self, morphs: MorphList, i: int) -> bool:
        morph = morphs[i]
        if morph.claimed or morph.accent is not None:
            return False
        if morph.morph not in QUASI_PARTICLE_SURFACES:
            return False
        return morph.pos_head in ("副詞", "助詞")

    def apply(self, morphs: MorphList, i: int) -> None:
        morph = morphs[i]
        morph.accent = 1                      # バ＼カリ / バ＼ッカ
        morph.claimed = True
        morph.derived_by = self.rule_id
        logic = (
            f"「{morph.morph}」为ばかり系副助詞（NHK Ⅲ-1 1.2 〜バ＼カリ；"
            "ばっか/ばっかり は口語変体）→ 前部単位へ接合し、付属語核を 1 拍目に置く"
        )
        morphs.add_report(self, (i, i), logic, morphs.render_range(i, i))


class OyasumiGreetingRule(Rule):
    """定型挨拶「おやすみなさい」：お＋休む連用形＋なさい。

    规则书未载。网络资料（ikuchannel 等）称整体 0 型，用户裁定取
    **オヤスミ━・ナサ＼イ**（2026-10-19 审核）；规则按語形/POS 识别，
    不使用单词表。差异记录见 ``docs/HARDCODE_AUDIT.md``。
    """

    rule_id = "R-LEX-OYASUMI"
    name = "定型挨拶おやすみなさい"
    source_ref = "规则书未载，用户确认 2026-10-19（オヤスミ━・ナサ＼イ）"
    priority = 235
    phase = RulePhase.DERIVATION

    def match(self, morphs: MorphList, i: int) -> bool:
        if i + 2 >= len(morphs):
            return False
        o, yasumi, nasai = morphs[i], morphs[i + 1], morphs[i + 2]
        if o.claimed or yasumi.claimed or nasai.claimed:
            return False
        return (
            o.morph == "お" and o.pos_head == "接頭辞"
            and yasumi.lemma == "休む" and "連用形" in (yasumi.conj_form or "")
            and nasai.morph == "なさい" and "命令形" in (nasai.conj_form or "")
        )

    def apply(self, morphs: MorphList, i: int) -> None:
        o, yasumi, nasai = morphs[i], morphs[i + 1], morphs[i + 2]
        o.accent = 0
        yasumi.accent = 0
        nasai.accent = 2                      # ナサ＼イ
        for morph in (o, yasumi, nasai):
            morph.claimed = True
            morph.derived_by = self.rule_id
        logic = (
            "「おやすみなさい」为定型挨拶（お＋休む連用形＋なさい）→ "
            "オヤスミ━・ナサ＼イ（规则书未载，用户确认 2026-10-19）"
        )
        morphs.add_report(self, (i, i + 2), logic, morphs.render_range(i, i + 2))
