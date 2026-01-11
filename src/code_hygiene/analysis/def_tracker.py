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
