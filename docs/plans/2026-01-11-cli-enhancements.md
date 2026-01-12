# CLI Enhancements for Law of Demeter Output

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Improve CLI output to auto-exclude third-party code, show source snippets, and group violations by root object.

**Architecture:** Extend CLI with exclusion logic, add source line capture to violations, implement grouping/sorting in output.

**Tech Stack:** Python (existing), no new dependencies

---

## Output Format

```
=== argparse (4 violations) ===

track-progress.py:345:4: chain length 7
  345| block_parser.add_argument(
  346|     "--reason",
  347|     help="Reason for blocking"
  348| )
  Resolved: argparse.ArgumentParser.add_subparsers.add_parser...add_argument

compare_servers.py:77:4: chain length 3
   77| parser.add_argument("--env")
  Resolved: argparse.ArgumentParser.add_argument

=== json (1 violation) ===

compare_servers.py:57:18: chain length 3
   57| package_data.get("dependencies", {})
  Resolved: json.load.get

=== Summary ===
5 violations across 2 root objects
```

---

## Auto-Exclusion

When scanning directories, automatically skip paths containing:

**Directory patterns:**
- `venv`, `.venv`, `env`, `.env` (virtual environments)
- `node_modules` (npm packages)
- `site-packages`, `dist-packages` (installed packages)
- `.git`, `.hg`, `.svn` (version control)
- `__pycache__`, `.pytest_cache` (cache dirs)
- `build`, `dist`, `.eggs`, `*.egg-info` (build artifacts)

**Implementation:** Check each path component. If any matches a skip pattern, exclude the file.

Always on by default. Users can scan excluded dirs by passing path directly.

---

## Code Snippet Display

- Read source lines from `lineno` to `end_lineno` (AST nodes have both)
- Display with line numbers: `  345| code here`
- Truncate lines longer than 100 chars with `...`
- Handle file read errors gracefully (fall back to Expression only)

---

## Grouping and Sorting

**Root extraction:** First component of resolved chain
- `argparse.ArgumentParser.add_argument` → `argparse`
- `BranchManager.get_worktree_path.parent` → `BranchManager`

**Grouping:** `dict[str, list[Violation]]` keyed by root

**Sorting:**
1. Groups by violation count (descending)
2. Within groups by chain length (descending)

---

## Tasks

### Task 1: Add source_lines to DemeterViolation

**Files:**
- Modify: `src/code_hygiene/detectors/demeter.py`
- Modify: `tests/test_demeter.py`

Add `source_lines: list[str]` field to `DemeterViolation` dataclass. Default to empty list.

Update `_ViolationDetector` to capture source lines when creating violations:
- Store the source code (passed to detect method or read from somewhere)
- Extract lines from `node.lineno` to `node.end_lineno`

### Task 2: Auto-exclude third-party directories

**Files:**
- Modify: `src/code_hygiene/cli.py`
- Modify: `tests/test_cli.py`

Add exclusion logic when collecting files:
- Define `EXCLUDED_DIRS` set with patterns
- Filter out files whose path contains any excluded directory
- Test with directory containing venv-like structure

### Task 3: Extract root object from resolved chain

**Files:**
- Modify: `src/code_hygiene/cli.py`
- Modify: `tests/test_cli.py`

Add helper function `get_root_object(resolved_chain: str) -> str`:
- Split on `.` and return first component
- Handle edge cases (empty string, single component)

### Task 4: Group and sort violations

**Files:**
- Modify: `src/code_hygiene/cli.py`
- Modify: `tests/test_cli.py`

Implement grouping:
- Build `dict[str, list[tuple[Path, Violation]]]` keyed by root object
- Sort groups by length descending
- Sort violations within groups by chain_length descending

### Task 5: Update output format

**Files:**
- Modify: `src/code_hygiene/cli.py`
- Modify: `tests/test_cli.py`

Update output to show:
- Group headers: `=== {root} ({count} violations) ===`
- Source lines with line numbers
- Resolved chain
- Summary at end

### Task 6: Handle long lines and edge cases

**Files:**
- Modify: `src/code_hygiene/cli.py`
- Modify: `tests/test_cli.py`

- Truncate source lines > 100 chars
- Handle missing source lines gracefully
- Handle single-violation groups
- Handle empty results

---

## Future Enhancements

- `--include-third-party` flag to override auto-exclusion
- `--exclude PATTERN` for custom exclusions
- Config file support for exclusions
