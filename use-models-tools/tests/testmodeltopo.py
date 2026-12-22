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

from nmt_sc.model_to_po import _clean_string, _uses_underscore_accelerators
import unittest


class TestModelToPo(unittest.TestCase):

    def test_clean_string_removes_accelerators(self):
        for text, expected in [("_File", "File"), ("&Open", "Open"), ("~Save", "Save"),
                               ("Save _As...", "Save As..."), ("Sa&ve", "Save"), ("E~xit", "Exit"),
                               ("Pre_ferences", "Preferences"), ("S_ave All", "Save All"),
                               ("Co_py", "Copy"), ("(_Cancel)", "(Cancel)"),
                               ("<b>_Save</b>", "<b>Save</b>"),
                               ("<a data_id=\"1\">_Open</a>", "<a data_id=\"1\">Open</a>"),
                               ("<b>Pre_ferences</b>", "<b>Preferences</b>"),
                               ("Save a_s...", "Save as..."),
                               ("Select `_Save' and then click `_Close'.", "Select `Save' and then click `Close'.")]:
            self.assertEqual(expected, _clean_string(text), text)

    def test_clean_string_keeps_other_uses(self):
        for text in ["my_variable_name", "24.6.x_-_PR_morph-browser_125", "Tom & Jerry",
                     "Fish &amp; chips", "Rock&Roll&Blues", "Use ``_a_b`` here",
                     "__init__", "_private_member", "AT&amp;T", "Area &sup2;", "&#x27;quoted&#39;",
                     "MAX_SIZE", "file_name.txt", "https://example.org/a_b",
                     "Set foo_bar and baz_qux", "Save {file_name}", "Open %(file_name)s",
                     "Export ${output_dir}", "Check $my_var"]:
            self.assertEqual(text, _clean_string(text), text)

    def test_clean_string_skips_code_spans(self):
        self.assertEqual("Use ``~/.config`` now", _clean_string("Use ``~/.config`` _now"))


    def test_mid_word_underscore_depends_on_file(self):
        self.assertTrue(_uses_underscore_accelerators(["Quit", "<b>_File</b>"]))
        self.assertFalse(_uses_underscore_accelerators(
            ["The user_id field", "__init__", "_private_member", "Use `_x` here", "&Open"]))
        for text, expected in [("The user_id field", "The user_id field"), ("Open file_name now", "Open file_name now"),
                               ("MAX_SIZE", "MAX_SIZE"), ("_File", "File"), ("Pre_ferences", "Preferences"),
                               ("S_ave All", "Save All"), ("Co_py", "Copy"), ("<b>Pre_ferences</b>", "<b>Preferences</b>")]:
            with self.subTest(text=text):
                self.assertEqual(expected, _clean_string(text, mid_word_underscore=False))

if __name__ == '__main__':
    unittest.main()
