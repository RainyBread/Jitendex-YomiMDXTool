# -*- coding: utf-8 -*-
"""Minimal MeCab Tagger-compatible adapter backed by fugashi.

The vendored Utaer engine targets ``mecab-python3``.  On Windows this project
uses fugashi (which bundles a MeCab runtime) together with the official
UniDic-CWJ 2025.12 dictionary.  This module exposes just enough of the
``MeCab.Tagger`` interface used by ``stage1_analyzer``:

* ``Tagger("-d <dicdir>")`` -- the mecabrc path is taken from the
  ``UTAER_MECABRC`` environment variable (set by the caller);
* ``parseToNode(text)`` returning a linked list of nodes with ``surface``,
  ``feature`` (raw CSV feature string), ``stat`` and ``next``;
* ``dictionary_info().filename`` for dictionary probes.

Only the read-only query interface is implemented; no dictionary mutation.
"""
from __future__ import annotations

import os
import re

import fugashi

_UNK_NODE = 1
_NOR_NODE = 0


class _DictionaryInfo:
    def __init__(self, filename: str):
        self.filename = filename


class _Node:
    __slots__ = ("surface", "feature", "stat", "next")

    def __init__(self, surface: str, feature: str, stat: int):
        self.surface = surface
        self.feature = feature
        self.stat = stat
        self.next = None


class Tagger:
    """fugashi-backed stand-in for ``MeCab.Tagger``."""

    def __init__(self, argstr: str = ""):
        m = re.search(r'-d\s+("[^"]*"|\'[^\']*\'|\S+)', argstr or "")
        if not m:
            raise RuntimeError("mecab_compat.Tagger: no -d dictionary path in %r" % argstr)
        dicdir = m.group(1).strip("\"'")
        mecabrc = os.environ.get("UTAER_MECABRC", "")
        argstr = '-d "%s"' % dicdir
        if mecabrc:
            argstr += ' -r "%s"' % mecabrc
        try:
            self._tagger = fugashi.Tagger(argstr)
        except Exception as exc:
            raise RuntimeError("fugashi init failed (dic=%s rc=%s): %s" % (dicdir, mecabrc, exc)) from exc
        self._dicdir = dicdir

    def parseToNode(self, text: str):
        head = tail = None
        for fn in self._tagger(text):
            raw = getattr(fn, "feature_raw", None)
            if raw is None:
                raw = str(fn.feature)
            stat = _UNK_NODE if getattr(fn, "is_unk", False) else _NOR_NODE
            if hasattr(fn, "stat") and getattr(fn, "stat", None) in (0, 1):
                stat = int(fn.stat)
            node = _Node(fn.surface or "", raw or "", stat)
            if head is None:
                head = tail = node
            else:
                tail.next = node
                tail = node
        return head

    def parse(self, text: str) -> str:
        return self._tagger.parse(text)

    def dictionary_info(self):
        return _DictionaryInfo(os.path.join(self._dicdir, "sys.dic"))
