# -*- coding: utf-8 -*-
#
# Copyright (c) 2020 Jordi Mas i Hernandez <jmas@softcatala.org>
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

from nmt_sc.preservemarkup import PreserveMarkup
import unittest


class TestPreserveMarkup(unittest.TestCase):

    TAG_0 = PreserveMarkup.TAG + "0"
    TAG_1 = PreserveMarkup.TAG + "1"
    TAG_2 = PreserveMarkup.TAG + "2"
    TAG_3 = PreserveMarkup.TAG + "3"

    def test_create_markers_in_string(self):
        preserve_markup = PreserveMarkup()
        text = '<b>Hello</b>'
        markers, text = preserve_markup.create_markers_in_string(text)
        keys = list(markers.keys())
        self.assertEqual(f"{self.TAG_0} Hello {self.TAG_1}", text)
        self.assertEqual(f"{self.TAG_0} ", keys[0])
        self.assertEqual(f" {self.TAG_1}", keys[1])

    def test_create_markers_in_string_two_words(self):
        preserve_markup = PreserveMarkup()
        text = '<b>Hello</b><u id=1>World</u>'
        markers, text = preserve_markup.create_markers_in_string(text)
        keys = list(markers.keys())
        self.assertEqual(f"{self.TAG_0} Hello {self.TAG_1}  {self.TAG_2} World {self.TAG_3}", text)
        self.assertEqual(f"{self.TAG_0} ", keys[0])
        self.assertEqual(f" {self.TAG_1} ", keys[1])
        self.assertEqual(f" {self.TAG_2} ", keys[2])
        self.assertEqual(f" {self.TAG_3}", keys[3])

    def test_create_markers_in_string_self_close(self):
        preserve_markup = PreserveMarkup()
        text = 'Hello<br/>my friends'
        markers, text = preserve_markup.create_markers_in_string(text)
        keys = list(markers.keys())
        self.assertEqual(f"Hello {self.TAG_0} my friends", text)
        self.assertEqual(f" {self.TAG_0} ", keys[0])
        
    def test_get_back_markup(self):
        preserve_markup = PreserveMarkup()
        src_text = '<b>Hello</b>'
        markers, text = preserve_markup.create_markers_in_string(src_text)
        translated = preserve_markup.get_back_markup(text, markers)
        self.assertEqual(src_text, translated)

    def _simulate_ctranslate_eating_spaces_when_translating(self, text, markers):
        marker0 = list(markers.keys())[0]
        marker3 = list(markers.keys())[3]
        translated_text = text.replace(marker0, marker0[0:-1])
        translated_text = translated_text.replace(marker3, marker3[1:])
        return translated_text

    def test_get_back_markup_spaces_removed_by_ctranslator(self):
        preserve_markup = PreserveMarkup()
        src_text = '<b>Hello</b><i>there</i>'
        markers, text = preserve_markup.create_markers_in_string(src_text)

        translated_text = self._simulate_ctranslate_eating_spaces_when_translating(text, markers)

        translated = preserve_markup.get_back_markup(translated_text, markers)
        self.assertEqual(src_text, translated)

    UNKNOWN = "_`@|>=€°"

    def _protect(self, text):
        preserve_markup = PreserveMarkup(lambda char: char in self.UNKNOWN)
        markers, marked = preserve_markup.create_markers_in_string(text)
        self.assertEqual(text, preserve_markup.get_back_markup(marked, markers))
        return list(markers.values()), marked

    def test_code_spans(self):
        text = ("An MR numbered 125 made against the ``ubports/24.6.x`` branch of Git repository "
                "``morph-browser`` will have an APT archive named ``24.6.x_-_PR_morph-browser_125``.")
        protected, marked = self._protect(text)
        self.assertEqual(["``ubports/24.6.x``", "``morph-browser``", "``24.6.x_-_PR_morph-browser_125``"], protected)
        self.assertNotIn("`", marked)

    def test_single_backtick_code_span(self):
        protected, _ = self._protect("Run `make install` now.")
        self.assertEqual(["`make install`"], protected)

    def test_words_with_unknown_chars(self):
        protected, marked = self._protect("Set my_variable_name and mail user@example.com.")
        self.assertEqual(["my_variable_name", "user@example.com"], protected)
        self.assertTrue(marked.endswith("."))

    def test_surrounding_punctuation_left_to_the_model(self):
        protected, marked = self._protect("(see my_var), then stop.")
        self.assertEqual(["my_var"], protected)
        self.assertTrue(marked.startswith("("))

    def test_standalone_unknown_chars(self):
        protected, _ = self._protect("If x >= 3, it costs 20 € at 30 °C, a | b.")
        self.assertEqual([">=", "€", "°", "|"], protected)

    def test_tags_keep_text_between_them(self):
        protected, marked = self._protect("Click <b>Save</b> to keep my_file.")
        self.assertEqual(["<b>", "</b>", "my_file"], protected)
        self.assertIn(" Save ", marked)

    def test_text_without_unknown_chars_is_unchanged(self):
        protected, marked = self._protect("Please restart your computer.")
        self.assertEqual([], protected)
        self.assertEqual("Please restart your computer.", marked)

    def test_get_back_markup_brace_removed_by_ctranslator(self):
        preserve = PreserveMarkup(lambda c: c == "_")
        markers, text = preserve.create_markers_in_string("See ([link](https://example.org/a_b)) now")
        # The model drops both the space and the {: "See ([link](877190 )) now".
        self.assertIn("link", text)
        restored = preserve.get_back_markup(text.replace(" {", ""), markers)
        self.assertEqual("See ([link](https://example.org/a_b)) now", restored)

    def test_more_than_ten_markers(self):
        text = " ".join(f"<i>w{i}</i>" for i in range(8))
        protected, _ = self._protect(text)
        self.assertEqual(16, len(protected))

    def test_custom_tag(self):
        preserve_markup = PreserveMarkup(tag="87719")
        markers, text = preserve_markup.create_markers_in_string("<b>Hello</b>")
        self.assertEqual("877190 Hello 877191", text)

    def test_japanese_unknown_char_does_not_freeze_sentence(self):
        preserve = PreserveMarkup(lambda c: c == "🙂", tag="87719")
        markers, marked = preserve.create_markers_in_string("こんにちは🙂元気ですか？")
        self.assertEqual(["🙂"], list(markers.values()))
        self.assertIn("こんにちは", marked)
        self.assertIn("元気ですか？", marked)
        self.assertEqual("Hola🙂Com estàs?", preserve.get_back_markup("Hola 877190 Com estàs?", markers))

    def test_unknown_letters_do_not_split_words(self):
        # Rare kanji or foreign accented letters must not split natural-language words with markers.
        preserve = PreserveMarkup(lambda c: c in "彗á🙂", tag="87719")
        markers, marked = preserve.create_markers_in_string("彗星とGalápagos🙂")
        self.assertEqual(["🙂"], list(markers.values()))
        self.assertIn("彗星とGalápagos", marked)

    def test_control_chars_are_not_protected_with_markers(self):
        # C1/control chars (e.g. \x97 mojibake in FLORES-200) should not produce numeric markers.
        preserve = PreserveMarkup(lambda c: c in "\x97€", tag="87719")
        markers, marked = preserve.create_markers_in_string("26 nominacions \x97 20 €")
        self.assertEqual(["€"], list(markers.values()))
        self.assertIn("\x97", marked)

    def test_ordinary_word_with_unknown_symbol_protects_only_symbol(self):
        preserve = PreserveMarkup(lambda c: c in "€🙂")
        markers, marked = preserve.create_markers_in_string("Cost 20€ hello🙂")
        self.assertEqual(["€", "🙂"], list(markers.values()))
        self.assertIn("20", marked)
        self.assertIn("hello", marked)

    def test_marker_avoids_source_collision(self):
        preserve = PreserveMarkup(tag="87719")
        src = "番号 877190 は `make` です。"
        markers, marked = preserve.create_markers_in_string(src)
        self.assertEqual(["`make`"], list(markers.values()))
        self.assertIn("877190", marked)
        self.assertIn("877191", marked)
        restored = preserve.get_back_markup("El número 877190 és 877191.", markers)
        self.assertEqual("El número 877190 és `make`.", restored)

    def test_marker_avoids_collision_with_brace_tag(self):
        preserve = PreserveMarkup(tag="{87719")
        src = "Code 877190 and 877191 in `make`."
        markers, marked = preserve.create_markers_in_string(src)
        self.assertIn("{877192", marked)
        restored = preserve.get_back_markup("Codi 877190 i 877191 a {877192.", markers)
        self.assertEqual("Codi 877190 i 877191 a `make`.", restored)

    def test_restore_stops_after_first_match_and_reports_duplicates(self):
        preserve = PreserveMarkup(tag="87719")
        markers, _ = preserve.create_markers_in_string("Use `make` now.")
        # Model hallucinated a duplicate marker 877190.
        restored, missing, duplicated = preserve.restore_markup("Useu 877190 ara 877190.", markers)
        self.assertEqual("Useu `make` ara.", restored)
        self.assertEqual([], missing)
        self.assertEqual(["877190"], duplicated)

    def test_restore_reports_missing_marker(self):
        preserve = PreserveMarkup(tag="87719")
        markers, _ = preserve.create_markers_in_string("Use `make` now.")
        restored, missing, duplicated = preserve.restore_markup("Useu ara.", markers)
        self.assertEqual("Useu ara.", restored)
        self.assertEqual(["877190"], missing)
        self.assertEqual([], duplicated)

    def test_restore_does_not_partially_match_higher_marker_id(self):
        preserve = PreserveMarkup(tag="87719")
        text = " ".join(f"`c{i}`" for i in range(11))
        markers, marked = preserve.create_markers_in_string(text)
        # Drop marker 1 and leave marker 10 unconsumed only by checking normal restoration first,
        # then simulate marker 10 remaining intact while marker 1 is missing.
        simulated = marked.replace("877191 ", "MISSING ", 1)
        # Marker 10 must restore to `c10`, and marker 1 must be reported missing (not match 8771910).
        restored, missing, duplicated = preserve.restore_markup(simulated, markers)
        self.assertIn("`c10`", restored)
        self.assertEqual(["877191"], missing)
        self.assertEqual([], duplicated)

    def test_restore_handles_backslashes_in_markup(self):
        preserve = PreserveMarkup(lambda c: c == "\\", tag="87719")
        src = r"Path `C:\1\name` here."
        markers, marked = preserve.create_markers_in_string(src)
        self.assertEqual(src, preserve.get_back_markup(marked, markers))

    def test_comparison_operators_not_matched_as_html(self):
        preserve = PreserveMarkup(lambda c: c in "<>")
        src = "If a < b, wait. When c > d, stop."
        markers, marked = preserve.create_markers_in_string(src)
        self.assertEqual(["<", ">"], list(markers.values()))
        self.assertIn("wait.", marked)
        self.assertIn("When c", marked)

    def test_comparison_operators_without_spaces_not_matched_as_html(self):
        preserve = PreserveMarkup(lambda c: c in "<>")
        src = "If a<b and c>d, stop."
        markers, marked = preserve.create_markers_in_string(src)
        self.assertEqual(["<", ">"], list(markers.values()))
        self.assertIn("and c", marked)

    def test_gnu_and_latex_quotes_not_matched_as_code(self):
        preserve = PreserveMarkup(lambda c: c == "`")
        src = "Select `Save' and then click `Close'."
        markers, marked = preserve.create_markers_in_string(src)
        self.assertEqual(["`", "`"], list(markers.values()))
        self.assertIn("and then click", marked)
        self.assertIn("Save'", marked)
        self.assertIn("Close'", marked)

        latex = "``Hello'' and ``World''."
        markers, marked = preserve.create_markers_in_string(latex)
        self.assertEqual(["``", "``"], list(markers.values()))
        self.assertIn("Hello'' and", marked)

        mixed = "Use `Save' and `make`."
        markers, marked = preserve.create_markers_in_string(mixed)
        self.assertEqual(["`", "`make`"], list(markers.values()))
        self.assertIn("Save' and", marked)

    def test_urls_and_balanced_parens(self):
        protected, marked = self._protect(
            "See (https://example.org/a_b) and https://en.wikipedia.org/wiki/Foo_(bar)."
        )
        self.assertEqual(["https://example.org/a_b", "https://en.wikipedia.org/wiki/Foo_(bar)"], protected)
        self.assertIn("(", marked)
        self.assertTrue(marked.endswith("."))

    def test_japanese_adjacent_code_span(self):
        preserve = PreserveMarkup(tag="87719")
        markers, marked = preserve.create_markers_in_string("番号は`make`です。")
        self.assertEqual(["`make`"], list(markers.values()))
        self.assertIn("番号は", marked)
        self.assertIn("です。", marked)

    def test_tags_with_valueless_attributes(self):
        for tag in ['<input type="checkbox" checked>', '<button disabled>', '<option value="1" selected>',
                    '<script async src="a.js">', '<INPUT DISABLED/>', '<div data-toggle>', '<p v-if="a > b" hidden>',
                    '<button @click="go()" :class="x">', '<!DOCTYPE html>', '<![CDATA[<b>hello</b>]]>',
                    '<?xml version="1.0"?>', '<%= name %>', '<https://example.org/a_b>', '<john_doe@example.org>']:
            with self.subTest(tag=tag):
                protected, _ = self._protect(f"Use {tag} here.")
                self.assertEqual([tag], protected)

    def test_prose_between_comparison_operators_is_not_a_tag(self):
        for text in ["when a <b and c> d", "a<b and c>d", 'if a <b or "c" > d',
                     'If a<b and x="1" and c>d, stop.']:
            with self.subTest(text=text):
                self.assertEqual([], PreserveMarkup.verbatim_spans(text))

    def test_joined_emoji_stay_whole(self):
        family = "\U0001F468\u200d\U0001F469\u200d\U0001F467"
        preserve_markup = PreserveMarkup(lambda char: ord(char) > 0x1F000)
        markers, _ = preserve_markup.create_markers_in_string(f"The family {family} is happy.")
        self.assertEqual([family], list(markers.values()))

    def test_peel_edge_tags(self):
        for text, expected in [
                ("Save", ("", "Save", "")),
                (" Save ", ("", " Save ", "")),
                ("<b>Save</b>", ("<b>", "Save", "</b>")),
                ("<p><b> Save </b></p>", ("<p><b> ", "Save", " </b></p>")),
                ("<br/> Save", ("<br/> ", "Save", "")),
                ("<!DOCTYPE html> Save", ("<!DOCTYPE html> ", "Save", "")),
                ("<p>First.", ("<p>", "First.", "")),
                ("Last.</p>", ("", "Last.", "</p>")),
                ("<img src=\"a.png\"> Save", ("<img src=\"a.png\"> ", "Save", "")),
                ("<br/>", ("<br/>", "", "")),
                # The partner stays in the core, so neither tag is peeled.
                ("<b>Save</b> now", ("", "<b>Save</b> now", "")),
                ("Click <b>Save</b>", ("", "Click <b>Save</b>", "")),
                ("<b>One</b> or <b>two</b>", ("", "<b>One</b> or <b>two</b>", "")),
                ("<p><b>Save</b> now</p>", ("<p>", "<b>Save</b> now", "</p>")),
                # Code, links and templates are part of the sentence.
                ("`make`: run", ("", "`make`: run", "")),
                ("See <https://example.org>", ("", "See <https://example.org>", "")),
                ("<%= name %> left", ("", "<%= name %> left", ""))]:
            with self.subTest(text=text):
                self.assertEqual(expected, PreserveMarkup.peel_edge_tags(text))
                self.assertEqual(text, "".join(PreserveMarkup.peel_edge_tags(text)))

    def test_emphasis_is_not_an_identifier(self):
        for text, protected in [("a _very important_ text", []), ("_read_ it", []), ("fill ____ in", []),
                                ("separator __-__ here", []), ("separator __/_ here", []),
                                ("the user_id field", ["user_id"]), ("call __init__ first", ["__init__"]),
                                ("use _private_member here", ["_private_member"]),
                                ("get 24.6.x_-_PR_morph-browser_125", ["24.6.x_-_PR_morph-browser_125"])]:
            with self.subTest(text=text):
                markers, _ = PreserveMarkup().create_markers_in_string(text)
                self.assertEqual(protected, list(markers.values()))

    def test_restore_when_model_changes_marker_spacing(self):
        preserve = PreserveMarkup()
        markers, marked = preserve.create_markers_in_string("(`a`)")
        self.assertEqual("( {877190 )", marked)
        for translated in ["( {877190 )", "({877190 )", "( {877190)", "({877190)", "( 877190 )", "(877190)"]:
            with self.subTest(translated=translated):
                self.assertEqual(("(`a`)", [], []), preserve.restore_markup(translated, markers))

    def test_restore_keeps_literal_brace_when_tag_has_no_brace(self):
        preserve = PreserveMarkup(tag="87719")
        markers, marked = preserve.create_markers_in_string("{<b>hi</b>}")
        self.assertEqual("{ 877190 hi 877191 }", marked)
        self.assertEqual(("{<b>hi</b>}", [], []),
                         preserve.restore_markup("{877190 hi 877191 }", markers))

    def test_terminal_punctuation_skipped_only_for_bare_numeric_marker(self):
        bare = PreserveMarkup(lambda c: c in "!?€", tag="87719")
        markers, marked = bare.create_markers_in_string("Costs 20 €!")
        self.assertEqual(["€"], list(markers.values()))
        self.assertEqual("Costs 20 877190 !", marked)
        self.assertEqual(({}, "Wait?!"), bare.create_markers_in_string("Wait?!"))

        braced = PreserveMarkup(lambda c: c in "!?€", tag="{87719")
        markers, marked = braced.create_markers_in_string("Costs 20 €!")
        self.assertEqual(["€!"], list(markers.values()))
        self.assertEqual("Costs 20 {877190", marked)

if __name__ == '__main__':
    unittest.main()
