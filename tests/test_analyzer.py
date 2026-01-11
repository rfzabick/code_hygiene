import tempfile
from pathlib import Path

from code_hygiene.analyzer import Analyzer


class TestAnalyzer:
    def setup_method(self):
        self.analyzer = Analyzer()
        self.source_code: str = ""
        self.temp_dir: tempfile.TemporaryDirectory | None = None
        self.file_path: Path | None = None
        self.result = None

    def teardown_method(self):
        if self.temp_dir:
            self.temp_dir.cleanup()

    def test_parses_valid_python_file(self):
        """Analyzer should parse a valid Python file and return an AST"""
        self.given_source_code("x = 1")

        self.when_analyzing_file()

        self.then_result_has_ast()

    def test_returns_error_for_invalid_syntax(self):
        """Analyzer should return an error for files with syntax errors"""
        self.given_source_code("def broken(")

        self.when_analyzing_file()

        self.then_result_has_syntax_error()

    def test_finds_demeter_violations(self):
        """Analyzer should detect Law of Demeter violations"""
        self.given_source_code("result = a.b.c.d()")

        self.when_analyzing_file()

        self.then_demeter_violation_count_is(1)

    # --- Given ---

    def given_source_code(self, code: str):
        self.source_code = code
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file_path = Path(self.temp_dir.name) / "test_file.py"
        self.file_path.write_text(code)

    # --- When ---

    def when_analyzing_file(self):
        self.result = self.analyzer.analyze_file(self.file_path)

    # --- Then ---

    def then_result_has_ast(self):
        assert self.result is not None
        assert self.result.ast is not None
        assert self.result.file_path == self.file_path

    def then_result_has_syntax_error(self):
        assert self.result is not None
        assert self.result.ast is None
        assert self.result.error is not None
        assert "syntax" in self.result.error.lower()

    def then_demeter_violation_count_is(self, expected: int):
        assert len(self.result.demeter_violations) == expected, (
            f"Expected {expected} Demeter violations, "
            f"got {len(self.result.demeter_violations)}"
        )
