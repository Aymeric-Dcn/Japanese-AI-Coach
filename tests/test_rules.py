"""
Regression tests of the rules that write exercises without a model (no SudachiPy, no bank.db needed: the
analyzer's tokens of a few Tatoeba sentences are kept in tests/sentences.json).

    python -m unittest discover tests
"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from coach import words  # noqa: E402
from coach.exercises import make_exercises
from coach.exercises import clauses, conjugate, patterns, word_order  # noqa: E402

S = json.loads((Path(__file__).parent / "sentences.json").read_text(encoding="utf-8"))


def text(tokens, span):
    return "".join(t[0] for t in tokens[span[0]:span[1]])


class Conjugation(unittest.TestCase):
    def test_te_past_negative(self):
        cases = {("書く", "五段-カ行"): ("書いて", "書いた", "書かない"),
                 ("行く", "五段-カ行"): ("行って", "行った", "行かない"),   # the exception of 行く
                 ("食べる", "下一段-バ行"): ("食べて", "食べた", "食べない"),
                 ("する", "サ行変格"): ("して", "した", "しない"),
                 ("来る", "カ行変格"): ("来て", "来た", "来ない")}
        for (verb, conj), (te, past, neg) in cases.items():
            f = conjugate.forms(verb, conj)
            self.assertEqual((f["te"], f["past"], f["negative"]), (te, past, neg), verb)


class Clauses(unittest.TestCase):
    def test_relative(self):
        t = S["relative"]["tokens"]                      # 拾った者が持ち主。
        spans = clauses.relative_blanks(t)
        self.assertEqual(text(t, spans[0]), "拾った")
        self.assertIn("forme simple", clauses.notes("relative", t, spans[0])["hint"])

    def test_mae(self):
        t = S["mae-ato"]["tokens"]                       # 飛ぶ前に見よ。
        self.assertEqual(text(t, clauses.mae_ato_blanks(t)[0]), "飛ぶ")

    def test_temo(self):
        t = S["temo"]["tokens"]                          # 望んでも無駄だ。
        self.assertEqual(text(t, clauses.temo_blanks(t)[0]), "望んでも")

    def test_not_temo(self):
        self.assertEqual(clauses.temo_blanks(S["totemo"]["tokens"]), [])    # とっても = とても
        self.assertEqual(clauses.temo_blanks(S["temo_ii"]["tokens"]), [])   # 〜てもいい: permission


class Patterns(unittest.TestCase):
    """Obligation and permission, てから, たり, adjectives, adverbs, しか / だけ (patterns.py)."""

    def blank(self, form, name):
        t = S[name]["tokens"]
        spans = clauses.BLANKS[form](t)
        self.assertEqual(len(spans), 1, name)
        return t, spans[0]

    def test_must_may(self):
        for name, answer, kind in (("must_not", "座っては", "Interdiction"), ("must", "しなければ", "Obligation"),
                                   ("may", "呼んでも", "Permission")):
            t, span = self.blank("must-may", name)
            self.assertEqual(text(t, span), answer)
            n = clauses.notes("must-may", t, span)
            self.assertTrue(n["explanation"].startswith(kind), name)
        t, span = self.blank("must-may", "must")
        self.assertIn("しなくては", clauses.notes("must-may", t, span)["answers"])   # both forms accepted
        t, span = self.blank("must-may", "must_not")
        self.assertIn("座っちゃ", clauses.notes("must-may", t, span)["answers"])

    def test_te_kara_tari(self):
        t, span = self.blank("te-kara", "te_kara")                # 熱い風呂に入ってから寝よう。
        self.assertEqual(text(t, span), "入って")
        t, span = self.blank("tari", "tari")                      # 雨が降ったりやんだりしている。
        self.assertEqual(text(t, span), "降ったり")
        self.assertIn("降った", clauses.notes("tari", t, span)["explanation"])
        self.assertEqual(clauses.BLANKS["tari"](S["tari_iku"]["tokens"]), [])   # 行ったり read as 行う

    def test_adjectives(self):
        t, span = self.blank("adjective", "adj_na")               # 金持ちは好きじゃない。
        n = clauses.notes("adjective", t, span)
        self.assertEqual(n["answers"][0], "好きじゃない")
        self.assertIn("好きではない", n["answers"])
        t, span = self.blank("adjective", "adj_i")                # 昨日はとても寒かった。
        self.assertEqual(text(t, span), "寒かった")
        t, span = self.blank("adjective", "adj_ii")               # 無事でよかった
        self.assertEqual(clauses.notes("adjective", t, span)["cue"], "いい")

    def test_adverbs(self):
        t, span = self.blank("adverb", "adverb")                  # その馬は速く走る。
        self.assertEqual(text(t, span), "速く")
        t, span = self.blank("adverb", "adverb_na")               # 親切に答えた
        self.assertEqual(text(t, span), "親切に")

    def test_shika_dake(self):
        from coach.exercises import make_exercises as mx
        for name, answer in (("shika", "しか"), ("dake", "だけ")):
            t = S[name]["tokens"]
            spans = mx.particle_blanks(t, {"しか", "だけ"}, {"副助詞"}, False)
            self.assertEqual(text(t, spans[0]), answer)
            self.assertEqual(mx.pair_rule({"しか", "だけ"}, t, spans[0][0], ""), [])
            self.assertIn(answer, clauses.notes("shika-dake", t, spans[0])["explanation"])


    def test_mimetic(self):
        t, span = self.blank("mimetic", "mimetic")                # 彼はぐっすり眠っているよ。
        n = clauses.notes("mimetic", t, span)
        self.assertEqual(n["answers"], ["ぐっすり"])
        self.assertEqual(len(n["allowed_answers"]), 4)
        self.assertIn("ぐっすり", n["allowed_answers"])
        groups = {patterns.MIMETIC[w][2] for w in n["allowed_answers"] if w != "ぐっすり"}
        self.assertNotIn(patterns.MIMETIC["ぐっすり"][2], groups)   # no near-synonym offered
        t, span = self.blank("mimetic", "mimetic_kata")           # ペラペラ: katakana, hiragana accepted
        self.assertEqual(clauses.notes("mimetic", t, span)["answers"], ["ペラペラ", "ぺらぺら"])
        self.assertEqual(clauses.BLANKS["mimetic"](S["hot"]["tokens"]), [])   # ホット = hot

    def test_mama(self):
        t, span = self.blank("mama", "mama")                      # 目を閉じたままベンチに座っていた
        n = clauses.notes("mama", t, span)
        self.assertEqual("".join(x[0] for x in t[span[0]:span[1]]), "閉じた")
        self.assertIn("まま", n["explanation"])

    def test_without(self):
        t, span = self.blank("without", "naide")                  # 歯を磨かないで寝てしまった
        self.assertEqual(clauses.notes("without", t, span)["answers"],
                         ["磨かないで", "みがかないで", "磨かずに", "みがかずに"])
        t, span = self.blank("without", "zuni")                   # お金を払わずに
        self.assertIn("払わないで", clauses.notes("without", t, span)["answers"])
        t, span = self.blank("without", "suru_zuni")              # 相談せずに: する → しないで
        self.assertEqual(clauses.notes("without", t, span)["answers"], ["せずに", "しないで"])
        self.assertEqual(clauses.BLANKS["without"](S["naide_kudasai"]["tokens"]), [])   # 〜ないでよ: « don't »

    def test_made_madeni(self):
        both = {"まで", "までに"}
        t = S["made"]["tokens"]                                   # 三時までここにいます
        spans = make_exercises.particle_blanks(t, both, "", False)
        self.assertEqual(["".join(x[0] for x in t[a:b]) for a, b in spans], ["まで"])
        t = S["madeni"]["tokens"]                                 # 六時までに戻る
        spans = make_exercises.particle_blanks(t, both, "", False)
        self.assertEqual(["".join(x[0] for x in t[a:b]) for a, b in spans], ["までに"])
        self.assertIn("d'ici", clauses.notes("deadline", t, spans[0])["explanation"])

    def test_give_receive(self):
        t, span = self.blank("give", "kureta")                    # 泳ぎ方を教えてくれた
        n = clauses.notes("give", t, span)
        self.assertEqual(n["answers"], ["くれた"])
        self.assertEqual(n["allowed_answers"], ["くれた", "もらった", "あげた"])
        t, span = self.blank("give", "moratta")                   # 時計を修理してもらった
        self.assertEqual(clauses.notes("give", t, span)["answers"], ["もらった"])

    def test_te_iru_shimau(self):
        t, span = self.blank("te-iru", "te_iru")                  # マンションに住んでいる
        self.assertEqual(clauses.notes("te-iru", t, span)["answers"], ["住んでいる", "すんでいる", "住んでる"])
        t, span = self.blank("shimau", "shimau")                  # 財布をなくしてしまった
        self.assertIn("なくしちゃった", clauses.notes("shimau", t, span)["answers"])

    def test_passive(self):
        t, span = self.blank("passive", "passive")                # 蜂に刺された
        n = clauses.notes("passive", t, span)
        self.assertEqual(n["answers"], ["刺された", "さされた"])
        self.assertIn("刺す → 刺さ + れる", n["explanation"])
        self.assertEqual(clauses.BLANKS["passive"](S["potential"]["tokens"]), [])   # 答えられなかった: potential

    def test_become(self):
        t, span = self.blank("become", "become_i")                # 顔は青くなった
        n = clauses.notes("become", t, span)
        self.assertEqual((n["cue"], n["answers"][0]), ("青い", "青くなった"))
        t, span = self.blank("become", "become_na")               # 静かにする
        self.assertEqual(clauses.notes("become", t, span)["answers"][0], "静かにする")


class WordOrder(unittest.TestCase):
    def test_tiles(self):
        o = S["order"]                                   # 彼は時々変です。
        ex = word_order.build(o["id"], o["jp"], o["fr"], o["en"], o["tokens"])
        self.assertEqual(ex["tiles"][-1], "変です")       # the predicate stays last
        self.assertEqual("".join(ex["tiles"]) + ex["ending"], o["jp"])


class Words(unittest.TestCase):
    def test_segment_gives_the_sentence_back(self):
        for item in S.values():
            w = words.segment(item["tokens"])
            self.assertTrue(words.matches(w, item["jp"]), item["jp"])
            self.assertTrue(words.has_readings(w))

    def test_conjugated_verb_in_one_piece(self):
        w = words.segment(S["conj"]["tokens"])           # やむなく学校を辞めさせられた。
        self.assertIn(["辞めさせられた", "辞める", "やめさせられた"], w)
        self.assertIn(["学校", "学校", "がっこう"], w)

    def test_no_reading_on_numbers(self):
        w = words.segment(S["number"]["tokens"])         # まだ13歳です。
        self.assertTrue(all(not x[2] for x in w if "13" in x[0]))

    def test_reading_in(self):
        w = words.segment(S["conj"]["tokens"])
        self.assertEqual(words.reading_in(w, S["conj"]["jp"], "学校を"), "がっこうを")
        self.assertEqual(words.reading_in(w, S["conj"]["jp"], "辞め"), "")   # cuts a word with kanji

    def test_choice_readings(self):
        self.assertEqual(words.choice_readings(["座った", "座ります", "座ろう", "座って"], "座って", "すわって",
                                               lambda w: ""),
                         ["すわった", "すわります", "すわろう", "すわって"])
        self.assertEqual(words.choice_readings(["で", "に"], "に", "", lambda w: ""), ["", ""])

    def test_exam_furigana(self):
        w = [["彼", "彼", "かれ"], ["は", "", ""], ["日本", "日本", "にほん"]]
        levels = {"彼": {"j": 3}, "日": {"j": 5}, "本": {"j": 5}}
        self.assertEqual(words.exam_furigana(w, "N4", levels), [0])   # 彼 is N3: above an N4 question


if __name__ == "__main__":
    unittest.main()
