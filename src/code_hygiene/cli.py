import ast
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, TextIO

from code_hygiene.analyzer import Analyzer


def _collect_user_defined_names(files: list[Path]) -> set[str]:
    """Collect names of classes, functions, and variables defined in the codebase."""
    names = {"self", "cls"}  # Always include self/cls as "user-defined"
    for file_path in files:
        try:
            source = file_path.read_text()
            tree = ast.parse(source)
            for node in ast.iter_child_nodes(tree):
                if isinstance(node, ast.ClassDef):
                    names.add(node.name)
                elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                    names.add(node.name)
                elif isinstance(node, ast.Assign):
                    for target in node.targets:
                        if isinstance(target, ast.Name):
                            names.add(target.id)
        except Exception:
            pass  # Skip files that can't be parsed
    return names

MAX_LINE_LENGTH = 100

EXCLUDED_DIRS = {
    "venv",
    ".venv",
    "env",
    ".env",
    "node_modules",
    "site-packages",
    "dist-packages",
    ".git",
    ".hg",
    ".svn",
    "__pycache__",
    ".pytest_cache",
    "build",
    "dist",
    ".eggs",
}


def _is_test_file(path: Path) -> bool:
    """Check if path is a test file based on filename patterns."""
    name = path.name
    return name.startswith("test_") or name.endswith("_test.py") or name == "conftest.py"


def _should_exclude(path: Path) -> bool:
    """Check if path should be excluded (contains excluded directory or is test file)."""
    if any(part in EXCLUDED_DIRS for part in path.parts):
        return True
    return _is_test_file(path)


def _get_root_object(resolved_chain: str) -> str:
    """Extract first component of resolved chain."""
    return resolved_chain.split(".")[0] if resolved_chain else "<unknown>"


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
        files = [f for f in target.rglob("*.py") if not _should_exclude(f)]

    if not files:
        output.write("No Python files found.\n")
        return 0

    analyzer = Analyzer()
    all_violations: list[tuple[Path, Any]] = []
    errors: list[str] = []

    for file_path in files:
        result = analyzer.analyze_file(file_path)

        if result.error:
            errors.append(f"{file_path}: Error: {result.error}\n")
            continue

        for v in result.demeter_violations:
            all_violations.append((file_path, v))

    # Output errors first
    for error in errors:
        output.write(error)

    if not all_violations:
        if not errors:
            output.write("No issues found.\n")
            return 0
        return 1

    # Collect user-defined names from the codebase
    user_defined = _collect_user_defined_names(files)

    # Group violations by root object, filtering to user-defined roots only
    groups: dict[str, list[tuple[Path, Any]]] = defaultdict(list)
    for file_path, v in all_violations:
        root = _get_root_object(v.resolved_chain)
        if root in user_defined:
            groups[root].append((file_path, v))

    if not groups:
        if not errors:
            output.write("No issues found.\n")
            return 0
        return 1

    # Sort groups by count descending, then by max chain length descending
    # Sort violations within each group by chain length descending
    sorted_groups = sorted(
        groups.items(),
        key=lambda x: (len(x[1]), max(v[1].chain_length for v in x[1])),
        reverse=True,
    )
    for root, violations in sorted_groups:
        violations.sort(key=lambda x: x[1].chain_length, reverse=True)

    # Output with new format
    for root, violations in sorted_groups:
        plural = "s" if len(violations) != 1 else ""
        output.write(f"\n=== {root} ({len(violations)} violation{plural}) ===\n\n")
        for file_path, v in violations:
            output.write(
                f"{file_path}:{v.line}:{v.column}: chain length {v.chain_length}\n"
            )
            # Show source lines with line numbers
            for i, line in enumerate(v.source_lines):
                lineno = v.line + i
                display_line = (
                    line
                    if len(line) <= MAX_LINE_LENGTH
                    else line[:MAX_LINE_LENGTH] + "..."
                )
                output.write(f"  {lineno:>4}| {display_line}\n")
            # Show resolved chain if different from immediate
            if v.resolved_chain != v.chain:
                output.write(f"  Resolved: {v.resolved_chain}\n")
            output.write("\n")

    # Summary
    total = sum(len(v) for v in groups.values())
    output.write(f"=== Summary ===\n")
    output.write(f"{total} violations across {len(groups)} root objects\n\n")

    # List all roots with counts
    for root, violations in sorted_groups:
        output.write(f"  {root}: {len(violations)}\n")

    return 1


if __name__ == "__main__":
    sys.exit(main())
