"""Parse ISO dates (YYYY-MM-DD). Fixture for the bug-fix behaviour eval: it accepts impossible days."""
import re

PATTERN = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


def parse(text):
    match = PATTERN.match(text)
    if not match:
        raise ValueError(f"not a date: {text}")
    year, month, day = (int(part) for part in match.groups())
    if not 1 <= month <= 12 or not 1 <= day <= 31:
        raise ValueError(f"out of range: {text}")
    return year, month, day
