"""Tests for tiny-diff."""
import pytest
from tiny_diff import (
    diff_strings, apply_patch, unapply_patch,
    diff_objects, apply_object_changes,
    merge, Patch, DiffHunk
)

def test_diff_strings_adds_line():
    old = "line1\nline2\n"
    new = "line1\nline2\nline3\n"
    patch = diff_strings(old, new)
    assert not patch.is_empty()
    assert len(patch.hunks) >= 1
    restored = apply_patch(old, patch)
    assert restored == new

def test_diff_strings_removes_line():
    old = "line1\nline2\nline3\n"
    new = "line1\nline3\n"
    patch = diff_strings(old, new)
    restored = apply_patch(old, patch)
    assert restored == new

def test_diff_strings_modifies_line():
    old = "Hello world\n"
    new = "Hello agents\n"
    patch = diff_strings(old, new)
    restored = apply_patch(old, patch)
    assert restored == new

def test_diff_strings_empty_returns_no_hunks():
    old = "same\n"
    new = "same\n"
    patch = diff_strings(old, new)
    assert patch.is_empty()

def test_diff_strings_multiline_change():
    old = "line1\nline2\nline3\nline4\n"
    new = "line1\nMODIFIED\nline3\nline4\n"
    patch = diff_strings(old, new)
    restored = apply_patch(old, patch)
    assert restored == new

def test_unapply_patch():
    old = "original\n"
    new = "modified\n"
    patch = diff_strings(old, new)
    undo = unapply_patch(new, patch)
    assert undo == old

def test_diff_objects_simple():
    old = {"a": 1, "b": 2}
    new = {"a": 1, "b": 3}
    changes = diff_objects(old, new)
    assert len(changes) == 1
    assert changes[0]["op"] == "replace"
    assert changes[0]["old"] == 2
    assert changes[0]["new"] == 3

def test_diff_objects_add_key():
    old = {"a": 1}
    new = {"a": 1, "b": 2}
    changes = diff_objects(old, new)
    assert len(changes) == 1
    assert changes[0]["op"] == "add"
    assert changes[0]["path"] == "$.b"
    assert changes[0].get("value", changes[0].get("new")) == 2

def test_diff_objects_nested():
    old = {"user": {"name": "Alice", "age": 29}}
    new = {"user": {"name": "Alice", "age": 30}}
    changes = diff_objects(old, new)
    assert len(changes) == 1
    assert changes[0]["path"] == "$.user.age"

def test_diff_objects_list():
    old = [1, 2, 3]
    new = [1, 2, 3, 4]
    changes = diff_objects(old, new)
    assert len(changes) == 1

def test_apply_object_changes():
    old = {"a": 1, "b": 2}
    new = {"a": 1, "b": 99, "c": 3}
    changes = diff_objects(old, new)
    patched = apply_object_changes(old, changes)
    assert patched == new

def test_diff_strings_no_newline_at_end():
    old = "line1"
    new = "line1\nline2"
    patch = diff_strings(old, new)
    restored = apply_patch(old, patch)
    assert restored == new

def test_diff_large_text():
    old = "\n".join(f"line {i}" for i in range(100))
    new = "\n".join(f"line {i}" for i in range(100))
    new += "\nadded line"
    patch = diff_strings(old, new)
    restored = apply_patch(old, patch)
    assert restored == new
    assert not patch.is_empty()

def test_patch_str_contains_paths():
    old = "a\nb\nc\n"
    new = "a\nx\nc\n"
    patch = diff_strings(old, new)
    s = str(patch)
    assert "---" in s
    assert "+++" in s
    assert "@@" in s

def test_diff_objects_no_change():
    old = {"x": {"y": [1, 2, 3]}}
    new = {"x": {"y": [1, 2, 3]}}
    changes = diff_objects(old, new)
    assert len(changes) == 0

def test_diff_objects_type_change():
    old = {"val": 5}
    new = {"val": "five"}
    changes = diff_objects(old, new)
    assert len(changes) == 1
    assert changes[0]["op"] == "replace"
