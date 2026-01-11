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

    def visit_Assign(self, node: ast.Assign) -> None:
        """Visit an assignment statement and create VarDefs.

        Handles simple assignments (x = expr) and tuple unpacking (a, b = expr).

        Args:
            node: The Assign AST node
        """
        # An Assign can have multiple targets (e.g., x = y = z = 1)
        # We process each target separately
        for target in node.targets:
            self._process_assignment_target(target, node.value, node)

        # Continue visiting children
        self.generic_visit(node)

    def visit_AugAssign(self, node: ast.AugAssign) -> None:
        """Visit an augmented assignment statement (x += expr).

        Args:
            node: The AugAssign AST node
        """
        # AugAssign target is always a Name, Attribute, or Subscript
        if isinstance(node.target, ast.Name):
            self._add_vardef(node.target.id, node, node, node.lineno)

        # Continue visiting children
        self.generic_visit(node)

    def visit_For(self, node: ast.For) -> None:
        """Visit a for loop and create VarDefs for loop variables.

        Args:
            node: The For AST node
        """
        # The loop target can be a Name or Tuple
        self._process_assignment_target(node.target, node.iter, node)

        # Continue visiting children
        self.generic_visit(node)

    def visit_AsyncFor(self, node: ast.AsyncFor) -> None:
        """Visit an async for loop and create VarDefs for loop variables.

        Args:
            node: The AsyncFor AST node
        """
        # Same as regular for loop
        self._process_assignment_target(node.target, node.iter, node)

        # Continue visiting children
        self.generic_visit(node)

    def visit_With(self, node: ast.With) -> None:
        """Visit a with statement and create VarDefs for 'as' variables.

        Args:
            node: The With AST node
        """
        for item in node.items:
            if item.optional_vars is not None:
                self._process_assignment_target(
                    item.optional_vars, item.context_expr, node
                )

        # Continue visiting children
        self.generic_visit(node)

    def visit_AsyncWith(self, node: ast.AsyncWith) -> None:
        """Visit an async with statement and create VarDefs for 'as' variables.

        Args:
            node: The AsyncWith AST node
        """
        for item in node.items:
            if item.optional_vars is not None:
                self._process_assignment_target(
                    item.optional_vars, item.context_expr, node
                )

        # Continue visiting children
        self.generic_visit(node)

    def visit_Import(self, node: ast.Import) -> None:
        """Visit an import statement and create VarDefs.

        Args:
            node: The Import AST node
        """
        for alias in node.names:
            # Use asname if provided, otherwise use the module name
            # For 'import foo.bar', the bound name is 'foo' (the root)
            name = alias.asname if alias.asname else alias.name.split(".")[0]
            self._add_vardef(name, node, None, node.lineno)

        # Continue visiting children
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        """Visit a from...import statement and create VarDefs.

        Args:
            node: The ImportFrom AST node
        """
        for alias in node.names:
            # Use asname if provided, otherwise use the imported name
            name = alias.asname if alias.asname else alias.name
            self._add_vardef(name, node, None, node.lineno)

        # Continue visiting children
        self.generic_visit(node)

    def _process_assignment_target(
        self,
        target: ast.expr,
        value_expr: ast.expr,
        node: ast.AST,
    ) -> None:
        """Process an assignment target, handling tuple unpacking recursively.

        Args:
            target: The target of the assignment (Name, Tuple, List, etc.)
            value_expr: The value expression being assigned
            node: The AST node for the assignment statement
        """
        if isinstance(target, ast.Name):
            # Simple name: x = expr
            self._add_vardef(target.id, node, value_expr, target.lineno)
        elif isinstance(target, (ast.Tuple, ast.List)):
            # Tuple/list unpacking: a, b = expr or [a, b] = expr
            # Check if RHS is also a tuple/list with same number of elements
            if isinstance(value_expr, (ast.Tuple, ast.List)) and len(
                value_expr.elts
            ) == len(target.elts):
                # Match each target with corresponding value element
                for t, v in zip(target.elts, value_expr.elts):
                    self._process_assignment_target(t, v, node)
            else:
                # Can't statically resolve - use whole expr for each target
                for t in target.elts:
                    self._process_assignment_target(t, value_expr, node)
        # Note: We ignore Starred, Attribute, and Subscript targets

    def _add_vardef(
        self,
        name: str,
        node: ast.AST,
        value_expr: ast.expr | None,
        line: int,
    ) -> None:
        """Add a VarDef to the current scope.

        Args:
            name: The variable name
            node: The AST node for the assignment
            value_expr: The RHS expression (can be None for imports)
            line: The line number
        """
        if self._current_scope is None:
            return

        var_def = VarDef(
            name=name,
            node=node,
            value_expr=value_expr,
            line=line,
            scope=self._current_scope,
        )

        if name not in self._current_scope.defs:
            self._current_scope.defs[name] = []
        self._current_scope.defs[name].append(var_def)


def get_active_def(name: str, line: int, scope: Scope) -> VarDef | None:
    """Find the most recent definition of `name` that is active at `line`.

    Searches the current scope first, then walks up the parent chain if not found.
    A definition is "active" at a line if the definition occurs before that line.

    Args:
        name: Variable name to look up
        line: Line number where the variable is being accessed
        scope: The scope where the access occurs

    Returns:
        The VarDef that is active at that line, or None if not found.
    """
    # Check current scope for definitions of this name
    defs = scope.defs.get(name)
    if defs:
        # Find the most recent definition where def.line < line
        # Definitions are stored in order, so we iterate backwards
        for var_def in reversed(defs):
            if var_def.line < line:
                return var_def

    # Not found in current scope, check parent (recursively)
    if scope.parent is not None:
        return get_active_def(name, line, scope.parent)

    # Not found anywhere
    return None


def resolve_chain(expr: ast.expr, line: int, scope: Scope) -> tuple[int, str]:
    """Resolve an expression through variable definitions to get effective chain.

    This function takes an expression (like `c.method()`) and resolves it through
    variable definitions to compute the effective chain length.

    Args:
        expr: An AST expression (typically ast.Attribute or ast.Call)
        line: Line number where expression occurs
        scope: The scope where expression occurs

    Returns:
        (chain_length, chain_string) - The resolved chain length and string representation

    Example:
        # Given: b = foo.bar; c = b.baz; c.method()
        resolve_chain(c.method(), line=3, scope)
        # Returns: (4, "foo.bar.baz.method")
    """
    # Case 1: Call expression - resolve the func and return that result
    if isinstance(expr, ast.Call):
        return resolve_chain(expr.func, line, scope)

    # Case 2: Attribute access - resolve value and add this attribute
    if isinstance(expr, ast.Attribute):
        base_length, base_str = resolve_chain(expr.value, line, scope)
        return (base_length + 1, f"{base_str}.{expr.attr}")

    # Case 3: Name - look up definition and resolve through it
    if isinstance(expr, ast.Name):
        var_def = get_active_def(expr.id, line, scope)
        if var_def is not None and var_def.value_expr is not None:
            # Found a definition - resolve through it
            return resolve_chain(var_def.value_expr, var_def.line, scope)
        # Not found or no value_expr - it's a base name (undefined or builtin)
        return (1, expr.id)

    # Case 4: Other expression types - can't resolve
    return (1, "<expr>")
