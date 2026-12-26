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


import logging
import re
import unicodedata


class PreserveMarkup():
    """Replaces text the model must not translate with markers, and puts it back afterwards.

    Protected:
    - HTML/XML tags and comments (each tag on its own, so text between them is still translated),
    - inline code (``code`` and `code`), excluding GNU/LaTeX quotation pairs,
    - URLs and email addresses,
    - ASCII underscore identifiers (e.g. my_variable_name, 24.6.x_-_PR_morph-browser_125),
    - and, when an is_unknown(char) function is given, any remaining contiguous runs of
      characters the model cannot represent (e.g. €, |, >=, 🙂), protected individually so
      surrounding words or unspaced sentences (such as Japanese) are still translated.
    """

    TAG = "{87719"
    # Strict HTML/XML tags and comments so comparison operators (< b, wait. When c >) are never matched.
    # Attributes without a value (<input disabled>) are only accepted for HTML boolean attributes
    # or hyphenated names (data-toggle, v-cloak), preventing prose between < and > from matching.
    _ATTR_VALUE = r"\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s\"'=<>`]+)"
    _BOOLEAN_ATTR = (
        r"(?i:allowfullscreen|async|autofocus|autoplay|checked|controls|default|defer|disabled|download"
        r"|formnovalidate|hidden|inert|ismap|itemscope|loop|multiple|muted|nomodule|novalidate|nowrap|open"
        r"|playsinline|readonly|required|reversed|selected)(?=[\s/>])"
    )
    HTML_TAG_REGEX = re.compile(
        r"<!--.*?-->"
        r"|<!\[CDATA\[.*?\]\]>"
        r"|<![A-Za-z][^<>]*>"  # <!DOCTYPE html>
        r"|<\?[A-Za-z].*?\?>"
        r"|<%.*?%>"
        r"|<(?:(?:https?|ftp)://|mailto:)[^\s<>]+>|<[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+>"  # autolinks
        r"|</[A-Za-z][A-Za-z0-9:_-]*\s*>"
        r"|<[A-Za-z][A-Za-z0-9:_-]*(?:\s+(?:[@:A-Za-z_][A-Za-z0-9:._-]*" + _ATTR_VALUE
        + r"|" + _BOOLEAN_ATTR + r"|[A-Za-z]+-[A-Za-z0-9-]+(?=[\s/>])))*\s*/?>"
    )
    # Inline code spans: require non-whitespace right inside delimiters and non-ASCII-alnum
    # right outside, so GNU (`Save' ... `Close') and LaTeX (``Hello'' ... ``World'') quotes
    # are never paired across words.
    CODE_REGEX = re.compile(
        r"(?<![A-Za-z0-9`])``(?=\S)(?:[^`\n]|`(?!`))+(?<=\S)``(?![A-Za-z0-9`])"
        r"|(?<![A-Za-z0-9`])`(?=\S)[^`\n]+(?<=\S)`(?![A-Za-z0-9`])"
    )
    URL_REGEX = re.compile(
        r"(?:https?|ftp)://[^\s<>\"'«»“”‘’]+"
        r"|mailto:[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+"
    )
    EMAIL_REGEX = re.compile(
        r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+(?![A-Za-z0-9-])"
    )
    # ASCII identifier tokens containing at least one underscore and one ASCII letter/digit.
    # Bounded by non-word checks so non-ASCII scripts (e.g. Japanese) are never matched.
    IDENTIFIER_REGEX = re.compile(
        r"(?<![^\W_])[A-Za-z0-9._:/-]*_[A-Za-z0-9._:/-]*(?![^\W_])"
    )
    # Tags, comments and declarations; not autolinks or templates (<%= name %>), which are content.
    PEELABLE_TAG_REGEX = re.compile(
        r"<(?!(?:https?|ftp)://|mailto:)(?:[!?]|(?P<close>/)?(?P<name>[A-Za-z][\w:.-]*)(?=[\s/>]))"
    )
    _VERBATIM_REGEX = re.compile(
        f"{HTML_TAG_REGEX.pattern}|{CODE_REGEX.pattern}|{URL_REGEX.pattern}|{EMAIL_REGEX.pattern}"
    )

    def __init__(self, is_unknown=None, tag=None):
        self.is_unknown = is_unknown or (lambda char: False)
        self.tag = tag or self.TAG

    def _get_marker(self, pos):
        return self.tag + str(pos)

    @staticmethod
    def _trim_url_span(text, start, end):
        while end > start:
            ch = text[end - 1]
            if ch in ".,;:!?\"'»”’":
                end -= 1
            elif ch == ")" and text[start:end].count(")") > text[start:end].count("("):
                end -= 1
            elif ch == "]" and text[start:end].count("]") > text[start:end].count("["):
                end -= 1
            else:
                break
        return start, end

    @classmethod
    def verbatim_spans(cls, text):
        """Return sorted non-overlapping (start, end) spans for tags, inline code, URLs, and emails."""
        spans = []
        for match in cls._VERBATIM_REGEX.finditer(text):
            start, end = match.span()
            matched = text[start:end]
            if matched.startswith(("http://", "https://", "ftp://")):
                start, end = cls._trim_url_span(text, start, end)
            spans.append((start, end))
        return spans

    @classmethod
    def split_verbatim(cls, text):
        """Split text into alternating [non_verbatim, verbatim, non_verbatim, ...] segments."""
        parts = []
        last = 0
        for start, end in cls.verbatim_spans(text):
            parts.append(text[last:start])
            parts.append(text[start:end])
            last = end
        parts.append(text[last:])
        return parts

    @classmethod
    def peel_edge_tags(cls, text):
        """Split text into (leading tags, core, trailing tags), so the core can be translated alone.

        A tag is peeled only if its partner is peeled too or is not in the text: in
        <b>Save</b> now, both tags stay in the core, since the model may move them.
        """
        tags = []
        partner = {}
        unclosed = []
        for start, end in cls.verbatim_spans(text):
            match = cls.PEELABLE_TAG_REGEX.match(text, start, end)
            if not match:
                continue
            index = len(tags)
            tags.append((start, end))
            name = match.group("name")
            if not name or text[end - 2] == "/":
                continue
            if not match.group("close"):
                unclosed.append((name.lower(), index))
                continue
            for i in range(len(unclosed) - 1, -1, -1):
                if unclosed[i][0] == name.lower():
                    partner[index] = unclosed[i][1]
                    partner[unclosed[i][1]] = index
                    del unclosed[i:]
                    break

        # Tags before index lead and from index trail on touch the edges of the text.
        lead = 0
        while lead < len(tags) and not text[tags[lead - 1][1] if lead else 0:tags[lead][0]].strip():
            lead += 1
        trail = len(tags)
        while trail > lead and not text[tags[trail - 1][1]:tags[trail][0] if trail < len(tags) else len(text)].strip():
            trail -= 1

        def stays(index):
            return lead <= partner.get(index, -1) < trail

        changed = True
        while changed:
            changed = False
            for i in range(lead):
                if stays(i):
                    lead, changed = i, True
                    break
            for i in range(len(tags) - 1, trail - 1, -1):
                if stays(i):
                    trail, changed = i + 1, True
                    break

        start = tags[lead - 1][1] if lead else 0
        end = tags[trail][0] if trail < len(tags) else len(text)
        core = text[start:end]
        # Keep the spaces next to a peeled tag out of the core; the model would drop them.
        if lead:
            start += len(core) - len(core.lstrip())
        if trail < len(tags) and core.strip():
            end -= len(core) - len(core.rstrip())
        return text[:start], text[start:end], text[end:]

    def _protected_spans(self, text):
        spans = self.verbatim_spans(text)

        # Blank out already-captured spans while preserving character positions.
        blanked = list(text)
        for start, end in spans:
            blanked[start:end] = " " * (end - start)
        blanked_str = "".join(blanked)

        # Protect ASCII underscore identifiers (e.g. my_variable_name, 24.6.x_-_PR_morph-browser_125).
        for match in self.IDENTIFIER_REGEX.finditer(blanked_str):
            start, end = match.span()
            while start < end and text[start] in ".:-":
                start += 1
            while end > start and text[end - 1] in ".:-/":
                end -= 1
            core = text[start:end]
            # An _ only at the edges is emphasis (_very important_), whose words are translated.
            stripped = core.strip("_")
            if any(c.isascii() and c.isalnum() for c in stripped) and ("_" in stripped or core.startswith("__")):
                spans.append((start, end))
                blanked[start:end] = " " * (end - start)

        # Protect remaining unknown non-letter, non-control characters individually (contiguous
        # runs only), never expanding to surrounding words or splitting natural-language words
        # on rare letters (e.g. rare Japanese kanji or foreign accented letters) or control chars.
        # Skip sentence-terminal punctuation (!, ?) when the marker is purely numeric (e.g. 87719),
        # since replacing final punctuation with bare digits perturbs clause decoding.
        bare_numeric_tag = self.tag.isdigit()

        def is_unknown_symbol(ch):
            if bare_numeric_tag and ch in "!?":
                return False
            return not ch.isalpha() and unicodedata.category(ch)[0] != "C" and self.is_unknown(ch)

        pos = 0
        n = len(blanked)
        while pos < n:
            if is_unknown_symbol(blanked[pos]):
                run = pos + 1
                while run < n and (is_unknown_symbol(blanked[run]) or (
                        # A zero-width joiner glues emoji into one (family, flags); do not split it.
                        blanked[run] == "\u200d" and run + 1 < n and is_unknown_symbol(blanked[run + 1]))):
                    run += 1
                spans.append((pos, run))
                pos = run
            else:
                pos += 1

        return sorted(spans)

    def _next_marker_id(self, text, start_id):
        marker_id = start_id
        while True:
            raw = self._get_marker(marker_id)
            bare = raw.lstrip("{")
            if raw not in text and bare not in text:
                return marker_id
            marker_id += 1

    def create_markers_in_string(self, text):
        markers = {}
        new_text = ""
        last = 0
        marker_id = 0
        for start, end in self._protected_spans(text):
            marker_id = self._next_marker_id(text, marker_id)
            marker = self._get_marker(marker_id)
            marker_id += 1
            if end < len(text) and text[end] != ' ':
                marker = marker + ' '
            if start > 0 and text[start - 1] != ' ':
                marker = ' ' + marker

            new_text += text[last:start] + marker
            markers[marker] = text[start:end]
            last = end

        return markers, new_text + text[last:]

    def restore_markup(self, translated, markers):
        """Restore markers and report (restored_text, missing_markers, duplicated_markers)."""
        missing = []
        duplicated = []
        has_brace = self.tag.startswith("{")
        brace_prefix = r"\{?" if has_brace else ""

        # Highest numbers first, so that marker 1 does not match the start of marker 10.
        for marker in reversed(list(markers.keys())):
            bare_str = marker.strip().lstrip("{") if has_brace else marker.strip()
            if bare_str not in translated:
                missing.append(marker.strip())
                continue

            markup = markers[marker]
            idx = translated.find(marker)
            if idx != -1 and (not marker[-1].isdigit() or idx + len(marker) == len(translated)
                              or not translated[idx + len(marker)].isdigit()):
                translated = translated[:idx] + markup + translated[idx + len(marker):]
            else:
                # The model may drop the { or the spaces added around the marker.
                bare = brace_prefix + re.escape(bare_str) + r"(?!\d)"
                pattern = (" ?" if marker[0] == " " else "") + bare + (" ?" if marker[-1] == " " else "")
                translated, count = re.subn(pattern, lambda _m: markup, translated, count=1)
                if not count:
                    missing.append(marker.strip())
                    continue

            if bare_str in translated:
                bare = brace_prefix + re.escape(bare_str) + r"(?!\d)"
                translated, count = re.subn(f" {bare}|{bare} ?", "", translated)
                if count:
                    duplicated.append(marker.strip())

        return translated, missing, duplicated

    def get_back_markup(self, translated, markers):
        translated, missing, duplicated = self.restore_markup(translated, markers)
        if missing:
            logging.warning("PreserveMarkup: missing markers during restoration: %s", missing)
        if duplicated:
            logging.warning("PreserveMarkup: duplicated markers stripped during restoration: %s", duplicated)
        return translated
