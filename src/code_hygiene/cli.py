import sys
from pathlib import Path
from typing import Any, TextIO

from code_hygiene.analyzer import Analyzer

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


def _should_exclude(path: Path) -> bool:
    """Check if path should be excluded (contains excluded directory)."""
    return any(part in EXCLUDED_DIRS for part in path.parts)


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

    # Sort by chain length descending (longest chains first)
    all_violations.sort(key=lambda x: x[1].chain_length, reverse=True)

    # Output errors first
    for error in errors:
        output.write(error)

    # Output violations sorted by chain length
    for file_path, v in all_violations:
        output.write(
            f"{file_path}:{v.line}:{v.column}: "
            f"Law of Demeter violation - chain length: {v.chain_length}\n"
        )
        output.write(f"  Expression: {v.chain}\n")
        # Only show Resolved line if different from immediate expression
        if v.resolved_chain != v.chain:
            output.write(f"  Resolved: {v.resolved_chain}\n")

    if not errors and not all_violations:
        output.write("No issues found.\n")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
