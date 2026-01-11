# Code Hygiene Agent

Analyze Python codebases to find and fix code quality issues.

## Key Principles

- Enforce Law of Demeter for clean abstractions
- Use ast module for static analysis
- Suggest ruff configuration improvements
- Find duplication and other code smells

## Tech Stack

- Python 3.12+
- uv for dependency management
- ast module for code analysis
- ruff for linting
- pytest for testing

## Project Structure

```
code_hygiene/
├── pyproject.toml
├── uv.lock
├── .python-version
├── src/
│   └── code_hygiene/
│       ├── __init__.py
│       ├── analyzer.py
│       └── cli.py
└── tests/
    └── test_analyzer.py
```

## Commands

- `uv sync` - Install dependencies
- `uv run pytest` - Run tests
- `uv run ruff check .` - Lint code
- `uv run ruff format .` - Format code
- `uv add <package>` - Add dependency

## Code Style

- Follow ruff defaults
- Modern pythonic standards
- When writing or reviewing test code, follow @TDD.md

## Core Behavior Loop

1. Analyze codebase using ast module
2. Suggest structural code changes
3. Suggest ruff configuration improvements
4. If user approves, make changes on a new feature branch
5. Run all tests and fix any failures
6. Let user review and decide next steps
