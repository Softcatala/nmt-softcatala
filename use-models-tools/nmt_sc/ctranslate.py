#!/usr/bin/env python3
# -*- encoding: utf-8 -*-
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

from __future__ import print_function
import os
from .texttokenizer import TextTokenizer
import ctranslate2
from .preservemarkup import PreserveMarkup
import re
import logging
import unicodedata
from .sentencepiecetokenizer import SentencePieceTokenizer

class CTranslate():

    INTER_THREADS = 'CTRANSLATE_INTER_THREADS'
    INTRA_THREADS = 'CTRANSLATE_INTRA_THREADS'
    BEAM_SIZE = 'CTRANSLATE_BEAM_SIZE'
    USE_VMAP = 'CTRANSLATE_USE_VMAP'
    DEVICE = 'DEVICE'
    LANGUAGE_MATCH = "([a-z]{3})-([a-z]{3})"
    TOKENIZER_SUBDIR = "tokenizer"
    TOKENIZER_FILE = "sp_m.model"
    # Replacements for typographic characters a model cannot represent, applied only when unknown.
    UNKNOWN_CHAR_REPLACEMENTS = {
        '’': "'", '‘': "'", '‚': "'", '‛': "'", '′': "'",
        '“': '"', '”': '"', '„': '"', '‟': '"', '″': '"',
        '«': '"', '»': '"', '‹': "'", '›': "'",
        '—': '-', '–': '-', '‐': '-', '‑': '-', '‒': '-', '―': '-', '−': '-',
        '…': '...',
        '¿': '', '¡': '',
    }
    # Backtick or acute accent typed as an apostrophe (Don`t, l´hora): only inside a plain
    # alphabetic word, so `make`s, foo_bar`baz and a/b`c are not affected.
    APOSTROPHE_REGEX = re.compile(
        r"(?<![^\s(\[\"'«])([^\W\d_]+)([`´])(?=[^\W\d_]+(?![^\s\])\"'».,;:!?-]))"
    )
    # Markers for protected text; the first one made only of characters the model knows is used.
    MARKER_CANDIDATES = ["{87719", "87719"]

    def __init__(self, models_path, model_name, translator = None):

        self._init_read_env_vars()

        model_path = os.path.join(models_path, model_name)
        tokenizer_path = os.path.join(model_path, self.TOKENIZER_SUBDIR, self.TOKENIZER_FILE)

        self.tokenizer = SentencePieceTokenizer(tokenizer_path)
        self.tokenizer_language = self._get_sentence_tokenizer_language(model_name)
        self.marker = next((m for m in self.MARKER_CANDIDATES
                            if not any(self.tokenizer.is_unknown(c) for c in m)), self.MARKER_CANDIDATES[-1])

        print(f"device: {self.device}, inter_threads: {self.inter_threads}, intra_threads: {self.intra_threads}, beam_size {self.beam_size}, use_vmap {self.use_vmap}")

        if translator is None:
            self.model_path = model_path
            ctranslate_model_path = os.path.join(model_path, "ctranslate2")
            self.translator = ctranslate2.Translator(ctranslate_model_path, device = self.device, inter_threads = self.inter_threads, intra_threads = self.intra_threads)
        else:
            self.translator = translator

        self.model_name = model_name


    def _init_read_env_vars(self):
        if self.INTER_THREADS in os.environ:
            self.inter_threads = int(os.environ[self.INTER_THREADS])
        else:
            self.inter_threads = 1

        if self.INTRA_THREADS in os.environ:
            self.intra_threads = int(os.environ[self.INTRA_THREADS])
        else:
            self.intra_threads = 4

        if self.BEAM_SIZE in os.environ:
            self.beam_size = int(os.environ[self.BEAM_SIZE])
        else:
            self.beam_size = 2

        if self.USE_VMAP in os.environ:
            self.use_vmap = True
        else:
            self.use_vmap = False

        self.device = os.environ.get(self.DEVICE, "cpu")

    def get_model_name(self):
        return self.model_name

    def get_model_description(self):
        filename = os.path.join(self.model_path, "metadata/model_description.txt")
        with open(filename, "r") as th_description:
            return th_description.read().splitlines()

    def _get_sentence_tokenizer_language(self, model_name):
        lang = re.match(self.LANGUAGE_MATCH, model_name).groups()[0]
        lang = lang[:2]

        choices = {'ca': 'Catalan', 'en': 'English', 'de' : 'German', 'fr' : 'French', 'sp' : 'Spanish', 'it' : 'Italian',
                  'nl' : 'Dutch', 'po' : 'Portuguese', 'jp': 'Japanese', 'gl': "Galician",
                  "oc": "Catalan", ## No Occitan support, Catalan rules probably the best for now
                  "sw": "Danish" ## Our best option today
                  }

        if lang in choices:
            return choices[lang]
        else:
            return "Generic"

    def _normalize_input_string(self, result):
        result = unicodedata.normalize('NFC', result)

        mapping = {char: replacement for char, replacement in self.UNKNOWN_CHAR_REPLACEMENTS.items()
                   if char in result and self.tokenizer.is_unknown(char)}
        if '\u00ad' in result:
            mapping['\u00ad'] = ''
        if self.model_name[:3] == "cat":
            mapping['’'] = '\''

        if not mapping and '`' not in result and '´' not in result:
            return result

        # Tags, inline code, URLs and emails are restored verbatim, so leave them untouched.
        parts = PreserveMarkup.split_verbatim(result)
        for i in range(0, len(parts), 2):
            for char, replacement in mapping.items():
                parts[i] = parts[i].replace(char, replacement)
            parts[i] = self.APOSTROPHE_REGEX.sub(
                lambda m: m.group(1) + "'" if self.tokenizer.is_unknown(m.group(2)) else m.group(0), parts[i])

        return "".join(parts)

    def _join_split_spans(self, text, sentences, translate):
        # The SRX rules can split inside a tag, inline code (``echo Hi. Bye``), URL or email,
        # so its pieces would be translated separately; rejoin them into one sentence.
        inside = set()
        for start, end in PreserveMarkup.verbatim_spans(text):
            inside.update(range(start + 1, end))

        joined, flags, pos = [], [], 0
        for sentence, flag in zip(sentences, translate):
            if joined and pos in inside:
                joined[-1] += sentence
                flags[-1] = True
            else:
                joined.append(sentence)
                flags.append(flag)
            pos += len(sentence)
        return joined, flags

    def translate_parallel(self, text):

        text = self._normalize_input_string(text)

        # Split sentences
        tokenizer = TextTokenizer()
        sentences, translate = tokenizer.tokenize(text, self.tokenizer_language)
        sentences, translate = self._join_split_spans(text, sentences, translate)
        input_batch = sentences

        num_sentences = len(sentences)
        sentences_batch = []
        indexes = []
        results = ["" for x in range(num_sentences)]
        for i in range(num_sentences):
            if translate[i] is False:
                continue

            sentences_batch.append(sentences[i])
            indexes.append(i)

        translated_batch = self._translate_batch(sentences_batch)
        for pos in range(0, len(translated_batch)):
            i = indexes[pos]
            results[i] = translated_batch[pos] 

        #Rebuild split sentences
        translated = tokenizer.sentence_from_tokens(sentences, translate, results)
        return translated


    def _run_model(self, texts):
        result = self.translator.translate_batch([self.tokenizer.tokenize(text) for text in texts],
                                                 return_scores=False, replace_unknowns=True,
                                                 beam_size=self.beam_size, use_vmap=self.use_vmap)
        return [self.tokenizer.detokenize(hypotheses[0]['tokens']) for hypotheses in result]

    _CORRUPTED_87_REGEX = re.compile(r"(?<!\d)87(?!\d)")

    def _has_corrupted_marker(self, translated, source):
        """True if translated contains a mangled fragment of our marker (8771909090, 8771, {87–90, 87)."""
        stem = self.marker.lstrip("{")
        for frag in (stem, "8771", "8719", "719", "{87"):
            if frag in translated and frag not in source:
                return True
        if self._CORRUPTED_87_REGEX.search(translated) and "87" not in source:
            return True
        return False

    @staticmethod
    def _has_translatable_text(text):
        """False for blank text or text made solely of verbatim spans (URLs, emails, code, tags) and punctuation."""
        if not text.strip():
            return False
        parts = PreserveMarkup.split_verbatim(text)
        if len(parts) > 1 and not any(ch.isalnum() for i in range(0, len(parts), 2) for ch in parts[i]):
            return False
        return True

    '''
        Translates asking CTranslate to batch / parallelize
    '''
    def _translate_batch(self, input_batch):

        preserve_markup = PreserveMarkup(self.tokenizer.is_unknown, self.marker)

        # Translate without the tags at the edges: the model often misplaces them or drops nearby words.
        edges = [PreserveMarkup.peel_edge_tags(sentence) for sentence in input_batch]
        cores = [core for _, core, _ in edges]
        active = [pos for pos, core in enumerate(cores) if self._has_translatable_text(core)]
        batch_output = list(cores)
        if not active:
            return [lead + core + trail for lead, core, trail in edges]

        marked = [preserve_markup.create_markers_in_string(cores[pos]) for pos in active]
        structured_only = PreserveMarkup(is_unknown=None, tag=self.marker)
        structured_retry = []
        plain_retry = []

        for idx, translated in enumerate(self._run_model([text for _, text in marked])):
            pos = active[idx]
            markers = marked[idx][0]
            translated, missing, duplicated = preserve_markup.restore_markup(translated, markers)
            if duplicated:
                logging.warning("PreserveMarkup: duplicated markers stripped during restoration: %s", duplicated)
            corrupted = bool(markers) and self._has_corrupted_marker(translated, cores[pos])
            if missing or corrupted:
                s_markers, s_text = structured_only.create_markers_in_string(cores[pos])
                if s_markers != markers:
                    logging.warning("PreserveMarkup: missing or corrupted markers during restoration (%s); retrying without unknown-char markers", missing)
                    structured_retry.append((pos, s_markers, s_text))
                elif corrupted or len(missing) == len(markers):
                    logging.warning("PreserveMarkup: all or corrupted markers lost in output (%s); retrying unmarked", missing)
                    plain_retry.append(pos)
                else:
                    logging.warning("PreserveMarkup: missing markers during restoration (%s); keeping surviving markup", missing)
            batch_output[pos] = translated

        if structured_retry:
            for (pos, s_markers, _), detok in zip(structured_retry, self._run_model([s_text for _, _, s_text in structured_retry])):
                restored, still_missing, still_dup = structured_only.restore_markup(detok, s_markers)
                if still_dup:
                    logging.warning("PreserveMarkup: duplicated markers stripped on retry: %s", still_dup)
                still_corrupted = bool(s_markers) and self._has_corrupted_marker(restored, cores[pos])
                all_missing = bool(s_markers) and len(still_missing) == len(s_markers)
                if not still_corrupted and not all_missing:
                    batch_output[pos] = restored
                elif s_markers:
                    plain_retry.append(pos)

        if plain_retry:
            for pos, translated in zip(plain_retry, self._run_model([cores[pos] for pos in plain_retry])):
                batch_output[pos] = translated

        return [lead + translated + trail for (lead, _, trail), translated in zip(edges, batch_output)]
