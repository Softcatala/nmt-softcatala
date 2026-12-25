#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
# Copyright (c) 2018-2021 Jordi Mas i Hernandez <jmas@softcatala.org>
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

from __future__ import print_function
import datetime
import polib
import re
from shutil import copyfile
import os
from optparse import OptionParser
import logging
from .ctranslate import CTranslate
from .preservemarkup import PreserveMarkup

def init_logging(del_logs):
    logfile = 'model-to-po.log'

    if del_logs and os.path.isfile(logfile):
        os.remove(logfile)

    logger = logging.getLogger()
    hdlr = logging.FileHandler(logfile)
    logger.addHandler(hdlr)
    logger.setLevel(logging.WARNING)

# HTML entities (&amp; &sup2; &#39; &#x27;) contain & but are not accelerators.
NOT_ENTITY = r"(?!(?:[a-zA-Z][a-zA-Z0-9]*|#\d+|#[xX][0-9a-fA-F]+);)"
# A UI accelerator starts a word (_File, &Open, ~Save), possibly after opening punctuation
# such as (_Cancel) or after an HTML tag (already separated by PreserveMarkup.split_verbatim).
# A leading _ counts only before a word with no further _, so __init__ and _private_member stay intact.
ACCELERATOR_REGEX = re.compile(
    r"(?:^|(?<=[\s(\[\"'«`]))(?:~(?=\w)|_(?=[^\W_]+(?!\w))|&" + NOT_ENTITY + r"(?=\w))"
)
LEADING_UNDERSCORE_REGEX = re.compile(r"(?:^|(?<=[\s(\[\"'«`]))_(?=[^\W_]+(?!\w))")
# KDE/Qt and LibreOffice put & or ~ inside a word (Sa&ve, E~xit).
MID_WORD_AMP_TILDE_REGEX = re.compile(r"(?<=[^\W\d_])(?:~|&" + NOT_ENTITY + r")(?=[^\W\d_])")
# GTK puts _ inside a word (Pre_ferences, S_ave All, Co_py, Save a_s...). Match only a purely
# alphabetic token not adjacent to dots/paths/hyphens or format placeholders ({var}, %(var)s, $var),
# and skip ALL_CAPS constants (MAX_SIZE).
MID_WORD_UNDERSCORE_REGEX = re.compile(
    r"(?<!\w)(?<!\w\.)(?<!%\()(?<![/\\:${}-])([^\W\d_]+)_([^\W\d_]+)(?!\w)(?!\.\w)(?![/\\:}-])"
)


def _uses_underscore_accelerators(texts):
    """True if any text has a leading _ accelerator (_File), as in GTK PO files."""
    return any(LEADING_UNDERSCORE_REGEX.search(part)
               for text in texts for part in PreserveMarkup.split_verbatim(text)[::2])


def _clean_string(result, mid_word_underscore=True):
    # Only accelerators are removed: tags, inline code, URLs, emails, multi-underscore
    # identifiers (my_variable_name, 24.6.x_-_PR) and HTML entities are kept intact.
    parts = PreserveMarkup.split_verbatim(result)

    for i in range(0, len(parts), 2):
        parts[i] = ACCELERATOR_REGEX.sub('', parts[i])

    # Mid-word accelerators appear at most once per UI string.
    if sum(len(MID_WORD_AMP_TILDE_REGEX.findall(parts[i])) for i in range(0, len(parts), 2)) == 1:
        for i in range(0, len(parts), 2):
            parts[i] = MID_WORD_AMP_TILDE_REGEX.sub('', parts[i])

    # Strip a single mid-word GTK underscore only when the non-verbatim text contains one _ total
    # and the token is not an ALL_CAPS constant. In files without leading _ accelerators
    # (mid_word_underscore=False), strip it only from capitalized words: Pre_ferences, not user_id.
    if sum(parts[i].count('_') for i in range(0, len(parts), 2)) == 1:
        for i in range(0, len(parts), 2):
            parts[i] = MID_WORD_UNDERSCORE_REGEX.sub(
                lambda m: m.group(0) if m.group(0).isupper() or not (mid_word_underscore or m.group(0)[0].isupper())
                else m.group(1) + m.group(2),
                parts[i],
            )

    return ''.join(parts).strip()


def read_parameters():
    parser = OptionParser()

    parser.add_option(
        '-m',
        '--model_name',
        type='string',
        action='store',
        default='eng-cat',
        dest='model_name',
        help="Translation model name. For example 'eng-cat' or 'cat-eng'"
    )

    parser.add_option(
        '-f',
        '--po-file',
        type='string',
        action='store',
        dest='po_file',
        help='PO File to translate'
    )

    parser.add_option(
        '-t',
        '--translated-file',
        type='string',
        action='store',
        dest='translated_file',
        default='',
        help='Name of the translated file'
    )

    parser.add_option(
        '-x',
        '--models',
        type='string',
        action='store',
        dest='models_path',
        default='',
        help='Path the model directory'
    )

    (options, args) = parser.parse_args()
    if options.po_file is None:  # if filename is not given
        parser.error('PO file not given')

    return options.model_name, options.po_file, options.translated_file,\
           options.models_path

def _translate(openNMT, src_org, mid_word_underscore=True):
    src = _clean_string(src_org, mid_word_underscore)
    tgt = openNMT.translate_parallel(src)
    # Models do not return \n, add it the translated sentece to save the postediting
    if src_org.endswith("\n") and not tgt.endswith("\n"):
        tgt += "\n"

    return tgt

def main():

    print("Applies a OpenNMT model to translate a PO file")
    start_time = datetime.datetime.now()

    init_logging(True)
    model_name, input_filename, target_filename, models_path = read_parameters()

    if len(target_filename) == 0:
        target_filename = input_filename + "-ca.po"

    copyfile(input_filename, target_filename)

    print(f"{models_path} - {model_name}")
    openNMT = CTranslate(models_path, model_name)
    po_file = polib.pofile(target_filename)
    mid_word_underscore = _uses_underscore_accelerators(
        text for entry in po_file if not entry.obsolete for text in (entry.msgid, entry.msgid_plural))
    translated = 0
    errors = 0
    for entry in po_file:

        if entry.translated():
            continue

        if 'fuzzy' in entry.flags or entry.obsolete:
            continue

        try:
            if len(entry.msgid_plural) > 0:
                tgt = _translate(openNMT, entry.msgid, mid_word_underscore)
                tgt_plural = _translate(openNMT, entry.msgid_plural, mid_word_underscore)
                entry.msgstr_plural[0] = tgt
                entry.msgstr_plural[1] = tgt_plural
            else:
                tgt = _translate(openNMT, entry.msgid, mid_word_underscore)
                entry.msgstr = tgt

            translated = translated + 1
            entry.flags.append('fuzzy')

            if translated % 500 == 0:
                print(translated)
                po_file.save(target_filename)
        
        except Exception as e:
            logging.error(str(e))
            logging.error("Processing: {0}".format(entry.msgid))
            errors = errors + 1

    po_file.save(target_filename)

    print("Sentences translated: {0}".format(translated))
    print("Sentences unable to translate: {0} (NMT errors)".format(errors))
    print("Time used: {0}".format(str(datetime.datetime.now() - start_time)))


if __name__ == "__main__":
    main()
