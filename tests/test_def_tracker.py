"""Tests for VarDef and Scope data structures used in multi-statement tracking."""

import ast

from code_hygiene.analysis.def_tracker import Scope, ScopeBuilder, ScopeKind, VarDef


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


class TestScopeBuilder:
    """Tests for the ScopeBuilder AST visitor."""

    def test_simple_module_creates_single_module_scope(self):
        """A module with no classes or functions should create a single module scope."""
        # Given: A simple module with only a variable assignment
        code = "x = 1"
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Then: We get a single module scope
        assert root.kind == "module"
        assert root.name == "<module>"
        assert root.parent is None

    def test_module_with_one_function_creates_function_child(self):
        """A module with one function should create module scope with function child."""
        # Given: A module with a single function
        code = """
def greet():
    pass
"""
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Then: The root is a module scope
        assert root.kind == "module"
        assert root.name == "<module>"

        # And: There should be a function scope with parent pointing to module
        # We verify this by checking the builder tracked the function scope
        assert len(builder.all_scopes) == 2
        func_scope = builder.all_scopes[1]
        assert func_scope.kind == "function"
        assert func_scope.name == "greet"
        assert func_scope.parent is root

    def test_module_with_one_class_creates_class_child(self):
        """A module with one class should create module scope with class child."""
        # Given: A module with a single class
        code = """
class MyClass:
    pass
"""
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Then: The root is a module scope
        assert root.kind == "module"

        # And: There should be a class scope with parent pointing to module
        assert len(builder.all_scopes) == 2
        class_scope = builder.all_scopes[1]
        assert class_scope.kind == "class"
        assert class_scope.name == "MyClass"
        assert class_scope.parent is root

    def test_class_containing_method_creates_full_hierarchy(self):
        """A class with a method should create module -> class -> function hierarchy."""
        # Given: A module with a class containing a method
        code = """
class Calculator:
    def add(self, a, b):
        return a + b
"""
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        builder.build(tree)

        # Then: We have three scopes in the correct hierarchy
        assert len(builder.all_scopes) == 3

        module_scope = builder.all_scopes[0]
        class_scope = builder.all_scopes[1]
        method_scope = builder.all_scopes[2]

        # Verify module scope
        assert module_scope.kind == "module"
        assert module_scope.name == "<module>"
        assert module_scope.parent is None

        # Verify class scope
        assert class_scope.kind == "class"
        assert class_scope.name == "Calculator"
        assert class_scope.parent is module_scope

        # Verify method scope
        assert method_scope.kind == "function"
        assert method_scope.name == "add"
        assert method_scope.parent is class_scope

    def test_nested_functions_create_correct_parent_chain(self):
        """Nested functions should have correct parent chain."""
        # Given: A module with nested functions
        code = """
def outer():
    def inner():
        pass
"""
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        builder.build(tree)

        # Then: We have three scopes: module, outer, inner
        assert len(builder.all_scopes) == 3

        module_scope = builder.all_scopes[0]
        outer_scope = builder.all_scopes[1]
        inner_scope = builder.all_scopes[2]

        # Verify the parent chain
        assert module_scope.parent is None
        assert outer_scope.parent is module_scope
        assert inner_scope.parent is outer_scope

        # Verify names and kinds
        assert outer_scope.kind == "function"
        assert outer_scope.name == "outer"
        assert inner_scope.kind == "function"
        assert inner_scope.name == "inner"

    def test_async_function_creates_function_scope(self):
        """Async functions should also create function scopes."""
        # Given: A module with an async function
        code = """
async def fetch_data():
    pass
"""
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Then: The async function creates a function scope
        assert len(builder.all_scopes) == 2
        async_scope = builder.all_scopes[1]
        assert async_scope.kind == "function"
        assert async_scope.name == "fetch_data"
        assert async_scope.parent is root

    def test_multiple_functions_at_module_level(self):
        """Multiple functions at module level should all have module as parent."""
        # Given: A module with multiple functions
        code = """
def foo():
    pass

def bar():
    pass
"""
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Then: Both functions have module as parent
        assert len(builder.all_scopes) == 3
        foo_scope = builder.all_scopes[1]
        bar_scope = builder.all_scopes[2]

        assert foo_scope.name == "foo"
        assert foo_scope.parent is root
        assert bar_scope.name == "bar"
        assert bar_scope.parent is root
