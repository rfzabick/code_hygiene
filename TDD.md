# Test-Driven Development (TDD) - Canon Workflow

**Source:** Kent Beck's "Canon TDD" (https://tidyfirst.substack.com/p/canon-tdd)

---

## The Core TDD Cycle (Steps 2-4 Repeat)

TDD is an **iterative cycle**, not a linear process. You will go through steps 2-4 multiple times until your test list is exhausted.

```
1. Create test list (once at start, grows during development)
   ↓
   ┌─────────────────────────────────┐
   │  2. Write ONE test              │
   │  3. Make it pass                │ ← This cycle repeats
   │  4. Optionally refactor         │    many times
   └─────────────────────────────────┘
   ↓
5. Done (when test list is empty)
```

---

## Step 1: Create Test List (Once, Then Grows)

**What:** Analyze the desired behavior change and list all expected test scenarios.

**How:**
- Write down edge cases, failure modes, happy paths
- Keep it high-level (e.g., "negative input", "empty list", "concurrent access")
- Don't write actual test code yet
- Don't decide implementation details yet
- With VERY, VERY few exceptions, the first time you run a new test, it should fail. This is because you're writing the test first. The implementation isn't there yet. This is helpful because when you start to implement the production code that will make the test pass, you find out if that code even gets called. If a brand new test doesn't fail the very first time you run it, make sure you're testing the right thing.
- It's perfectly fine to invoke more than one `then_` method in a single test.

**Key insight:** Tests drive interface design. Implementation details emerge while making tests pass.

**Key principle:** "Chill. There will be plenty of time to decide how the internals will look later."

**Example test list for "add user authentication":**
```
Test List:
- [ ] Valid credentials → success
- [ ] Invalid password → failure
- [ ] Non-existent user → failure
- [ ] Empty credentials → failure
- [ ] SQL injection attempt → safe failure
```

---

## Step 2: Write ONE Test (Pick from List)

**What:** Convert exactly **one** item from your test list into a concrete, automated test.

**How:**
- Pick the next test from your list (order matters!)
- Write test with: given, when, and then helper methods. The givens set up the initial state of the system under test. The whens trigger the behavior under test. The thens assert the expected behavior.
- Mock out dependencies, but it's ok to use the file system as long as it's using the tempfile module. Make sure that the test is isolated from other tests. Make sure that the temp files/directories are cleaned up afterwards, but create an option to leave the files around for debugging.
- If you have multiple test methods that call the same given, when, and then methods, but only differ in the parameters passed to those methods, get rid of the duplication and use @pytest.mark.parametrize with the different parameters on a single test method.

**Don't:**
- ❌ Write multiple tests at once
- ❌ Write tests without assertions (just for coverage)
- ❌ Convert entire test list to tests before making any pass
- ❌ Put "given", "when", or "then" comments in the test method.
- ❌ Put imports inside methods.

**Example:**
```python
def test_valid_credentials_returns_success(self):
    """Valid username and password should authenticate successfully"""
    self.given_authenticator_configured_with("config.yaml")

    self.when_login_is_called_with("alice", "correct-password")

    self.then_result_is_success()

def test_valid_credentials_returns_success(self):
    """Invalid username and password should fail to authenticate"""
    self.given_authenticator_configured_with("config.yaml")

    self.when_login_is_called_with("alice", "WRONG")

    self.then_result_is_failure()


def given_authenticator_configured_with(self, config:str):
    self.authenticator = Authenticator(config)

def when_login_is_called_with(self, username:str, password:str):
    self.result = self.authenticator.login(username, password)

def then_result_is_success(self):
    assert self.result.success

def then_result_is_failure(self):
    assert not self.result.success
```

**Mark it off your list:**
```
Test List:
- [IN PROGRESS] Valid credentials → success
- [ ] Invalid password → failure
- [ ] Non-existent user → failure
...
```

---

## Step 3: Make It Pass (Discover New Tests)

**What:** Modify code so this test AND all previous tests pass.

**How:**
- Write the minimal code to pass
- Don't worry about elegance yet (that's refactoring)
- If you discover new test cases, **ADD THEM TO THE LIST**

**Critical insight:** While making code pass, you WILL discover tests you didn't think of. Add them to the list, don't implement them immediately.

**Example discovery:**
```python
# While implementing login(), you realize:
# "Oh, we need to handle database connection failures"

# ADD TO LIST (don't implement now):
Test List:
- [✓] Valid credentials → success
- [ ] Invalid password → failure
- [ ] Database connection failure → graceful error  ← NEW!
- [ ] Non-existent user → failure
...
```

**If discovery invalidates previous work:** You must decide:
- Continue with current approach?
- Or restart with different test order?

**Order matters:** Which test you pick next significantly affects:
- Programming experience
- Final result quality

---

## Step 4: Optionally Refactor

**What:** Improve the design/structure of code that makes tests pass.

**Key word: OPTIONAL**
- You don't have to refactor every cycle
- Only refactor when duplication/ugliness bothers you
- "Make it run, then make it right"

**How:**
- Extract methods/classes
- Remove duplication (but "duplication is a hint, not a command")
- Improve naming
- Simplify complex logic

**Don't:**
- ❌ Mix refactoring into the passing phase (step 3)
- ❌ Over-refactor beyond what's needed for this session
- ❌ Abstract too early

**Example refactoring:**
```python
# Before (passes tests, but duplicated):
def login(user, password):
    if user == "":
        return Error("empty user")
    if password == "":
        return Error("empty password")
    # ...

# After refactoring:
def login(self, user, password):
    self._validate_not_empty(user, "user")
    self._validate_not_empty(password, "password")
    # ...
```

**After refactoring:** All tests still pass (no behavior change).

---

## Step 5: Repeat Until List is Empty

**What:** Go back to Step 2, pick the next test from your list.

**The cycle continues:**
```
Current state:
- [✓] Valid credentials → success          ← Done
- [IN PROGRESS] Invalid password → failure ← Working on this now
- [ ] Database connection failure → error  ← Added during step 3
- [ ] Non-existent user → failure          ← Waiting
```

**You keep cycling:**
1. Write test for "invalid password"
2. Make it pass (maybe discover "locked account" → add to list)
3. Maybe refactor
4. Write test for "database connection failure"
5. Make it pass
6. Maybe refactor
7. ...continue until list is empty...

**End state:** "Transform fear for the behavior of the code into boredom."

---

## Key Principles:

1. Docstring states the behavior that the test is meant to enforce.
2. Code organized with given_, when_, and then_ methods.
3. The given_methods set up the test data and preconditions.
4. The when_ methods execute the code under test, and trigger the behavior being tested.
5. The then_ methods assert the expected outcomes.
6. Test names describe the behavior, not the implementation
7. Use sensible defaults for helper method parameters. Given/When/Then helper methods should have default values for commonly-used parameters
8. Only override defaults when the test needs specific values
 **Example:**
  ```python
  def given_upgrade_result(self,
                           project_path=Path("/test/vue-project"),
                           similarity_threshold=99.5,
                           files_modified=15):
      # Most tests can use: self.given_upgrade_result()
      # Special cases can override: self.given_upgrade_result(files_modified=20)
```


## Advanced Testing Patterns
For testing components with external dependencies (subprocess calls, file I/O, etc.), see tests/capabilities/test_container_executor.py as a reference implementation.

Key patterns demonstrated:

- Dependency injection for testability: Using SubprocessRunner to mock subprocess calls
- Flexible mock helpers: Methods like given_subprocess_runner_that_returns_status_0_except_on() allow testing specific error conditions without duplicating setup code
- Helper functions: Extract complex assertion logic (e.g., first_array_starts_with_second_array) to keep tests readable and focused on behavior

## Anti-Patterns (What NOT to Do)

### ❌ Write all tests before any code
```
# WRONG:
test_valid_login()
test_invalid_password()
test_empty_credentials()
test_sql_injection()
# ...write 20 tests...
# ...THEN start implementing...

# RIGHT:
# Write test 1 → pass → refactor
# Write test 2 → pass → refactor
# ...one at a time...
```

### ❌ Write tests without assertions
```python
# WRONG (fake coverage):
def test_login_runs():
    auth.login("user", "pass")  # No assertion!

# RIGHT:
def test_login_with_valid_credentials_succeeds():
    result = auth.login("user", "pass")
    assert result.success is True
```


### ❌ Mix refactoring into passing phase
```python
# WRONG sequence:
# 1. Write test
# 2. Make it pass WHILE ALSO refactoring everything

# RIGHT sequence:
# 1. Write test
# 2. Make it pass (even if ugly)
# 3. THEN refactor
```

### ❌ Delete assertions to make tests pass
```python
# WRONG:
def test_validation():
    result = validate(bad_input)
    # assert result.error is not None  ← Commented out to pass!

# RIGHT:
def test_validation():
    result = validate(bad_input)
    assert result.error is not None  # Fix the code, not the test
```

### ❌ Test the ability of a dataclass to be instantiated with specific values
We know that dataclasses reliably set instance attributes to the provided values.
```python
# WRONG:
def test_can_be_instantiated_with_specific_values():
    result = User(username="alice", password="")
    assert result.username == "alice"
    assert result.password == ""
```

### ❌ Given methods that only instantiate the class under test
`given_` methods set up data and preconditions. They should NOT instantiate the class under test.

**Valid uses of `given_` methods:**
1. Set up parameters that will be passed to the constructor
2. Set up parameters that will be passed to methods under test
3. Set up external state (test files, preconditions, etc.)

**Where to instantiate the class under test:**
- In `__init__` if the same instance works for all tests
- In `when_` method if instantiation depends on `given_` parameters

```python
# WRONG - given method just instantiates with no setup:
def given_parser(self):
    self.parser = ConsoleLogParser()  # Should be in __init__

# RIGHT - class in __init__, given sets up method parameters:
class TestConsoleLogParser:
    def __init__(self):
        self.parser = ConsoleLogParser()

    def given_console_log_with_error(self):
        self.log_content = "[ERROR] Uncaught TypeError..."  # Method parameter

    def when_parsing_log(self):
        self.result = self.parser.parse(self.log_content)

# RIGHT - given sets up constructor parameters, when creates instance:
def given_high_threshold(self):
    self.threshold = 0.99  # Constructor parameter

def when_creating_fixer(self):
    self.fixer = DiffFixer(threshold=self.threshold)  # Uses given parameter
```

**Why:** `given_` describes context/preconditions. Creating the class under test is an action, not a precondition. If instantiation is identical across tests, it belongs in `__init__`.

---

## Design Split: Interface vs Implementation

**Interface design** (how behavior is invoked):
- Happens during test writing (step 2)
- Defines public API, method signatures

**Implementation design** (how it works internally):
- Happens during passing phase (step 3)
- Refined during refactoring (step 4)

**Key insight:** Tests drive interface design. Implementation details emerge while making tests pass.

---

## Why This Workflow?

The TDD cycle ensures:
1. ✅ Existing functionality continues working (regression safety)
2. ✅ New behavior works as intended (correctness)
3. ✅ System remains ready for changes (maintainability)
4. ✅ Team confidence in code quality (psychological safety)

---

## Common Misunderstanding Corrected

**Strawman TDD:** "TDD suckz dude because I hate writing all the tests before I write any code"

**Canon TDD:** You maintain a test LIST, but only write ONE concrete test at a time. The list grows during development as you discover new scenarios.

---

## Using This Guide

When doing TDD work:

1. **Start with a test list** (can be rough, will grow)
2. **Pick one test** (order matters, start with simplest or most valuable)
3. **Write the test** (Given/When/Then, with assertions)
4. **Make it pass** (add discoveries to list, don't chase them)
5. **Maybe refactor** (only if duplication/ugliness bothers you)
6. **Repeat** until list is empty

**Remember:** It's a CYCLE, not a linear path. You'll go through steps 2-4 many times. The test list grows as you learn more about the problem.

## Organization
Organize your test files in the following order:
1. All imports at the top of the file
2. All the test methods
3. All the given methods
4. All the when methods
5. All the then methods

## Style
To paraphrase someone famous, tests are written primarily for humans, not computers.
So make sure that the tests are readable and illustrate the intended behavior.

Don't be afraid to introduce a helper method to make configuration clear, and to keep down the duplication.

### Example
The following is fine.
```python
def test_sorts_batches_by_region_count_descending(self):
    """Batches should be sorted largest first"""
    self.given_regions_with_metadata(
        [
            {"selector": ".small", "property": "color"},  # 1 region
            {"selector": ".large", "property": "font"},  # 3 regions
            {"selector": ".large", "property": "font"},
            {"selector": ".large", "property": "font"},
            {"selector": ".medium", "property": "size"},  # 2 regions
            {"selector": ".medium", "property": "size"},
        ]
    )

    self.when_creating_batches()

    self.then_first_batch_should_have_selector(".large")
    self.then_second_batch_should_have_selector(".medium")
    self.then_third_batch_should_have_selector(".small")
```
But this version is better because it keeps us from having to introduce as many single-use helper methods.

```python
def test_sorts_batches_by_region_count_descending(self):
    """Batches should be sorted largest first"""
    self.given_regions_with_metadata(
        [
            {"selector": ".small", "property": "color"},  # 1 region
            {"selector": ".large", "property": "font"},  # 3 regions
            {"selector": ".large", "property": "font"},
            {"selector": ".large", "property": "font"},
            {"selector": ".medium", "property": "size"},  # 2 regions
            {"selector": ".medium", "property": "size"},
        ]
    )

    self.when_creating_batches()

    self.then_batch_number(1).should_have_selector(".large")
    self.then_batch_number(2).should_have_selector(".medium")
    self.then_batch_number(3).should_have_selector(".small")

def then_batch_number(self, batch_number:int) -> unittest.TestCase:
    self.batch_number = batch_number
    return self

def should_have_selector(self, selector:str) -> None:
    assert self.batches[self.batch_number - 1].selector == selector
```
Don't go overboard with this technique. Just use it when it aids legibility and keeps us from having to introduce too many helper methods that are really similar.
If you find yourself writing a lot of similar then methods, it's time to start thinking about using this technique.
If you find yourself writing then methods that are similar and have names that are like a sequence (ex: then_first_batch_should_have_selector, then_second_batch_should_have_selector, then_third_batch_should_have_selector), it's time to consider using this technique.
