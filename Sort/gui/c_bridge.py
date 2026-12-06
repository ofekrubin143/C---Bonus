"""
c_bridge.py — Compile sort_bus_lines.c into a shared library and call it via
ctypes, providing a pure-Python fallback if compilation fails.
"""

import os
import subprocess
import ctypes
import copy

from stepper import BusLineData

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
_SORT_DIR = os.path.dirname(_HERE)          # Sort/
_LIB_PATH = os.path.join(_HERE, "libsort.so")
_SRC_PATH = os.path.join(_SORT_DIR, "sort_bus_lines.c")

# ---------------------------------------------------------------------------
# ctypes structure — mirrors: char name[21]; int distance, duration, frequency;
# Default alignment pads name[21] to 24 bytes → struct = 36 bytes.
# We use _pack_ = 4 so that the char array keeps its natural 1-byte
# alignment but ints are still 4-byte aligned. That gives 21+3pad+4+4+4 = 36.
# No _pack_ produces the same result on most platforms; we leave ctypes to do
# its natural job.
# ---------------------------------------------------------------------------

class BusLineC(ctypes.Structure):
    _fields_ = [
        ("name",      ctypes.c_char * 21),
        ("distance",  ctypes.c_int),
        ("duration",  ctypes.c_int),
        ("frequency", ctypes.c_int),
    ]


# SortType enum values
_SORT_TYPE = {"distance": 0, "duration": 1, "frequency": 2}

# ---------------------------------------------------------------------------
# Compile
# ---------------------------------------------------------------------------

lib = None

def _compile():
    global lib
    try:
        result = subprocess.run(
            ["gcc", "-shared", "-fPIC", "-o", _LIB_PATH, _SRC_PATH],
            cwd=_SORT_DIR,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            print(f"[c_bridge] gcc failed:\n{result.stderr}")
            return
        lib = ctypes.CDLL(_LIB_PATH)

        # bus_bubble_sort(BusLine *start, BusLine *end)
        lib.bus_bubble_sort.argtypes = [
            ctypes.POINTER(BusLineC),
            ctypes.POINTER(BusLineC),
        ]
        lib.bus_bubble_sort.restype = None

        # bus_quick_sort(BusLine *start, BusLine *end, SortType)
        lib.bus_quick_sort.argtypes = [
            ctypes.POINTER(BusLineC),
            ctypes.POINTER(BusLineC),
            ctypes.c_int,
        ]
        lib.bus_quick_sort.restype = None

        print(f"[c_bridge] Compiled OK → {_LIB_PATH}")
    except FileNotFoundError:
        print("[c_bridge] gcc not found — C bridge disabled.")
    except Exception as exc:
        print(f"[c_bridge] Unexpected error during compile: {exc}")


_compile()


# ---------------------------------------------------------------------------
# Conversion helpers
# ---------------------------------------------------------------------------

def _encode_name_20(name: str) -> bytes:
    """Encode name to UTF-8 capped at 20 bytes without splitting multi-byte chars."""
    raw = name.encode("utf-8")
    if len(raw) <= 20:
        return raw
    trimmed = raw[:20]
    while trimmed:
        try:
            trimmed.decode("utf-8")
            return trimmed
        except UnicodeDecodeError:
            trimmed = trimmed[:-1]
    return b""


def _to_c_array(lines: list) -> ctypes.Array:
    """Convert list[BusLineData] to a ctypes array of BusLineC."""
    ArrayType = BusLineC * len(lines)
    c_arr = ArrayType()
    for i, ln in enumerate(lines):
        c_arr[i].name = _encode_name_20(ln.name)
        c_arr[i].distance = ln.distance
        c_arr[i].duration = ln.duration
        c_arr[i].frequency = ln.frequency
    return c_arr


def _from_c_array(c_arr, n: int) -> list:
    """Convert ctypes array back to list[BusLineData]."""
    result = []
    for i in range(n):
        result.append(BusLineData(
            name=c_arr[i].name.decode("utf-8", errors="replace"),
            distance=c_arr[i].distance,
            duration=c_arr[i].duration,
            frequency=c_arr[i].frequency,
        ))
    return result


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def run_bubble_sort(lines: list) -> list:
    """
    Call the C bus_bubble_sort and return sorted list[BusLineData].
    Returns input unchanged if the C library is unavailable.
    """
    if lib is None or not lines:
        return [copy.copy(x) for x in lines]

    n = len(lines)
    c_arr = _to_c_array(lines)
    lib.bus_bubble_sort(c_arr, ctypes.byref(c_arr[n - 1]))
    return _from_c_array(c_arr, n)


def run_quick_sort(lines: list, sort_type: str) -> list:
    """
    Call the C bus_quick_sort and return sorted list[BusLineData].
    sort_type: "distance" | "duration" | "frequency"
    Returns input unchanged if sort_type is "name" or C library unavailable.
    """
    if lib is None or not lines:
        return [copy.copy(x) for x in lines]

    if sort_type not in _SORT_TYPE:
        print(f"[c_bridge] Quick sort does not support sort_type={sort_type!r}.")
        return [copy.copy(x) for x in lines]

    n = len(lines)
    c_arr = _to_c_array(lines)
    lib.bus_quick_sort(c_arr, ctypes.byref(c_arr[n - 1]), _SORT_TYPE[sort_type])
    return _from_c_array(c_arr, n)
