"""Reference CSV parser (known-good solution for task C1)."""


def parse(text: str) -> list[list[str]]:
    if text.startswith("﻿"):
        text = text[1:]
    if text == "":
        return []
    records: list[list[str]] = []
    record: list[str] = []
    i, n, line = 0, len(text), 1
    while True:
        field: list[str] = []
        if i < n and text[i] == '"':
            start_line = line
            i += 1
            while True:
                if i >= n:
                    raise ValueError(f"unterminated quoted field starting on line {start_line}")
                c = text[i]
                if c == '"':
                    if i + 1 < n and text[i + 1] == '"':
                        field.append('"')
                        i += 2
                        continue
                    i += 1
                    break
                if c == "\n":
                    line += 1
                field.append(c)
                i += 1
            if i < n and text[i] not in ",\n" and not text.startswith("\r\n", i):
                raise ValueError(f"unexpected character after closing quote on line {line}")
        else:
            while i < n and text[i] not in ",\n" and not text.startswith("\r\n", i):
                field.append(text[i])
                i += 1
        record.append("".join(field))
        if i >= n:
            records.append(record)
            return records
        if text[i] == ",":
            i += 1
            continue
        i += 2 if text[i] == "\r" else 1
        line += 1
        records.append(record)
        record = []
        if i >= n:
            return records
