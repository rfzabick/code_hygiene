import re
import tempfile
from io import StringIO
from pathlib import Path

from code_hygiene.cli import main


class TestCli:
    def setup_method(self):
        self.temp_dir: tempfile.TemporaryDirectory | None = None
        self.file_path: Path | None = None
        self.dir_path: Path | None = None
        self.exit_code: int | None = None
        self.output: str = ""

    def teardown_method(self):
        if self.temp_dir:
            self.temp_dir.cleanup()

    def test_analyzes_file_and_reports_violations(self):
        """CLI should analyze a file and report violations with new format"""
        self.given_python_file_with_content("result = a.b.c.d()")

        self.when_running_cli()

        self.then_exit_code_is(1)
        self.then_output_contains("Law of Demeter violation - chain length: 4")
        self.then_output_contains("Expression: a.b.c.d")
        # For single-expression violations, no Resolved line should appear
        self.then_output_does_not_contain("Resolved:")

    def test_reports_clean_for_good_code(self):
        """CLI should report clean for code without violations"""
        self.given_python_file_with_content("x = 1")

        self.when_running_cli()

        self.then_exit_code_is(0)
        self.then_output_contains("No issues found")

    def test_analyzes_directory_recursively(self):
        """CLI should analyze all Python files in a directory"""
        self.given_directory_with_files(
            {
                "good.py": "x = 1",
                "bad.py": "result = a.b.c()",
                "subdir/also_bad.py": "y = foo.bar.baz()",
            }
        )

        self.when_running_cli_on_directory()

        self.then_exit_code_is(1)
        self.then_output_contains("bad.py")
        self.then_output_contains("also_bad.py")

    def test_sorts_output_by_chain_length_descending(self):
        """CLI should sort violations by chain length, longest first"""
        self.given_python_file_with_content(
            "short = a.b.c()\n"  # chain length 3
            "long = x.y.z.w.v()\n"  # chain length 5
            "medium = p.q.r.s()\n"  # chain length 4
        )

        self.when_running_cli()

        self.then_output_lines_are_sorted_by_chain_length()

    def test_multi_statement_violation_shows_resolved_chain(self):
        """CLI should show both Expression and Resolved for multi-statement violations"""
        self.given_python_file_with_content(
            "b = foo.bar\n"  # line 1: b -> foo.bar
            "c = b.baz\n"  # line 2: c -> foo.bar.baz
            "c.method()\n"  # line 3: violation - looks like c.method but resolves to foo.bar.baz.method
        )

        self.when_running_cli()

        self.then_exit_code_is(1)
        self.then_output_contains("Law of Demeter violation - chain length: 4")
        self.then_output_contains("Expression: c.method")
        self.then_output_contains("Resolved: foo.bar.baz.method")

    # --- Given ---

    def given_python_file_with_content(self, content: str):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file_path = Path(self.temp_dir.name) / "test_file.py"
        self.file_path.write_text(content)

    def given_directory_with_files(self, files: dict[str, str]):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.dir_path = Path(self.temp_dir.name)
        for rel_path, content in files.items():
            file_path = self.dir_path / rel_path
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(content)

    # --- When ---

    def when_running_cli(self):
        output_buffer = StringIO()
        self.exit_code = main([str(self.file_path)], output=output_buffer)
        self.output = output_buffer.getvalue()

    def when_running_cli_on_directory(self):
        output_buffer = StringIO()
        self.exit_code = main([str(self.dir_path)], output=output_buffer)
        self.output = output_buffer.getvalue()

    # --- Then ---

    def then_exit_code_is(self, expected: int):
        assert self.exit_code == expected, (
            f"Expected exit code {expected}, got {self.exit_code}"
        )

    def then_output_contains(self, text: str):
        assert text in self.output, f"Expected '{text}' in output:\n{self.output}"

    def then_output_does_not_contain(self, text: str):
        assert text not in self.output, (
            f"Did not expect '{text}' in output:\n{self.output}"
        )

    def then_output_lines_are_sorted_by_chain_length(self):
        lines = [
            line for line in self.output.strip().split("\n") if "chain length:" in line
        ]
        chain_lengths = []
        for line in lines:
            match = re.search(r"chain length: (\d+)", line)
            if match:
                chain_lengths.append(int(match.group(1)))
        assert chain_lengths == sorted(chain_lengths, reverse=True), (
            f"Expected chain lengths sorted descending, got: {chain_lengths}"
        )
