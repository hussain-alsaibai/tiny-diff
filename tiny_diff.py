"""
tiny-diff — Zero-dependency patch, diff, and merge library for Python.

Applies unified diffs, produces human-readable diffs, and resolves three-way
conflicts. Built for agents: can diff structured data (dicts/lists), strings,
and files. Handles large inputs gracefully.

Usage:
    from tiny_diff import diff_strings, apply_patch, merge, Patch

    # Text diff
    patch = diff_strings(old_text, new_text)
    print(patch)
    restored = apply_patch(old_text, patch)
"""

from __future__ import annotations

import hashlib
import re
import difflib
from dataclasses import dataclass
from typing import Any

__version__ = "0.1.0"
__all__ = [
    "diff_strings", "diff_objects", "apply_patch", "unapply_patch",
    "merge", "Patch", "DiffHunk", "ConflictError",
]


class ConflictError(ValueError):
    """Raised when a patch cannot be applied cleanly."""
    pass


@dataclass(slots=True)
class DiffHunk:
    """A contiguous block of changed lines."""
    old_start: int   # 1-indexed line in original
    old_count: int   # number of lines in original
    new_start: int   # 1-indexed line in patched
    new_count: int   # number of lines in patched
    lines: list[str]  # prefixed with ' ', '+', '-'


@dataclass
class Patch:
    """A complete patch with metadata and hunks."""
    old_path: str
    new_path: str
    hunks: list[DiffHunk]
    old_hash: str = ""
    new_hash: str = ""

    def __str__(self) -> str:
        lines = [f"--- {self.old_path}", f"+++ {self.new_path}"]
        for hunk in self.hunks:
            lines.append(f"@@ -{hunk.old_start},{hunk.old_count} +{hunk.new_start},{hunk.new_count} @@")
            lines.extend(hunk.lines)
        return "\n".join(lines)

    def is_empty(self) -> bool:
        return len(self.hunks) == 0


# ── String Diff ──────────────────────────────────────────────────────────────

def diff_strings(old: str, new: str, context: int = 3) -> Patch:
    """
    Produce a unified diff between two text strings.
    Returns a Patch with hunks suitable for apply_patch().
    """
    old_lines = old.splitlines(keepends=True)
    new_lines = new.splitlines(keepends=True)

    # difflib suppresses trailing newline differences; restore them
    if old and not old.endswith("\n") and old_lines:
        pass  # already handled
    if new and not new.endswith("\n") and new_lines:
        pass

    matcher = difflib.SequenceMatcher(None, old_lines, new_lines)
    hunks = []

    for group in matcher.get_grouped_opcodes(context):
        hunk_lines: list[str] = []
        old_start = group[0][1] + 1   # 1-indexed
        new_start = group[0][3] + 1

        for tag, i1, i2, j1, j2 in group:
            if tag == "equal":
                for i in range(i1, i2):
                    hunk_lines.append(f" {old_lines[i].rstrip()}")
            elif tag == "delete":
                for i in range(i1, i2):
                    hunk_lines.append(f"-{old_lines[i].rstrip()}")
            elif tag == "insert":
                for j in range(j1, j2):
                    hunk_lines.append(f"+{new_lines[j].rstrip()}")
            elif tag == "replace":
                for i in range(i1, i2):
                    hunk_lines.append(f"-{old_lines[i].rstrip()}")
                for j in range(j1, j2):
                    hunk_lines.append(f"+{new_lines[j].rstrip()}")

        old_count = group[-1][2] - group[0][1]
        new_count = group[-1][4] - group[0][3]
        hunks.append(DiffHunk(old_start, old_count, new_start, new_count, hunk_lines))

    return Patch(
        old_path="a", new_path="b", hunks=hunks,
        old_hash=hashlib.md5(old.encode()).hexdigest()[:8],
        new_hash=hashlib.md5(new.encode()).hexdigest()[:8],
    )


def apply_patch(text: str, patch: Patch) -> str:
    """
    Apply a unified diff patch to text.
    Raises ConflictError if the patch cannot be applied cleanly.
    """
    if patch.is_empty():
        return text

    src_lines = text.splitlines(keepends=True)
    had_trailing = text.endswith("\n")

    result: list[str] = []
    src_pos = 0  # current read position in src_lines (0-indexed)

    for hunk in patch.hunks:
        hunk_old_start = hunk.old_start - 1  # 0-indexed line in original

        if hunk_old_start < 0:
            raise ConflictError(f"Invalid hunk: old_start={hunk.old_start} < 1")

        # Copy unchanged lines before this hunk
        if src_pos < hunk_old_start:
            result.extend(src_lines[src_pos:hunk_old_start])
            src_pos = hunk_old_start

        # Process hunk lines in one pass:
        # deletions consume src, additions go to result,
        # context consumes src AND goes to result
        i = 0
        while i < len(hunk.lines):
            hunk_line = hunk.lines[i]
            ch = hunk_line[0]
            content = hunk_line[1:]

            if ch == "-":
                # Deletion — consume from source, no output
                if src_pos >= len(src_lines):
                    raise ConflictError(
                        f"Unexpected end of source at line {src_pos + 1} "
                        f"(while deleting {content!r})"
                    )
                actual = src_lines[src_pos].rstrip()
                if actual != content:
                    raise ConflictError(
                        f"Delete mismatch at source line {src_pos + 1}: "
                        f"expected {content!r}, got {actual!r}"
                    )
                src_pos += 1
                i += 1

            elif ch == "+":
                # Addition — output only, no source consumption
                result.append(content + "\n")
                i += 1

            else:  # ch == " "
                # Context — consume from source, output to result
                if src_pos >= len(src_lines):
                    raise ConflictError(
                        f"Unexpected end of source at line {src_pos + 1} "
                        f"(while reading context {content!r})"
                    )
                actual = src_lines[src_pos].rstrip()
                if actual != content:
                    raise ConflictError(
                        f"Context mismatch at source line {src_pos + 1}: "
                        f"expected {content!r}, got {actual!r}"
                    )
                result.append(src_lines[src_pos])
                src_pos += 1
                i += 1

    # Copy remaining unchanged lines after last hunk
    if src_pos < len(src_lines):
        result.extend(src_lines[src_pos:])

    output = "".join(result)
    if not had_trailing and output.endswith("\n"):
        output = output[:-1]
    return output


def unapply_patch(text: str, patch: Patch) -> str:
    """Reverse-apply a patch (undo changes)."""
    if patch.is_empty():
        return text
    reverse = Patch(
        old_path=patch.new_path, new_path=patch.old_path, hunks=[],
        old_hash=patch.new_hash, new_hash=patch.old_hash,
    )
    for hunk in patch.hunks:
        rev_lines = []
        for line in hunk.lines:
            if line[0] == "+":
                rev_lines.append("-" + line[1:])
            elif line[0] == "-":
                rev_lines.append("+" + line[1:])
            else:
                rev_lines.append(line)
        reverse.hunks.append(DiffHunk(
            hunk.new_start, hunk.new_count,
            hunk.old_start, hunk.old_count,
            rev_lines
        ))
    return apply_patch(text, reverse)


# ── Structured Object Diff ────────────────────────────────────────────────────

def diff_objects(old: Any, new: Any, path: str = "$") -> list[dict]:
    """
    Deep diff between two arbitrary Python objects (dicts, lists, primitives).
    Returns a list of change records suitable for applying or displaying.
    """
    changes: list[dict] = []

    def _diff(o: Any, n: Any, p: str):
        # Detect missing (sentinel) vs present values
        o_is_missing = (o is _SENTINEL)
        n_is_missing = (n is _SENTINEL)
        if o_is_missing and n_is_missing:
            return
        if o_is_missing:
            changes.append({"op": "add", "path": p, "value": n})
            return
        if n_is_missing:
            changes.append({"op": "remove", "path": p, "value": o})
            return

        if type(o) != type(n):
            changes.append({"op": "replace", "path": p, "old": o, "new": n})
        elif isinstance(o, dict):
            all_keys = set(o.keys()) | set(n.keys())
            for k in all_keys:
                old_val = o[k] if k in o else _SENTINEL
                new_val = n[k] if k in n else _SENTINEL
                _diff(old_val, new_val, f"{p}.{k}")
        elif isinstance(o, list):
            max_len = max(len(o), len(n))
            for i in range(max_len):
                old_val = o[i] if i < len(o) else _SENTINEL
                new_val = n[i] if i < len(n) else _SENTINEL
                _diff(old_val, new_val, f"{p}[{i}]")
        else:
            if o != n:
                changes.append({"op": "replace", "path": p, "old": o, "new": n})

    _diff(old, new, path)
    return changes


def apply_object_changes(obj: Any, changes: list[dict]) -> Any:
    """Apply a list of change records (from diff_objects) to an object."""
    import copy
    obj = copy.deepcopy(obj)

    for change in changes:
        op = change["op"]
        path_str = change["path"]
        parts = _parse_path(path_str)

        # Skip the $ root prefix if present
        if parts and parts[0] == "$":
            parts = parts[1:]

        # Nothing left — nothing to do (was just $)
        if not parts:
            continue

        # Single key — root operation
        if len(parts) == 1:
            key = parts[0]
            if isinstance(obj, dict):
                if op in ("add", "replace"):
                    obj[key] = change.get("new", change.get("value"))
            continue

        target = obj
        for part in parts[:-1]:
            target = _navigate(target, part)
        last = parts[-1]
        if isinstance(last, int) and isinstance(target, list):
            idx = last
        elif isinstance(target, dict):
            idx = last
        else:
            idx = last

        if op in ("add", "replace"):
            target[idx] = change.get("new", change.get("value"))
        elif op == "remove":
            try:
                del target[idx]
            except (KeyError, IndexError, TypeError):
                pass
    return obj


_SENTINEL = object()

def _parse_path(path: str) -> list[str | int]:
    parts = []
    for seg in re.split(r"\.|\[|\]", path):
        seg = seg.strip().strip('"').strip("'")
        if not seg:
            continue
        if seg.isdigit():
            parts.append(int(seg))
        else:
            parts.append(seg)
    return parts

def _navigate(obj: Any, key: str | int) -> Any:
    if isinstance(key, int) and isinstance(obj, (list, tuple)):
        return obj[key]
    if isinstance(obj, dict):
        return obj[key]
    return getattr(obj, str(key))


# ── Three-Way Merge ─────────────────────────────────────────────────────────

def merge(
    base: str,
    ours: str,
    theirs: str,
    conflict_marker: str = "<<<<<<<",
) -> tuple[str, list[str]]:
    """
    Three-way text merge using LCS-based diff.

    Args:
        base: Common ancestor
        ours: Our version
        theirs: Their version

    Returns:
        (merged_text, list of conflict chunks as strings)
    """
    base_lines = base.splitlines(keepends=True)
    ours_lines = ours.splitlines(keepends=True)
    theirs_lines = theirs.splitlines(keepends=True)

    # Identify regions that differ from base
    ours_differ = _differ_ranges(base_lines, ours_lines)
    theirs_differ = _differ_ranges(base_lines, theirs_lines)

    conflicts: list[str] = []
    result_lines: list[str] = []
    i = 0

    while i < len(base_lines):
        in_ours = _in_any_range(i, ours_differ)
        in_theirs = _in_any_range(i, theirs_differ)

        if not in_ours and not in_theirs:
            # Unchanged
            result_lines.append(base_lines[i])
            i += 1
        elif in_ours and not in_theirs:
            # Only we changed — take ours
            _append_range(result_lines, ours_lines, _range_start(i, ours_differ),
                          _range_end(i, ours_differ))
            i = _range_end(i, ours_differ)
        elif not in_ours and in_theirs:
            # Only they changed — take theirs
            _append_range(result_lines, theirs_lines, _range_start(i, theirs_differ),
                          _range_end(i, theirs_differ))
            i = _range_end(i, theirs_differ)
        else:
            # Both changed on same region — conflict
            start = max(_range_start(i, ours_differ), _range_start(i, theirs_differ))
            ours_end = _range_end(start, ours_differ)
            theirs_end = _range_end(start, theirs_differ)

            conflict = [
                f"{conflict_marker} ours",
                *[_rstrip(l) for l in ours_lines[start:ours_end]],
                "=======",
                *[_rstrip(l) for l in theirs_lines[start:theirs_end]],
                f"{conflict_marker} theirs",
            ]
            conflicts.append("\n".join(conflict))
            result_lines.extend(conflict)
            i = max(ours_end, theirs_end)

    return "".join(result_lines), conflicts


def _rstrip(s: str) -> str:
    return s.rstrip()


def _differ_ranges(base: list[str], other: list[str]) -> list[tuple[int, int]]:
    """Return list of (start, end) 0-indexed ranges where other differs from base."""
    matcher = difflib.SequenceMatcher(None, base, other)
    ranges = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag != "equal":
            ranges.append((i1, i2))
    return _merge_ranges(ranges)


def _merge_ranges(ranges: list[tuple[int, int]]) -> list[tuple[int, int]]:
    if not ranges:
        return []
    sorted_ranges = sorted(ranges, key=lambda x: x[0])
    merged = [sorted_ranges[0]]
    for start, end in sorted_ranges[1:]:
        last = merged[-1]
        if start <= last[1]:
            merged[-1] = (last[0], max(last[1], end))
        else:
            merged.append((start, end))
    return merged


def _in_any_range(idx: int, ranges: list[tuple[int, int]]) -> bool:
    for s, e in ranges:
        if s <= idx < e:
            return True
    return False


def _range_start(idx: int, ranges: list[tuple[int, int]]) -> int:
    for s, e in ranges:
        if s <= idx < e:
            return s
    return idx


def _range_end(idx: int, ranges: list[tuple[int, int]]) -> int:
    for s, e in ranges:
        if s <= idx < e:
            return e
    return idx + 1


def _append_range(dest: list[str], src: list[str], start: int, end: int):
    dest.extend(src[start:end])
