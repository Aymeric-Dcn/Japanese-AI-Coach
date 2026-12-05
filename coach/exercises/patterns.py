"""
Grammar patterns where the blank and its notes are written by rules (no model needed), like clauses.py.

    "must-may":   obligation, prohibition, permission, no need. The end of the phrase stays in the sentence,
                  the blank is the verb and its link, and the translation tells which one:
                    行かなければ / 行かなくては + ならない / いけない   (must)
                    行っては + いけない / だめ                      (must not)
                    行っても + いい                                (may)
                    行かなくても + いい                            (need not)
    "te-kara":    食べてから (after doing): て-form + から.
    "tari":       読んだり…したりする: the first たり of the list is the blank.
    "adjective":  past and negative of い / な adjectives: 高くなかった, 静かだった, 元気じゃない, 大きくて.
    "adverb":     an adjective used as an adverb before a verb: 速く走る, 静かに話す.
    "shika-dake": the notes of the particle pair しか / だけ (the blank comes from make_exercises.particle_blanks).
    "mama", "without", "give", and the particle pair まで / までに ("deadline"): bloc 2, at the end of the file.
    "mimetic":    onomatopoeia and mimetic words (擬態語): はっきり, ゆっくり, ずっと, わくわく… The blank is the word,
                  four of them are offered (the answer and three of other meanings).

Every function returns at most one span per sentence ([] when there is none or more than one), and notes()
returns {} when the form found is not the regular one: then the sentence is dropped rather than explained wrongly.
"""

from coach.exercises import clauses, conjugate

PERMISSION = clauses.PERMISSION                                     # いい, 構わない, 大丈夫…
MUST_END = {"なる", "成る", "いける", "行ける", "だめ", "駄目", "ダメ"}   # ならない, いけない, だめ


def _verb(tokens: list, v: int) -> bool:
    t = tokens[v]
    return t[1] == "動詞" and not clauses._auxiliary(tokens, v) and not t[4].endswith("ずる")


def _set_phrase(tokens: list, v: int) -> bool:
    """にしても, どうしても, 何としても: fixed phrases, not the grammar point."""
    before = tokens[v - 1][0] if v else ""
    return before in ("に", "何と", "なんと") or (tokens[v][4] in ("する", "為る") and before in ("どう", "いずれ"))


def _ends(tokens: list, i: int, words: set) -> bool:
    return i < len(tokens) and (tokens[i][4] in words or tokens[i][0] in words)


def _te(t: list) -> bool:
    return t[0] in ("て", "で") and t[2] == "接続助詞"


# ---------------------------------------------------------------------------
# Where the blank goes
# ---------------------------------------------------------------------------

def must_may_kind(tokens: list, v: int):
    """("must" | "must-not" | "may" | "need-not", end of the blank) for the verb at v, or None."""
    if not _verb(tokens, v) or _set_phrase(tokens, v):
        return None
    n = tokens[v + 1:v + 5]
    s = [t[0] for t in n]
    if s[:2] == ["なけれ", "ば"] and _ends(tokens, v + 3, MUST_END):
        return "must", v + 3
    if s[:3] == ["なく", "て", "は"] and _ends(tokens, v + 4, MUST_END):
        return "must", v + 4
    if s[:3] == ["なく", "て", "も"] and _ends(tokens, v + 4, PERMISSION):
        return "need-not", v + 4
    if n and _te(n[0]) and s[1:2] == ["は"] and _ends(tokens, v + 3, MUST_END):
        return "must-not", v + 3
    if n and _te(n[0]) and s[1:2] == ["も"] and _ends(tokens, v + 3, PERMISSION):
        return "may", v + 3
    return None


def must_may_blanks(tokens: list) -> list:
    spans = []
    for v in range(len(tokens)):
        found = must_may_kind(tokens, v)
        if found:
            spans.append((v, found[1]))
    return spans if len(spans) == 1 else []


def te_kara_blanks(tokens: list) -> list:
    """食べて (blank) + から: « after doing »."""
    spans = []
    for v in range(len(tokens) - 2):
        if _verb(tokens, v) and _te(tokens[v + 1]) and tokens[v + 2][0] == "から" and tokens[v + 2][1] == "助詞":
            spans.append((v, v + 2))
    return spans if len(spans) == 1 else []


def tari_blanks(tokens: list) -> list:
    """The first verb + たり of a list of at least two たり (読んだり、書いたりする)."""
    taris = [k for k, t in enumerate(tokens) if t[4] in ("たり", "だり") and t[1] == "助詞"]
    if len(taris) < 2:
        return []
    k = taris[0]
    if k == 0 or not _verb(tokens, k - 1):
        return []
    if tokens[k - 1][0] == "行っ" and tokens[k - 1][4] == "行う":
        return []   # 行ったり来たり is read as 行う (to carry out): the cue would be wrong
    return [(k - 1, k + 1)]


def _adjective(t: list) -> str:
    """"i", "na" or "" for the token t."""
    if t[1] == "形容詞" and (t[2] == "一般" or t[4] in ("よい", "良い", "いい")) and t[4] not in ("ない", "無い"):
        return "i"
    if (t[1] == "形状詞" and t[2] == "一般") or (t[1] == "名詞" and len(t) > 5 and t[5] == "形状詞可能"):
        return "na"
    return ""


def _is(t, surface, pos=None):
    return t is not None and t[0] == surface and (pos is None or t[1] == pos)


def adjective_span(tokens: list, a: int):
    """(end, form name) of a past / negative / て form of the adjective at a, or None."""
    kind = _adjective(tokens[a])
    nxt = lambda i: tokens[a + i] if a + i < len(tokens) else None   # noqa: E731
    s = tokens[a][0]
    if kind == "i":
        if s.endswith("く") and _is(nxt(1), "なかっ") and _is(nxt(2), "た"):
            return a + 3, "negative_past"
        if s.endswith("く") and _is(nxt(1), "ない") and nxt(1)[1] == "形容詞":
            return a + 2, "negative"
        if s.endswith("かっ") and _is(nxt(1), "た", "助動詞"):
            return a + 2, "past"
        if s.endswith("く") and nxt(1) and _te(nxt(1)) and not (nxt(2) and nxt(2)[0] in ("も", "は")):
            return a + 2, "te"
        return None
    if kind == "na":
        if _is(nxt(1), "だっ") and _is(nxt(2), "た", "助動詞"):
            return a + 3, "past"
        for link in (["じゃ"], ["で", "は"]):
            n = len(link)
            if all(_is(nxt(1 + i), w) for i, w in enumerate(link)):
                if _is(nxt(1 + n), "なかっ") and _is(nxt(2 + n), "た"):
                    return a + 3 + n, "negative_past"
                if _is(nxt(1 + n), "ない"):
                    return a + 2 + n, "negative"
                return None
        if _is(nxt(1), "で") and nxt(1)[4] == "だ" and nxt(2) and nxt(2)[0] not in ("は", "も") \
                and nxt(2)[4] not in ("ある", "有る", "ない"):
            return a + 2, "te"
    return None


def adjective_blanks(tokens: list) -> list:
    spans = []
    for a in range(len(tokens)):
        if a and tokens[a - 1][0] in ("お", "ご"):
            continue   # お静か: polite prefix
        found = adjective_span(tokens, a)
        if found:
            spans.append((a, found[0]))
    return spans if len(spans) == 1 else []


NOT_ADVERB = {"多い", "近い", "遠い", "よい", "良い", "いい", "無い", "ない",   # 多く, 近く: nouns; よく: « often »
              "そんな", "こんな", "あんな", "どんな", "風", "ふう"}           # そんなに, こんな風に: not adjectives
LIGHT_VERBS = {"なる", "成る", "する", "為る", "ある", "有る", "いる", "居る"}   # 高くなる: another point (devenir)


def adverb_blanks(tokens: list) -> list:
    """速く (blank) + 走る, 静かに (blank) + 話す."""
    spans = []
    for a, t in enumerate(tokens):
        if a and tokens[a - 1][0] in ("お", "ご"):
            continue
        kind = _adjective(t)
        if kind == "i" and t[0].endswith("く") and t[4] not in NOT_ADVERB:
            end = a + 1
        elif kind == "na" and t[4] not in NOT_ADVERB and a + 1 < len(tokens) and tokens[a + 1][0] == "に" \
                and tokens[a + 1][1] == "助動詞":   # に of だ; a particle に (幸せに満ちる) is not an adverb
            end = a + 2
        else:
            continue
        verb = tokens[end] if end < len(tokens) else None
        if verb and verb[1] == "動詞" and verb[4] not in LIGHT_VERBS and verb[4] not in ("よる", "因る", "依る"):
            spans.append((a, end))
    return spans if len(spans) == 1 else []


# Onomatopoeia and mimetic words (N4): meaning, group. Distractors come from the other groups, so that two
# offered words never mean nearly the same thing (わくわく / どきどき).
MIMETIC = {
    "はっきり": ("clairement, nettement", "clearly, distinctly", "manner"),
    "ゆっくり": ("lentement, tranquillement", "slowly, at ease", "pace"),
    "しっかり": ("solidement, sérieusement, comme il faut", "firmly, properly", "manner"),
    "ぴったり": ("pile, parfaitement ajusté", "exactly, a perfect fit", "manner"),
    "そっと": ("doucement, sans bruit", "gently, quietly", "pace"),
    "じっと": ("sans bouger, fixement", "still, fixedly", "pace"),
    "ぺらぺら": ("couramment (une langue)", "fluently", "manner"),
    "ぐっすり": ("profondément (dormir)", "soundly (sleep)", "pace"),
    "すっかり": ("complètement (un changement, un oubli)", "completely", "degree"),
    "さっぱり": ("frais, net ; avec un négatif : pas du tout", "refreshing; with a negative: not at all", "degree"),
    "ずっと": ("tout le temps, depuis longtemps ; bien plus (comparaison)", "all along; far more", "time"),
    "だんだん": ("petit à petit", "gradually", "time"),
    "どんどん": ("de plus en plus, à toute allure", "more and more, rapidly", "time"),
    "そろそろ": ("il est bientôt temps", "it's about time", "time"),
    "きっと": ("sûrement, à coup sûr", "surely", "certainty"),
    "びっくり": ("surpris (びっくりする)", "surprised", "feeling"),
    "がっかり": ("déçu (がっかりする)", "disappointed", "feeling"),
    "ほっと": ("soulagé (ほっとする)", "relieved", "feeling"),
    "にこにこ": ("tout souriant (にこにこする)", "smiling", "feeling"),
    "わくわく": ("impatient, tout excité (わくわくする)", "excited", "feeling"),
    "どきどき": ("le cœur qui bat, la nervosité (どきどきする)", "heart pounding, nervous", "feeling"),
    "いらいら": ("énervé, agacé (いらいらする)", "irritated", "feeling"),
}


def hiragana(word: str) -> str:
    return "".join(chr(ord(c) - 96) if "ァ" <= c <= "ヶ" else c for c in word)


def mimetic_blanks(tokens: list) -> list:
    spans = [(k, k + 1) for k, t in enumerate(tokens)
             if hiragana(t[0]) in MIMETIC and t[1] in ("副詞", "名詞", "形状詞") and t[0] != "ホット"]   # ホット = hot
    return spans if len(spans) == 1 else []


def mimetic_choices(word: str, seed: str) -> list:
    """The answer and three words of other groups, in a fixed order that does not give the answer away."""
    import random
    group = MIMETIC[word][2]
    rng = random.Random(seed)
    others = rng.sample(sorted(w for w, v in MIMETIC.items() if v[2] != group), 3)
    return sorted([word] + others, key=lambda w: rng.random())


def _mimetic_notes(tokens: list, a: int) -> dict:
    surface = tokens[a][0]
    word = hiragana(surface)
    fr, en, _ = MIMETIC[word]
    seed = "".join(t[0] for t in tokens)
    after = tokens[a + 1][4] if a + 1 < len(tokens) else ""
    with_suru = after in ("する", "為る")
    use = f" Ici avec する : {word}する." if with_suru else ""
    use_en = f" Here with する: {word}する." if with_suru else ""
    return {"cue": "", "cue_reading": "", "answers": _answers(surface, word),
            "allowed_answers": mimetic_choices(word, seed),
            "hint": "Lis la traduction : quel mot dit comment ça se passe, ou ce que l'on ressent ?",
            "hint_en": "Read the translation: which word tells how it happens, or what one feels?",
            "explanation": f"{word} = « {fr} ».{use} Ces mots (擬態語) décrivent une manière, un état ou un "
                           f"sentiment ; beaucoup s'emploient seuls devant le verbe, ou avec する.",
            "explanation_en": f"{word} = « {en} ».{use_en} These words (擬態語) describe a manner, a state or a "
                              f"feeling; many are used alone before the verb, or with する."}


BLANKS = {"must-may": must_may_blanks, "te-kara": te_kara_blanks, "tari": tari_blanks,
          "adjective": adjective_blanks, "adverb": adverb_blanks, "mimetic": mimetic_blanks}


# ---------------------------------------------------------------------------
# Hints and explanations
# ---------------------------------------------------------------------------

def _kana(tokens: list, a: int, b: int) -> str:
    return "".join(t[3] for t in tokens[a:b])


def _answers(*items) -> list:
    return list(dict.fromkeys(x for x in items if x))


MUST_HINT = ("Lis la traduction : faut-il le faire, ne pas le faire, peut-on le faire, ou est-ce inutile ? "
             "Puis regarde la fin de la phrase, juste après le blanc.")
MUST_HINT_EN = ("Read the translation: must you do it, must you not, may you, or is there no need? "
                "Then look at the end of the phrase, right after the blank.")


def _must_may(tokens: list, a: int, b: int) -> dict:
    kind = must_may_kind(tokens, a)[0]
    verb = tokens[a]
    lemma, conj = verb[4], verb[6] if len(verb) > 6 else ""
    stem, stem_kana = verb[0], verb[3]
    answer, kana = "".join(t[0] for t in tokens[a:b]), _kana(tokens, a, b)
    if kind in ("must", "need-not"):
        neg = conjugate.conjugate(lemma, "negative", conj)
        if not neg or neg != stem + "ない":
            return {}
        if kind == "must":
            answers = _answers(answer, kana, stem + "なければ", stem_kana + "なければ", stem + "なくては",
                               stem_kana + "なくては", stem + "なきゃ", stem + "なくちゃ")
            return {"answers": answers, "hint": MUST_HINT, "hint_en": MUST_HINT_EN,
                    "explanation": f"Obligation (« il faut… ») : négatif {neg}, sans le い final, + ければ → "
                                   f"{stem}なければ, ou + くて + は → {stem}なくては, suivi de ならない / いけない. "
                                   f"Les deux se valent. À l'oral : {stem}なきゃ / {stem}なくちゃ.",
                    "explanation_en": f"Obligation (« must… »): negative {neg}, without the final い, + ければ → "
                                      f"{stem}なければ, or + くて + は → {stem}なくては, followed by ならない / いけない. "
                                      f"Both mean the same. In speech: {stem}なきゃ / {stem}なくちゃ."}
        return {"answers": _answers(answer, kana), "hint": MUST_HINT, "hint_en": MUST_HINT_EN,
                "explanation": f"Pas besoin (« inutile de… ») : négatif {neg} → {stem}なくて + も = {stem}なくても, "
                               f"suivi de いい (ou 構わない). C'est le contraire de {stem}なければならない (« il faut »).",
                "explanation_en": f"No need (« don't have to… »): negative {neg} → {stem}なくて + も = {stem}なくても, "
                                  f"followed by いい (or 構わない). It is the opposite of {stem}なければならない (« must »)."}
    te = answer[:-1]
    if conjugate.conjugate(lemma, "te", conj) != te:
        return {}
    if kind == "must-not":
        short = te[:-1] + ("ちゃ" if te.endswith("て") else "じゃ")
        return {"answers": _answers(answer, kana, short), "hint": MUST_HINT, "hint_en": MUST_HINT_EN,
                "explanation": f"Interdiction (« il ne faut pas… ») : forme en て + は → {te}は, suivi de いけない / "
                               f"だめ. À l'oral : {short}. Avec も au lieu de は ({te}もいい), ce serait une permission.",
                "explanation_en": f"Prohibition (« must not… »): て-form + は → {te}は, followed by いけない / だめ. "
                                  f"In speech: {short}. With も instead of は ({te}もいい) it would be a permission."}
    return {"answers": _answers(answer, kana), "hint": MUST_HINT, "hint_en": MUST_HINT_EN,
            "explanation": f"Permission (« on peut… ») : forme en て + も → {te}も, suivi de いい (ou 構わない). En question "
                           f"({te}もいいですか ?), on demande la permission. Avec は ({te}はいけない), ce serait une interdiction.",
            "explanation_en": f"Permission (« may… »): て-form + も → {te}も, followed by いい (or 構わない). As a question "
                              f"({te}もいいですか?) it asks for permission. With は ({te}はいけない) it would be a prohibition."}


I_ENDINGS = {"negative": "くない", "past": "かった", "negative_past": "くなかった", "te": "くて"}
NA_ENDINGS = {"negative": ("じゃない", "ではない"), "past": ("だった",), "negative_past": ("じゃなかった", "ではなかった"),
              "te": ("で",)}
FORM_FR = {"negative": "négatif", "past": "passé", "negative_past": "négatif passé", "te": "forme en て, pour relier"}
FORM_EN = {"negative": "negative", "past": "past", "negative_past": "negative past", "te": "て-form, to link"}


def _adjective_notes(tokens: list, a: int, b: int) -> dict:
    end, name = adjective_span(tokens, a)
    if end != b:
        return {}
    t = tokens[a]
    answer, kana = "".join(x[0] for x in tokens[a:b]), _kana(tokens, a, b)
    if _adjective(t) == "i":
        stem = t[0][:-1] if t[0].endswith("く") else t[0][:-2]
        if answer != stem + I_ENDINGS[name]:
            return {}
        good = t[4] in ("よい", "良い", "いい")
        cue = "いい" if good else t[4]
        if not good and not cue.endswith("い"):
            return {}
        note = (" いい est irrégulier : il se conjugue toujours à partir de よい (jamais いくない)." if good else "")
        note_en = (" いい is irregular: it is always conjugated from よい (never いくない)." if good else "")
        return {"cue": cue, "cue_kind": "adjective", "answers": _answers(answer, kana),
                "hint": f"{cue} est un adjectif en い. La traduction dit le temps, et si c'est négatif." + note,
                "hint_en": f"{cue} is an い adjective. The translation tells the tense, and whether it is negative." + note_en,
                "explanation": f"{cue} → {answer} ({FORM_FR[name]}) : on enlève le い final et on ajoute "
                               f"{I_ENDINGS[name]}. Les autres : {stem}くない, {stem}かった, {stem}くなかった, {stem}くて." + note,
                "explanation_en": f"{cue} → {answer} ({FORM_EN[name]}): drop the final い and add {I_ENDINGS[name]}. "
                                  f"The others: {stem}くない, {stem}かった, {stem}くなかった, {stem}くて." + note_en}
    lemma = t[0]
    endings = NA_ENDINGS[name]
    if answer not in [lemma + e for e in endings]:
        return {}
    swap = {"じゃ": "では", "では": "じゃ"}
    other = next((answer.replace(k, v, 1) for k, v in swap.items() if answer[len(lemma):].startswith(k)), "")
    other_kana = next((kana.replace(k, v, 1) for k, v in swap.items() if k in kana[len(t[3]):]), "") if other else ""
    return {"cue": lemma, "cue_kind": "adjective", "answers": _answers(answer, kana, other, other_kana),
            "hint": f"{lemma} est un adjectif en な : il se conjugue comme un nom, avec だ. La traduction dit le temps, "
                    f"et si c'est négatif.",
            "hint_en": f"{lemma} is a な adjective: it is conjugated like a noun, with だ. The translation tells the tense, "
                       f"and whether it is negative.",
            "explanation": f"{lemma} → {answer} ({FORM_FR[name]}). Adjectif en な : {lemma}だった (passé), "
                           f"{lemma}じゃない ou {lemma}ではない (négatif), {lemma}じゃなかった (négatif passé), "
                           f"{lemma}で (pour relier). じゃ est la forme orale de では.",
            "explanation_en": f"{lemma} → {answer} ({FORM_EN[name]}). な adjective: {lemma}だった (past), "
                              f"{lemma}じゃない or {lemma}ではない (negative), {lemma}じゃなかった (negative past), "
                              f"{lemma}で (to link). じゃ is the spoken form of では."}


def _adverb_notes(tokens: list, a: int, b: int) -> dict:
    t = tokens[a]
    verb = tokens[b][4]
    answer, kana = "".join(x[0] for x in tokens[a:b]), _kana(tokens, a, b)
    if _adjective(t) == "i":
        if not t[4].endswith("い") or answer != t[4][:-1] + "く":
            return {}
        return {"cue": t[4], "cue_kind": "adverb", "answers": _answers(answer, kana),
                "hint": f"Le blanc dit comment se fait l'action ({verb}). {t[4]} est un adjectif en い.",
                "hint_en": f"The blank tells how the action ({verb}) is done. {t[4]} is an い adjective.",
                "explanation": f"{t[4]} → {answer} : un adjectif en い devient un adverbe en remplaçant le い final par く "
                               f"(速い → 速く). Il décrit la manière de « {verb} ». Adjectif en な : + に (静か → 静かに).",
                "explanation_en": f"{t[4]} → {answer}: an い adjective becomes an adverb by replacing the final い with く "
                                  f"(速い → 速く). It describes how « {verb} » is done. な adjective: + に (静か → 静かに)."}
    lemma = t[0]
    if answer != lemma + "に":
        return {}
    return {"cue": lemma, "cue_kind": "adverb", "answers": _answers(answer, kana),
            "hint": f"Le blanc dit comment se fait l'action ({verb}). {lemma} est un adjectif en な.",
            "hint_en": f"The blank tells how the action ({verb}) is done. {lemma} is a な adjective.",
            "explanation": f"{lemma} → {answer} : un adjectif en な devient un adverbe avec に (静か → 静かに). Il décrit "
                           f"la manière de « {verb} ». Adjectif en い : い → く (速い → 速く).",
            "explanation_en": f"{lemma} → {answer}: a な adjective becomes an adverb with に (静か → 静かに). It describes "
                              f"how « {verb} » is done. い adjective: い → く (速い → 速く)."}


def _shika_dake(tokens: list, a: int) -> dict:
    noun = tokens[a - 1][0]
    if tokens[a][0] == "しか":
        return {"hint": "Regarde le verbe de la fin : affirmatif ou négatif ?",
                "hint_en": "Look at the verb at the end: affirmative or negative?",
                "explanation": f"しか + verbe au négatif = « ne… que » ({noun}しか…ない : rien d'autre que {noun}). "
                               f"しか va toujours avec un négatif, même si le sens est positif. だけ (« seulement ») "
                               f"irait avec un verbe affirmatif.",
                "explanation_en": f"しか + negative verb = « only, nothing but » ({noun}しか…ない: nothing other than "
                                  f"{noun}). しか always takes a negative, even when the meaning is positive. だけ "
                                  f"(« only ») would go with an affirmative verb."}
    return {"hint": "Regarde le verbe de la fin : affirmatif ou négatif ?",
            "hint_en": "Look at the verb at the end: affirmative or negative?",
            "explanation": f"だけ = « seulement » ({noun}だけ), avec un verbe affirmatif. しか est impossible ici : "
                           f"il exige un verbe au négatif ({noun}しか…ない).",
            "explanation_en": f"だけ = « only » ({noun}だけ), with an affirmative verb. しか is impossible here: it "
                              f"needs a negative verb ({noun}しか…ない)."}


def notes(form: str, tokens: list, span: tuple) -> dict:
    a, b = span
    if form == "must-may":
        return _must_may(tokens, a, b)
    if form == "adjective":
        return _adjective_notes(tokens, a, b)
    if form == "adverb":
        return _adverb_notes(tokens, a, b)
    if form == "shika-dake":
        return _shika_dake(tokens, a)
    if form == "mimetic":
        return _mimetic_notes(tokens, a)
    verb = tokens[a]
    lemma, conj = verb[4], verb[6] if len(verb) > 6 else ""
    answer = "".join(t[0] for t in tokens[a:b])
    if form == "te-kara":
        d = conjugate.describe(lemma, "te", answer, conj)
        if not d:
            return {}
        return {"hint": d["hint"] + " Puis + から.", "hint_en": d["hint_en"] + " Then + から.",
                "explanation": f"{d['rule']} 〜てから = « après avoir… » : forme en て + から. La première action est "
                               f"finie avant la seconde. Attention : avec le passé, 〜たから voudrait dire « parce que ».",
                "explanation_en": f"{d['rule_en']} 〜てから = « after doing… »: て-form + から. The first action is done "
                                  f"before the second. Careful: with the past, 〜たから would mean « because »."}
    if form == "tari":
        d = conjugate.describe(lemma, "past", answer[:-1], conj)
        if not d:
            return {}
        return {"hint": d["hint"] + " Comme le passé en た, puis + り.",
                "hint_en": d["hint_en"] + " Like the た past, then + り.",
                "explanation": f"{d['rule']} + り = {answer}. 〜たり〜たりする = « faire (entre autres) ceci et cela » : "
                               f"passé en た + り pour chaque action, et la liste se termine par する.",
                "explanation_en": f"{d['rule_en']} + り = {answer}. 〜たり〜たりする = « do things like this and that »: "
                                  f"た past + り for each action, and the list ends with する."}
    return {}


NOTES = set(BLANKS) | {"shika-dake"}


# ---------------------------------------------------------------------------
# Bloc 2 (from the student's N4 mock exam): 〜たまま, 〜ないで / 〜ずに, まで / までに, くれる / もらう / あげる
# ---------------------------------------------------------------------------

def mama_blanks(tokens: list) -> list:
    """開けた (blank) + まま: the past before まま."""
    spans = []
    for k in range(2, len(tokens)):
        if tokens[k][0] == "まま" and tokens[k - 1][0] in ("た", "だ") and tokens[k - 1][1] == "助動詞" \
                and _verb(tokens, k - 2):
            spans.append((k - 2, k))
    return spans if len(spans) == 1 else []


REQUEST_AFTER = {"くださる", "下さる", "くれる", "呉れる", "ほしい", "欲しい", "いる", "居る", "おく", "置く",
                 "もらう", "貰う", "ちょうだい", "頂戴", "いただく", "頂く", "いただける", "頂ける",
                 "もらえる", "貰える", "済む", "すむ", "いい", "良い", "よい"}   # 〜ないでください (« don't »), 〜ないで済む…: other points


def without_blanks(tokens: list) -> list:
    """行かないで / 行かずに (blank) + the main action: « without doing »."""
    spans = []
    for k in range(len(tokens) - 3):
        if not _verb(tokens, k):
            continue
        a, b, after = tokens[k + 1], tokens[k + 2], tokens[k + 3]
        if after[1] == "補助記号" or after[4] in REQUEST_AFTER or after[2] == "終助詞" or after[0] in ("って", "と") \
                or (after[0] in ("は", "も") and k + 4 < len(tokens) and tokens[k + 4][4] in ("いる", "居る")):
            continue   # 〜ないでよ (« don't! »), 〜ずにはいられない (« can't help »): other points
        if a[0] == "ない" and a[1] == "助動詞" and b[0] == "で" and b[1] == "助詞":
            spans.append((k, k + 3))
        elif a[0] == "ず" and a[1] == "助動詞" and b[0] == "に":
            spans.append((k, k + 3))
    return spans if len(spans) == 1 else []


TIME_SUFFIX = ("日", "時", "年", "月", "週", "曜", "末", "分", "朝", "夜", "晩", "方", "後", "中")
DURATIVE = {"待つ", "いる", "居る", "ある", "有る", "働く", "寝る", "眠る", "続く", "続ける", "住む", "遊ぶ", "泊まる",
            "残る", "降る", "開く", "空く", "休む", "滞在", "勉強", "仕事", "練習", "営業", "我慢"}
PUNCTUAL = {"終わる", "終える", "帰る", "来る", "着く", "出す", "返す", "決める", "届く", "済ませる", "済む", "戻る",
            "出る", "払う", "送る", "知らせる", "片付ける", "仕上げる", "書き上げる", "読み終える", "始める",
            "提出", "連絡", "完成", "出発", "到着", "返事", "予約", "準備", "報告", "決定", "返却", "用意", "卒業"}


def _time_before(tokens: list, k: int) -> bool:
    t = tokens[k - 1] if k else None
    return bool(t) and t[1] == "名詞" and (t[2] in ("数詞", "助数詞") or (len(t) > 5 and t[5] == "副詞可能")
                                         or t[0].endswith(TIME_SUFFIX))


def deadline_verb(tokens: list, e: int) -> str:
    """"punctual", "durative" or "" for the first predicate after まで(に)."""
    for j in range(e, len(tokens)):
        t = tokens[j]
        if t[1] == "補助記号" and t[0] in ("。", "？", "！"):
            return ""
        if t[1] == "動詞" and t[2] != "非自立可能" or t[4] in ("する", "為る", "いる", "居る", "ある", "有る"):
            lemma = t[4]
            if lemma in ("する", "為る") and j:
                lemma = tokens[j - 1][4] if tokens[j - 1][1] == "名詞" else (tokens[j - 2][4] if j > 1 and tokens[j - 1][0] == "を" else lemma)
            if lemma in PUNCTUAL:
                return "punctual"
            if lemma in DURATIVE:
                return "durative"
            return ""
    return ""


def deadline_blanks(tokens: list) -> list:
    """まで (blank) or までに (blank) after a time, when the verb after tells which one."""
    spans = []
    for k, t in enumerate(tokens):
        if t[0] != "まで" or t[1] != "助詞" or not _time_before(tokens, k):
            continue
        with_ni = k + 1 < len(tokens) and tokens[k + 1][0] == "に" and tokens[k + 1][1] == "助詞"
        e = k + 2 if with_ni else k + 1
        kind = deadline_verb(tokens, e)
        if (with_ni and kind == "punctual") or (not with_ni and kind == "durative"):
            spans.append((k, e))
    return spans if len(spans) == 1 else []


GIVE = {"くれる": "くれ", "もらう": "もら", "あげる": "あげ"}
GIVE_FORMS = {   # form → (くれる, もらう, あげる)
    "dict": ("くれる", "もらう", "あげる"), "past": ("くれた", "もらった", "あげた"),
    "masu": ("くれます", "もらいます", "あげます"), "mashita": ("くれました", "もらいました", "あげました"),
    "nai": ("くれない", "もらわない", "あげない"), "nakatta": ("くれなかった", "もらわなかった", "あげなかった"),
    "masen": ("くれません", "もらいません", "あげません"), "tai": ("くれたい", "もらいたい", "あげたい"),
    "volitional": ("くれよう", "もらおう", "あげよう"), "mashou": ("くれましょう", "もらいましょう", "あげましょう"),
    "te_iru": ("くれている", "もらっている", "あげている")}
GIVE_ORDER = ("くれる", "もらう", "あげる")


def give_span(tokens: list, k: int):
    """(end, form, verb) of くれる / もらう / あげる after the て-form at k, or None."""
    if not (_te(tokens[k]) and k + 1 < len(tokens)):
        return None
    aux = tokens[k + 1]
    if aux[4] not in GIVE or aux[1] != "動詞" or not aux[0].startswith(GIVE[aux[4]]) or k == 0 or tokens[k - 1][1] != "動詞":
        return None
    e = k + 2
    while e < len(tokens) and tokens[e][1] == "助動詞":
        e += 1
    if e < len(tokens) and tokens[e][0] in ("て", "で") and e + 1 < len(tokens) and tokens[e + 1][4] in ("いる", "居る"):
        e += 2
    surface = "".join(t[0] for t in tokens[k + 1:e])
    i = GIVE_ORDER.index(aux[4])
    form = next((f for f, v in GIVE_FORMS.items() if v[i] == surface), None)
    if not form:
        return None
    return e, form, aux[4]


def give_blanks(tokens: list) -> list:
    spans = []
    for k in range(1, len(tokens) - 1):
        found = give_span(tokens, k)
        if found:
            e, form, verb = found
            if verb == "もらう" and not any(t[0] in ("に", "から") and t[1] == "助詞" for t in tokens[:k]):
                continue   # もらう with no に / から: whom the favour came from is not in the sentence
            spans.append((k + 1, e))
    return spans if len(spans) == 1 else []


def _mama_notes(tokens: list, a: int, b: int) -> dict:
    verb = tokens[a]
    answer = "".join(t[0] for t in tokens[a:b])
    d = conjugate.describe(verb[4], "past", answer, verb[6] if len(verb) > 6 else "")
    if not d:
        return {}
    return {"hint": d["hint"] + " Puis まま.", "hint_en": d["hint_en"] + " Then まま.",
            "explanation": f"{d['rule']} 〜たまま = « en laissant tel quel » : l'état créé par l'action continue alors qu'on "
                           f"attendrait qu'il change (電気をつけたまま寝た : je me suis endormi la lumière allumée). "
                           f"Devant まま, le verbe est toujours au passé en た.",
            "explanation_en": f"{d['rule_en']} 〜たまま = « leaving it as it is »: the state created by the action goes on "
                              f"when you would expect it to change (電気をつけたまま寝た: I fell asleep with the light on). "
                              f"Before まま the verb is always in the た past."}


def _without_notes(tokens: list, a: int, b: int) -> dict:
    verb = tokens[a]
    lemma, conj = verb[4], verb[6] if len(verb) > 6 else ""
    answer, kana = "".join(t[0] for t in tokens[a:b]), _kana(tokens, a, b)
    neg = conjugate.conjugate(lemma, "negative", conj)
    suru = conjugate.verb_class(lemma, conj) == "suru"
    if answer.endswith("ないで"):
        stem, rstem = verb[0], verb[3]
        if neg != stem + "ない":
            return {}
        zuni = (stem[:-1] + "せ" if suru and stem.endswith("し") else stem) + "ずに"
        zuni_kana = (rstem[:-1] + "せ" if suru and rstem.endswith("し") else rstem) + "ずに"
        naide = answer
    else:
        stem, rstem = verb[0], verb[3]
        base = stem[:-1] + "し" if suru and stem.endswith("せ") else stem
        if neg != base + "ない":
            return {}
        naide, zuni, zuni_kana = base + "ないで", answer, kana
    return {"answers": _answers(answer, kana, naide, zuni, zuni_kana),
            "hint": "« Sans + verbe » : le négatif en ない + で (ou ずに, à l'écrit).",
            "hint_en": "« Without doing »: the ない negative + で (or ずに, in writing).",
            "explanation": f"{neg} → {naide} = « sans {lemma} » : l'action principale se fait sans celle-ci. "
                           f"À l'écrit on dit aussi {zuni} (même sens ; する → せずに). Attention : en fin de phrase, "
                           f"〜ないでください = « ne fais pas ».",
            "explanation_en": f"{neg} → {naide} = « without {lemma} »: the main action happens without this one. "
                              f"In writing also {zuni} (same meaning; する → せずに). Careful: at the end of a sentence, "
                              f"〜ないでください = « please don't »."}


def _deadline_notes(tokens: list, a: int, b: int) -> dict:
    time = tokens[a - 1][0]
    if b - a == 2:
        return {"hint": "L'action dure jusqu'à ce moment-là, ou elle se fait une fois avant cette limite ?",
                "hint_en": "Does the action last until then, or happen once before that limit?",
                "explanation": f"{time}までに = « d'ici {time}, au plus tard » : l'action se fait une fois, avant la "
                               f"limite (終わる, 帰る, 出す…). まで (« jusqu'à ») irait avec une action qui dure jusque-là "
                               f"(待つ, いる, 働く…).",
                "explanation_en": f"{time}までに = « by {time} »: the action happens once, before the limit (終わる, 帰る, "
                                  f"出す…). まで (« until ») would go with an action that lasts until then (待つ, いる, 働く…)."}
    return {"hint": "L'action dure jusqu'à ce moment-là, ou elle se fait une fois avant cette limite ?",
            "hint_en": "Does the action last until then, or happen once before that limit?",
            "explanation": f"{time}まで = « jusqu'à {time} » : l'action dure tout ce temps-là (待つ, いる, 働く…). までに "
                           f"(« d'ici à ») irait avec une action qui se fait une fois avant la limite (終わる, 出す…).",
            "explanation_en": f"{time}まで = « until {time} »: the action lasts all that time (待つ, いる, 働く…). までに "
                              f"(« by ») would go with an action done once before the limit (終わる, 出す…)."}


GIVE_FR = {"くれる": "くれる : quelqu'un fait quelque chose POUR MOI (ou pour mon groupe). Celui qui rend service est "
                    "le sujet (が / は).",
           "もらう": "もらう : JE reçois le service. Je suis le sujet ; celui qui rend service prend に (ou から).",
           "あげる": "あげる : je fais quelque chose pour quelqu'un d'autre (ou une personne pour une autre, pas pour moi)."}
GIVE_EN = {"くれる": "くれる: someone does something FOR ME (or my group). The one doing the favour is the subject (が / は).",
           "もらう": "もらう: I receive the favour. I am the subject; the one doing it takes に (or から).",
           "あげる": "あげる: I do something for someone else (or someone does it for another person, not for me)."}


def _give_notes(tokens: list, a: int, b: int) -> dict:
    found = give_span(tokens, a - 1)
    if not found or found[0] != b:
        return {}
    _, form, verb = found
    answer = "".join(t[0] for t in tokens[a:b])
    te = tokens[a - 2][0] + tokens[a - 1][0]
    return {"cue": "", "cue_reading": "", "answers": [answer], "allowed_answers": list(GIVE_FORMS[form]),
            "hint": "Qui rend service à qui ? Regarde la traduction, et la particule de la personne (が / は ou に).",
            "hint_en": "Who does the favour for whom? Look at the translation, and at the person's particle (が / は or に).",
            "explanation": f"{te}{answer}. {GIVE_FR[verb]}",
            "explanation_en": f"{te}{answer}. {GIVE_EN[verb]}"}


BLANKS.update({"mama": mama_blanks, "without": without_blanks, "give": give_blanks})
_BLOC2_NOTES = {"mama": _mama_notes, "without": _without_notes, "give": _give_notes, "deadline": _deadline_notes}
_notes_bloc1 = notes


def notes(form: str, tokens: list, span: tuple) -> dict:   # noqa: F811  (bloc 2 forms, then bloc 1)
    if form in _BLOC2_NOTES:
        return _BLOC2_NOTES[form](tokens, span[0], span[1])
    return _notes_bloc1(form, tokens, span)


NOTES = set(BLANKS) | {"shika-dake", "deadline"}


# ---------------------------------------------------------------------------
# Bloc 3 (the rest of the N4 mock exam): passive, 〜ている, 〜てしまう, 〜くなる / 〜にする
# ---------------------------------------------------------------------------

def _chain(tokens: list, e: int) -> int:
    """End of the 助動詞 after a verb (た, ます, ない, まし + た…), with a final て / で if there is one
    (褒められて, 住んでいて): the blank never cuts a word in two."""
    while e < len(tokens) and tokens[e][1] == "助動詞":
        e += 1
    if e < len(tokens) and _te(tokens[e]):
        e += 1
    return e


def _safe(verb: list, form: str) -> str:
    try:
        return conjugate.conjugate(verb[4], form, verb[6] if len(verb) > 6 else "")
    except (KeyError, IndexError):
        return ""   # katakana or odd lemmas (バズる…)


def _agent_before(tokens: list, k: int) -> bool:
    return any(t[0] in ("に", "から") and t[1] == "助詞" for t in tokens[:k]) or \
        any(t[0] == "によって" or (t[0] == "に" and i + 1 < k and tokens[i + 1][4] in ("よる", "因る")) for i, t in enumerate(tokens[:k]))


def passive_span(tokens: list, k: int):
    if not _verb(tokens, k) or k + 1 >= len(tokens):
        return None
    aux = tokens[k + 1]
    if aux[1] != "助動詞" or aux[4] not in ("れる", "られる"):
        return None
    verb = tokens[k]
    passive = _safe(verb, "passive")
    if not passive or not (verb[0] + aux[0]).startswith(passive[:-1]):
        return None
    return _chain(tokens, k + 2)


def passive_blanks(tokens: list) -> list:
    """褒められた (blank): the passive, when the one doing the action is in the sentence (に / から)."""
    spans = []
    for k in range(len(tokens) - 1):
        e = passive_span(tokens, k)
        if not e or not _agent_before(tokens, k) or tokens[k][4] in ("いる", "居る"):
            continue   # 〜ずにはいられない: another point
        if tokens[k + 1][4] == "られる" and any(t[4] in ("ない", "ぬ") for t in tokens[k + 2:e]):
            continue   # 答えられない, 来られない: almost always the potential
        if True:
            spans.append((k, e))
    return spans if len(spans) == 1 else []


def aux_span(tokens: list, k: int, lemmas: tuple):
    """住ん + で + い + ます: end of « verb + て + auxiliary (いる / しまう) + its endings », or None."""
    if k + 2 >= len(tokens) or not _verb(tokens, k) or not _te(tokens[k + 1]):
        return None
    aux = tokens[k + 2]
    if aux[1] != "動詞" or aux[4] not in lemmas:
        return None
    if lemmas[0] == "いる" and not aux[0].startswith("い"):
        return None   # 〜てる (spoken): only the full form in the sentence
    if lemmas[0] == "しまう" and not aux[0].startswith("しま"):
        return None   # 〜ちゃう
    te = _safe(tokens[k], "te")
    if te != tokens[k][0] + tokens[k + 1][0]:
        return None
    return _chain(tokens, k + 3)


def te_iru_blanks(tokens: list) -> list:
    spans = [(k, e) for k in range(len(tokens) - 2) for e in [aux_span(tokens, k, ("いる", "居る"))] if e]
    return spans if len(spans) == 1 else []


def shimau_blanks(tokens: list) -> list:
    spans = [(k, e) for k in range(len(tokens) - 2) for e in [aux_span(tokens, k, ("しまう", "仕舞う"))] if e]
    return spans if len(spans) == 1 else []


BECOME_VERBS = {"なる": "なる", "成る": "なる", "する": "する", "為る": "する"}


def become_span(tokens: list, a: int):
    """(end, adjective, verb) for 大きく + なる / 静か + に + する (+ endings), or None."""
    t = tokens[a]
    kind = _adjective(t)
    if a and tokens[a - 1][0] in ("お", "ご"):
        return None
    if kind == "i" and t[0].endswith("く"):
        v = a + 1
        if v < len(tokens) and tokens[v][0] == "なく" and tokens[v][1] == "形容詞":
            v += 1   # さびしくなくなる: no longer
    elif kind == "na" and a + 1 < len(tokens) and tokens[a + 1][0] == "に" and tokens[a + 1][1] == "助動詞":
        v = a + 2
    else:
        return None
    if v >= len(tokens) or tokens[v][1] != "動詞" or tokens[v][4] not in BECOME_VERBS:
        return None
    e = _chain(tokens, v + 1)
    if e < len(tokens) and tokens[e][1] == "動詞" and tokens[e][2] == "非自立可能" and tokens[e - 1][0] in ("て", "で"):
        return None   # 大きくなっている: ている is another point
    lemma = "いい" if t[4] in ("良い", "よい") else t[4]
    return e, lemma, BECOME_VERBS[tokens[v][4]]


def become_blanks(tokens: list) -> list:
    spans = []
    for a in range(len(tokens) - 1):
        found = become_span(tokens, a)
        if found:
            spans.append((a, found[0]))
    return spans if len(spans) == 1 else []


def _rest(answer: str, base: str) -> str:
    return f" Puis {base} → {answer}." if answer != base else ""


def _rest_en(answer: str, base: str) -> str:
    return f" Then {base} → {answer}." if answer != base else ""


def _passive_notes(tokens: list, a: int, b: int) -> dict:
    verb = tokens[a]
    conj = verb[6] if len(verb) > 6 else ""
    passive = conjugate.conjugate(verb[4], "passive", conj)
    d = conjugate.describe(verb[4], "passive", passive, conj)
    if not d:
        return {}
    answer, kana = "".join(t[0] for t in tokens[a:b]), _kana(tokens, a, b)
    return {"answers": _answers(answer, kana), "hint": d["hint"] + " Puis au passif.",
            "hint_en": d["hint_en"] + " Then the passive.",
            "explanation": f"{d['rule']}{_rest(answer, passive)} Passif : le sujet subit l'action, et celui qui la fait "
                           f"prend に (先生に褒められた : j'ai été félicité par le prof). Godan : -a + れる (盗まれる), "
                           f"ichidan : + られる (見られる), する → される, 来る → 来られる.",
            "explanation_en": f"{d['rule_en']}{_rest_en(answer, passive)} Passive: the subject undergoes the action, and "
                              f"the one doing it takes に (先生に褒められた: I was praised by the teacher). Godan: -a + れる "
                              f"(盗まれる), ichidan: + られる (見られる), する → される, 来る → 来られる."}


def _te_aux_notes(tokens: list, a: int, b: int, aux: str) -> dict:
    verb = tokens[a]
    conj = verb[6] if len(verb) > 6 else ""
    te = verb[0] + tokens[a + 1][0]
    d = conjugate.describe(verb[4], "te", te, conj)
    if not d:
        return {}
    answer, kana = "".join(t[0] for t in tokens[a:b]), _kana(tokens, a, b)
    tail = "".join(t[0] for t in tokens[a + 2:b])
    if aux == "いる":   # spoken 〜てる accepted: 住んでる, 住んでます
        short = te + tail[1:] if tail.startswith("い") else ""
        return {"answers": _answers(answer, kana, short),
                "hint": d["hint"] + " Puis いる.", "hint_en": d["hint_en"] + " Then いる.",
                "explanation": f"{d['rule']} + {tail} = {answer}. 〜ている : une action en cours (食べている : il est en "
                               f"train de manger), un état qui dure après un changement (結婚している : il est marié, "
                               f"知っている : je sais, 住んでいる : j'habite), ou une habitude (毎朝走っている).",
                "explanation_en": f"{d['rule_en']} + {tail} = {answer}. 〜ている: an action going on (食べている: he is "
                                  f"eating), a state lasting after a change (結婚している: he is married, 知っている: I "
                                  f"know, 住んでいる: I live), or a habit (毎朝走っている)."}
    rest = tail[2:]                                  # しまっ + た → っ + た
    short = te[:-1] + ("ちゃ" if te.endswith("て") else "じゃ") + rest
    return {"answers": _answers(answer, kana, short),
            "hint": d["hint"] + " Puis しまう.", "hint_en": d["hint_en"] + " Then しまう.",
            "explanation": f"{d['rule']} + {tail} = {answer}. 〜てしまう : l'action est faite complètement (全部食べてしまった : "
                           f"j'ai tout mangé), ou c'est un accident, un regret (財布をなくしてしまった : j'ai perdu mon "
                           f"portefeuille, zut). À l'oral : {short}.",
            "explanation_en": f"{d['rule_en']} + {tail} = {answer}. 〜てしまう: the action is done completely (全部食べて"
                              f"しまった: I ate it all), or it is an accident, a regret (財布をなくしてしまった: I lost my "
                              f"wallet, sadly). Spoken: {short}."}


def _become_notes(tokens: list, a: int, b: int) -> dict:
    found = become_span(tokens, a)
    if not found or found[0] != b:
        return {}
    _, lemma, verb = found
    answer, kana = "".join(t[0] for t in tokens[a:b]), _kana(tokens, a, b)
    na = _adjective(tokens[a]) == "na"
    adv = lemma + "に" if na else ("よく" if lemma == "いい" else lemma[:-1] + "く")
    neg = "なく" in answer[len(adv):len(adv) + 2]
    if not na and not answer.startswith(adv) and lemma != "いい":
        return {}
    meaning = "devenir" if verb == "なる" else "rendre, faire en sorte que"
    meaning_en = "become" if verb == "なる" else "make (something) …"
    extra = (f" Ici {lemma[:-1]}くない → {lemma[:-1]}くなく + なる = « ne plus être {lemma} »." if neg else "")
    extra_en = (f" Here {lemma[:-1]}くない → {lemma[:-1]}くなく + なる = « no longer {lemma} »." if neg else "")
    return {"cue": lemma, "cue_kind": "become", "cue_reading": "", "answers": _answers(answer, kana),
            "hint": "Ça devient comme ça tout seul (なる), ou quelqu'un le rend comme ça (する) ? Adjectif en い : く, en な : に.",
            "hint_en": "Does it become like that by itself (なる), or does someone make it so (する)? い adjective: く, な adjective: に.",
            "explanation": f"{lemma} → {adv} + {verb} ({meaning}) = {answer}.{extra} Adjectif en い : い → く (高くなる, "
                           f"高くする) ; en な : + に (きれいになる, 大切にする). なる = ça change tout seul, "
                           f"する = quelqu'un le fait changer.",
            "explanation_en": f"{lemma} → {adv} + {verb} ({meaning_en}) = {answer}.{extra_en} い adjective: い → く "
                              f"(高くなる, 高くする); な adjective: + に (きれいになる, 大切にする). なる = it changes by "
                              f"itself, する = someone makes it change."}


BLANKS.update({"passive": passive_blanks, "te-iru": te_iru_blanks, "shimau": shimau_blanks, "become": become_blanks})
_BLOC3_NOTES = {"passive": _passive_notes, "become": _become_notes,
                "te-iru": lambda t, a, b: _te_aux_notes(t, a, b, "いる"),
                "shimau": lambda t, a, b: _te_aux_notes(t, a, b, "しまう")}
_notes_bloc2 = notes


def notes(form: str, tokens: list, span: tuple) -> dict:   # noqa: F811  (bloc 3 forms, then the others)
    if form in _BLOC3_NOTES:
        return _BLOC3_NOTES[form](tokens, span[0], span[1])
    return _notes_bloc2(form, tokens, span)


NOTES = set(BLANKS) | {"shika-dake", "deadline"}
