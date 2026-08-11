#!/usr/bin/env python3
"""
PythonCB - brace-delimited block syntax for Python.

Forward: .pyb -> .py
Reverse: .py -> .pyb
"""

from __future__ import annotations

import argparse
import io
import sys
import tokenize
from dataclasses import dataclass
from pathlib import Path


BLOCK_STARTERS = {
    "if", "elif", "else", "for", "while", "try", "except", "finally",
    "with", "def", "class", "match", "case",
}
ASYNC_BLOCK_STARTERS = {"def", "for", "with"}


class PythonCBError(SyntaxError):
    """An error in PythonCB source syntax."""


@dataclass(frozen=True)
class BraceMark:
    line: int
    column: int
    kind: str


def _meaningful_names(tokens):
    return [tok.string for tok in tokens if tok.type == tokenize.NAME]


def _looks_like_block_header(tokens):
    names = _meaningful_names(tokens)
    if not names:
        return False
    if names[0] in BLOCK_STARTERS:
        return True
    return len(names) >= 2 and names[0] == "async" and names[1] in ASYNC_BLOCK_STARTERS


def _line_tail_is_comment_or_whitespace(line, column):
    tail = line[column:]
    return not tail.strip() or tail.lstrip().startswith("#")


def find_block_braces(source):
    """Find PythonCB block braces while leaving Python {} expressions alone."""
    lines = source.splitlines(keepends=True)
    marks = []
    paren_depth = 0
    bracket_depth = 0
    expression_curly_depth = 0
    statement_tokens = []

    try:
        for tok in tokenize.generate_tokens(io.StringIO(source).readline):
            typ, value = tok.type, tok.string

            if typ in {tokenize.ENCODING, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER}:
                continue

            if typ in {tokenize.NL, tokenize.NEWLINE}:
                if paren_depth == 0 and bracket_depth == 0 and expression_curly_depth == 0:
                    statement_tokens = []
                continue

            if typ == tokenize.OP and value == "{":
                line = lines[tok.start[0] - 1] if tok.start[0] <= len(lines) else ""
                if (
                    paren_depth == 0 and bracket_depth == 0
                    and expression_curly_depth == 0
                    and _line_tail_is_comment_or_whitespace(line, tok.end[1])
                    and _looks_like_block_header(statement_tokens)
                ):
                    marks.append(BraceMark(tok.start[0], tok.start[1], "open"))
                    statement_tokens = []
                else:
                    expression_curly_depth += 1
                    statement_tokens.append(tok)
                continue

            if typ == tokenize.OP and value == "}":
                if expression_curly_depth:
                    expression_curly_depth -= 1
                    statement_tokens.append(tok)
                else:
                    marks.append(BraceMark(tok.start[0], tok.start[1], "close"))
                    statement_tokens = []
                continue

            if typ == tokenize.OP:
                if value == "(":
                    paren_depth += 1
                elif value == ")":
                    paren_depth -= 1
                    if paren_depth < 0:
                        raise PythonCBError(f"unexpected ')' at line {tok.start[0]}")
                elif value == "[":
                    bracket_depth += 1
                elif value == "]":
                    bracket_depth -= 1
                    if bracket_depth < 0:
                        raise PythonCBError(f"unexpected ']' at line {tok.start[0]}")

            statement_tokens.append(tok)

    except (tokenize.TokenError, IndentationError) as exc:
        raise PythonCBError(str(exc)) from exc

    return marks


def compile_source(source, filename="<string>"):
    """Translate PythonCB into ordinary Python."""
    marks = find_block_braces(source)
    by_line = {}
    for mark in marks:
        by_line.setdefault(mark.line, []).append(mark)
    for line_marks in by_line.values():
        line_marks.sort(key=lambda mark: mark.column)

    lines = source.splitlines()
    output = []
    indent_level = 0

    for line_number, line in enumerate(lines, start=1):
        line_marks = by_line.get(line_number, [])

        if not line_marks:
            stripped = line.strip()
            output.append(("    " * indent_level + stripped) if stripped else "")
            continue

        cursor = 0
        current_indent = indent_level

        for mark in line_marks:
            text = line[cursor:mark.column]

            if mark.kind == "open":
                header = text.strip()
                if not header:
                    raise PythonCBError(f"empty block header before '{{' at line {line_number}")
                if header.endswith(":"):
                    header = header[:-1].rstrip()
                output.append("    " * current_indent + header + ":")
                indent_level += 1
            else:
                if text.strip():
                    output.append("    " * current_indent + text.strip())
                indent_level -= 1
                if indent_level < 0:
                    raise PythonCBError(f"unexpected '}}' at line {line_number}")
                current_indent = indent_level

            cursor = mark.column + 1

        tail = line[cursor:].strip()
        if tail:
            output.append("    " * current_indent + tail)

    if indent_level:
        raise PythonCBError(f"{indent_level} unclosed PythonCB block(s) at end of file")

    result = "\n".join(output) + "\n"

    try:
        compile(result, filename, "exec")
    except (SyntaxError, IndentationError) as exc:
        raise PythonCBError(
            f"generated Python is invalid: {exc.msg} (line {exc.lineno})"
        ) from exc

    return result


def transpile_to_pyb(source, filename="<string>"):
    """Translate ordinary Python indentation into PythonCB braces."""
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except (tokenize.TokenError, IndentationError) as exc:
        raise PythonCBError(str(exc)) from exc

    suite_colons = set()
    dedents = {}
    prefix_by_line = {}
    indent_lines = set()

    indent_stack = []
    candidate_colon = None

    for tok in tokens:
        line_no = tok.start[0]

        if tok.type == tokenize.INDENT:
            indent_lines.add(line_no)
            indent_stack.append(tok.string)
            prefix_by_line[line_no] = tok.string
            candidate_colon = None
            continue

        if tok.type == tokenize.DEDENT:
            dedents[line_no] = dedents.get(line_no, 0) + 1
            if indent_stack:
                indent_stack.pop()
            # A DEDENT terminates the previous suite; it cannot be part of it.
            candidate_colon = None
            prefix_by_line.setdefault(line_no, indent_stack[-1] if indent_stack else "")
            continue

        # For every ordinary token, remember the active block indentation.
        prefix_by_line.setdefault(line_no, indent_stack[-1] if indent_stack else "")

        if tok.type == tokenize.OP and tok.string == ":":
            candidate_colon = tok
            continue

        if tok.type == tokenize.NL:
            # Multiline logical statements keep the candidate alive.
            continue

        if tok.type == tokenize.NEWLINE:
            # A colon immediately preceding the logical newline is a suite colon.
            if candidate_colon is not None:
                suite_colons.add(
                    (candidate_colon.start[0], candidate_colon.start[1])
                )
            candidate_colon = None
            continue

        if tok.type == tokenize.COMMENT:
            # A comment after a suite colon is still followed by NEWLINE.
            continue

        # Any significant token after a colon means that colon was not a suite
        # colon (e.g. a dictionary entry, slice, annotation, or ternary expression).
        candidate_colon = None

    lines = source.splitlines(keepends=True)

    depth_by_line = {}
    depth = 0
    for line_no in range(1, len(lines) + 1):
        # DEDENT applies before the first statement on this line; INDENT applies
        # to the first statement on the newly indented line.
        if line_no in dedents:
            depth = max(0, depth - dedents[line_no])
        if line_no in indent_lines:
            depth += 1
        depth_by_line[line_no] = depth

    output = []

    for line_no, raw in enumerate(lines, start=1):
        line = raw.rstrip("\r\n")
        prefix = prefix_by_line.get(line_no, "")

        if prefix and line.startswith(prefix):
            line = line[len(prefix):]

        # Replace only suite colons.
        for original_col in sorted(
            [col for ln, col in suite_colons if ln == line_no],
            reverse=True,
        ):
            pos = original_col - len(prefix)
            if 0 <= pos < len(line) and line[pos] == ":":
                replacement = "{"
                # Canonical PythonCB style: `if x {`, not `if x{`.
                before = line[:pos]
                if before and not before[-1].isspace():
                    replacement = " {"
                    pos -= 1
                    line = before[:pos + 1] + replacement + line[pos + 2:]
                else:
                    line = line[:pos] + replacement + line[pos + 1:]

        for _ in range(dedents.get(line_no, 0)):
            output.append("    " * depth_by_line[line_no] + "}")

        # Block indentation is now represented by braces, but keep conventional
        # indentation as visual formatting in the generated .pyb.
        line = "    " * depth_by_line[line_no] + line.lstrip()
        output.append(line.rstrip())

    # Final DEDENTs may be reported on the EOF line, which is beyond splitlines()
    # when the source ends in a newline.
    eof_closes = sum(
        count for line_no, count in dedents.items()
        if line_no > len(lines)
    )
    for _ in range(eof_closes):
        output.append("}")

    result = "\n".join(output) + "\n"
    compile_source(result, filename + " [reverse]")
    return result

def format_source(source, filename="<string>"):
    """Canonicalize PythonCB block indentation without translating through Python."""
    marks = find_block_braces(source)
    by_line = {}
    for mark in marks:
        by_line.setdefault(mark.line, []).append(mark)
    for items in by_line.values():
        items.sort(key=lambda m: m.column)

    lines = source.splitlines()
    output = []
    depth = 0

    for line_no, line in enumerate(lines, 1):
        marks_here = by_line.get(line_no, [])

        # A closing brace at the start of a structural line closes the block
        # before that line is displayed. This gives the conventional:
        #
        #     }
        #     else {
        #
        # rather than indenting the closing brace one level too deeply.
        leading_close = bool(marks_here and marks_here[0].kind == "close")
        display_depth = max(0, depth - 1) if leading_close else depth

        cursor = 0
        rebuilt = ""
        for mark in marks_here:
            rebuilt += line[cursor:mark.column]
            if mark.kind == "open":
                rebuilt = rebuilt.rstrip() + " {"
            else:
                rebuilt = rebuilt.rstrip() + "}"
            cursor = mark.column + 1
        rebuilt += line[cursor:]

        stripped = rebuilt.strip()
        output.append(
            ("    " * display_depth + stripped) if stripped else ""
        )

        # Structural depth changes after the line has been emitted.
        for mark in marks_here:
            if mark.kind == "open":
                depth += 1
            else:
                depth -= 1
                if depth < 0:
                    raise PythonCBError(f"unexpected '}}' at line {line_no}")

    if depth != 0:
        raise PythonCBError(f"{depth} unclosed PythonCB block(s) at end of file")

    result = "\n".join(output).rstrip() + "\n"
    compile_source(result, filename + " [formatted]")
    return result


def format_file(input_path, output_path=None):
    generated = format_source(
        input_path.read_text(encoding="utf-8"),
        str(input_path),
    )
    if output_path is not None:
        output_path.write_text(generated, encoding="utf-8")
    return generated


def compile_file(input_path, output_path=None):
    generated = compile_source(input_path.read_text(encoding="utf-8"), str(input_path))
    if output_path is not None:
        output_path.write_text(generated, encoding="utf-8")
    return generated


def transpile_file(input_path, output_path=None):
    generated = transpile_to_pyb(input_path.read_text(encoding="utf-8"), str(input_path))
    if output_path is not None:
        output_path.write_text(generated, encoding="utf-8")
    return generated


def _default_output(path, reverse):
    return path.with_suffix(".pyb" if reverse else ".py")


def _run(generated, source_path, program_args):
    old_argv = sys.argv[:]
    sys.argv = [str(source_path), *program_args]
    namespace = {
        "__name__": "__main__",
        "__file__": str(source_path),
        "__package__": None,
        "__cached__": None,
    }
    try:
        exec(compile(generated, str(source_path), "exec"), namespace, namespace)
    finally:
        sys.argv = old_argv
    return 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog="pythoncb",
        description="PythonCB <-> Python source translator",
    )
    parser.add_argument(
        "--reverse", action="store_true",
        help="translate ordinary Python (.py) into PythonCB (.pyb)",
    )
    parser.add_argument(
        "--format", action="store_true",
        help="format a PythonCB (.pyb) file in canonical PythonCB style",
    )
    parser.add_argument("source", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--stdout", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--version", action="version", version="pythoncb 0.3.0")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.reverse and args.format:
        parser.error("--reverse and --format cannot be used together")
    if args.format and args.run:
        parser.error("--run cannot be used together with --format")
    if args.stdout and args.output:
        parser.error("--stdout and --output cannot be used together")

    expected = ".py" if args.reverse else ".pyb"
    if args.source.suffix.lower() != expected:
        parser.error(f"expected a {expected} source file")

    try:
        if args.format:
            generated = format_file(
                args.source,
                None if (args.stdout or args.check)
                else (args.output or args.source),
            )
        elif args.reverse:
            generated = transpile_file(
                args.source,
                None if (args.stdout or args.check)
                else (args.output or _default_output(args.source, True)),
            )
        else:
            generated = compile_file(
                args.source,
                None if (args.stdout or args.run or args.check)
                else (args.output or _default_output(args.source, False)),
            )

        if args.stdout:
            sys.stdout.write(generated)

        if args.check:
            if args.format:
                original = args.source.read_text(encoding="utf-8")
                if original != generated:
                    print(f"NOT FORMATTED: {args.source}", file=sys.stderr)
                    return 1
            print(f"OK: {args.source}", file=sys.stderr)

        if args.run:
            return _run(generated, args.source, [])

        if not args.stdout and not args.check:
            output = args.output or (
                args.source if args.format
                else _default_output(args.source, args.reverse)
            )
            print(f"{args.source} -> {output}")

        return 0

    except (OSError, PythonCBError) as exc:
        print(f"pythoncb: error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
