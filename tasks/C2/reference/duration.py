"""Reference duration parser (known-good solution for task C2)."""
import re
from fractions import Fraction

MAX_SECONDS = 315_360_000
FLAGS = re.IGNORECASE
NUM = r"\d+(?:\.\d+)?"
UNIT_SECONDS = {"w": 604800, "d": 86400, "h": 3600, "m": 60, "s": 1}
ORDER = "dhms"

_TOKEN = re.compile(rf"({NUM})([dhms])", FLAGS)
_ISO_WEEK = re.compile(rf"P({NUM})W", FLAGS)
_ISO = re.compile(rf"P(?:({NUM})D)?(?:T(?:({NUM})H)?(?:({NUM})M)?(?:({NUM})S)?)?", FLAGS)


def _total(components: list[tuple[str, str]]) -> int:
    """components: (number text, unit letter) in order of appearance."""
    total = Fraction(0)
    for idx, (num, unit) in enumerate(components):
        if "." in num and idx != len(components) - 1:
            raise ValueError("only the last component may be fractional")
        total += Fraction(num) * UNIT_SECONDS[unit.lower()]
    if total.denominator != 1:
        raise ValueError("duration is not a whole number of seconds")
    if total > MAX_SECONDS:
        raise OverflowError(f"duration exceeds {MAX_SECONDS} seconds")
    return int(total)


def _compact(t: str) -> int:
    pos, comps = 0, []
    while pos < len(t):
        if comps:
            while pos < len(t) and t[pos].isspace():
                pos += 1
        m = _TOKEN.match(t, pos)
        if not m:
            raise ValueError(f"invalid duration component at position {pos}: {t!r}")
        comps.append((m.group(1), m.group(2).lower()))
        pos = m.end()
    idx = [ORDER.index(u) for _, u in comps]
    if any(b <= a for a, b in zip(idx, idx[1:])):
        raise ValueError("units must be in descending order and appear at most once")
    return _total(comps)


def _iso(t: str) -> int:
    m = _ISO_WEEK.fullmatch(t)
    if m:
        return _total([(m.group(1), "w")])
    m = _ISO.fullmatch(t)
    if not m:
        raise ValueError(f"invalid ISO 8601 duration: {t!r}")
    d, h, mi, s = m.groups()
    if "T" in t.upper() and not (h or mi or s):
        raise ValueError("'T' must be followed by a time component")
    comps = [(v, u) for v, u in ((d, "d"), (h, "h"), (mi, "m"), (s, "s")) if v is not None]
    if not comps:
        raise ValueError("empty ISO 8601 duration")
    return _total(comps)


def parse_duration(s: str) -> int:
    if not isinstance(s, str):
        raise TypeError(f"expected str, got {type(s).__name__}")
    t = s.strip()
    if not t:
        raise ValueError("empty duration")
    if re.fullmatch(r"\d+", t):
        return _total([(t, "s")])
    if t[0] in "pP":
        return _iso(t)
    return _compact(t)
