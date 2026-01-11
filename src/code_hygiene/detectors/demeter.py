import ast
from dataclasses import dataclass


@dataclass
class DemeterViolation:
    line: int
    column: int
    chain_length: int
    chain: str


class DemeterDetector:
    def __init__(self, max_chain_length: int = 2):
        self.max_chain_length = max_chain_length

    def detect(self, tree: ast.Module) -> list[DemeterViolation]:
        violations = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                chain_length = self._get_chain_length(node.func)
                if chain_length > self.max_chain_length:
                    violations.append(
                        DemeterViolation(
                            line=node.lineno,
                            column=node.col_offset,
                            chain_length=chain_length,
                            chain=self._get_chain_string(node.func),
                        )
                    )
        return violations

    def _get_chain_length(self, node: ast.expr) -> int:
        length = 0
        current = node
        while isinstance(current, ast.Attribute):
            length += 1
            current = current.value
        if isinstance(current, ast.Name):
            # Don't count 'self' or 'cls' as part of the chain
            if current.id not in ("self", "cls"):
                length += 1
        return length

    def _get_chain_string(self, node: ast.expr) -> str:
        parts = []
        current = node
        while isinstance(current, ast.Attribute):
            parts.append(current.attr)
            current = current.value
        if isinstance(current, ast.Name):
            parts.append(current.id)
        return ".".join(reversed(parts))
