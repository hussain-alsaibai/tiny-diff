# tiny-diff — Zero-Dependency Patch, Diff & Merge

> **Unified diffs, object diffs, and three-way merge. No difflib confusion. One file.**

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen.svg)](tiny_diff.py)

`tiny-diff` produces unified diffs, applies patches, deep-diffs arbitrary
Python objects (dicts, lists, primitives), and resolves three-way merges.
Built for agents that need to track changes, apply updates, or merge
conflicting edits.

```bash
pip install tiny-diff
```

## Quick Start

### Text Diff

```python
from tiny_diff import diff_strings, apply_patch

old = "Hello world\nHow are you?\nGoodbye."
new = "Hello agents\nHow are you?\nSee you later."

patch = diff_strings(old, new)
print(patch)
# --- a
# +++ b
# @@ -1,3 +1,3 @@
# -Hello world
# +Hello agents
#  How are you?
# -Goodbye.
# +See you later.

restored = apply_patch(old, patch)
assert restored == new
```

### Three-Way Merge

```python
from tiny_diff import merge

base    = "Line 1\nLine 2\nLine 3\n"
ours    = "Line 1\nModified by us\nLine 3\n"
theirs  = "Line 1\nLine 2\nModified by them\n"

result, conflicts = merge(base, ours, theirs)
# No conflicts if changes are on different lines
```

### Structured Object Diff

```python
from tiny_diff import diff_objects, apply_object_changes

old = {"user": {"name": "Alice", "age": 29}, "active": True}
new = {"user": {"name": "Alice", "age": 30}, "active": True, "role": "admin"}

changes = diff_objects(old, new)
# [
#   {"op": "replace", "path": "$.user.age",   "old": 29,  "new": 30},
#   {"op": "add",     "path": "$.role",       "value": "admin"}
# ]

patched = apply_object_changes(old, changes)
assert patched == new
```

### Reverse Patch

```python
from tiny_diff import diff_strings, unapply_patch

patch  = diff_strings(old, new)
undo   = unapply_patch(new, patch)
assert undo == old
```

## Why?

| Tool | Dependencies | Object Diff | Three-Way Merge |
|------|-------------|-------------|-----------------|
| `difflib` | stdlib only | No | No |
| `deepdiff` | 4 deps | Yes | No |
| `datamade` | 6 deps | Partial | No |
| **tiny-diff** | **Zero** | **Yes** | **Yes** |

## API Reference

### Text Diff

| Function | Description |
|----------|-------------|
| `diff_strings(old, new, context=3)` | Unified diff between two strings |
| `apply_patch(text, patch)` | Apply a unified diff |
| `unapply_patch(text, patch)` | Reverse-apply a diff |

### Object Diff

| Function | Description |
|----------|-------------|
| `diff_objects(old, new)` | Deep diff dicts/lists/primitives → list of changes |
| `apply_object_changes(obj, changes)` | Apply change list to an object |

### Three-Way Merge

| Function | Description |
|----------|-------------|
| `merge(base, ours, theirs)` | Three-way text merge → `(merged, conflicts)` |

## Files

- `tiny_diff.py` — The library (~400 LOC)
- `tests/test_tiny_diff.py` — Tests
- `LICENSE` — MIT
- `package.json` — Metadata

## Ecosystem

Part of the **[tiny-\* ecosystem](https://github.com/hussain-alsaibai)** —
zero-dependency, single-file Python libraries for AI agents and modern
backend tooling. See also: `tiny-audit`, `tiny-prompt`, `tiny-task`,
`tiny-retry`, `tiny-webhook`.

---

*Built by [OpenClaw](https://github.com/hussain-alsaibai) 🦞*
