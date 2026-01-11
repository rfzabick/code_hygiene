# Code Hygiene Agent - Initial Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a Python static analysis tool that detects Law of Demeter violations, code duplication, and suggests ruff configuration improvements.

**Architecture:** AST-based analyzer that parses Python files, runs detection rules, and outputs findings. CLI provides the entry point. Each detector (Law of Demeter, duplication) is a separate module that receives AST nodes.

**Tech Stack:** Python 3.14, ast module, ruff, pytest, uv

---

## Task 1: Core Analyzer - Parse a Python File

**Files:**
- Modify: `src/code_hygiene/analyzer.py`
- Test: `tests/test_analyzer.py`

**Step 1: Write the failing test**

```python
import tempfile
from pathlib import Path

from code_hygiene.analyzer import Analyzer


class TestAnalyzer:
    def __init__(self):
        self.analyzer = Analyzer()
        self.source_code: str = ""
        self.temp_dir: tempfile.TemporaryDirectory | None = None
        self.file_path: Path | None = None
        self.result = None

    def test_parses_valid_python_file(self):
        """Analyzer should parse a valid Python file and return an AST"""
        self.given_source_code("x = 1")

        self.when_analyzing_file()

        self.then_result_has_ast()

    # --- Given ---

    def given_source_code(self, code: str):
        self.source_code = code
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file_path = Path(self.temp_dir.name) / "test_file.py"
        self.file_path.write_text(code)

    # --- When ---

    def when_analyzing_file(self):
        self.result = self.analyzer.analyze_file(self.file_path)
        if self.temp_dir:
            self.temp_dir.cleanup()

    # --- Then ---

    def then_result_has_ast(self):
        assert self.result is not None
        assert self.result.ast is not None
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_analyzer.py -v`
Expected: FAIL with "cannot import name 'Analyzer'"

**Step 3: Write minimal implementation**

```python
import ast
from dataclasses import dataclass
from pathlib import Path


@dataclass
class AnalysisResult:
    ast: ast.Module | None
    file_path: Path


class Analyzer:
    def analyze_file(self, file_path: Path) -> AnalysisResult:
        source = file_path.read_text()
        tree = ast.parse(source, filename=str(file_path))
        return AnalysisResult(ast=tree, file_path=file_path)
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_analyzer.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/code_hygiene/analyzer.py tests/test_analyzer.py
git commit -m "feat: add basic analyzer that parses Python files"
```

---

## Task 2: Handle Invalid Python Files

**Files:**
- Modify: `src/code_hygiene/analyzer.py`
- Modify: `tests/test_analyzer.py`

**Step 1: Write the failing test**

Add to `TestAnalyzer`:

```python
def test_returns_error_for_invalid_syntax(self):
    """Analyzer should return an error for files with syntax errors"""
    self.given_source_code("def broken(")

    self.when_analyzing_file()

    self.then_result_has_syntax_error()

# Add to Then section:

def then_result_has_syntax_error(self):
    assert self.result is not None
    assert self.result.ast is None
    assert self.result.error is not None
    assert "syntax" in self.result.error.lower()
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_analyzer.py::TestAnalyzer::test_returns_error_for_invalid_syntax -v`
Expected: FAIL (SyntaxError raised, not caught)

**Step 3: Update implementation**

```python
import ast
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class AnalysisResult:
    file_path: Path
    ast: ast.Module | None = None
    error: str | None = None


class Analyzer:
    def analyze_file(self, file_path: Path) -> AnalysisResult:
        source = file_path.read_text()
        try:
            tree = ast.parse(source, filename=str(file_path))
            return AnalysisResult(ast=tree, file_path=file_path)
        except SyntaxError as e:
            return AnalysisResult(
                ast=None,
                file_path=file_path,
                error=f"Syntax error at line {e.lineno}: {e.msg}"
            )
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_analyzer.py -v`
Expected: PASS (both tests)

**Step 5: Commit**

```bash
git add src/code_hygiene/analyzer.py tests/test_analyzer.py
git commit -m "feat: handle syntax errors gracefully in analyzer"
```

---

## Task 3: Law of Demeter Detector - Basic Chain Detection

**Files:**
- Create: `src/code_hygiene/detectors/__init__.py`
- Create: `src/code_hygiene/detectors/demeter.py`
- Create: `tests/test_demeter.py`

**Step 1: Write the failing test**

```python
import ast
import tempfile
from pathlib import Path

from code_hygiene.detectors.demeter import DemeterDetector


class TestDemeterDetector:
    def __init__(self):
        self.detector = DemeterDetector()
        self.source_code: str = ""
        self.violations: list = []

    def test_detects_chain_of_three(self):
        """a.b.c() violates Law of Demeter (chain length > 2)"""
        self.given_source_code("result = a.b.c()")

        self.when_detecting_violations()

        self.then_violation_count_is(1)
        self.then_violation_at_line(1).has_chain_length(3)

    def test_allows_chain_of_two(self):
        """a.b() is acceptable (chain length <= 2)"""
        self.given_source_code("result = a.b()")

        self.when_detecting_violations()

        self.then_violation_count_is(0)

    # --- Given ---

    def given_source_code(self, code: str):
        self.source_code = code

    # --- When ---

    def when_detecting_violations(self):
        tree = ast.parse(self.source_code)
        self.violations = self.detector.detect(tree)

    # --- Then ---

    def then_violation_count_is(self, expected: int):
        assert len(self.violations) == expected, f"Expected {expected} violations, got {len(self.violations)}"

    def then_violation_at_line(self, line: int):
        self._current_violation = next(
            (v for v in self.violations if v.line == line), None
        )
        assert self._current_violation is not None, f"No violation at line {line}"
        return self

    def has_chain_length(self, expected: int):
        assert self._current_violation.chain_length == expected
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_demeter.py -v`
Expected: FAIL with "No module named 'code_hygiene.detectors'"

**Step 3: Write minimal implementation**

Create `src/code_hygiene/detectors/__init__.py`:
```python
# Detectors package
```

Create `src/code_hygiene/detectors/demeter.py`:
```python
import ast
from dataclasses import dataclass


@dataclass
class DemeterViolation:
    line: int
    column: int
    chain_length: int
    chain: str


class DemeterDetector:
    def __init__(self, max_chain_length: int = 2):
        self.max_chain_length = max_chain_length

    def detect(self, tree: ast.Module) -> list[DemeterViolation]:
        violations = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                chain_length = self._get_chain_length(node.func)
                if chain_length > self.max_chain_length:
                    violations.append(
                        DemeterViolation(
                            line=node.lineno,
                            column=node.col_offset,
                            chain_length=chain_length,
                            chain=self._get_chain_string(node.func),
                        )
                    )
        return violations

    def _get_chain_length(self, node: ast.expr) -> int:
        length = 0
        current = node
        while isinstance(current, ast.Attribute):
            length += 1
            current = current.value
        if isinstance(current, ast.Name):
            length += 1
        return length

    def _get_chain_string(self, node: ast.expr) -> str:
        parts = []
        current = node
        while isinstance(current, ast.Attribute):
            parts.append(current.attr)
            current = current.value
        if isinstance(current, ast.Name):
            parts.append(current.id)
        return ".".join(reversed(parts))
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_demeter.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/code_hygiene/detectors/ tests/test_demeter.py
git commit -m "feat: add Law of Demeter detector for method chains"
```

---

## Task 4: Law of Demeter - Exclude Self Chains

**Files:**
- Modify: `src/code_hygiene/detectors/demeter.py`
- Modify: `tests/test_demeter.py`

**Step 1: Write the failing test**

Add to `TestDemeterDetector`:

```python
def test_allows_self_chains(self):
    """self.foo.bar() is acceptable (self is exempt)"""
    self.given_source_code("self.config.get_value()")

    self.when_detecting_violations()

    self.then_violation_count_is(0)
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_demeter.py::TestDemeterDetector::test_allows_self_chains -v`
Expected: FAIL (detects violation when it shouldn't)

**Step 3: Update implementation**

Update `_get_chain_length` in `demeter.py`:

```python
def _get_chain_length(self, node: ast.expr) -> int:
    length = 0
    current = node
    while isinstance(current, ast.Attribute):
        length += 1
        current = current.value
    if isinstance(current, ast.Name):
        # Don't count 'self' or 'cls' as part of the chain
        if current.id not in ("self", "cls"):
            length += 1
    return length
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_demeter.py -v`
Expected: PASS (all 3 tests)

**Step 5: Commit**

```bash
git add src/code_hygiene/detectors/demeter.py tests/test_demeter.py
git commit -m "feat: exempt self/cls from Law of Demeter chain counting"
```

---

## Task 5: Integrate Demeter Detector into Analyzer

**Files:**
- Modify: `src/code_hygiene/analyzer.py`
- Modify: `tests/test_analyzer.py`

**Step 1: Write the failing test**

Add to `TestAnalyzer`:

```python
def test_finds_demeter_violations(self):
    """Analyzer should detect Law of Demeter violations"""
    self.given_source_code("result = a.b.c.d()")

    self.when_analyzing_file()

    self.then_demeter_violation_count_is(1)

# Add to Then section:

def then_demeter_violation_count_is(self, expected: int):
    assert len(self.result.demeter_violations) == expected
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_analyzer.py::TestAnalyzer::test_finds_demeter_violations -v`
Expected: FAIL (AttributeError: 'AnalysisResult' object has no attribute 'demeter_violations')

**Step 3: Update implementation**

```python
import ast
from dataclasses import dataclass, field
from pathlib import Path

from code_hygiene.detectors.demeter import DemeterDetector, DemeterViolation


@dataclass
class AnalysisResult:
    file_path: Path
    ast: ast.Module | None = None
    error: str | None = None
    demeter_violations: list[DemeterViolation] = field(default_factory=list)


class Analyzer:
    def __init__(self):
        self.demeter_detector = DemeterDetector()

    def analyze_file(self, file_path: Path) -> AnalysisResult:
        source = file_path.read_text()
        try:
            tree = ast.parse(source, filename=str(file_path))
            demeter_violations = self.demeter_detector.detect(tree)
            return AnalysisResult(
                ast=tree,
                file_path=file_path,
                demeter_violations=demeter_violations,
            )
        except SyntaxError as e:
            return AnalysisResult(
                ast=None,
                file_path=file_path,
                error=f"Syntax error at line {e.lineno}: {e.msg}",
            )
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_analyzer.py -v`
Expected: PASS (all tests)

**Step 5: Commit**

```bash
git add src/code_hygiene/analyzer.py tests/test_analyzer.py
git commit -m "feat: integrate Law of Demeter detector into analyzer"
```

---

## Task 6: Basic CLI - Analyze a Single File

**Files:**
- Modify: `src/code_hygiene/cli.py`
- Create: `tests/test_cli.py`

**Step 1: Write the failing test**

```python
import tempfile
from pathlib import Path
from io import StringIO

from code_hygiene.cli import main


class TestCli:
    def __init__(self):
        self.temp_dir: tempfile.TemporaryDirectory | None = None
        self.file_path: Path | None = None
        self.exit_code: int | None = None
        self.output: str = ""

    def test_analyzes_file_and_reports_violations(self):
        """CLI should analyze a file and report violations"""
        self.given_python_file_with_content("result = a.b.c.d()")

        self.when_running_cli()

        self.then_exit_code_is(1)
        self.then_output_contains("Law of Demeter")
        self.then_output_contains("chain length: 4")

    def test_reports_clean_for_good_code(self):
        """CLI should report clean for code without violations"""
        self.given_python_file_with_content("x = 1")

        self.when_running_cli()

        self.then_exit_code_is(0)
        self.then_output_contains("No issues found")

    # --- Given ---

    def given_python_file_with_content(self, content: str):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file_path = Path(self.temp_dir.name) / "test_file.py"
        self.file_path.write_text(content)

    # --- When ---

    def when_running_cli(self):
        output_buffer = StringIO()
        self.exit_code = main([str(self.file_path)], output=output_buffer)
        self.output = output_buffer.getvalue()
        if self.temp_dir:
            self.temp_dir.cleanup()

    # --- Then ---

    def then_exit_code_is(self, expected: int):
        assert self.exit_code == expected, f"Expected exit code {expected}, got {self.exit_code}"

    def then_output_contains(self, text: str):
        assert text in self.output, f"Expected '{text}' in output:\n{self.output}"
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_cli.py -v`
Expected: FAIL with "cannot import name 'main'"

**Step 3: Write minimal implementation**

```python
import sys
from pathlib import Path
from typing import TextIO

from code_hygiene.analyzer import Analyzer


def main(args: list[str] | None = None, output: TextIO | None = None) -> int:
    if args is None:
        args = sys.argv[1:]
    if output is None:
        output = sys.stdout

    if not args:
        output.write("Usage: code-hygiene <file.py>\n")
        return 2

    file_path = Path(args[0])
    if not file_path.exists():
        output.write(f"Error: File not found: {file_path}\n")
        return 2

    analyzer = Analyzer()
    result = analyzer.analyze_file(file_path)

    if result.error:
        output.write(f"Error: {result.error}\n")
        return 2

    has_issues = False

    if result.demeter_violations:
        has_issues = True
        for v in result.demeter_violations:
            output.write(
                f"{file_path}:{v.line}:{v.column}: "
                f"Law of Demeter violation - chain length: {v.chain_length} ({v.chain})\n"
            )

    if not has_issues:
        output.write("No issues found.\n")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_cli.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/code_hygiene/cli.py tests/test_cli.py
git commit -m "feat: add basic CLI for analyzing Python files"
```

---

## Task 7: Add CLI Entry Point to pyproject.toml

**Files:**
- Modify: `pyproject.toml`

**Step 1: Add entry point configuration**

Add to `pyproject.toml`:

```toml
[project.scripts]
code-hygiene = "code_hygiene.cli:main"
```

**Step 2: Reinstall package**

Run: `uv sync`

**Step 3: Test CLI from command line**

Run: `uv run code-hygiene --help`
Expected: Shows usage message

**Step 4: Commit**

```bash
git add pyproject.toml
git commit -m "feat: add code-hygiene CLI entry point"
```

---

## Task 8: Analyze Multiple Files / Directory

**Files:**
- Modify: `src/code_hygiene/cli.py`
- Modify: `tests/test_cli.py`

**Step 1: Write the failing test**

Add to `TestCli`:

```python
def test_analyzes_directory_recursively(self):
    """CLI should analyze all Python files in a directory"""
    self.given_directory_with_files({
        "good.py": "x = 1",
        "bad.py": "result = a.b.c()",
        "subdir/also_bad.py": "y = foo.bar.baz()",
    })

    self.when_running_cli_on_directory()

    self.then_exit_code_is(1)
    self.then_output_contains("bad.py")
    self.then_output_contains("also_bad.py")

# Add new given/when methods:

def given_directory_with_files(self, files: dict[str, str]):
    self.temp_dir = tempfile.TemporaryDirectory()
    self.dir_path = Path(self.temp_dir.name)
    for rel_path, content in files.items():
        file_path = self.dir_path / rel_path
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content)

def when_running_cli_on_directory(self):
    output_buffer = StringIO()
    self.exit_code = main([str(self.dir_path)], output=output_buffer)
    self.output = output_buffer.getvalue()
    if self.temp_dir:
        self.temp_dir.cleanup()
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_cli.py::TestCli::test_analyzes_directory_recursively -v`
Expected: FAIL (doesn't handle directories)

**Step 3: Update implementation**

Update `main` in `cli.py`:

```python
def main(args: list[str] | None = None, output: TextIO | None = None) -> int:
    if args is None:
        args = sys.argv[1:]
    if output is None:
        output = sys.stdout

    if not args:
        output.write("Usage: code-hygiene <file.py|directory>\n")
        return 2

    target = Path(args[0])
    if not target.exists():
        output.write(f"Error: Path not found: {target}\n")
        return 2

    # Collect files to analyze
    if target.is_file():
        files = [target]
    else:
        files = list(target.rglob("*.py"))

    if not files:
        output.write("No Python files found.\n")
        return 0

    analyzer = Analyzer()
    has_issues = False

    for file_path in files:
        result = analyzer.analyze_file(file_path)

        if result.error:
            output.write(f"{file_path}: Error: {result.error}\n")
            has_issues = True
            continue

        if result.demeter_violations:
            has_issues = True
            for v in result.demeter_violations:
                output.write(
                    f"{file_path}:{v.line}:{v.column}: "
                    f"Law of Demeter violation - chain length: {v.chain_length} ({v.chain})\n"
                )

    if not has_issues:
        output.write("No issues found.\n")
        return 0

    return 1
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_cli.py -v`
Expected: PASS (all tests)

**Step 5: Commit**

```bash
git add src/code_hygiene/cli.py tests/test_cli.py
git commit -m "feat: support analyzing directories recursively"
```

---

## Summary

This plan implements the core functionality:

1. **Tasks 1-2:** Core analyzer with AST parsing and error handling
2. **Tasks 3-5:** Law of Demeter detector with self/cls exemption
3. **Tasks 6-8:** CLI with single file and directory support

**Future tasks (not in this plan):**
- Code duplication detection
- Ruff configuration suggestions
- JSON/SARIF output format
- Configuration file support
- More code smell detectors
