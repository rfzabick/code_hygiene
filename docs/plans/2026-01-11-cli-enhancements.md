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

## Testing Strategy

**High-level BDD-style tests** using representative codebases. The implementation may change; tests should verify behavior, not internals.

### Corpus Structure

```
tests/resources/codebases/
├── cli_enhancements/
│   ├── with_venv/                    # Tests auto-exclusion
│   │   ├── app.py                    # User code with violations
│   │   └── venv/
│   │       └── lib/
│   │           └── somepackage.py    # Should be excluded
│   │
│   ├── grouped_violations/           # Tests grouping/sorting
│   │   ├── uses_argparse.py          # Multiple argparse violations
│   │   ├── uses_json.py              # One json violation
│   │   └── uses_pathlib.py           # Two pathlib violations
│   │
│   ├── multiline_expressions/        # Tests source snippet display
│   │   └── multiline.py              # Violations spanning multiple lines
│   │
│   └── long_lines/                   # Tests line truncation
│       └── long_lines.py             # Lines > 100 chars
```

### Test Approach

Each test:
1. Points CLI at a corpus directory
2. Captures output
3. Asserts output matches expected behavior

```python
def test_excludes_venv_by_default(self):
    """Should exclude venv/ directories automatically"""
    self.given_codebase("cli_enhancements/with_venv")

    self.when_running_cli()

    self.then_output_contains("app.py")
    self.then_output_does_not_contain("venv/")
    self.then_output_does_not_contain("somepackage.py")

def test_groups_violations_by_root_object(self):
    """Should group by root object, sorted by count descending"""
    self.given_codebase("cli_enhancements/grouped_violations")

    self.when_running_cli()

    # argparse has most violations, should appear first
    self.then_group_appears_before("argparse", "pathlib")
    self.then_group_appears_before("pathlib", "json")
    self.then_output_contains("=== argparse")
    self.then_output_contains("=== pathlib")
    self.then_output_contains("=== json")
```

### Minimal Unit Tests

Only where truly needed (e.g., edge case in root extraction). Most logic tested via CLI output.

---

## Tasks

### Task 1: Create test corpus for CLI enhancements

**Files:**
- Create: `tests/resources/codebases/cli_enhancements/` structure
- Create: `tests/test_cli_enhancements.py` with BDD-style test class

Build the corpus directories with representative Python files. Set up test infrastructure with helper methods like `given_codebase()`, `when_running_cli()`, `then_group_appears_before()`.

### Task 2: Implement auto-exclusion

**Files:**
- Modify: `src/code_hygiene/cli.py`

Add exclusion logic. Test passes when `with_venv` corpus correctly excludes venv files.

### Task 3: Capture source lines in violations

**Files:**
- Modify: `src/code_hygiene/detectors/demeter.py`
- Modify: `src/code_hygiene/analyzer.py`

Add `source_lines: list[str]` to `DemeterViolation`. Capture lines from source during analysis. Test passes when `multiline_expressions` corpus shows full source snippets.

### Task 4: Implement grouping, sorting, and new output format

**Files:**
- Modify: `src/code_hygiene/cli.py`

- Extract root object from resolved chain
- Group violations by root
- Sort groups by count, violations by chain length
- Output with group headers, source snippets, summary

Test passes when `grouped_violations` corpus shows correct grouping/sorting.

### Task 5: Handle edge cases

**Files:**
- Modify: `src/code_hygiene/cli.py`
- Extend corpus as needed

- Truncate long lines (>100 chars)
- Handle missing source gracefully
- Handle empty results
- Handle single-violation groups

Test passes when `long_lines` corpus shows truncation.

---

## Future Enhancements

- `--include-third-party` flag to override auto-exclusion
- `--exclude PATTERN` for custom exclusions
- Config file support for exclusions
