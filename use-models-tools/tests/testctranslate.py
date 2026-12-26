# -*- coding: utf-8 -*-
#
# Copyright (c) 2021 Jordi Mas i Hernandez <jmas@softcatala.org>
#
# This program is free software; you can redistribute it and/or
# modify it under the terms of the GNU Lesser General Public
# License as published by the Free Software Foundation; either
# version 2.1 of the License, or (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
# Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public
# License along with this program; if not, write to the
# Free Software Foundation, Inc., 59 Temple Place - Suite 330,
# Boston, MA 02111-1307, USA.

from nmt_sc.ctranslate import CTranslate
from nmt_sc.texttokenizer import TextTokenizer
import unittest

class CTranslate2Mock():

    def translate_batch(self, source, target_prefix=None, max_batch_size=0, batch_type="examples", beam_size=2, num_hypotheses=1,
         length_penalty=0, coverage_penalty=0, max_decoding_length=250, min_decoding_length=1, use_vmap=False,
         return_scores=True, return_attention=False, return_alternatives=False, sampling_topk=1, sampling_temperature=1,
         replace_unknowns=False):

        eng_to_cat = {
                        "▁Hello." : ["▁Hola", "."],
                        "▁How▁are▁you?" : ["▁Com", "▁estàs", "?"],
                        "▁It▁is▁getting▁late" : ["▁És", "▁tard", "."],
                        '▁Hello▁everybody.' : ['▁Hola', '▁a', '▁tothom', '.'],
                        '▁It▁is▁a▁sunny▁day.' : ['▁És', '▁un', '▁dia', '▁as', 'sol', 'ella', 't', '.'],
                        "▁Let's▁go▁to▁the▁beach." : ['▁Anem', '▁a', '▁la', '▁platja', '.']
                     }

        translations = []

        for sentence in source:
            translated_sentence = []
            single_text = ''
            for word in sentence:
                single_text += word

            if single_text in eng_to_cat:
                translated= eng_to_cat[single_text]
            else:
                translated = sentence

            token_dict = {}
            token_dict["tokens"] = translated
            translations.append([token_dict])

        return translations


class TestCTranslate(unittest.TestCase):

    def test_translate_parallel(self):
        ctranslate = CTranslate("tests/data/", "eng-cat", translator = CTranslate2Mock())

        text = 'Hello.\rHow are you?\rIt is getting late'
        translated = ctranslate.translate_parallel(text)

        sentences = translated.split("\r")
        self.assertEqual(3, len(sentences))
        self.assertEqual("Hola.", sentences[0])
        self.assertEqual("Com estàs?", sentences[1])
        self.assertEqual("És tard.", sentences[2])

    def test_translate_parallel_three_sentences_one_line(self):
        ctranslate = CTranslate("tests/data/", "eng-cat", translator = CTranslate2Mock())

        text = "Hello everybody. It is a sunny day. Let's go to the beach."
        translated = ctranslate.translate_parallel(text)

        self.assertEqual("Hola a tothom. És un dia assolellat. Anem a la platja.", translated)

    def test_normalize_input_string_cat(self):
        ctranslate = CTranslate("tests/data/", "cat-eng", translator = CTranslate2Mock())

        text = 'L’oferta demà és molt bona'

        result = ctranslate._normalize_input_string(text)
        self.assertEqual("L'oferta demà és molt bona", result)

    def test_normalize_input_string_only_unknown_chars(self):
        ctranslate = CTranslate("tests/data/", "eng-cat", translator = CTranslate2Mock())
        # “ ” and ’ are known to this model and kept; ¿ ¡ are unknown and dropped.
        self.assertEqual("“It’s” fine? Yes!", ctranslate._normalize_input_string("“It’s” fine? ¡Yes!¿"))

    def test_normalize_input_string_skips_code_and_tags(self):
        ctranslate = CTranslate("tests/data/", "eng-cat", translator = CTranslate2Mock())
        text = "¡Run ``printf '¡Hola!¿'`` and <a title=\"¿Qué?\">this</a>!"
        self.assertEqual("Run ``printf '¡Hola!¿'`` and <a title=\"¿Qué?\">this</a>!",
                         ctranslate._normalize_input_string(text))

    def test_normalize_input_string_removes_soft_hyphens_outside_verbatim(self):
        ctranslate = CTranslate("tests/data/", "eng-cat", translator = CTranslate2Mock())
        text = "Co\u00adoperate with ``co\u00adop`` and <b>re\u00adload</b>."
        self.assertEqual("Cooperate with ``co\u00adop`` and <b>reload</b>.",
                         ctranslate._normalize_input_string(text))

    def test_join_split_spans(self):
        ctranslate = CTranslate("tests/data/", "eng-cat", translator = CTranslate2Mock())
        text = "Run ``echo Hello. Goodbye world`` now. Then stop."
        sentences, translate = TextTokenizer().tokenize(text, "English")
        self.assertEqual(text, "".join(sentences))
        sentences, translate = ctranslate._join_split_spans(text, sentences, translate)
        self.assertEqual(["Run ``echo Hello. Goodbye world`` now.", " ", "Then stop."], sentences)
        self.assertEqual([True, False, True], translate)

    def test_join_split_spans_does_not_merge_comparison_operators(self):
        ctranslate = CTranslate("tests/data/", "eng-cat", translator = CTranslate2Mock())
        text = "If a < b, wait. When c > d, stop."
        sentences, translate = TextTokenizer().tokenize(text, "English")
        sentences, translate = ctranslate._join_split_spans(text, sentences, translate)
        self.assertEqual(["If a < b, wait.", " ", "When c > d, stop."], sentences)
        self.assertEqual([True, False, True], translate)

    def test_marker_uses_known_chars(self):
        ctranslate = CTranslate("tests/data/", "eng-cat", translator = CTranslate2Mock())
        self.assertEqual("{87719", ctranslate.marker)

    def test_translate_parallel_keeps_unknown_chars(self):
        ctranslate = CTranslate("tests/data/", "eng-cat", translator = CTranslate2Mock())
        # The mock echoes untranslated input, so protected text must come back as it was.
        text = "Run ``make_all`` as user@example.com."
        self.assertEqual(text, ctranslate.translate_parallel(text))

    def test_translate_parallel_avoids_marker_collision_and_gnu_quotes(self):
        ctranslate = CTranslate("tests/data/", "eng-cat", translator = CTranslate2Mock())
        for text in [
            "Number 877190 is `make`.",
            "If a < b, wait. When c > d, stop.",
            "Select `Save' and then click `Close'.",
        ]:
            self.assertEqual(text, ctranslate.translate_parallel(text))

    def test_translate_batch_falls_back_when_marker_corrupted(self):
        class CorruptingMock:
            def translate_batch(self, source, **kwargs):
                out = []
                for tokens in source:
                    joined = "".join(tokens)
                    if "877190" in joined:
                        # Simulate model mangling marker into repeated digits.
                        out.append([{"tokens": ["▁Watch", "▁out", "▁8771909090"]}])
                    else:
                        out.append([{"tokens": ["▁Watch", "▁out"]}])
                return out

        ctranslate = CTranslate("tests/data/", "eng-cat", translator=CorruptingMock())
        translated = ctranslate.translate_parallel("Watch out €")
        self.assertNotIn("87719", translated)
        self.assertEqual("Watch out", translated)

    def test_translate_batch_keeps_surviving_markup_when_one_tag_dropped_cleanly(self):
        class DropOneTagMock:
            def __init__(self):
                self.calls = 0

            def translate_batch(self, source, **kwargs):
                self.calls += 1
                out = []
                for tokens in source:
                    text = "".join(tokens).replace("▁", " ").strip()
                    # Drop marker 3 (</i>) cleanly without leaving corrupted marker digits.
                    text = text.replace("{877193", "")
                    out.append([{"tokens": ["▁" + text]}])
                return out

        mock = DropOneTagMock()
        ctranslate = CTranslate("tests/data/", "eng-cat", translator=mock)
        translated = ctranslate.translate_parallel("Click <b>Save</b> and <i>close</i> ``my_var``.")
        self.assertEqual(1, mock.calls)
        self.assertIn("<b>", translated)
        self.assertIn("</b>", translated)
        self.assertIn("<i>", translated)
        self.assertIn("``my_var``", translated)

    def test_languages(self):
        ctranslate = CTranslate("tests/data/", "cat-eng", translator = CTranslate2Mock())

        self.assertEqual('English', ctranslate._get_sentence_tokenizer_language("eng-cat"))
        self.assertEqual('Catalan', ctranslate._get_sentence_tokenizer_language("cat-eng"))
        self.assertEqual('Catalan', ctranslate._get_sentence_tokenizer_language("oci-eng"))
        self.assertEqual('Danish', ctranslate._get_sentence_tokenizer_language("swe-eng"))
        self.assertEqual('Generic', ctranslate._get_sentence_tokenizer_language("xxx-xxx"))

    def test_normalize_input_string_backtick_as_apostrophe(self):
        ctranslate = CTranslate("tests/data/", "eng-cat", translator = CTranslate2Mock())
        # Unlike the deployed models, the one in tests/data knows the backtick.
        ctranslate.tokenizer.is_unknown = lambda char: char in "`´"
        self.assertEqual("Don't stop, it isn't \"it's\".",
                         ctranslate._normalize_input_string('Don`t stop, it isn´t "it`s".'))
        for text in ["Run `make install` now.", "Several `make`s ran.", "Select `Save' and ``Close''.",
                     "Use foo_bar`baz and a/b`c."]:
            self.assertEqual(text, ctranslate._normalize_input_string(text))

    def test_translate_batch_translates_without_edge_tags(self):
        class RecordingMock:
            def __init__(self):
                self.source = []

            def translate_batch(self, source, **kwargs):
                self.source.extend("".join(tokens).replace("▁", " ").strip() for tokens in source)
                return [[{"tokens": ["▁Desa"]}] for _ in source]

        mock = RecordingMock()
        ctranslate = CTranslate("tests/data/", "eng-cat", translator=mock)
        self.assertEqual("<b>Desa</b>", ctranslate.translate_parallel("<b>Save</b>"))
        self.assertEqual("<br/>", ctranslate.translate_parallel("<br/>"))
        self.assertEqual(["Save"], mock.source)

    def test_has_corrupted_marker(self):
        ctranslate = CTranslate("tests/data/", "eng-cat", translator=object())
        for translated, source, corrupted in [
                ("és de {87–90 500 francs", "es de 5 500 francs", True),
                ("Mireu 8771909090", "Watch €", True),
                ("Tampa Crisis 8771 Howard", "Tampa Crisis", True),
                ("El * n 87 168", "* Nr. 168", True),
                ("d87ku ´olla´", "dâku ´olla´", True),
                ("87年(貞観9年)", "http://aclae.org/", True),
                ("Costa 87 euros", "It costs 87 €", False),
                ("Any '87", "Year 1987 €", False),
                ("Codi 719", "Code 719 €", False)]:
            with self.subTest(translated=translated):
                self.assertEqual(corrupted, ctranslate._has_corrupted_marker(translated, source))

    def test_translate_batch_retries_only_corrupted_sentences(self):
        class CorruptSecondMock:
            def __init__(self):
                self.calls = []

            def translate_batch(self, source, **kwargs):
                texts = ["".join(tokens).replace("▁", " ").strip() for tokens in source]
                self.calls.append((texts, kwargs))
                # First sentence loses one of two markers cleanly (one survives); second gets mangled digits.
                return [[{"tokens": ["▁" + text.replace(" {877191", "").replace("Two {877190", "Two 8771909090")]}]
                        for text in texts]

        mock = CorruptSecondMock()
        ctranslate = CTranslate("tests/data/", "eng-cat", translator=mock)
        self.assertEqual(["One `a`", "Two `b`", "Three `c`"], ctranslate._translate_batch(["One `a` `x`", "Two `b`", "Three `c`"]))
        self.assertEqual(2, len(mock.calls))
        self.assertEqual(1, len(mock.calls[1][0]))
        self.assertEqual(mock.calls[0][1], mock.calls[1][1])

    def test_translate_batch_retries_unmarked_when_all_markers_dropped(self):
        class DropSingleUrlMock:
            def __init__(self):
                self.calls = []

            def translate_batch(self, source, **kwargs):
                texts = ["".join(tokens).replace("▁", " ").strip() for tokens in source]
                self.calls.append(texts)
                # Drop the sole marker cleanly on pass 1; echo unmarked text on plain retry.
                return [[{"tokens": ["▁" + text.replace(" at {877190", "")]}] for text in texts]

        mock = DropSingleUrlMock()
        ctranslate = CTranslate("tests/data/", "eng-cat", translator=mock)
        self.assertEqual(["Available at https://example.com"],
                         ctranslate._translate_batch(["Available at https://example.com"]))
        self.assertEqual(2, len(mock.calls))
        self.assertEqual(["Available at https://example.com"], mock.calls[1])

    def test_translate_batch_skips_model_for_standalone_verbatim_spans(self):
        class FailIfCalledMock:
            def translate_batch(self, source, **kwargs):
                raise AssertionError(f"translate_batch should not be called: {source}")

        ctranslate = CTranslate("tests/data/", "eng-cat", translator=FailIfCalledMock())
        for text in [
                "http://aclae.org/",
                "https://books.google.com/books?id=8aGfBwAAQBAJ.",
                "<b>http://aclae.org/</b>",
                "user@example.com",
                "``git status``",
        ]:
            with self.subTest(text=text):
                self.assertEqual(text, ctranslate.translate_parallel(text))

    def test_translate_batch_retries_when_87_leaks_without_missing_markers(self):
        class Leak87Mock:
            def __init__(self):
                self.calls = []

            def translate_batch(self, source, **kwargs):
                texts = ["".join(tokens).replace("▁", " ").strip() for tokens in source]
                self.calls.append(texts)
                out = []
                for text in texts:
                    if "{877190" in text:
                        out.append([{"tokens": ["▁" + text.replace("Nr.", "n 87")]}])
                    else:
                        out.append([{"tokens": ["▁" + text]}])
                return out

        mock = Leak87Mock()
        ctranslate = CTranslate("tests/data/", "eng-cat", translator=mock)
        # Force € to be an unknown-char marker while leaving Nr. untouched.
        ctranslate.tokenizer.is_unknown = lambda ch: ch == "€"
        self.assertEqual(["€ Nr. 168"], ctranslate._translate_batch(["€ Nr. 168"]))
        self.assertEqual(2, len(mock.calls))
        self.assertEqual(["€ Nr. 168"], mock.calls[1])

    def test_translate_batch_structured_retry_keeps_code_when_symbol_corrupted(self):
        class CorruptSymbolMock:
            def __init__(self):
                self.calls = []

            def translate_batch(self, source, **kwargs):
                texts = ["".join(tokens).replace("▁", " ").strip() for tokens in source]
                self.calls.append(texts)
                # First pass has two markers (`make` + €); corrupt marker 1 (€).
                return [[{"tokens": ["▁" + text.replace("{877191", "87719191")]}] for text in texts]

        mock = CorruptSymbolMock()
        ctranslate = CTranslate("tests/data/", "eng-cat", translator=mock)
        self.assertEqual(["Run `make` for 20 €"], ctranslate._translate_batch(["Run `make` for 20 €"]))
        self.assertEqual(2, len(mock.calls))
        self.assertEqual(["Run {877190 for 20 €"], mock.calls[1])

if __name__ == '__main__':
    unittest.main()
