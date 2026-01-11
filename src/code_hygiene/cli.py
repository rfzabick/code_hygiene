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
