"""Data structures for tracking variable definitions across scopes.

This module provides the core data structures needed to detect Law of Demeter
violations that span multiple statements. It tracks:
- Variable definitions (VarDef): where a variable is assigned and what expression it holds
- Scopes (Scope): hierarchical containers for variable definitions

Example usage:
    When analyzing code like:
        b = foo.bar      # line 1
        c = b.baz        # line 2
        c.method()       # line 3

    We track that 'b' holds 'foo.bar' and 'c' holds 'b.baz', allowing us to
    resolve that c.method() is really foo.bar.baz.method() (chain length 4).
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from typing import Literal

# ScopeKind represents the type of scope: module-level, class body, or function body
ScopeKind = Literal["module", "class", "function"]


@dataclass
class VarDef:
    """Represents a variable definition (assignment).

    Tracks where a variable was assigned and what expression was assigned to it,
    enabling chain resolution across multiple statements.

    Attributes:
        name: The variable name being assigned to
        node: The AST node for the assignment statement
        value_expr: The right-hand side expression being assigned
        line: Line number of the assignment
        scope: The scope containing this definition
    """

    name: str
    node: ast.AST
    value_expr: ast.expr
    line: int
    scope: Scope


@dataclass
class Scope:
    """Represents a scope containing variable definitions.

    Scopes form a hierarchy: function scopes can be nested in class scopes,
    which are nested in module scope. This enables proper variable resolution
    following Python's scoping rules.

    Attributes:
        kind: The type of scope (module, class, or function)
        name: The name of the scope (module name, class name, or function name)
        parent: The enclosing scope, or None for module-level scope
        defs: Mapping from variable name to list of VarDefs (multiple assignments
              to the same variable are tracked in order)
    """

    kind: ScopeKind
    name: str
    parent: Scope | None
    defs: dict[str, list[VarDef]] = field(default_factory=dict)


class ScopeBuilder(ast.NodeVisitor):
    """Builds a scope tree from an AST.

    Walks the AST and creates a hierarchy of Scope objects representing
    module, class, and function scopes. Each scope has a parent pointer
    to its enclosing scope.

    Attributes:
        all_scopes: List of all scopes created during the build, in order
                   of creation (module first, then depth-first traversal)
        _current_scope: The scope currently being visited (used internally)
    """

    def __init__(self) -> None:
        """Initialize the ScopeBuilder."""
        self.all_scopes: list[Scope] = []
        self._current_scope: Scope | None = None

    def build(self, tree: ast.Module) -> Scope:
        """Build scope tree from AST.

        Args:
            tree: The AST module node to analyze

        Returns:
            The root (module) scope of the scope tree
        """
        # Create the root module scope
        module_scope = Scope(kind="module", name="<module>", parent=None)
        self.all_scopes.append(module_scope)
        self._current_scope = module_scope

        # Visit all child nodes
        self.generic_visit(tree)

        return module_scope

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        """Visit a class definition and create a class scope.

        Args:
            node: The ClassDef AST node
        """
        # Create a new class scope with current scope as parent
        class_scope = Scope(kind="class", name=node.name, parent=self._current_scope)
        self.all_scopes.append(class_scope)

        # Save current scope and enter the new class scope
        parent_scope = self._current_scope
        self._current_scope = class_scope

        # Visit children (methods, nested classes, etc.)
        self.generic_visit(node)

        # Restore the parent scope
        self._current_scope = parent_scope

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        """Visit a function definition and create a function scope.

        Args:
            node: The FunctionDef AST node
        """
        self._visit_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        """Visit an async function definition and create a function scope.

        Args:
            node: The AsyncFunctionDef AST node
        """
        self._visit_function(node)

    def _visit_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        """Handle both sync and async function definitions.

        Args:
            node: The FunctionDef or AsyncFunctionDef AST node
        """
        # Create a new function scope with current scope as parent
        func_scope = Scope(kind="function", name=node.name, parent=self._current_scope)
        self.all_scopes.append(func_scope)

        # Save current scope and enter the new function scope
        parent_scope = self._current_scope
        self._current_scope = func_scope

        # Visit children (nested functions, nested classes, etc.)
        self.generic_visit(node)

        # Restore the parent scope
        self._current_scope = parent_scope
