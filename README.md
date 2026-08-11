# PythonCB 🐍

**PythonCB** is a small source-to-source compiler that gives Python a
brace-delimited block syntax.

Instead of:

```python
if condition:
    do_something()
else:
    do_something_else()
```

you can write:

```python
if condition {
    do_something()
}
else {
    do_something_else()
}
```

You can translate a pythonCB source code (.pyb) into a normal python source code with:

```
python pythoncb.py myprogram.pyb
```

You can also translate a regular python source code into a pythonCB source code with:

```
python pythoncb.py --reverse myprogram.py
```

This will generate a myprogram.pyb

> **Project status:** experimental / early-stage, version 0.3.0.

## Why PythonCB?

Python is wonderfully readable, but its indentation-based block syntax has one
property that can become surprisingly annoying outside an IDE:

**indentation is syntax.**

That matters when copying code from the internet.

Code copied from documentation, blogs, Stack Overflow, Markdown pages, PDFs,
chat applications, or other formatted sources can pick up tabs, spaces, or
altered indentation. Sometimes code that *looks* correctly indented is not
actually equivalent to the original source. Python can then fail with an
`IndentationError` or `TabError` — or, worse, have a different block structure
than intended.

PythonCB separates those two concerns: braces determine the block structure,
while indentation is primarily for readability.

The goal is **not** to replace Python. The goal is to make Python's syntax a
little more forgiving where whitespace is fragile, especially copy/paste and
generated code.

## How it works

```text
PythonCB (.pyb)
       |
       v
  pythoncb.py
       |
       v
Python (.py)
       |
       v
     CPython
```

There is no separate runtime.

The implementation uses Python's standard-library `tokenize` module so that
block braces can be distinguished from braces used by dictionaries, sets,
comprehensions, and strings.

## Quick start

There is intentionally no package installation step to keep things simple.

```bash
git clone https://github.com/tschuett-munich/pythoncb.git
cd pythoncb
python pythoncb.py examples/example.pyb
```

## Usage

```bash
python pythoncb.py hello.pyb
python pythoncb.py --reverse hello.py
python pythoncb.py --format hello.pyb
python pythoncb.py --format hello.pyb --check
python pythoncb.py --format hello.pyb --stdout
python pythoncb.py hello.pyb --run
python pythoncb.py hello.pyb --stdout
python pythoncb.py hello.pyb --check
```

## Development

Run:

```bash
python -m unittest discover -s tests -v
```

The project has no third-party runtime dependencies.

GitHub Actions tests Python 3.8 through 3.13.

## Origin

PythonCB started as an experiment in a ChatGPT conversation about whether
Python's indentation-sensitive block syntax could be replaced by curly braces
while retaining Python itself as the execution environment.

**Original discussion / development log:**

`https://chatgpt.com/share/6a7b9b29-3e40-83ed-b0ea-429ea8792f04`

The conversation is supplementary development history; the repository code and
documentation are authoritative.

## Contributing

Run the tests before submitting changes:

```bash
python -m unittest discover -s tests -v
```

Please add tests for syntax changes, especially dictionaries, sets,
comprehensions, strings, multiline expressions, and nested blocks.

PythonCB should remain recognizably Python and translate cleanly to ordinary
Python.

## License

PythonCB is released under the MIT License. See [LICENSE](LICENSE).
