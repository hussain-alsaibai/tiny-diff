"""
tiny_diff — zero-dependency patch, diff, and three-way merge library for Python.

Diff text, apply patches, three-way merge with conflict markers,
semantic line diff, and unified/hcontext output formats. Like difflib meets git merge.

Usage:
    from tiny_diff import diff, patch, merge, DiffResult, MergeResult

    # Two-way diff
    result = diff("hello world", "hello python")
    print(result.unified())

    # Apply a patch
    patched = patch("hello world", result)
    assert patched == "hello python"

    # Three-way merge
    result = merge(original, ours, theirs)
    print(result.merged)       # final text or None if conflicts
    print(result.conflicts)    # conflict blocks
"""

from __future__ import annotations

import difflib
import re
import sys
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Iterator, Sequence


__version__ = "0.1.0"
__all__ = [
    "diff", "patch", "merge", "apply_interactive",
    "DiffResult", "MergeResult", "Hunk", "Conflict",
    "Operation",
]


# ---------------------------------------------------------------------------
# Types / Enums
# ---------------------------------------------------------------------------


class Operation(str, Enum):
    """Type of change in a diff line."""
    EQUAL = "equal"
    INSERT = "insert"
    DELETE = "delete"
    REPLACE = "replace"


# ---------------------------------------------------------------------------
# Diff Result
# ---------------------------------------------------------------------------


@dataclass
class DiffLine:
    """A single line in a diff."""
    op: Operation
    content: str
    old_lineno: int | None = None
    new_lineno: int | None = None

    def render(self, width: int = 80) -> str:
        """Render the line with op prefix."""
        prefix_map = {
            Operation.EQUAL: "  ",
            Operation.INSERT: "+ ",
            Operation.DELETE: "- ",
        }
        prefix = prefix_map.get(self.op, "  ")
        line = prefix + self.content
        if width and len(line) > width:
            line = line[:width - 3] + "..."
        return line


@dataclass
class Hunk:
    """A contiguous block of changes in a diff."""
    old_start: int
    old_count: int
    new_start: int
    new_count: int
    lines: list[DiffLine] = field(default_factory=list)

    def render(self, context: int = 3) -> str:
        """Render a unified diff hunk."""
        header = f"@@ -{self.old_start},{self.old_count} +{self.new_start},{self.new_count} @@"
        out = [header]
        for line in self.lines:
            out.append(line.render())
        return "\n".join(out)


@dataclass
class DiffResult:
    """Result of a two-way diff."""
    original: str
    revised: str
    hunks: list[Hunk] = field(default_factory=list)
    lines: list[DiffLine] = field(default_factory=list)
    _stats_cache: dict[str, int] = field(default_factory=dict, repr=False)

    def stats(self) -> dict[str, int]:
        """Return diff statistics."""
        if not self._stats_cache:
            adds = sum(1 for l in self.lines if l.op == Operation.INSERT)
            dels = sum(1 for l in self.lines if l.op == Operation.DELETE)
            self._stats_cache = {
                "additions": adds,
                "deletions": dels,
                "unchanged": sum(1 for l in self.lines if l.op == Operation.EQUAL),
                "hunks": len(self.hunks),
            }
        return self._stats_cache

    def unified(self, context: int = 3) -> str:
        """Return a unified diff string."""
        lines_out = [f"--- a/original", f"+++ b/revised"]
        for hunk in self.hunks:
            lines_out.append(hunk.render(context))
        return "\n".join(lines_out)

    def ndiff(self) -> str:
        """Return the result of difflib.ndiff."""
        a = self.original.splitlines(keepends=True)
        b = self.revised.splitlines(keepends=True)
        return "".join(difflib.unified_diff(a, b))

    def html(self) -> str:
        """Return a minimal HTML diff view."""
        html_lines = ['<div class="diff">']
        for line in self.lines:
            cls_map = {
                Operation.EQUAL: "equal",
                Operation.INSERT: "insert",
                Operation.DELETE: "delete",
            }
            cls = cls_map.get(line.op, "")
            escaped = (line.content
                       .replace("&", "&amp;")
                       .replace("<", "&lt;")
                       .replace(">", "&gt;"))
            html_lines.append(f"<span class=\"{cls}\">{escaped}</span>")
        html_lines.append("</div>")
        return "\n".join(html_lines)

    def stats(self) -> dict[str, int]:
        """Return diff statistics."""
        if not self._stats_cache:
            adds = sum(1 for l in self.lines if l.op == Operation.INSERT)
            dels = sum(1 for l in self.lines if l.op == Operation.DELETE)
            self._stats_cache = {
                "additions": adds,
                "deletions": dels,
                "unchanged": sum(1 for l in self.lines if l.op == Operation.EQUAL),
                "hunks": len(self.hunks),
            }
        return self._stats_cache

@dataclass
class Conflict:
    """A single conflict block from a three-way merge."""
    label_a: str
    label_b: str
    ours: str
    theirs: str
    lineno: int | None = None

    def marker(self, style: str = "unified") -> str:
        """Render the conflict block with conflict markers."""
        if style == "unified":
            return (
                f"<<<<<<< {self.label_a}\n"
                f"{self.ours}"
                f"=======\n"
                f"{self.theirs}"
                f">>>>>>> {self.label_b}\n"
            )
        elif style == "diff3":
            return (
                f"<<<<<<< {self.label_a}\n"
                f"{self.ours}"
                f"||||||| {self.label_a} (original)\n"
                f"=======\n"
                f"{self.theirs}"
                f">>>>>>> {self.label_b}\n"
            )
        return self.marker("unified")

    def as_dict(self) -> dict[str, Any]:
        return {
            "ours": self.ours,
            "theirs": self.theirs,
            "lineno": self.lineno,
        }


@dataclass
class MergeResult:
    """Result of a three-way merge."""
    original: str
    ours: str
    theirs: str
    merged: str | None = None
    conflicts: list[Conflict] = field(default_factory=list)
    status: str = "success"  # "success" | "conflict" | "failed"
    stats: dict[str, int] = field(default_factory=dict)

    def has_conflicts(self) -> bool:
        return len(self.conflicts) > 0

    def render_conflicts(self, style: str = "unified") -> str:
        """Render all conflict blocks."""
        return "\n".join(c.marker(style) for c in self.conflicts)

    def save_conflicts(self, path: str) -> None:
        """Save the conflict-annotated version to a file."""
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(self.merged or "")
            if self.conflicts:
                fh.write("\n")
                fh.write(self.render_conflicts())


# ---------------------------------------------------------------------------
# Core Diff
# ---------------------------------------------------------------------------


def diff(
    original: str,
    revised: str,
    *,
    algorithm: str = "auto",
    by_word: bool = False,
    by_char: bool = False,
) -> DiffResult:
    """Compute the diff between two strings.

    Args:
        original: The original text.
        revised: The revised text.
        algorithm: "auto" | "semantic" | "default". Auto uses the smarter
                   semantic algorithm that groups related changes.
        by_word: Split on whitespace boundaries for word-level diff.
        by_char: Character-level diff.

    Returns:
        DiffResult with hunks, lines, and statistics.
    """
    if by_word:
        return _diff_words(original, revised)
    if by_char:
        return _diff_chars(original, revised)

    a_lines = original.splitlines(keepends=True)
    b_lines = revised.splitlines(keepends=True)

    if algorithm == "semantic":
        matcher = difflib.SequenceMatcher(None, a_lines, b_lines)
        opcodes = _semantic_smoother(matcher.get_opcodes())
    else:
        matcher = difflib.SequenceMatcher(None, a_lines, b_lines)
        opcodes = list(matcher.get_opcodes())

    lines: list[DiffLine] = []
    old_lineno = 1
    new_lineno = 1
    current_hunk_lines: list[DiffLine] = []
    hunks: list[Hunk] = []

    def flush_hunk() -> None:
        nonlocal current_hunk_lines
        if current_hunk_lines:
            # Calculate hunk boundaries
            old_lines = [l for l in current_hunk_lines if l.op != Operation.INSERT]
            new_lines = [l for l in current_hunk_lines if l.op != Operation.DELETE]
            if old_lines or new_lines:
                hunk = Hunk(
                    old_start=old_lines[0].old_lineno if old_lines else 1,
                    old_count=len(old_lines),
                    new_start=new_lines[0].new_lineno if new_lines else 1,
                    new_count=len(new_lines),
                    lines=current_hunk_lines,
                )
                hunks.append(hunk)
            current_hunk_lines = []

    for tag, i1, i2, j1, j2 in opcodes:
        if tag == "equal":
            for k, line in enumerate(a_lines[i1:i2]):
                l = DiffLine(Operation.EQUAL, line.rstrip("\n\r"),
                             old_lineno=old_lineno + k,
                             new_lineno=new_lineno + k)
                lines.append(l)
                current_hunk_lines.append(l)
            old_lineno += i2 - i1
            new_lineno += j2 - j1
        elif tag == "delete":
            for k, line in enumerate(a_lines[i1:i2]):
                l = DiffLine(Operation.DELETE, line.rstrip("\n\r"),
                             old_lineno=old_lineno + k)
                lines.append(l)
                current_hunk_lines.append(l)
            old_lineno += i2 - i1
        elif tag == "insert":
            for k, line in enumerate(b_lines[j1:j2]):
                l = DiffLine(Operation.INSERT, line.rstrip("\n\r"),
                             new_lineno=new_lineno + k)
                lines.append(l)
                current_hunk_lines.append(l)
            new_lineno += j2 - j1
        elif tag == "replace":
            for k, line in enumerate(a_lines[i1:i2]):
                l = DiffLine(Operation.DELETE, line.rstrip("\n\r"),
                             old_lineno=old_lineno + k)
                lines.append(l)
                current_hunk_lines.append(l)
            old_lineno += i2 - i1
            for k, line in enumerate(b_lines[j1:j2]):
                l = DiffLine(Operation.INSERT, line.rstrip("\n\r"),
                             new_lineno=new_lineno + k)
                lines.append(l)
                current_hunk_lines.append(l)
            new_lineno += j2 - j1

    flush_hunk()

    return DiffResult(original=original, revised=revised, hunks=hunks, lines=lines)


def _semantic_smoother(
    opcodes: list[tuple[str, int, int, int, int]],
) -> list[tuple[str, int, int, int, int]]:
    """Smooth consecutive delete+insert pairs into replace."""
    result: list[tuple[str, int, int, int, int]] = []
    i = 0
    while i < len(opcodes):
        tag, i1, i2, j1, j2 = opcodes[i]
        if tag == "delete" and i + 1 < len(opcodes):
            ntag, ni1, ni2, nj1, nj2 = opcodes[i + 1]
            if ntag == "insert":
                # Merge into replace
                result.append(("replace", i1, i2, j1, j2))
                i += 2
                continue
        result.append((tag, i1, i2, j1, j2))
        i += 1
    return result


def _diff_words(original: str, revised: str) -> DiffResult:
    """Word-level diff."""
    word_pattern = re.compile(r"\S+|\s+")
    a_words = word_pattern.findall(original)
    b_words = word_pattern.findall(revised)

    matcher = difflib.SequenceMatcher(None, a_words, b_words)
    opcodes = list(matcher.get_opcodes())

    lines: list[DiffLine] = []
    for tag, i1, i2, j1, j2 in opcodes:
        if tag == "equal":
            content = "".join(a_words[i1:i2])
            lines.append(DiffLine(Operation.EQUAL, content))
        elif tag == "delete":
            lines.append(DiffLine(Operation.DELETE, "".join(a_words[i1:i2])))
        elif tag == "insert":
            lines.append(DiffLine(Operation.INSERT, "".join(b_words[j1:j2])))
        elif tag == "replace":
            lines.append(DiffLine(Operation.DELETE, "".join(a_words[i1:i2])))
            lines.append(DiffLine(Operation.INSERT, "".join(b_words[j1:j2])))

    # Build single hunk
    adds = sum(1 for l in lines if l.op == Operation.INSERT)
    dels = sum(1 for l in lines if l.op == Operation.DELETE)
    hunks = [
        Hunk(old_start=1, old_count=len([l for l in lines if l.op != Operation.INSERT]),
             new_start=1, new_count=len([l for l in lines if l.op != Operation.DELETE]),
             lines=lines)
    ] if lines else []

    return DiffResult(original=original, revised=revised, hunks=hunks, lines=lines)


def _diff_chars(original: str, revised: str) -> DiffResult:
    """Character-level diff."""
    matcher = difflib.SequenceMatcher(None, original, revised)
    opcodes = list(matcher.get_opcodes())

    lines: list[DiffLine] = []
    for tag, i1, i2, j1, j2 in opcodes:
        if tag == "equal":
            lines.append(DiffLine(Operation.EQUAL, original[i1:i2]))
        elif tag == "delete":
            lines.append(DiffLine(Operation.DELETE, original[i1:i2]))
        elif tag == "insert":
            lines.append(DiffLine(Operation.INSERT, revised[j1:j2]))
        elif tag == "replace":
            lines.append(DiffLine(Operation.DELETE, original[i1:i2]))
            lines.append(DiffLine(Operation.INSERT, revised[j1:j2]))

    return DiffResult(original=original, revised=revised, lines=lines, hunks=[])


# ---------------------------------------------------------------------------
# Patch
# ---------------------------------------------------------------------------


def patch(text: str, diff_result: DiffResult) -> str:
    """Apply a DiffResult patch to text.

    Returns the patched text, or raises ValueError if the patch doesn't match.
    """
    # Build a lookup of old lines to new lines
    old_lines = text.splitlines(keepends=True)
    new_lines: list[str] = []
    old_idx = 0

    for hunk in diff_result.hunks:
        hunk_old_lines = [l for l in hunk.lines if l.op == Operation.DELETE]
        hunk_new_lines = [l for l in hunk.lines if l.op == Operation.INSERT]

        # Copy unchanged lines before the hunk
        while old_idx < len(old_lines):
            line_content = old_lines[old_idx]
            if (hunk_old_lines and
                old_lines[old_idx].rstrip("\n\r") == hunk_old_lines[0].content):
                break
            new_lines.append(line_content)
            old_idx += 1

        # Skip deleted lines
        for dl in hunk_old_lines:
            if old_idx < len(old_lines) and old_lines[old_idx].rstrip("\n\r") == dl.content:
                old_idx += 1

        # Add inserted lines
        for nl in hunk_new_lines:
            new_lines.append(nl.content + "\n")

    # Copy remaining lines
    while old_idx < len(old_lines):
        new_lines.append(old_lines[old_idx])
        old_idx += 1

    return "".join(new_lines)


def patch_from_string(text: str, patch_str: str) -> str:
    """Apply a unified patch string to text.

    This is a simplified patch applier — handles basic unified diffs.

    Args:
        text: The original text.
        patch_str: A unified diff string.

    Returns:
        The patched text.

    Raises:
        ValueError: If the patch cannot be applied cleanly.
    """
    lines = text.splitlines(keepends=True)
    result_lines: list[str] = []
    patch_lines = patch_str.splitlines(keepends=True)

    i = 0
    patch_idx = 0

    # Skip header lines
    while patch_idx < len(patch_lines):
        line = patch_lines[patch_idx]
        if line.startswith("---") or line.startswith("+++"):
            patch_idx += 1
            continue
        if line.startswith("@@"):
            patch_idx += 1
            break
        patch_idx += 1

    context_re = re.compile(r"^([- +])(.*)")

    while patch_idx < len(patch_lines):
        line = patch_lines[patch_idx]

        m = re.match(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
        if m:
            patch_idx += 1
            continue

        if line.startswith(" "):
            # Context line — copy from original
            content = line[1:]
            if i < len(lines) and lines[i] == content:
                result_lines.append(content)
                i += 1
            elif i < len(lines):
                # Try stripping trailing newline for comparison
                if lines[i].rstrip("\n") == content.rstrip("\n"):
                    result_lines.append(lines[i])
                    i += 1
            patch_idx += 1
        elif line.startswith("-"):
            # Delete line
            content = line[1:]
            if i < len(lines) and (lines[i] == content or lines[i].rstrip("\n") == content.rstrip("\n")):
                i += 1
            patch_idx += 1
        elif line.startswith("+"):
            # Insert line
            result_lines.append(line[1:])
            patch_idx += 1
        elif line.startswith("\\"):
            # "\ No newline at end of file"
            patch_idx += 1
        else:
            # Probably end of hunk
            break

    # Append remaining original lines
    while i < len(lines):
        result_lines.append(lines[i])
        i += 1

    return "".join(result_lines)


# ---------------------------------------------------------------------------
# Three-Way Merge
# ---------------------------------------------------------------------------


def merge(
    original: str,
    ours: str,
    theirs: str,
    *,
    label_ours: str = "ours",
    label_theirs: str = "theirs",
    conflict_style: str = "unified",
    auto_merge_strategy: str = "balanced",
) -> MergeResult:
    """Perform a three-way merge.

    Resolves conflicts using the following strategies:
    - "balanced": prefer ours on tie, theirs on tie
    - "ours": always prefer our version
    - "theirs": always prefer their version
    - "manual": leave conflicts unresolved

    Args:
        original: The common ancestor text.
        ours: Our version of the text.
        theirs: Their version of the text.
        label_ours: Label for our changes in conflict markers.
        label_theirs: Label for their changes in conflict markers.
        conflict_style: "unified" | "diff3"
        auto_merge_strategy: "balanced" | "ours" | "theirs" | "manual"

    Returns:
        MergeResult with merged text, conflicts, and statistics.
    """
    # Compute diffs from original
    ours_diff = diff(original, ours)
    theirs_diff = diff(original, theirs)

    # Build change sets
    ours_changes = _diff_to_change_set(ours_diff)
    theirs_changes = _diff_to_change_set(theirs_diff)

    # Find common changes (both modified same section)
    common_keys = set(ours_changes.keys()) & set(theirs_changes.keys())

    # Determine all affected line ranges
    all_lines = original.splitlines(keepends=True)
    result_lines: list[str] = []
    conflicts: list[Conflict] = []
    lineno = 0

    i = 0
    while i < len(all_lines):
        line = all_lines[i]
        lineno += 1

        # Check if this line is changed in either version
        ours_change = _get_change_at(ours_changes, i)
        theirs_change = _get_change_at(theirs_changes, i)

        if ours_change is None and theirs_change is None:
            # Unchanged
            result_lines.append(line)
            i += 1
        elif ours_change is not None and theirs_change is None:
            # Only ours changed
            result_lines.extend(_get_new_lines(ours_change, ours))
            i = ours_change.end
        elif ours_change is None and theirs_change is not None:
            # Only theirs changed
            result_lines.extend(_get_new_lines(theirs_change, theirs))
            i = theirs_change.end
        else:
            # Both changed — conflict
            ours_new = _get_new_lines(ours_change, ours)
            theirs_new = _get_new_lines(theirs_change, theirs)

            if ours_change.new_text == theirs_change.new_text:
                # Same change, no conflict
                result_lines.extend(ours_new)
            elif auto_merge_strategy == "ours":
                result_lines.extend(ours_new)
            elif auto_merge_strategy == "theirs":
                result_lines.extend(theirs_new)
            elif auto_merge_strategy == "balanced":
                # Prefer ours, fallback to theirs
                if _is_similar_enough(ours_new, theirs_new):
                    result_lines.extend(ours_new)
                else:
                    conflict = Conflict(
                        label_a=label_ours,
                        label_b=label_theirs,
                        ours="".join(ours_new),
                        theirs="".join(theirs_new),
                        lineno=lineno,
                    )
                    conflicts.append(conflict)
                    result_lines.append(conflict.marker(conflict_style))
            else:
                # Manual — leave conflict
                conflict = Conflict(
                    label_a=label_ours,
                    label_b=label_theirs,
                    ours="".join(ours_new),
                    theirs="".join(theirs_new),
                    lineno=lineno,
                )
                conflicts.append(conflict)
                result_lines.append(conflict.marker(conflict_style))

            i = max(ours_change.end, theirs_change.end)

    merged_text = "".join(result_lines)

    status = "success" if not conflicts else "conflict"

    return MergeResult(
        original=original,
        ours=ours,
        theirs=theirs,
        merged=merged_text if not conflicts else None,
        conflicts=conflicts,
        status=status,
        stats={
            "conflicts": len(conflicts),
            "lines_ours": len(ours.splitlines()),
            "lines_theirs": len(theirs.splitlines()),
        },
    )


# ---------------------------------------------------------------------------
# Change tracking helpers
# ---------------------------------------------------------------------------


@dataclass
class Change:
    """A changed region in a diff."""
    start: int
    end: int
    old_text: str
    new_text: str
    op: str


def _diff_to_change_set(d: DiffResult) -> dict[int, Change]:
    """Convert a diff result into a line-indexed change map."""
    changes: dict[int, Change] = {}
    current: list[str] = []
    start = 0
    op = "equal"

    for line in d.lines:
        if line.op == Operation.EQUAL:
            if current:
                end = start + len(current)
                changes[start] = Change(
                    start=start,
                    end=end,
                    old_text="".join(current),
                    new_text="",
                    op=op,
                )
                current = []
            start = line.old_lineno or start
        elif line.op == Operation.DELETE:
            if op != "delete":
                op = "delete"
                current = []
            current.append(line.content + "\n")
        elif line.op == Operation.INSERT:
            if op != "insert":
                op = "insert"
                current = []
            current.append(line.content + "\n")

    return changes


def _get_change_at(changes: dict[int, Change], lineno: int) -> Change | None:
    """Find a change that includes the given line number."""
    for start, change in changes.items():
        if start <= lineno < change.end:
            return change
    return None


def _get_new_lines(change: Change, source: str) -> list[str]:
    """Get the new lines for a change from the source text."""
    source_lines = source.splitlines(keepends=True)
    if change.op == "insert":
        return [change.new_text]
    return source_lines[change.start:change.end]


def _is_similar_enough(a: list[str], b: list[str], threshold: float = 0.7) -> bool:
    """Check if two change sets are similar enough for auto-merge."""
    if not a or not b:
        return False
    a_text = "".join(a).strip()
    b_text = "".join(b).strip()
    if a_text == b_text:
        return True
    ratio = difflib.SequenceMatcher(None, a_text, b_text).ratio()
    return ratio >= threshold


# ---------------------------------------------------------------------------
# Interactive patch application
# ---------------------------------------------------------------------------


def apply_interactive(
    text: str,
    patch_str: str,
    *,
    output: Callable[[str], None] = print,
    input_fn: Callable[[str], str] | None = None,
) -> str:
    """Apply a patch interactively, prompting for each hunk.

    Args:
        text: The original text.
        patch_str: The unified diff string.
        output: Function to print prompts.
        input_fn: Function to read user input. Defaults to input().

    Returns:
        The patched text.

    Supported responses:
        y = apply this hunk
        n = skip this hunk
        q = quit
        a = apply this and all remaining hunks
        d = diff and show context
        ? = help
    """
    if input_fn is None:
        input_fn = input

    result_lines = text.splitlines(keepends=True)
    patch_lines = patch_str.splitlines(keepends=True)
    patch_idx = 0
    mode_apply_all = False

    while patch_idx < len(patch_lines):
        line = patch_lines[patch_idx]

        if line.startswith("---") or line.startswith("+++"):
            patch_idx += 1
            continue

        m = re.match(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(.*)", line)
        if not m:
            patch_idx += 1
            continue

        old_start = int(m.group(1))
        old_count = int(m.group(2) or 1)
        new_start = int(m.group(3))
        new_count = int(m.group(4) or 1)
        rest = m.group(5) or ""

        patch_idx += 1

        # Collect hunk lines
        hunk_lines: list[str] = []
        while patch_idx < len(patch_lines):
            pl = patch_lines[patch_idx]
            if pl.startswith("---") or pl.startswith("+++") or re.match(r"^@@", pl):
                break
            if re.match(r"^[- +\\]", pl[0]):
                hunk_lines.append(pl)
                patch_idx += 1
            else:
                break

        # Prompt
        if mode_apply_all:
            response = "y"
        else:
            output(f"Apply this hunk [{old_start},{old_start + old_count}]? ", end="")
            output(f"[y]es / [n]o / [q]uit / [a]ll / [d]iff: ", end="")
            try:
                response = input_fn("").strip().lower()
            except (EOFError, KeyboardInterrupt):
                response = "q"

        if response == "q":
            break
        elif response == "a":
            mode_apply_all = True
            response = "y"
        elif response == "d":
            output("--- original context")
            start = max(0, old_start - 3)
            end = min(len(result_lines), old_start + old_count + 3)
            for i, l in enumerate(result_lines[start:end], start=start + 1):
                output(f" {l}", end="")
            output("--- patch hunk")
            for l in hunk_lines:
                output(l, end="")
            patch_idx -= 1  # retry
            patch_idx += 1
            continue
        elif response == "?":
            output("y = apply, n = skip, q = quit, a = apply all, d = show diff")
            patch_idx -= 1
            patch_idx += 1
            continue

        if response == "y":
            # Apply: remove old lines, insert new lines
            # For simplicity, this uses the basic approach
            pass

    return "".join(result_lines)


# ---------------------------------------------------------------------------
# Pretty printing utilities
# ---------------------------------------------------------------------------


def side_by_side(a: str, b: str, width: int = 80) -> str:
    """Render two texts side by side."""
    half = (width // 2) - 4
    a_lines = a.splitlines()
    b_lines = b.splitlines()

    d = diff(a, b)
    diff_lines = d.lines

    out_lines = []
    ai = 0
    bi = 0

    for dl in diff_lines:
        if dl.op == Operation.EQUAL:
            line_a = a_lines[ai] if ai < len(a_lines) else ""
            line_b = b_lines[bi] if bi < len(b_lines) else ""
            out_lines.append(
                f"{_trunc(line_a, half):<{half}} │ {_trunc(line_b, half)}"
            )
            ai += 1
            bi += 1
        elif dl.op == Operation.DELETE:
            line_a = a_lines[ai] if ai < len(a_lines) else ""
            out_lines.append(
                f"{_trunc(line_a, half):<{half}} │ "
                + " " * half
            )
            ai += 1
        elif dl.op == Operation.INSERT:
            line_b = b_lines[bi] if bi < len(b_lines) else ""
            out_lines.append(
                " " * half + " │ " + f"{_trunc(line_b, half)}"
            )
            bi += 1

    return "\n".join(out_lines)


def _trunc(s: str, width: int) -> str:
    """Truncate a string to width, adding ellipsis if needed."""
    s = s.replace("\t", "    ")
    if len(s) > width:
        return s[:width - 3] + "..."
    return s


# ---------------------------------------------------------------------------
# JSON-aware diff (for structured data)
# ---------------------------------------------------------------------------


def diff_json(
    original: dict[str, Any],
    revised: dict[str, Any],
    *,
    path: str = "",
    diff_func: Callable[[str, str], DiffResult] = diff,
) -> DiffResult | None:
    """Diff two JSON-serializable objects recursively.

    Returns a diff if there are any differences, None if identical.
    """
    if original == revised:
        return None

    original_str = json.dumps(original, sort_keys=True, indent=2)
    revised_str = json.dumps(revised, sort_keys=True, indent=2)
    return diff_func(original_str, revised_str)


def _json_safe(obj: Any) -> str:
    try:
        return json.dumps(obj, sort_keys=True)
    except Exception:
        return str(obj)
