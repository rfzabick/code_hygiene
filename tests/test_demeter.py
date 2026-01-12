import ast

from code_hygiene.detectors.demeter import DemeterDetector


class TestDemeterDetector:
    def setup_method(self):
        self.detector = DemeterDetector()
        self.source_code: str = ""
        self.violations: list = []
        self._current_violation = None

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

    def test_allows_self_chains(self):
        """self.foo.bar() is acceptable (self is exempt)"""
        self.given_source_code("self.config.get_value()")

        self.when_detecting_violations()

        self.then_violation_count_is(0)

    # --- Given ---

    def given_source_code(self, code: str):
        self.source_code = code

    # --- When ---

    def when_detecting_violations(self):
        tree = ast.parse(self.source_code)
        self.violations = self.detector.detect(tree, self.source_code)

    # --- Then ---

    def then_violation_count_is(self, expected: int):
        assert len(self.violations) == expected, (
            f"Expected {expected} violations, got {len(self.violations)}"
        )

    def then_violation_at_line(self, line: int):
        self._current_violation = next(
            (v for v in self.violations if v.line == line), None
        )
        assert self._current_violation is not None, f"No violation at line {line}"
        return self

    def has_chain_length(self, expected: int):
        assert self._current_violation.chain_length == expected

    def has_resolved_chain(self, expected: str):
        assert self._current_violation.resolved_chain == expected
        return self

    def has_chain(self, expected: str):
        assert self._current_violation.chain == expected
        return self

    def has_source_lines(self, expected: list[str]):
        assert self._current_violation.source_lines == expected, (
            f"Expected source_lines {expected!r}, "
            f"got {self._current_violation.source_lines!r}"
        )
        return self


class TestSourceLinesCapture:
    """Tests for capturing source code lines in violations."""

    def setup_method(self):
        self.detector = DemeterDetector()
        self.source_code: str = ""
        self.violations: list = []
        self._current_violation = None

    def test_captures_single_line_source(self):
        """Single-line violations capture the line"""
        self.given_source_code("result = a.b.c()")

        self.when_detecting_violations()

        self.then_violation_count_is(1)
        self.then_violation_at_line(1).has_source_lines(["result = a.b.c()"])

    def test_captures_multiline_source(self):
        """Multiline expressions capture all lines of the call"""
        self.given_source_code(
            """\
result = (
    obj.first
    .second
    .third()
)
"""
        )

        self.when_detecting_violations()

        # The call starts at line 2 (obj.first) and ends at line 4 (.third())
        self.then_violation_count_is(1)
        self.then_violation_at_line(2).has_source_lines(
            [
                "    obj.first",
                "    .second",
                "    .third()",
            ]
        )

    def test_no_source_lines_when_source_not_provided(self):
        """When source is not provided, source_lines is empty"""
        self.given_source_code("result = a.b.c()")
        tree = ast.parse(self.source_code)

        # Call without source
        self.violations = self.detector.detect(tree)

        assert len(self.violations) == 1
        assert self.violations[0].source_lines == []

    # --- Given ---

    def given_source_code(self, code: str):
        self.source_code = code

    # --- When ---

    def when_detecting_violations(self):
        tree = ast.parse(self.source_code)
        self.violations = self.detector.detect(tree, self.source_code)

    # --- Then ---

    def then_violation_count_is(self, expected: int):
        assert len(self.violations) == expected, (
            f"Expected {expected} violations, got {len(self.violations)}"
        )

    def then_violation_at_line(self, line: int):
        self._current_violation = next(
            (v for v in self.violations if v.line == line), None
        )
        assert self._current_violation is not None, f"No violation at line {line}"
        return self

    def has_source_lines(self, expected: list[str]):
        assert self._current_violation.source_lines == expected, (
            f"Expected source_lines {expected!r}, "
            f"got {self._current_violation.source_lines!r}"
        )
        return self


class TestMultiStatementDetection:
    """Tests for multi-statement Law of Demeter violation detection."""

    def setup_method(self):
        self.detector = DemeterDetector()
        self.source_code: str = ""
        self.violations: list = []
        self._current_violation = None

    def test_detects_multi_statement_chain_in_module_scope(self):
        """Chains spanning multiple statements should be detected."""
        self.given_source_code(
            """\
b = foo.bar
c = b.baz
c.method()
"""
        )

        self.when_detecting_violations()

        # c.method() resolves to foo.bar.baz.method (chain length 4)
        self.then_violation_count_is(1)
        self.then_violation_at_line(3).has_chain_length(4)
        self.then_violation_at_line(3).has_resolved_chain("foo.bar.baz.method")
        self.then_violation_at_line(3).has_chain("c.method")

    def test_detects_multi_statement_chain_in_function_scope(self):
        """Chains inside functions should be detected."""
        self.given_source_code(
            """\
def process():
    b = foo.bar
    c = b.baz
    c.method()
"""
        )

        self.when_detecting_violations()

        # c.method() inside function resolves to foo.bar.baz.method (chain length 4)
        self.then_violation_count_is(1)
        self.then_violation_at_line(4).has_chain_length(4)
        self.then_violation_at_line(4).has_resolved_chain("foo.bar.baz.method")

    def test_detects_multi_statement_chain_in_class_scope(self):
        """Chains in class bodies should be detected."""
        self.given_source_code(
            """\
class MyClass:
    b = foo.bar
    c = b.baz
    c.method()
"""
        )

        self.when_detecting_violations()

        # c.method() in class body resolves to foo.bar.baz.method (chain length 4)
        self.then_violation_count_is(1)
        self.then_violation_at_line(4).has_chain_length(4)
        self.then_violation_at_line(4).has_resolved_chain("foo.bar.baz.method")

    def test_detects_chain_in_nested_scope(self):
        """Chains in nested scopes (method inside class) should be detected."""
        self.given_source_code(
            """\
class MyClass:
    def process(self):
        b = foo.bar
        c = b.baz
        c.method()
"""
        )

        self.when_detecting_violations()

        # c.method() in method resolves to foo.bar.baz.method (chain length 4)
        self.then_violation_count_is(1)
        self.then_violation_at_line(5).has_chain_length(4)
        self.then_violation_at_line(5).has_resolved_chain("foo.bar.baz.method")

    def test_single_expression_chain_still_detected(self):
        """Single-expression chains should still work as before."""
        self.given_source_code("result = a.b.c()")

        self.when_detecting_violations()

        self.then_violation_count_is(1)
        self.then_violation_at_line(1).has_chain_length(3)
        self.then_violation_at_line(1).has_resolved_chain("a.b.c")
        self.then_violation_at_line(1).has_chain("a.b.c")

    def test_resolved_chain_differs_from_immediate_chain(self):
        """resolved_chain shows full chain, chain shows immediate expression."""
        self.given_source_code(
            """\
x = a.b.c
x.d()
"""
        )

        self.when_detecting_violations()

        self.then_violation_count_is(1)
        # chain is the immediate expression "x.d"
        # resolved_chain is "a.b.c.d"
        self.then_violation_at_line(2).has_chain("x.d")
        self.then_violation_at_line(2).has_resolved_chain("a.b.c.d")
        self.then_violation_at_line(2).has_chain_length(4)

    # --- Given ---

    def given_source_code(self, code: str):
        self.source_code = code

    # --- When ---

    def when_detecting_violations(self):
        tree = ast.parse(self.source_code)
        self.violations = self.detector.detect(tree, self.source_code)

    # --- Then ---

    def then_violation_count_is(self, expected: int):
        assert len(self.violations) == expected, (
            f"Expected {expected} violations, got {len(self.violations)}: {self.violations}"
        )

    def then_violation_at_line(self, line: int):
        self._current_violation = next(
            (v for v in self.violations if v.line == line), None
        )
        assert self._current_violation is not None, (
            f"No violation at line {line}. Violations: {self.violations}"
        )
        return self

    def has_chain_length(self, expected: int):
        assert self._current_violation.chain_length == expected, (
            f"Expected chain_length {expected}, got {self._current_violation.chain_length}"
        )
        return self

    def has_resolved_chain(self, expected: str):
        assert self._current_violation.resolved_chain == expected, (
            f"Expected resolved_chain '{expected}', got '{self._current_violation.resolved_chain}'"
        )
        return self

    def has_chain(self, expected: str):
        assert self._current_violation.chain == expected, (
            f"Expected chain '{expected}', got '{self._current_violation.chain}'"
        )
        return self
