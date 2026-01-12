import ast
from dataclasses import dataclass, field

from code_hygiene.analysis.def_tracker import Scope, ScopeBuilder, resolve_chain


@dataclass
class DemeterViolation:
    line: int
    column: int
    chain_length: int
    chain: str
    resolved_chain: str
    source_lines: list[str] = field(default_factory=list)


class _ViolationDetector(ast.NodeVisitor):
    """AST visitor that tracks scope while detecting violations.

    This visitor walks the AST and maintains a reference to the current
    scope, allowing resolve_chain to be called with the correct scope context.
    """

    def __init__(
        self,
        max_chain_length: int,
        root_scope: Scope,
        all_scopes: list[Scope],
        source_lines: list[str],
    ):
        self.max_chain_length = max_chain_length
        self.root_scope = root_scope
        self.all_scopes = all_scopes
        self._source_lines = source_lines
        self.violations: list[DemeterViolation] = []
        self._current_scope = root_scope
        # Map from (kind, name) to scope for quick lookup
        self._scope_stack: list[Scope] = [root_scope]

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        """Visit a class and track scope."""
        # Find the class scope that was created by ScopeBuilder
        class_scope = self._find_child_scope("class", node.name)
        if class_scope:
            self._scope_stack.append(class_scope)
            self._current_scope = class_scope
            self.generic_visit(node)
            self._scope_stack.pop()
            self._current_scope = self._scope_stack[-1]
        else:
            self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        """Visit a function and track scope."""
        self._visit_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        """Visit an async function and track scope."""
        self._visit_function(node)

    def _visit_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        """Handle both sync and async function definitions."""
        func_scope = self._find_child_scope("function", node.name)
        if func_scope:
            self._scope_stack.append(func_scope)
            self._current_scope = func_scope
            self.generic_visit(node)
            self._scope_stack.pop()
            self._current_scope = self._scope_stack[-1]
        else:
            self.generic_visit(node)

    def _find_child_scope(self, kind: str, name: str) -> Scope | None:
        """Find a child scope of the current scope with given kind and name."""
        for scope in self.all_scopes:
            if scope.kind == kind and scope.name == name:
                if scope.parent is self._current_scope:
                    return scope
        return None

    def visit_Call(self, node: ast.Call) -> None:
        """Check if a Call node has a chain that's too long."""
        # Get the immediate chain string (for backward compatibility)
        immediate_chain = self._get_immediate_chain_string(node.func)

        # Resolve the chain through variable definitions
        resolved_length, resolved_chain_str = resolve_chain(
            node.func, node.lineno, self._current_scope
        )

        # Apply self/cls exemption to resolved chain
        resolved_length = self._apply_self_exemption(
            resolved_chain_str, resolved_length
        )

        if resolved_length > self.max_chain_length:
            # Extract source lines for the violation (lineno is 1-indexed)
            source_lines = self._source_lines[node.lineno - 1 : node.end_lineno]
            self.violations.append(
                DemeterViolation(
                    line=node.lineno,
                    column=node.col_offset,
                    chain_length=resolved_length,
                    chain=immediate_chain,
                    resolved_chain=resolved_chain_str,
                    source_lines=source_lines,
                )
            )

        # Continue visiting children (nested calls)
        self.generic_visit(node)

    def _apply_self_exemption(self, chain_str: str, length: int) -> int:
        """Reduce chain length if it starts with self or cls."""
        if chain_str.startswith("self.") or chain_str.startswith("cls."):
            return length - 1
        return length

    def _get_immediate_chain_string(self, node: ast.expr) -> str:
        """Get chain string without resolving through definitions."""
        parts = []
        current = node
        while isinstance(current, ast.Attribute):
            parts.append(current.attr)
            current = current.value
        if isinstance(current, ast.Name):
            parts.append(current.id)
        return ".".join(reversed(parts))


class DemeterDetector:
    def __init__(self, max_chain_length: int = 2):
        self.max_chain_length = max_chain_length

    def detect(
        self, tree: ast.Module, source: str | None = None
    ) -> list[DemeterViolation]:
        # Build scope tree with definitions
        builder = ScopeBuilder()
        root_scope = builder.build(tree)

        # Convert source to lines for extracting violation context
        source_lines = source.splitlines() if source else []

        # Walk tree while tracking scope context
        detector = _ViolationDetector(
            self.max_chain_length, root_scope, builder.all_scopes, source_lines
        )
        detector.visit(tree)

        return detector.violations
