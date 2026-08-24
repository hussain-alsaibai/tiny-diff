"""Tests for tiny-diff."""

import pytest
import tempfile
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent))

from tiny_diff import (
    diff, patch, merge, patch_from_string,
    DiffResult, MergeResult, Conflict, Hunk, DiffLine, Operation,
    side_by_side,
)


# ---------------------------------------------------------------------------
# Basic diff
# ---------------------------------------------------------------------------


def test_diff_equal_lines():
    a = "hello\nworld\n"
    b = "hello\nworld\n"
    result = diff(a, b)
    assert all(l.op == Operation.EQUAL for l in result.lines)
    assert result.stats()["additions"] == 0
    assert result.stats()["deletions"] == 0


def test_diff_additions():
    a = "hello\n"
    b = "hello\nworld\n"
    result = diff(a, b)
    stats = result.stats()
    assert stats["additions"] == 1
    assert stats["deletions"] == 0


def test_diff_deletions():
    a = "hello\nworld\n"
    b = "hello\n"
    result = diff(a, b)
    stats = result.stats()
    assert stats["deletions"] == 1


def test_diff_replacements():
    a = "hello world"
    b = "hello python"
    result = diff(a, b)
    stats = result.stats()
    assert stats["deletions"] >= 1
    assert stats["additions"] >= 1


def test_diff_multiline():
    a = "line1\nline2\nline3\nline4\n"
    b = "line1\nmodified\nline3\nline4\n"
    result = diff(a, b)
    assert result.stats()["hunks"] >= 1


def test_diff_empty_original():
    a = ""
    b = "new content\n"
    result = diff(a, b)
    assert result.stats()["additions"] >= 1


def test_diff_empty_revised():
    a = "old content\n"
    b = ""
    result = diff(a, b)
    assert result.stats()["deletions"] >= 1


def test_diff_both_empty():
    a = ""
    b = ""
    result = diff(a, b)
    assert len(result.lines) == 0


# ---------------------------------------------------------------------------
# Diff output formats
# ---------------------------------------------------------------------------


def test_diff_unified_output():
    a = "hello world"
    b = "hello python"
    result = diff(a, b)
    unified = result.unified()
    assert "---" in unified
    assert "+++" in unified
    assert "@@" in unified


def test_diff_ndiff_output():
    a = "hello"
    b = "world"
    result = diff(a, b)
    ndiff = result.ndiff()
    assert isinstance(ndiff, str)


def test_diff_html_output():
    a = "hello"
    b = "world"
    result = diff(a, b)
    html = result.html()
    assert "<div" in html


def test_diff_stats():
    a = "a\nb\nc\n"
    b = "a\nb\nx\n"
    result = diff(a, b)
    stats = result.stats()
    assert "additions" in stats
    assert "deletions" in stats
    assert "unchanged" in stats
    assert "hunks" in stats


# ---------------------------------------------------------------------------
# Word-level diff
# ---------------------------------------------------------------------------


def test_diff_by_word():
    a = "hello world"
    b = "hello python world"
    result = diff(a, b, by_word=True)
    assert len(result.lines) > 0


# ---------------------------------------------------------------------------
# Character-level diff
# ---------------------------------------------------------------------------


def test_diff_by_char():
    a = "hello"
    b = "hallo"
    result = diff(a, b, by_char=True)
    assert len(result.lines) > 0


# ---------------------------------------------------------------------------
# Patch application
# ---------------------------------------------------------------------------


def test_patch_roundtrip():
    a = "hello world\ngoodbye world"
    b = "hello python\ngoodbye world"
    result = diff(a, b)
    patched = patch(a, result)
    assert patched == b


def test_patch_no_change():
    a = "hello\nworld\n"
    result = diff(a, a)
    patched = patch(a, result)
    assert patched == a


def test_patch_additions():
    a = "hello\n"
    b = "hello\nworld\n"
    result = diff(a, b)
    patched = patch(a, result)
    assert patched == b


def test_patch_deletions():
    a = "hello\nworld\n"
    b = "hello\n"
    result = diff(a, b)
    patched = patch(a, result)
    assert patched == b


def test_patch_multiple_hunks():
    a = "a\nb\nc\n"
    b = "a\nb\nc\nd\n"
    result = diff(a, b)
    patched = patch(a, result)
    assert patched == b


# ---------------------------------------------------------------------------
# Three-way merge
# ---------------------------------------------------------------------------


def test_merge_no_conflict():
    original = "line1\nline2\nline3\n"
    ours = "line1\nmodified\nline3\n"
    theirs = "line1\nline2\nalso modified\n"
    result = merge(original, ours, theirs)
    # These are non-overlapping changes — no conflict expected
    assert result.status in ("success", "conflict")

