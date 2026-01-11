import tempfile
from io import StringIO
from pathlib import Path

from code_hygiene.cli import main


class TestCli:
    def setup_method(self):
        self.temp_dir: tempfile.TemporaryDirectory | None = None
        self.file_path: Path | None = None
        self.exit_code: int | None = None
        self.output: str = ""

    def teardown_method(self):
        if self.temp_dir:
            self.temp_dir.cleanup()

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

    # --- Then ---

    def then_exit_code_is(self, expected: int):
        assert self.exit_code == expected, (
            f"Expected exit code {expected}, got {self.exit_code}"
        )

    def then_output_contains(self, text: str):
        assert text in self.output, f"Expected '{text}' in output:\n{self.output}"
