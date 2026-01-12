import tempfile
from io import StringIO
from pathlib import Path

from code_hygiene.cli import main


class TestCliEnhancements:
    def setup_method(self):
        self.codebase_path: Path | None = None
        self.output: str = ""
        self.exit_code: int | None = None
        self._temp_dir = None

    def teardown_method(self):
        if self._temp_dir:
            self._temp_dir.cleanup()

    # --- Given ---

    def given_codebase(self, relative_path: str):
        """Set codebase to a path under tests/resources/codebases/"""
        base = Path(__file__).parent / "resources" / "codebases"
        self.codebase_path = base / relative_path

    def given_codebase_with_clean_code(self):
        """Create a temp directory with clean Python code"""
        self._temp_dir = tempfile.TemporaryDirectory()
        self.codebase_path = Path(self._temp_dir.name)
        (self.codebase_path / "clean.py").write_text("x = 1\ny = 2\n")

    # --- When ---

    def when_running_cli(self):
        """Run CLI on the codebase and capture output"""
        output_buffer = StringIO()
        self.exit_code = main([str(self.codebase_path)], output=output_buffer)
        self.output = output_buffer.getvalue()

    # --- Then ---

    def then_output_contains(self, text: str):
        assert text in self.output, f"Expected '{text}' in:\n{self.output}"

    def then_output_does_not_contain(self, text: str):
        assert text not in self.output, f"Unexpected '{text}' in:\n{self.output}"

    def then_groups_in_order(self, groups: tuple[str, ...]):
        """Assert groups appear in output in this order"""
        positions = []
        for group in groups:
            pattern = f"=== {group}"
            pos = self.output.find(pattern)
            assert pos != -1, f"Expected group '{pattern}' in:\n{self.output}"
            positions.append(pos)

        for i in range(len(positions) - 1):
            assert positions[i] < positions[i + 1], (
                f"Expected groups in order {groups}, "
                f"but '{groups[i]}' came after '{groups[i + 1]}'"
            )

    def then_source_line_shown(self, line_fragment: str):
        """Assert a source code line appears in output"""
        assert line_fragment in self.output, (
            f"Expected source line containing '{line_fragment}' in:\n{self.output}"
        )

    # --- Tests ---

    def test_corpus_loads(self):
        """Verify test corpus loads and CLI runs without error"""
        self.given_codebase("cli_enhancements/grouped_violations")
        self.when_running_cli()
        # Just verify it runs without error for now
        assert self.exit_code in (0, 1)

    def test_excludes_venv_by_default(self):
        """Should exclude venv/ directories automatically"""
        self.given_codebase("cli_enhancements/with_venv")

        self.when_running_cli()

        self.then_output_contains("app.py")
        self.then_output_does_not_contain("somepackage.py")

    def test_groups_violations_by_root_object(self):
        """Should group by root object, sorted by count descending"""
        self.given_codebase("cli_enhancements/grouped_violations")

        self.when_running_cli()

        self.then_groups_in_order(("Config", "Service", "Repository"))

    def test_shows_source_code_snippet(self):
        """Should display the actual source code for violations with line numbers"""
        self.given_codebase("cli_enhancements/multiline_expressions")

        self.when_running_cli()

        # Check for line number format "N| code"
        # Violation starts at line 7 (obj.first), after class definition
        self.then_source_line_shown("7|")
        self.then_source_line_shown("obj.first")

    def test_shows_summary(self):
        """Should show summary at the end"""
        self.given_codebase("cli_enhancements/grouped_violations")

        self.when_running_cli()

        self.then_output_contains("=== Summary ===")
        self.then_output_contains("violations across")

    def test_truncates_long_lines(self):
        """Should truncate source lines longer than 100 chars"""
        self.given_codebase("cli_enhancements/long_lines")

        self.when_running_cli()

        # Should show truncated line with ...
        self.then_output_contains("...")
        # Should not show the full very long line
        self.then_output_does_not_contain("final_call()")

    def test_handles_no_violations(self):
        """Should report clean when no violations found"""
        self.given_codebase_with_clean_code()

        self.when_running_cli()

        self.then_output_contains("No issues found")
