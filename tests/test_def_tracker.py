"""Tests for VarDef and Scope data structures used in multi-statement tracking."""

import ast

from code_hygiene.analysis.def_tracker import (
    Scope,
    ScopeBuilder,
    ScopeKind,
    VarDef,
    get_active_def,
)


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


class TestAssignmentCollection:
    """Tests for ScopeBuilder assignment collection."""

    def test_simple_assignment_creates_vardef_in_correct_scope(self):
        """Simple assignment `x = expr` should create VarDef in current scope."""
        # Given: Code with a simple assignment
        code = "x = foo.bar"
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Then: A VarDef for 'x' is created in the module scope
        assert "x" in root.defs
        assert len(root.defs["x"]) == 1
        var_def = root.defs["x"][0]
        assert var_def.name == "x"
        assert var_def.line == 1
        assert var_def.scope is root
        # The value_expr should be foo.bar (an Attribute node)
        assert isinstance(var_def.value_expr, ast.Attribute)
        assert var_def.value_expr.attr == "bar"

    def test_simple_assignment_in_function_scope(self):
        """Assignment inside function should create VarDef in function scope."""
        # Given: Code with assignment inside a function
        code = """
def process():
    result = data.transform()
"""
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Then: 'result' is in the function scope, not module scope
        func_scope = builder.all_scopes[1]
        assert func_scope.name == "process"
        assert "result" in func_scope.defs
        assert "result" not in root.defs

        var_def = func_scope.defs["result"][0]
        assert var_def.name == "result"
        assert var_def.scope is func_scope

    def test_tuple_unpacking_creates_multiple_vardefs(self):
        """Tuple unpacking `a, b = expr1, expr2` should create VarDef for each target."""
        # Given: Code with tuple unpacking assignment
        code = "a, b = foo.x, bar.y"
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Then: VarDefs for both 'a' and 'b' are created
        assert "a" in root.defs
        assert "b" in root.defs
        assert len(root.defs["a"]) == 1
        assert len(root.defs["b"]) == 1

        # 'a' should have foo.x as value_expr
        var_def_a = root.defs["a"][0]
        assert var_def_a.name == "a"
        assert isinstance(var_def_a.value_expr, ast.Attribute)
        assert var_def_a.value_expr.attr == "x"

        # 'b' should have bar.y as value_expr
        var_def_b = root.defs["b"][0]
        assert var_def_b.name == "b"
        assert isinstance(var_def_b.value_expr, ast.Attribute)
        assert var_def_b.value_expr.attr == "y"

    def test_tuple_unpacking_from_single_value(self):
        """Tuple unpacking `a, b = some_tuple` should use whole expr for each target."""
        # Given: Code with tuple unpacking from a single expression
        code = "a, b = some_tuple"
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Then: VarDefs for both 'a' and 'b' are created
        assert "a" in root.defs
        assert "b" in root.defs

        # Both should have some_tuple as value_expr (can't resolve statically)
        var_def_a = root.defs["a"][0]
        var_def_b = root.defs["b"][0]
        assert isinstance(var_def_a.value_expr, ast.Name)
        assert var_def_a.value_expr.id == "some_tuple"
        assert isinstance(var_def_b.value_expr, ast.Name)
        assert var_def_b.value_expr.id == "some_tuple"

    def test_augmented_assignment_creates_vardef(self):
        """Augmented assignment `x += expr` should create VarDef for x."""
        # Given: Code with augmented assignment
        code = "x += value.amount"
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Then: A VarDef for 'x' is created
        assert "x" in root.defs
        assert len(root.defs["x"]) == 1
        var_def = root.defs["x"][0]
        assert var_def.name == "x"
        assert var_def.line == 1
        # value_expr is the AugAssign node itself
        assert isinstance(var_def.value_expr, ast.AugAssign)

    def test_for_loop_variable_creates_vardef(self):
        """For loop `for x in iter` should create VarDef for loop variable."""
        # Given: Code with a for loop
        code = """
for item in collection.items():
    pass
"""
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Then: A VarDef for 'item' is created
        assert "item" in root.defs
        assert len(root.defs["item"]) == 1
        var_def = root.defs["item"][0]
        assert var_def.name == "item"
        # value_expr is the iter expression (collection.items())
        assert isinstance(var_def.value_expr, ast.Call)

    def test_for_loop_tuple_unpacking(self):
        """For loop with tuple unpacking should create VarDef for each variable."""
        # Given: Code with tuple unpacking in for loop
        code = """
for key, value in data.items():
    pass
"""
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Then: VarDefs for both 'key' and 'value' are created
        assert "key" in root.defs
        assert "value" in root.defs
        # Both have the iter expression as value_expr
        var_def_key = root.defs["key"][0]
        var_def_value = root.defs["value"][0]
        assert isinstance(var_def_key.value_expr, ast.Call)
        assert isinstance(var_def_value.value_expr, ast.Call)

    def test_with_statement_creates_vardef(self):
        """With statement `with expr as x` should create VarDef for x."""
        # Given: Code with a with statement
        code = """
with open(path) as f:
    pass
"""
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Then: A VarDef for 'f' is created
        assert "f" in root.defs
        assert len(root.defs["f"]) == 1
        var_def = root.defs["f"][0]
        assert var_def.name == "f"
        # value_expr is the context expression (open(path))
        assert isinstance(var_def.value_expr, ast.Call)

    def test_with_statement_without_as_clause(self):
        """With statement without 'as' clause should not create VarDef."""
        # Given: Code with a with statement without as clause
        code = """
with lock:
    pass
"""
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Then: No VarDef is created (no variable is assigned)
        assert len(root.defs) == 0

    def test_import_statement_creates_vardef(self):
        """Import statement `import foo` should create VarDef for foo."""
        # Given: Code with an import statement
        code = "import os"
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Then: A VarDef for 'os' is created
        assert "os" in root.defs
        assert len(root.defs["os"]) == 1
        var_def = root.defs["os"][0]
        assert var_def.name == "os"

    def test_import_with_alias_creates_vardef_for_alias(self):
        """Import statement `import foo as f` should create VarDef for f."""
        # Given: Code with an aliased import
        code = "import numpy as np"
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Then: A VarDef for 'np' is created (not 'numpy')
        assert "np" in root.defs
        assert "numpy" not in root.defs
        var_def = root.defs["np"][0]
        assert var_def.name == "np"

    def test_from_import_creates_vardef(self):
        """From import `from bar import baz` should create VarDef for baz."""
        # Given: Code with a from import statement
        code = "from os import path"
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Then: A VarDef for 'path' is created
        assert "path" in root.defs
        assert len(root.defs["path"]) == 1
        var_def = root.defs["path"][0]
        assert var_def.name == "path"

    def test_from_import_with_alias_creates_vardef_for_alias(self):
        """From import `from bar import baz as b` should create VarDef for b."""
        # Given: Code with an aliased from import
        code = "from os.path import join as pjoin"
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Then: A VarDef for 'pjoin' is created (not 'join')
        assert "pjoin" in root.defs
        assert "join" not in root.defs
        var_def = root.defs["pjoin"][0]
        assert var_def.name == "pjoin"

    def test_multiple_imports_in_one_statement(self):
        """Import statement `import a, b` should create VarDef for each."""
        # Given: Code with multiple imports
        code = "import os, sys"
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Then: VarDefs for both 'os' and 'sys' are created
        assert "os" in root.defs
        assert "sys" in root.defs

    def test_multiple_from_imports(self):
        """From import `from x import a, b` should create VarDef for each."""
        # Given: Code with multiple from imports
        code = "from os import path, getcwd"
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Then: VarDefs for both 'path' and 'getcwd' are created
        assert "path" in root.defs
        assert "getcwd" in root.defs

    def test_assignment_in_nested_scope(self):
        """Assignments in nested scopes should go to correct scope."""
        # Given: Code with assignments at multiple scope levels
        code = """
module_var = foo.bar

class MyClass:
    class_var = baz.qux

    def method(self):
        method_var = data.value
"""
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        builder.build(tree)

        # Then: Each assignment is in the correct scope
        module_scope = builder.all_scopes[0]
        class_scope = builder.all_scopes[1]
        method_scope = builder.all_scopes[2]

        assert "module_var" in module_scope.defs
        assert "module_var" not in class_scope.defs
        assert "module_var" not in method_scope.defs

        assert "class_var" in class_scope.defs
        assert "class_var" not in module_scope.defs
        assert "class_var" not in method_scope.defs

        assert "method_var" in method_scope.defs
        assert "method_var" not in module_scope.defs
        assert "method_var" not in class_scope.defs

    def test_multiple_assignments_to_same_variable(self):
        """Multiple assignments to same variable should create multiple VarDefs."""
        # Given: Code with multiple assignments to the same variable
        code = """
x = first.value
x = second.value
x = third.value
"""
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Then: All three VarDefs are stored in order
        assert "x" in root.defs
        assert len(root.defs["x"]) == 3
        assert root.defs["x"][0].line == 2
        assert root.defs["x"][1].line == 3
        assert root.defs["x"][2].line == 4

    def test_nested_tuple_unpacking(self):
        """Nested tuple unpacking should handle nested targets."""
        # Given: Code with nested tuple unpacking
        code = "(a, b), c = nested_tuple"
        tree = ast.parse(code)

        # When: We build the scope tree
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Then: VarDefs for all three variables are created
        assert "a" in root.defs
        assert "b" in root.defs
        assert "c" in root.defs


class TestGetActiveDef:
    """Tests for the get_active_def lookup function."""

    def test_single_definition_returns_that_def(self):
        """Variable with single definition returns that def when accessed after."""
        # Given: Code with a single assignment
        code = """
b = foo.bar
b.method()
"""
        tree = ast.parse(code)
        builder = ScopeBuilder()
        root = builder.build(tree)

        # When: We look up 'b' at line 3 (the access line)
        result = get_active_def("b", 3, root)

        # Then: We get the VarDef from line 2
        assert result is not None
        assert result.name == "b"
        assert result.line == 2

    def test_multiple_definitions_returns_most_recent_before_access(self):
        """Variable with multiple definitions returns most recent before access line."""
        # Given: Code with multiple assignments to the same variable
        code = """
b = foo.bar
b.method1()
b = x.y
b.method2()
"""
        tree = ast.parse(code)
        builder = ScopeBuilder()
        root = builder.build(tree)

        # When: We look up 'b' at line 3 (first access)
        result1 = get_active_def("b", 3, root)

        # Then: We get the first definition (line 2)
        assert result1 is not None
        assert result1.line == 2

        # When: We look up 'b' at line 5 (second access)
        result2 = get_active_def("b", 5, root)

        # Then: We get the second definition (line 4)
        assert result2 is not None
        assert result2.line == 4

    def test_access_before_any_definition_returns_none(self):
        """Variable accessed before any definition returns None."""
        # Given: Code where variable is used before being defined
        code = """
print(x)
x = value
"""
        tree = ast.parse(code)
        builder = ScopeBuilder()
        root = builder.build(tree)

        # When: We look up 'x' at line 2 (before definition at line 3)
        result = get_active_def("x", 2, root)

        # Then: We get None (no definition active yet)
        assert result is None

    def test_variable_not_in_scope_returns_none(self):
        """Variable not defined in scope returns None."""
        # Given: Code with one variable defined
        code = """
x = foo.bar
"""
        tree = ast.parse(code)
        builder = ScopeBuilder()
        root = builder.build(tree)

        # When: We look up 'y' which is never defined
        result = get_active_def("y", 2, root)

        # Then: We get None
        assert result is None

    def test_variable_in_parent_scope_is_found(self):
        """Variable defined in parent scope is found via scope chain lookup."""
        # Given: Code with variable in module scope, accessed in function scope
        code = """
x = foo.bar

def process():
    x.method()
"""
        tree = ast.parse(code)
        builder = ScopeBuilder()
        builder.build(tree)

        # The function scope is builder.all_scopes[1]
        func_scope = builder.all_scopes[1]
        assert func_scope.name == "process"

        # When: We look up 'x' in the function scope at line 5
        result = get_active_def("x", 5, func_scope)

        # Then: We find the definition from parent (module) scope
        assert result is not None
        assert result.name == "x"
        assert result.line == 2

    def test_variable_shadowed_in_inner_scope_uses_inner_def(self):
        """Variable shadowed in inner scope uses inner scope's definition."""
        # Given: Code with variable shadowed in function
        code = """
x = foo.bar

def process():
    x = baz.qux
    x.method()
"""
        tree = ast.parse(code)
        builder = ScopeBuilder()
        builder.build(tree)

        func_scope = builder.all_scopes[1]
        assert func_scope.name == "process"

        # When: We look up 'x' in the function scope at line 6
        result = get_active_def("x", 6, func_scope)

        # Then: We get the inner (function) scope's definition, not module's
        assert result is not None
        assert result.name == "x"
        assert result.line == 5  # The definition inside the function

    def test_access_on_same_line_as_definition_uses_previous_def(self):
        """Access on same line as definition uses previous def, not current."""
        # Given: Code where variable is accessed and redefined on same line
        # (This can happen with augmented assignment or other patterns)
        code = """
x = foo.bar
x = x.method()
"""
        tree = ast.parse(code)
        builder = ScopeBuilder()
        root = builder.build(tree)

        # When: We look up 'x' at line 3 (where x = x.method() happens)
        # The access to 'x' on RHS should see the previous definition
        result = get_active_def("x", 3, root)

        # Then: We get the first definition (line 2), not the one being defined on line 3
        assert result is not None
        assert result.line == 2


class TestResolveChain:
    """Tests for the resolve_chain function."""

    def test_direct_chain_resolves_to_itself(self):
        """Direct chain `a.b.c.d()` resolves to itself (length 4)."""
        # Given: Code with a direct chain call
        code = "a.b.c.d()"
        tree = ast.parse(code)
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Get the expression (the Call node)
        expr_stmt = tree.body[0]
        call_expr = expr_stmt.value

        # When: We resolve the chain
        from code_hygiene.analysis.def_tracker import resolve_chain

        length, chain_str = resolve_chain(call_expr, 1, root)

        # Then: We get length 4 and the chain string
        assert length == 4
        assert chain_str == "a.b.c.d"

    def test_single_variable_undefined_resolves_with_length_2(self):
        """Single variable `x.method()` where x is undefined resolves to length 2."""
        # Given: Code with undefined variable
        code = "x.method()"
        tree = ast.parse(code)
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Get the expression
        expr_stmt = tree.body[0]
        call_expr = expr_stmt.value

        # When: We resolve the chain
        from code_hygiene.analysis.def_tracker import resolve_chain

        length, chain_str = resolve_chain(call_expr, 1, root)

        # Then: We get length 2 (x.method)
        assert length == 2
        assert chain_str == "x.method"

    def test_basic_chain_resolution_from_corpus(self):
        """Basic chain resolution through variable definitions from corpus."""
        # Given: Code from basic.py corpus file
        # b = foo.bar
        # c = b.baz
        # c.method()
        import pathlib

        corpus_path = (
            pathlib.Path(__file__).parent
            / "resources/codebases/multi_statement_chain/basic.py"
        )
        code = corpus_path.read_text()
        tree = ast.parse(code)
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Get the expression c.method() on line 3
        expr_stmt = tree.body[2]
        call_expr = expr_stmt.value

        # When: We resolve the chain
        from code_hygiene.analysis.def_tracker import resolve_chain

        length, chain_str = resolve_chain(call_expr, 3, root)

        # Then: We get length 4 (foo.bar.baz.method)
        assert length == 4
        assert chain_str == "foo.bar.baz.method"

    def test_reassignment_chain_resolution_from_corpus(self):
        """Chain resolution after reassignment from corpus."""
        # Given: Code from reassignment.py corpus file
        # b = foo.bar
        # b.method1()
        # b = x.y
        # b.method2()
        import pathlib

        corpus_path = (
            pathlib.Path(__file__).parent
            / "resources/codebases/multi_statement_chain/reassignment.py"
        )
        code = corpus_path.read_text()
        tree = ast.parse(code)
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Test first access: b.method1() on line 2
        expr_stmt1 = tree.body[1]
        call_expr1 = expr_stmt1.value

        from code_hygiene.analysis.def_tracker import resolve_chain

        length1, chain_str1 = resolve_chain(call_expr1, 2, root)
        # b was assigned foo.bar, so b.method1() = foo.bar.method1 = length 3
        assert length1 == 3
        assert chain_str1 == "foo.bar.method1"

        # Test second access: b.method2() on line 4
        expr_stmt2 = tree.body[3]
        call_expr2 = expr_stmt2.value

        length2, chain_str2 = resolve_chain(call_expr2, 4, root)
        # b was reassigned x.y, so b.method2() = x.y.method2 = length 3
        assert length2 == 3
        assert chain_str2 == "x.y.method2"

    def test_nested_resolution_through_multiple_variables(self):
        """Nested resolution through multiple variable definitions."""
        # Given: Code with multiple levels of indirection
        code = """
a = obj.prop
b = a.method()
c = b.result
c.final()
"""
        tree = ast.parse(code)
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Get the expression c.final() on line 5
        expr_stmt = tree.body[3]
        call_expr = expr_stmt.value

        from code_hygiene.analysis.def_tracker import resolve_chain

        length, chain_str = resolve_chain(call_expr, 5, root)

        # c = b.result, b = a.method(), a = obj.prop
        # c.final() -> b.result.final() -> a.method().result.final() -> obj.prop.method.result.final
        # length = 5
        assert length == 5
        assert chain_str == "obj.prop.method.result.final"

    def test_resolution_stops_at_undefined_names(self):
        """Resolution stops at undefined names (builtins, parameters, etc.)."""
        # Given: Code where some variables are undefined
        code = """
y = x.value
y.method()
"""
        tree = ast.parse(code)
        builder = ScopeBuilder()
        root = builder.build(tree)

        # Get the expression y.method() on line 3
        expr_stmt = tree.body[1]
        call_expr = expr_stmt.value

        from code_hygiene.analysis.def_tracker import resolve_chain

        length, chain_str = resolve_chain(call_expr, 3, root)

        # y = x.value, so y.method() = x.value.method = length 3
        # x is undefined so resolution stops there
        assert length == 3
        assert chain_str == "x.value.method"

    def test_call_expression_resolves_func(self):
        """Call expression resolves its func attribute."""
        # Given: A simple call expression
        code = "obj.method()"
        tree = ast.parse(code)
        builder = ScopeBuilder()
        root = builder.build(tree)

        expr_stmt = tree.body[0]
        call_expr = expr_stmt.value

        from code_hygiene.analysis.def_tracker import resolve_chain

        length, chain_str = resolve_chain(call_expr, 1, root)

        # obj.method() has length 2
        assert length == 2
        assert chain_str == "obj.method"

    def test_attribute_on_call_result(self):
        """Attribute access on call result resolves correctly."""
        # Given: Attribute access on a call result
        code = "obj.method().result"
        tree = ast.parse(code)
        builder = ScopeBuilder()
        root = builder.build(tree)

        expr_stmt = tree.body[0]
        attr_expr = expr_stmt.value

        from code_hygiene.analysis.def_tracker import resolve_chain

        length, chain_str = resolve_chain(attr_expr, 1, root)

        # obj.method().result has length 3
        assert length == 3
        assert chain_str == "obj.method.result"

    def test_simple_name_undefined_returns_length_1(self):
        """Simple undefined name returns length 1."""
        # Given: A simple name expression
        code = "x"
        tree = ast.parse(code)
        builder = ScopeBuilder()
        root = builder.build(tree)

        expr_stmt = tree.body[0]
        name_expr = expr_stmt.value

        from code_hygiene.analysis.def_tracker import resolve_chain

        length, chain_str = resolve_chain(name_expr, 1, root)

        # x is undefined, so length 1
        assert length == 1
        assert chain_str == "x"

    def test_simple_name_defined_resolves_to_definition(self):
        """Simple name with definition resolves through definition."""
        # Given: A name that has a definition
        code = """
x = obj.attr
x
"""
        tree = ast.parse(code)
        builder = ScopeBuilder()
        root = builder.build(tree)

        expr_stmt = tree.body[1]
        name_expr = expr_stmt.value

        from code_hygiene.analysis.def_tracker import resolve_chain

        length, chain_str = resolve_chain(name_expr, 3, root)

        # x = obj.attr, so x resolves to obj.attr = length 2
        assert length == 2
        assert chain_str == "obj.attr"

    def test_other_expression_types_return_placeholder(self):
        """Other expression types (literals, etc.) return placeholder."""
        # Given: A literal expression
        code = "123"
        tree = ast.parse(code)
        builder = ScopeBuilder()
        root = builder.build(tree)

        expr_stmt = tree.body[0]
        literal_expr = expr_stmt.value

        from code_hygiene.analysis.def_tracker import resolve_chain

        length, chain_str = resolve_chain(literal_expr, 1, root)

        # Can't resolve a literal, return placeholder
        assert length == 1
        assert chain_str == "<expr>"

    def test_chained_calls_resolve_correctly(self):
        """Chained method calls resolve correctly."""
        # Given: Chained method calls
        code = "obj.method1().method2().method3()"
        tree = ast.parse(code)
        builder = ScopeBuilder()
        root = builder.build(tree)

        expr_stmt = tree.body[0]
        call_expr = expr_stmt.value

        from code_hygiene.analysis.def_tracker import resolve_chain

        length, chain_str = resolve_chain(call_expr, 1, root)

        # obj.method1().method2().method3() has length 4
        assert length == 4
        assert chain_str == "obj.method1.method2.method3"
