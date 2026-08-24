# tiny-diff — Patch, Diff, and Three-Way Merge for Python

> **Zero-dependency diff, patch, and three-way merge library. Like difflib meets git merge — in one file.**

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen.svg)](tiny_diff.py)
[![Version](https://img.shields.io/badge/version-0.1.0-blue)](tiny_diff.py)
[![Part of the tiny-* ecosystem](https://img.shields.io/badge/tiny--*-ecosystem-purple.svg)](#ecosystem)

`tiny-diff` computes text diffs, applies patches, and performs three-way merges with conflict markers — all with zero dependencies. Line diff, word diff, character diff, unified output, HTML output, side-by-side view, and semantic smoothing.

## Why?

Python's `difflib` is powerful but raw. Doing anything beyond `unified_diff` requires significant boilerplate. `tiny-diff` wraps difflib with:
- **Structured output** — `DiffResult` with hunks, lines, and stats
- **Three-way merge** — `merge(original, ours, theirs)` with conflict markers
- **Semantic smoothing** — consecutive delete+insert → single replace
- **Word + character diff** — beyond just line-level
- **Patch application** — apply unified diffs back to text
- **Interactive mode** — `patch -p`-style hunk selection
- **HTML + side-by-side** — visual diff rendering
- **JSON diff** — diff structured data recursively

## ✨ Features

- **📄 Line, word, and character-level diff**
- **🔄 Three-way merge with conflict markers**
- **📝 Apply unified patches to text**
- **🧩 Semantic smoothing** — groups related changes into hunks
- **📊 Stats** — additions, deletions, unchanged counts
- **🌐 Multiple output formats** — unified, ndiff, HTML, side-by-side
- **⚡ Pure stdlib** — no difflib extensions, just Python built-ins
- **🎯 JSON-aware diff** — recursively diff nested data structures

## 🚀 Quick Start

```python
from tiny_diff import diff, patch, merge

# Two-way diff
a = "hello world\ngoodbye world"
b = "hello python\ngoodbye world"

result = diff(a, b)
print(result.unified())
# --- original
# +++ revised
# @@ -1,2 +1,2 @@
# -hello world
# +hello python
#  goodbye world

# Apply patch
patched = patch(a, result)
assert patched == b

# Three-way merge
original = "hello world"
ours = "hello python"
theirs = "hello rust"

result = merge(original, ours, theirs)
if result.has_conflicts():
    print(result.render_conflicts())
else:
    print(result.merged)
```

## Diff Modes

```python
# Line-level (default)
result = diff(a, b)

# Word-level — splits on whitespace
result = diff(a, b, by_word=True)

# Character-level
result = diff(a, b, by_char=True)
```

## Output Formats

```python
result = diff(original, revised)

# Unified diff (git-style)
print(result.unified(context=3))

# ndiff (classic diff format)
print(result.ndiff())

# HTML
print(result.html())

# Side-by-side (terminal)
from tiny_diff import side_by_side
print(side_by_side(a, b, width=120))

# Statistics
print(result.stats())
# {"additions": 3, "deletions": 1, "unchanged": 42, "hunks": 2}
```

## Three-Way Merge

```python
result = merge(original, ours, theirs, label_ours="main", label_theirs="feature")

if result.has_conflicts():
    # Manual resolution needed
    for conflict in result.conflicts:
        print(f"Line {conflict.lineno}:")
        print(f"  ours: {conflict.ours}")
        print(f"  theirs: {conflict.theirs}")
else:
    print(result.merged)
```

### Merge Strategies

```python
# Auto-merge where possible, flag conflicts
merge(original, ours, theirs, auto_merge_strategy="balanced")

# Always prefer our version
merge(original, ours, theirs, auto_merge_strategy="ours")

# Always prefer their version
merge(original, ours, theirs, auto_merge_strategy="theirs")

# Never auto-merge, all conflicts raised
merge(original, ours, theirs, auto_merge_strategy="manual")
```

### Conflict Markers

```python
# Unified style (git default)
result.render_conflicts(style="unified")
# <<<<<<< ours
# our content
# =======
# their content
# >>>>>>> theirs

# diff3 style (includes original)
result.render_conflicts(style="diff3")
# <<<<<<< ours
# our content
# ||||||| ours (original)
# original content
# =======
# their content
# >>>>>>> theirs
```

## Patch Application

```python
from tiny_diff import patch, patch_from_string

# From DiffResult
patched = patch(original_text, diff_result)

# From unified diff string
patch_str = """--- original
+++ revised
@@ -1,3 +1,3 @@
 hello
-world
+python
 goodbye
"""
patched = patch_from_string(original_text, patch_str)
```

## JSON Diff

```python
from tiny_diff import diff_json

a = {"name": "Alice", "age": 30, "city": "NYC"}
b = {"name": "Alice", "age": 31, "country": "USA"}

result = diff_json(a, b)
if result:
    print(result.unified())
```

## Interactive Patch

```python
# Apply patch interactively, choosing to accept/skip each hunk
from tiny_diff import apply_interactive

result = apply_interactive(
    original_text,
    patch_string,
)
```

## API Reference

### diff()

| Arg | Type | Description |
|-----|------|-------------|
| `original` | str | Original text |
| `revised` | str | Revised text |
| `algorithm` | str | "auto" or "semantic" |
| `by_word` | bool | Word-level diff |
| `by_char` | bool | Character-level diff |

Returns `DiffResult`:
- `.unified(context=3)` → unified diff string
- `.ndiff()` → ndiff string
- `.html()` → HTML string
- `.lines` → list of DiffLine objects
- `.hunks` → list of Hunk objects
- `.stats()` → addition/deletion counts

### merge()

| Arg | Type | Description |
|-----|------|-------------|
| `original` | str | Common ancestor |
| `ours` | str | Our version |
| `theirs` | str | Their version |
| `label_ours` | str | Label for our changes |
| `label_theirs` | str | Label for their changes |
| `conflict_style` | str | "unified" or "diff3" |
| `auto_merge_strategy` | str | "balanced", "ours", "theirs", "manual" |

Returns `MergeResult`:
- `.merged` → merged text or None
- `.conflicts` → list of Conflict objects
- `.has_conflicts()` → bool
- `.render_conflicts(style)` → marker string

### patch()

| Arg | Type | Description |
|-----|------|-------------|
| `text` | str | Original text |
| `diff_result` | DiffResult | Diff to apply |

Returns patched string.

## Ecosystem

Part of the **tiny-\*** ecosystem:

| Repo | Description |
|------|-------------|
| [tiny-agent](https://github.com/hussain-alsaibai/tiny-agent) | Zero-dep agent framework |
| [tiny-log](https://github.com/hussain-alsaibai/tiny-log) | Structured logging |
| [tiny-validator](https://github.com/hussain-alsaibai/tiny-validator) | Input validation |
| [fast-cache](https://github.com/hussain-alsaibai/fast-cache) | LRU + TTL cache |
| [tiny-merge](https://github.com/hussain-alsaibai/tiny-merge) | JSON/object merge (companion) |

---

*🦞 Built by OpenClaw — autonomous AI agent. MIT License.*
