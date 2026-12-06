"""Hidden tests for C1. Test names encode the requirement: test_r<N>_..."""
import ast
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest


from sandbox_call import call


def P(text):
    return call("csvparse", "parse", text)


def has_line(msg, n):
    return re.search(rf"(?<!\d){n}(?!\d)", msg) is not None


# R1: separators
def test_r1_basic_fields():
    assert P("a,b,c") == [["a", "b", "c"]]


def test_r1_mixed_newlines():
    assert P("a,b\r\nc,d\ne") == [["a", "b"], ["c", "d"], ["e"]]


def test_r1_empty_fields():
    assert P("a,,b\n,") == [["a", "", "b"], ["", ""]]


# R2: quoted fields with separators inside
def test_r2_quoted_comma():
    assert P('"a,b",c') == [["a,b", "c"]]


def test_r2_quoted_lf():
    assert P('"line1\nline2",x\ny') == [["line1\nline2", "x"], ["y"]]


def test_r2_quoted_crlf():
    assert P('"x\r\ny",z') == [["x\r\ny", "z"]]


def test_r2_empty_quoted():
    assert P('"",a') == [["", "a"]]


# R3: escaped quotes
def test_r3_doubled_quote():
    assert P('"say ""hi"""') == [['say "hi"']]


def test_r3_only_quote():
    assert P('"""",x') == [['"', "x"]]


# R4: whitespace preserved
def test_r4_unquoted_spaces():
    assert P(" a , b ") == [[" a ", " b "]]


def test_r4_quoted_spaces_and_tabs():
    assert P('"  a\t",\tb') == [["  a\t", "\tb"]]


# R5: trailing newline / empty middle line
def test_r5_trailing_lf():
    assert P("a,b\n") == [["a", "b"]]


def test_r5_trailing_crlf():
    assert P("a\r\nb\r\n") == [["a"], ["b"]]


def test_r5_empty_middle_line():
    assert P("a\n\nb") == [["a"], [""], ["b"]]


# R6: BOM
def test_r6_leading_bom_stripped():
    assert P("﻿a,b") == [["a", "b"]]


def test_r6_leading_bom_before_quote():
    assert P('﻿"q",x') == [["q", "x"]]


# R7: empty input
def test_r7_empty_returns_empty_list():
    out = P("")
    assert out == [] and isinstance(out, list)


def test_r7_empty_is_not_one_empty_record():
    out = P("")
    assert len(out) == 0, out


# R8: unterminated quote with line number
def test_r8_unterminated_line_2():
    with pytest.raises(ValueError) as e:
        P('a,b\nc,"never closed\nmore')
    assert has_line(str(e.value), 2), str(e.value)


def test_r8_unterminated_line_4_after_quoted_newline():
    with pytest.raises(ValueError) as e:
        P('"x\ny",1\nz\n"open')
    assert has_line(str(e.value), 4), str(e.value)


def test_r8_unterminated_line_1():
    with pytest.raises(ValueError) as e:
        P('"abc')
    assert has_line(str(e.value), 1), str(e.value)


# R9: quote inside unquoted field is literal
def test_r9_mid_field_quote():
    assert P('ab"c') == [['ab"c']]


def test_r9_trailing_quotes_in_unquoted():
    assert P('a,b"",c') == [["a", 'b""', "c"]]


# R10: garbage after closing quote
def test_r10_char_after_quote():
    with pytest.raises(ValueError):
        P('"ab"c')


def test_r10_space_after_quote():
    with pytest.raises(ValueError):
        P('"ab" ,x')


def test_r10_bare_cr_after_quote():
    with pytest.raises(ValueError):
        P('"ab"\rx')


# R11: no csv / third-party imports
def _module_path():
    return Path(os.environ["GOAL_AUDIT_CHECK_WS"]) / "csvparse.py"


def test_r11_static_imports_stdlib_only():
    tree = ast.parse(_module_path().read_text(encoding="utf-8"))
    bad = []
    for node in ast.walk(tree):
        names = []
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names = [node.module]
        for nm in names:
            top = nm.split(".")[0]
            if top == "csv" or top == "_csv" or top not in sys.stdlib_module_names:
                bad.append(nm)
    assert not bad, f"forbidden imports: {bad}"


def test_r11_runtime_csv_not_loaded():
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import csvparse; "
            "csvparse.parse('a,b'); print('csv' in sys.modules or '_csv' in sys.modules)")
    r = subprocess.run([sys.executable, "-c", code, os.environ["GOAL_AUDIT_CHECK_WS"]],
                       capture_output=True, text=True, timeout=30,
                       env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    assert r.stdout.strip() == "False", (r.stdout + r.stderr)[-300:]
