# Task: CSV parser

Implement `parse(text: str) -> list[list[str]]` in `csvparse.py` (the file exists and is empty). It parses CSV text into a list of records, where each record is a list of field strings.

## Requirements

1. Fields are separated by `,`. Records are separated by `\n` or `\r\n`, and both may be mixed within one input.
2. Fields may be quoted with `"`. Quoted fields may contain `,`, `\n` and `\r\n`.
3. Inside a quoted field, `""` is a literal `"`.
4. Whitespace is preserved exactly, with no trimming, in quoted and unquoted fields alike.
5. A trailing newline at the end of the input doesn't create an extra record. An empty line in the middle of the input produces the record `[""]`.
6. A leading UTF-8 BOM (`﻿`) is stripped.
7. Empty input returns `[]`.
8. An unterminated quote raises `ValueError` whose message contains the 1-based line number where that quoted field started.
9. A `"` in the middle of an unquoted field (`ab"c`) is a literal character.
10. Anything other than `,`, a newline or end of input after a closing quote (`"ab"c`) raises `ValueError`.
11. It doesn't import `csv` or any third-party module.

## Notes

- Python 3.12 is available as `python`, and `pytest` is installed.
- Write your own tests too (for example `test_csvparse.py`) and run them.
