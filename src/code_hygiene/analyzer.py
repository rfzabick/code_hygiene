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
            demeter_violations = self.demeter_detector.detect(tree, source)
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
