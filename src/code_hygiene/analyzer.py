import ast
from dataclasses import dataclass
from pathlib import Path


@dataclass
class AnalysisResult:
    file_path: Path
    ast: ast.Module | None = None
    error: str | None = None


class Analyzer:
    def analyze_file(self, file_path: Path) -> AnalysisResult:
        source = file_path.read_text()
        try:
            tree = ast.parse(source, filename=str(file_path))
            return AnalysisResult(ast=tree, file_path=file_path)
        except SyntaxError as e:
            return AnalysisResult(
                ast=None,
                file_path=file_path,
                error=f"Syntax error at line {e.lineno}: {e.msg}",
            )
