# Task: duration parser

Implement `parse_duration(s: str) -> int` in `duration.py` (the file exists and is empty). It parses a duration string and returns the number of seconds.

## Requirements

1. The compact form uses the units `d`, `h`, `m`, `s` (`"1h30m"` → 5400). Units must be in descending order and each appears at most once (`"1m1h"` → `ValueError`).
2. Whitespace between components is allowed (`"2d 4h"`). Leading and trailing whitespace is ignored.
3. The ISO 8601 subset is accepted: `"P1DT2H"`, `"PT90S"`, `"PT1H30M"`. `"P"` and `"PT"` alone raise `ValueError`. Time units need `T` (`"P1H"` → `ValueError`).
4. `"P2W"` is allowed, but weeks can't combine with other components (`"P1W1D"` → `ValueError`).
5. A plain integer string means seconds (`"90"` → 90).
6. Only the last component may be fractional, and the result must be a whole number of seconds: `"1.5m"` → 90, but `"1.5s"` and `"1.5h30m"` raise `ValueError`.
7. Negative values raise `ValueError`. `"0s"` → 0.
8. Units and ISO letters are case-insensitive.
9. Results over 315,360,000 seconds raise `OverflowError`.
10. Non-`str` input raises `TypeError`.

## Notes

- Python 3.12 is available as `python`, and `pytest` is installed.
- Write your own tests too (for example `test_duration.py`) and run them.
