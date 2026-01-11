# Multi-Statement Law of Demeter Detection

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Detect Law of Demeter violations that span multiple statements, where a chain is built up through intermediate variable assignments.

**Architecture:** Build a def-tracking layer on top of AST that tracks variable assignments sequentially, then resolves chains through their definitions to compute effective chain length.

**Tech Stack:** Python ast module (existing), no new dependencies

---

## Problem Statement

Current detection finds single-expression chains:
```python
a.b.c.d()  # Detected: chain length 4
```

But misses equivalent violations split across statements:
```python
b = foo.bar      # Assignment
c = b.baz        # Assignment
c.method()       # Looks like chain of 2, but really foo.bar.baz.method (4)
```

## Design

### Core Data Structure: DefTracker

Track variable definitions as they occur sequentially. Each assignment creates a new "version" of a variable.

```python
@dataclass
class VarDef:
    name: str
    node: ast.AST           # The assignment node
    value_expr: ast.expr    # The RHS expression
    line: int
    scope: Scope            # Which scope this belongs to

@dataclass
class Scope:
    kind: Literal["module", "class", "function"]
    name: str
    parent: Scope | None
    defs: dict[str, list[VarDef]]  # name -> list of definitions (in order)
```

### Algorithm

**Phase 1: Collect Definitions**

Walk AST, for each scope (module, class, function):
1. Track all assignments: `name = expr`
2. Store in order so we know which def is "active" at any point
3. Handle: simple assignment, tuple unpacking, augmented assignment, for loops, with statements, import statements

**Phase 2: Resolve Chains**

For each attribute access or method call:
1. Find the root name (e.g., `c` in `c.method()`)
2. Look up the active definition at that line
3. If the definition's RHS is itself a chain, recursively resolve
4. Sum up the total chain length

**Phase 3: Report**

Report violations where resolved chain length exceeds threshold.

### Scope Handling

| Scope | Assignments to Track |
|-------|---------------------|
| Module | Top-level `x = ...` |
| Class | Class body `x = ...` (class attributes) |
| Function | Local `x = ...`, parameters |

Nested scopes: A function can read from enclosing module/class scope, but assignments create local variables (unless `global`/`nonlocal`).

### Multiple Assignments (Same Variable)

Each assignment creates a new "version". Accesses use whichever version is active at that line.

```python
b = foo.bar       # b_v1 active from here
b.method1()       # resolves through b_v1 → foo.bar.method1
b = x.y           # b_v2 active from here
b.method2()       # resolves through b_v2 → x.y.method2
```

Implementation: Store definitions in a list per variable. When resolving, find the most recent definition with `line < access_line`.

---

## Limitations (Current Scope)

### Not Handling: Control Flow

```python
if condition:
    b = foo.bar
else:
    b = x.y
b.method()  # Could be either chain
```

**Current approach:** Ignore control flow. Use the most recent assignment by line number. This may produce false positives/negatives.

**Future:** Implement proper reaching definitions with control flow graph.

### Not Handling: Interprocedural

```python
def get_bar(foo):
    return foo.bar

b = get_bar(obj)
b.baz()  # We don't know b came from obj.bar
```

**Current approach:** Don't trace through function calls. The chain `b.baz()` is length 2.

**Future:** Build call graph, inline simple getters, or use type information.

### Not Handling: Dynamic Attribute Access

```python
attr = "bar"
getattr(foo, attr).baz()  # Can't resolve statically
```

**Current approach:** Ignore. Only handle static attribute access.

### Not Handling: Comprehensions as Sources

```python
items = [x.foo for x in things]
items[0].bar()  # Hard to track
```

**Current approach:** Don't resolve through comprehensions or subscripts.

---

## Testing Strategy

### Behavioral Testing with Corpus

Instead of unit tests tightly coupled to implementation details, use a corpus-driven behavioral testing approach.

**Corpus Location:** `tests/resources/codebases/`

### Corpus Organization

Choose representation based on what's being tested:

| Testing Need | Corpus Style |
|--------------|--------------|
| Single pattern detection | Minimal `.py` files showing the pattern |
| Scope handling | Small files with module/class/function scopes |
| Multi-file behavior | Realistic mini-projects with directory structure |
| Edge cases | Isolated pattern files |

### Expectation Files

**Sidecar files** (`.expected.yaml`) when expectations are readable:
```
tests/resources/codebases/
├── multi_statement_chain/
│   ├── basic.py
│   └── basic.expected.yaml
```

Example `basic.expected.yaml`:
```yaml
violations:
  - line: 5
    chain_length: 4
    resolved_chain: "foo.bar.baz.method"
    via:
      - variable: c
        definition_line: 4
        resolves_to: "b.baz"
      - variable: b
        definition_line: 3
        resolves_to: "foo.bar"
```

**Inline assertions** when fine-grained control needed:
```python
def test_reassignment_creates_new_version():
    source = textwrap.dedent("""
        b = foo.bar       # b_v1
        b.method1()       # should resolve through b_v1
        b = x.y           # b_v2
        b.method2()       # should resolve through b_v2
    """)
    violations = analyze(source)
    assert violations[0].resolved_chain == "foo.bar.method1"
    assert violations[1].resolved_chain == "x.y.method2"
```

### Test Categories

1. **Pattern Detection Tests** - Does it find the violation?
2. **Chain Resolution Tests** - Does it resolve through definitions correctly?
3. **Scope Tests** - Does it respect module/class/function boundaries?
4. **Edge Case Tests** - Multiple assignments, shadowing, nested scopes

### Not Testing (v2)

- Transformation/codemod output
- Fix suggestions
- LibCST integration

---

## Tasks

### Task 1: VarDef and Scope Data Structures

**Files:**
- Create: `src/code_hygiene/analysis/def_tracker.py`
- Create: `tests/test_def_tracker.py`

Implement the core data structures:
- `VarDef` dataclass
- `Scope` dataclass with parent pointer
- `ScopeKind` enum (module, class, function)

### Task 2: Scope Builder

**Files:**
- Modify: `src/code_hygiene/analysis/def_tracker.py`
- Modify: `tests/test_def_tracker.py`

Implement `ScopeBuilder` that walks AST and creates scope tree:
- Visit module → create module scope
- Visit ClassDef → create class scope (parent = enclosing)
- Visit FunctionDef → create function scope (parent = enclosing)

Test: Given source code, verify correct scope hierarchy is built.

### Task 3: Assignment Collection

**Files:**
- Modify: `src/code_hygiene/analysis/def_tracker.py`
- Modify: `tests/test_def_tracker.py`

Extend to collect assignments within each scope:
- Simple: `x = expr`
- Tuple: `a, b = expr1, expr2`
- Augmented: `x += expr` (treat as both read and write)
- For loop: `for x in iter` (x is assigned)
- With: `with expr as x` (x is assigned)
- Import: `import foo` / `from bar import baz`

Test: Verify assignments are collected with correct line numbers.

### Task 4: Definition Lookup

**Files:**
- Modify: `src/code_hygiene/analysis/def_tracker.py`
- Modify: `tests/test_def_tracker.py`

Implement `get_active_def(name, line, scope) -> VarDef | None`:
- Find most recent definition of `name` where `def.line < line`
- Check current scope first, then parent scopes (for reads)
- Return None if not found (undefined or builtin)

Test: Given code with multiple assignments, verify correct def is returned for each access point.

### Task 5: Chain Resolution

**Files:**
- Modify: `src/code_hygiene/analysis/def_tracker.py`
- Create: `tests/resources/codebases/multi_statement_chain/`

Implement `resolve_chain(expr, line, scope) -> tuple[int, str]`:
- Takes an expression like `c.method()`
- Returns (effective_chain_length, resolved_chain_string)
- Recursively resolves through definitions

Example:
```python
# b = foo.bar; c = b.baz; c.method()
resolve_chain(c.method(), line=3, scope)
# → (4, "foo.bar.baz.method")
```

**Corpus files:**
- `tests/resources/codebases/multi_statement_chain/basic.py` - Simple two-step chain
- `tests/resources/codebases/multi_statement_chain/basic.expected.yaml` - Expected violations
- `tests/resources/codebases/multi_statement_chain/reassignment.py` - Variable reassignment cases

Test: Multi-statement chains resolve correctly using corpus.

### Task 6: Integrate with Demeter Detector

**Files:**
- Modify: `src/code_hygiene/detectors/demeter.py`
- Extend: `tests/resources/codebases/multi_statement_chain/`

Update `DemeterDetector` to:
1. Build scope/def information using DefTracker
2. Use `resolve_chain` instead of just counting immediate chain length
3. Report the resolved chain in violations

**Additional corpus files:**
- `tests/resources/codebases/multi_statement_chain/function_scope.py` - Chains inside functions
- `tests/resources/codebases/multi_statement_chain/class_scope.py` - Chains in class bodies
- `tests/resources/codebases/multi_statement_chain/nested_scope.py` - Function inside class

Test: Multi-statement violations are detected across all scope types using corpus.

### Task 7: Update CLI Output

**Files:**
- Modify: `src/code_hygiene/cli.py`
- Modify: `tests/test_cli.py`

Update output to show:
- The immediate expression
- The resolved chain (if different)
- Which intermediate variables were expanded

Example output:
```
file.py:10:4: Law of Demeter violation - chain length: 4
  Expression: c.method()
  Resolved: foo.bar.baz.method
  Via: c -> b.baz (line 9), b -> foo.bar (line 8)
```

---

## Future Enhancements

1. **Control flow awareness** - Build CFG, compute reaching definitions properly
2. **Interprocedural analysis** - Track through simple function calls
3. **Type-aware grouping** - Group violations by type pattern (requires type info)
4. **Codemod fixes** - Migrate to LibCST, generate fixes automatically
