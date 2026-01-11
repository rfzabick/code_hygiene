"""Tests for VarDef and Scope data structures used in multi-statement tracking."""

import ast

from code_hygiene.analysis.def_tracker import Scope, ScopeKind, VarDef


class TestVarDef:
    """Tests for the VarDef dataclass."""

    def test_can_instantiate_with_all_fields(self):
        """VarDef should be instantiable with all required fields."""
        # Given: A simple assignment node from parsed code
        code = "x = foo.bar"
        tree = ast.parse(code)
        assign_node = tree.body[0]
        value_expr = assign_node.value

        # And: A scope to contain the definition
        scope = Scope(kind="module", name="test_module", parent=None)

        # When: We create a VarDef
        var_def = VarDef(
            name="x",
            node=assign_node,
            value_expr=value_expr,
            line=1,
            scope=scope,
        )

        # Then: All fields should be accessible
        assert var_def.name == "x"
        assert var_def.node is assign_node
        assert var_def.value_expr is value_expr
        assert var_def.line == 1
        assert var_def.scope is scope

    def test_value_expr_holds_ast_expression(self):
        """VarDef.value_expr should hold the RHS expression for later analysis."""
        # Given: An assignment with an attribute chain
        code = "result = obj.method().value"
        tree = ast.parse(code)
        assign_node = tree.body[0]
        value_expr = assign_node.value

        scope = Scope(kind="function", name="test_func", parent=None)

        # When: We create a VarDef
        var_def = VarDef(
            name="result",
            node=assign_node,
            value_expr=value_expr,
            line=1,
            scope=scope,
        )

        # Then: We can traverse the value expression
        assert isinstance(var_def.value_expr, ast.Attribute)
        assert var_def.value_expr.attr == "value"


class TestScope:
    """Tests for the Scope dataclass."""

    def test_can_instantiate_with_defaults(self):
        """Scope should be instantiable with default empty defs dict."""
        # When: We create a Scope without specifying defs
        scope = Scope(kind="module", name="my_module", parent=None)

        # Then: defs should default to empty dict
        assert scope.kind == "module"
        assert scope.name == "my_module"
        assert scope.parent is None
        assert scope.defs == {}
        assert isinstance(scope.defs, dict)

    def test_parent_pointer_creates_scope_hierarchy(self):
        """Nested scopes should form a proper hierarchy via parent pointers."""
        # Given: A module-level scope
        module_scope = Scope(kind="module", name="my_module", parent=None)

        # When: We create nested scopes
        class_scope = Scope(kind="class", name="MyClass", parent=module_scope)
        method_scope = Scope(kind="function", name="my_method", parent=class_scope)

        # Then: We can traverse up the hierarchy
        assert method_scope.parent is class_scope
        assert class_scope.parent is module_scope
        assert module_scope.parent is None

        # And: We can access names up the chain
        assert method_scope.parent.name == "MyClass"
        assert method_scope.parent.parent.name == "my_module"

    def test_defs_can_store_multiple_vardefs_for_same_name(self):
        """Multiple definitions of the same variable should be tracked in order."""
        # Given: A scope
        scope = Scope(kind="function", name="process", parent=None)

        # And: Two assignments to the same variable
        code = """
x = foo.bar
x = baz.qux
"""
        tree = ast.parse(code)
        assign1 = tree.body[0]
        assign2 = tree.body[1]

        var_def1 = VarDef(
            name="x",
            node=assign1,
            value_expr=assign1.value,
            line=2,
            scope=scope,
        )
        var_def2 = VarDef(
            name="x",
            node=assign2,
            value_expr=assign2.value,
            line=3,
            scope=scope,
        )

        # When: We add both definitions to the scope
        scope.defs["x"] = [var_def1, var_def2]

        # Then: Both definitions are stored in order
        assert len(scope.defs["x"]) == 2
        assert scope.defs["x"][0] is var_def1
        assert scope.defs["x"][1] is var_def2
        assert scope.defs["x"][0].line == 2
        assert scope.defs["x"][1].line == 3

    def test_scope_kind_accepts_all_valid_values(self):
        """ScopeKind should accept module, class, and function."""
        # When/Then: All scope kinds should be valid
        module_scope = Scope(kind="module", name="mod", parent=None)
        class_scope = Scope(kind="class", name="cls", parent=None)
        func_scope = Scope(kind="function", name="fn", parent=None)

        assert module_scope.kind == "module"
        assert class_scope.kind == "class"
        assert func_scope.kind == "function"


class TestScopeKind:
    """Tests for the ScopeKind type."""

    def test_scope_kind_values(self):
        """ScopeKind should have module, class, and function as valid values."""
        # These are the valid ScopeKind values
        valid_kinds: list[ScopeKind] = ["module", "class", "function"]

        # Create scopes with each kind to verify they're valid
        for kind in valid_kinds:
            scope = Scope(kind=kind, name="test", parent=None)
            assert scope.kind == kind
