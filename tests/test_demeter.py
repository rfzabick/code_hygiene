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
        self.violations = self.detector.detect(tree)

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
