"""
bus_app.py
----------
Python equivalent of main.c — handles all I/O and validation in Python,
then delegates ALL sorting to the C library via sort_bus_lines_binding.

Usage:
    python bus_app.py <mode>

Modes:
    distance   - Sort by distance  (Quick Sort in C)
    duration   - Sort by duration  (Quick Sort in C)
    frequency  - Sort by frequency (Quick Sort in C)
    name       - Sort by name      (Bubble Sort in C)
    test       - Run all sort tests (mirrors tester() from main.c)
"""

import copy
import sys
from sort_bus_lines_binding import BusLine, SortType, bus_bubble_sort, bus_quick_sort

# ---------------------------------------------------------------------------
# Constants (mirrors main.c defines & safety limits)
# ---------------------------------------------------------------------------
ARGS_NUMBER         = 2
MODES               = {"distance", "duration", "frequency", "name", "test"}

# Safe limit for number of lines to prevent Stack Overflow in C recursion
MIN_LINES           = 1
MAX_LINES           = 10_000

MIN_NAME_LENGTH     = 1
MAX_NAME_LENGTH     = 20
MIN_DISTANCE        = 0
MAX_DISTANCE        = 1000
MIN_DURATION        = 10
MAX_DURATION        = 100
MIN_FREQUENCY       = 1
MAX_FREQUENCY       = 50

# Input string length limit (prevents DoS via memory exhaustion)
MAX_INPUT_LINE_LEN  = 120

DISTANCE  = SortType.DISTANCE
DURATION  = SortType.DURATION
FREQUENCY = SortType.FREQUENCY

# ---------------------------------------------------------------------------
# Validation helpers (strict ASCII validation matching C)
# ---------------------------------------------------------------------------

def is_valid_name(name: str) -> bool:
    """
    Mirrors are_specs_valid name check in C:
    Must be 1–20 characters, containing ONLY strict ASCII digits '0'-'9'
    and lowercase letters 'a'-'z'.
    Prevents Unicode bypasses (e.g. accents, non-ASCII letters).
    """
    if not (MIN_NAME_LENGTH <= len(name) <= MAX_NAME_LENGTH):
        return False
    return all(('0' <= c <= '9') or ('a' <= c <= 'z') for c in name)


def is_valid_int(value: str, min_val: int, max_val: int) -> bool:
    """
    Mirrors is_num_valid in C:
    Must contain ONLY strict ASCII digits '0'-'9' and parse within [min_val, max_val].
    Avoids Python's isdigit() accepting Unicode superscript/subscript digits
    which can trigger unhandled ValueError on int() conversion.
    """
    if not value:
        return False
    if not all('0' <= c <= '9' for c in value):
        return False
    try:
        n = int(value)
        return min_val <= n <= max_val
    except (ValueError, OverflowError):
        return False

# ---------------------------------------------------------------------------
# Input helpers
# ---------------------------------------------------------------------------

def safe_readline(prompt: str) -> str | None:
    """
    Reads a line from stdin safely up to MAX_INPUT_LINE_LEN characters.
    Handles EOFError gracefully.
    """
    try:
        sys.stdout.write(prompt)
        sys.stdout.flush()
        line = sys.stdin.readline(MAX_INPUT_LINE_LEN)
        if not line:
            return None
        return line.strip()
    except (KeyboardInterrupt, EOFError):
        return None


def get_number_of_lines() -> int | None:
    """Loops until the user enters a valid number of lines, or returns None on EOF."""
    while True:
        raw = safe_readline("Enter number of lines. Then enter\n")
        if raw is None:
            return None
        if is_valid_int(raw, MIN_LINES, MAX_LINES):
            return int(raw)
        print("Error: bad number")


def get_bus_lines(n: int) -> list[BusLine] | None:
    """
    Reads n BusLine entries from stdin.
    Mirrors table_filler() from main.c:
    re-prompts on bad specifications instead of failing.
    Expected format per line: name,distance,duration,frequency
    """
    lines = []
    collected = 0
    while collected < n:
        raw = safe_readline("Enter line info. Then enter\n")
        if raw is None:
            return None
        parts = raw.split(",")
        if len(parts) != 4:
            print("Error: bad number")
            continue
        name, dis_s, dur_s, freq_s = parts[0], parts[1], parts[2], parts[3]

        if not is_valid_name(name):
            print("Error: bad name")
            continue
        if not is_valid_int(dis_s, MIN_DISTANCE, MAX_DISTANCE):
            print("Error: bad distance")
            continue
        if not is_valid_int(dur_s, MIN_DURATION, MAX_DURATION):
            print("Error: bad duration")
            continue
        if not is_valid_int(freq_s, MIN_FREQUENCY, MAX_FREQUENCY):
            print("Error: bad frequency")
            continue

        bl = BusLine()
        bl.name      = name.encode('ascii')
        bl.distance  = int(dis_s)
        bl.duration  = int(dur_s)
        bl.frequency = int(freq_s)
        lines.append(bl)
        collected += 1
    return lines


def print_bus_lines(bus_lines: list[BusLine]):
    """Prints each BusLine in the exact format of main.c."""
    for bl in bus_lines:
        name_str = bl.name.decode('ascii', errors='replace')
        print(f"{name_str},{bl.distance},{bl.duration},{bl.frequency}")

# ---------------------------------------------------------------------------
# Test mode (mirrors tester() from main.c)
# ---------------------------------------------------------------------------

def _is_sorted_by(bus_lines, attr):
    return all(
        getattr(bus_lines[i], attr) <= getattr(bus_lines[i+1], attr)
        for i in range(len(bus_lines) - 1)
    )

def _is_sorted_by_name(bus_lines):
    return all(
        bus_lines[i].name <= bus_lines[i+1].name
        for i in range(len(bus_lines) - 1)
    )

def _is_equal(a: list[BusLine], b: list[BusLine]) -> bool:
    """Mirrors is_equal: checks the same multiset of values regardless of order."""
    def key(bl):
        return (bl.name, bl.distance, bl.duration, bl.frequency)
    return sorted(key(x) for x in a) == sorted(key(x) for x in b)


def run_tests(original: list[BusLine]):
    """Mirrors tester() from main.c — runs 8 tests."""
    index = 1
    tests = [
        (DISTANCE,  "distance", "Not sorted by distance"),
        (DURATION,  "duration", "Not sorted by duration"),
        (FREQUENCY, "frequency","Not sorted by frequency"),
        ("name",    None,       "Not sorted by name"),
    ]

    for sort_key, attr, fail_msg in tests:
        working = copy.deepcopy(original)

        if sort_key == "name":
            sorted_lines = bus_bubble_sort(working)
            passed_sort  = _is_sorted_by_name(sorted_lines)
        else:
            sorted_lines = bus_quick_sort(working, sort_key)
            passed_sort  = _is_sorted_by(sorted_lines, attr)

        passed_equal = _is_equal(sorted_lines, original)

        label_sort  = "No errors" if passed_sort  else fail_msg
        label_equal = "No errors" if passed_equal else "Array has been changed"

        print(f"TEST {index} {'PASSED' if passed_sort  else 'FAILED'}: {label_sort}")
        index += 1
        print(f"TEST {index} {'PASSED' if passed_equal else 'FAILED'}: {label_equal}")
        index += 1

# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    if len(sys.argv) != ARGS_NUMBER or sys.argv[1] not in MODES:
        if len(sys.argv) != ARGS_NUMBER:
            print("Usage: invalid number of args")
        else:
            print("Usage: invalid mode")
        sys.exit(1)

    mode = sys.argv[1]
    n = get_number_of_lines()
    if n is None:
        sys.exit(1)

    bus_lines = get_bus_lines(n)
    if bus_lines is None:
        sys.exit(1)

    if mode == "test":
        run_tests(bus_lines)
    elif mode == "name":
        result = bus_bubble_sort(bus_lines)
        print_bus_lines(result)
    else:
        sort_map = {
            "distance":  SortType.DISTANCE,
            "duration":  SortType.DURATION,
            "frequency": SortType.FREQUENCY,
        }
        result = bus_quick_sort(bus_lines, sort_map[mode])
        print_bus_lines(result)


if __name__ == "__main__":
    main()
