#!/usr/bin/env python
# -*- encoding: utf-8 -*-
#
# Copyright (c) 2020-2024 Jordi Mas i Hernandez <jmas@softcatala.org>
#           and 2024 Mikel L. Forcada <mlf@prompsit.com>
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

import os
import re
import string
import threading
import unicodedata
from abc import ABC, abstractmethod


def _is_punctuation(char):
    return char in string.punctuation or unicodedata.category(char).startswith("P")


def _strip_edge_punctuation(word):
    start = 0
    end = len(word)
    while start < end and _is_punctuation(word[start]):
        start += 1
    while end > start and _is_punctuation(word[end - 1]):
        end -= 1
    return word[start:end]


class GenderBiasTermsLoader:
    _cached_terms = {}
    _cache_lock = threading.Lock()

    @classmethod
    def load_terms(cls, file_path):
        key = os.path.abspath(file_path)
        if key not in cls._cached_terms:
            with cls._cache_lock:
                if key not in cls._cached_terms:
                    with open(file_path, "r", encoding="utf-8") as fp:
                        cls._cached_terms[key] = {
                            line.strip().lower() for line in fp if line.strip()
                        }

        return cls._cached_terms[key]

class GenderBiasDetectionFactory:
    @staticmethod
    def get(languages):
        if languages == 'eng-cat':
            return GenderBiasDetection()

        if languages == 'eus-cat':
            return GenderBiasDetectionBasque()

        return None

class GenderBiasBase():
    def get_words(self, sentence):
        words = self._compute(sentence)
        return words

    @abstractmethod
    def _compute(self, sentence):
        pass

class GenderBiasDetection(GenderBiasBase):
    _PUNCT_TRANSLATOR = str.maketrans("", "", string.punctuation)

    def __init__(self, terms_file_path="eng-gender-bias-terms.txt"):
        self.terms = GenderBiasTermsLoader.load_terms(terms_file_path)

    def _compute(self, sentence):
        words = set()

        for word in sentence.split():
            word = _strip_edge_punctuation(
                word.translate(self._PUNCT_TRANSLATOR)
            ).lower()
            if word in self.terms and word not in words:
                words.add(word)

        return words


class GenderBiasDetectionBasque(GenderBiasBase):

    class Trie:

        class TrieNode:
            def __init__(self):
                self.children = {}
                self.label = None

        def __init__(self):
            self.dict = {}
            self.root = self.TrieNode()

        def insert(self, word, label):
            node = self.root
            for char in word:
                if char not in node.children:
                    node.children[char] = self.TrieNode()
                node = node.children[char]
            node.label = label

        def get_prefixes(self, word):
            node = self.root
            prefix = ""
            prefixes = []
            for char in word:
                if char in node.children:
                    node = node.children[char]
                    prefix = prefix + char
                    if node.label:
                        prefixes.append((prefix, node.label))
                else:
                    break
            return prefixes

        def has_prefix(self, word):
            prefixes = self.get_prefixes(word)
            return prefixes[0] if prefixes else False

    _cached_data = {}
    _cache_lock = threading.Lock()

    def __init__(self, terms = "eus-gender-bias-terms.tsv", regexs = "eus-gender-regex.tsv"):
        self.words = list()
        self.terms = terms
        self.regexs = regexs

        cache_key = (os.path.abspath(terms), os.path.abspath(regexs))
        if cache_key not in self._cached_data:
            with self._cache_lock:
                if cache_key not in self._cached_data:
                    prefixlist = self.Trie()
                    suffixlist = dict()
                    self.load_data(prefixlist)
                    self.load_regexes(suffixlist)
                    self._cached_data[cache_key] = (prefixlist, suffixlist)

        self.prefixlist, self.suffixlist = self._cached_data[cache_key]

    def load_data(self, prefixlist):
        with open(self.terms, "r", encoding="utf-8") as fp:
            for line in fp:
                line = line.strip()
                if not line:
                    continue
                word, label = line.split("\t")
                prefixlist.insert(word.lower(), label)

    #  read regular expressions in a dictionary
    #  and compile them
    def load_regexes(self, suffixlist):
        with open(self.regexs, "r", encoding="utf-8") as fp:
            for line in fp:
                line = line.strip()
                if not line:
                    continue
                try:
                    label, regex = line.split("\t")
                except ValueError as error:
                    raise ValueError(
                        "Error reading suffix regex line starting " + line[:30] + "..."
                    ) from error
                try:
                    suffixlist[label] = re.compile(regex)
                except re.error as error:
                    raise ValueError(
                        "Found an error in the regex for suffix "
                        + label
                        + ": "
                        + str(error)
                    ) from error

    def _compute(self, sentence):
        words = list()
        for word in sentence.split():
            word = _strip_edge_punctuation(word).lower()
            if not word or word in words:
                continue
            for prefix, label in self.prefixlist.get_prefixes(word):
                suffix = word[len(prefix):]
                if self.suffixlist[label].fullmatch(suffix):
                    words.append(word)
                    break

        return words
