"""Turn loosely written measurements into whole millimetres, or say "can't tell".

Why: customers write "60cm", "24 inches", "1.2m" or just "120 wide". The factory
needs millimetres. Code converts what is clear and returns None for the rest,
so a measurement is never guessed.
"""

import math
import re

# A number, then an optional unit, then an optional dimension word ("wide").
# Anything else ("600 x 450", "about 60") does not match, so it is unreadable.
_PATTERN = re.compile(
    r"""^(?P<number>\d+(?:\.\d+)?)\s*
        (?P<unit>mm|cm|m|inches|inch|in|ft|"|')?\s*
        (?P<word>wide|deep|high|tall)?$""",
    re.VERBOSE,
)

_MM_PER_UNIT = {"mm": 1, "cm": 10, "m": 1000, "in": 25.4, "inch": 25.4, "inches": 25.4, '"': 25.4, "ft": 304.8, "'": 304.8}

# Customers say "120 wide" meaning 120 cm. Below this, a bare number with a
# dimension word is read as centimetres.
_CM_WITH_WORD_BELOW = 300


def _round_half_up(value: float) -> int:
    """Round to the nearest whole number, .5 going up (Python's round() goes to even)."""
    return math.floor(value + 0.5)


def _tidy(text: str) -> str:
    """Lower-case, straighten curly quotes and collapse spaces."""
    text = text.replace("”", '"').replace("“", '"').replace("″", '"')
    text = text.replace("’", "'").replace("‘", "'").replace("′", "'")
    return " ".join(text.lower().split())


def to_mm(value: "str | int | float | None") -> "int | None":
    """Convert a loosely written measurement to millimetres, or None if unclear.

    Rules for a number with no unit (these are judgement calls, kept simple):
    - with a dimension word ("120 wide", "45 deep"): below 300 it is centimetres
      (customers mean 120 cm), otherwise millimetres;
    - on its own: 100 or more is millimetres, below 100 is centimetres
      ("60" means 60 cm).
    Zero, negative numbers, ranges and "600 x 450" give None.
    """
    if value is None or isinstance(value, bool):
        return None
    match = _PATTERN.match(_tidy(str(value)))
    if match is None:
        return None
    number = float(match.group("number"))
    unit = match.group("unit")
    if unit is None:
        if match.group("word"):
            unit = "cm" if number < _CM_WITH_WORD_BELOW else "mm"
        else:
            unit = "mm" if number >= 100 else "cm"
    millimetres = _round_half_up(number * _MM_PER_UNIT[unit])
    return millimetres if millimetres > 0 else None
