# Contributing to PythonCB

Thanks for helping with PythonCB.

## Before submitting a change

Run:

```bash
python -m unittest discover -s tests -v
```

Please add tests for syntax changes, especially cases involving dictionaries,
sets, comprehensions, strings, multiline expressions, and nested blocks.

## Design principle

PythonCB should remain recognizably Python. Prefer small, predictable syntax
changes over introducing a second programming language with unrelated semantics.

## Pull requests

Please explain:

1. what syntax or behavior changed;
2. why it is useful;
3. how compatibility was considered;
4. which tests cover it.
