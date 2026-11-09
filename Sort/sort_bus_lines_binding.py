"""
sort_bus_lines_binding.py
-------------------------
Python ctypes binding for sort_bus_lines.dll.
Exposes the C structs, enums, and sorting functions to Python
WITHOUT copying any sorting logic — all sorting runs in C.
"""

import ctypes
import os
import sys
from enum import IntEnum

# ---------------------------------------------------------------------------
# Load the shared library safely
# ---------------------------------------------------------------------------
_current_dir = os.path.dirname(os.path.abspath(__file__))
_dll_path = os.path.join(_current_dir, "sort_bus_lines.dll")

try:
    _lib = ctypes.CDLL(_dll_path)
except OSError as e:
    sys.stderr.write(
        f"Error: Failed to load dynamic library at '{_dll_path}'.\n"
        f"Make sure 'build.bat' was executed successfully.\nDetails: {e}\n"
    )
    raise

# ---------------------------------------------------------------------------
# Mirror of the C struct BusLine
# ---------------------------------------------------------------------------
NAME_LEN = 21

class BusLine(ctypes.Structure):
    """
    Mirrors the C struct:
        typedef struct BusLine {
            char name[21];
            int distance, duration, frequency;
        } BusLine;
    """
    _fields_ = [
        ("name",      ctypes.c_char * NAME_LEN),
        ("distance",  ctypes.c_int),
        ("duration",  ctypes.c_int),
        ("frequency", ctypes.c_int),
    ]

    def __repr__(self):
        return (
            f"BusLine(name={self.name.decode(errors='replace')!r}, "
            f"distance={self.distance}, "
            f"duration={self.duration}, "
            f"frequency={self.frequency})"
        )

# ---------------------------------------------------------------------------
# Mirror of the C enum SortType
# ---------------------------------------------------------------------------
class SortType(IntEnum):
    """
    Mirrors the C enum:
        typedef enum SortType { DISTANCE, DURATION, FREQUENCY } SortType;
    """
    DISTANCE  = 0
    DURATION  = 1
    FREQUENCY = 2

# ---------------------------------------------------------------------------
# Function signatures (argtypes + restype)
# ---------------------------------------------------------------------------

# void bus_bubble_sort(BusLine *start, BusLine *end)
_lib.bus_bubble_sort.argtypes = [
    ctypes.POINTER(BusLine),
    ctypes.POINTER(BusLine),
]
_lib.bus_bubble_sort.restype = None

# void bus_quick_sort(BusLine *start, BusLine *end, SortType sort_type)
_lib.bus_quick_sort.argtypes = [
    ctypes.POINTER(BusLine),
    ctypes.POINTER(BusLine),
    ctypes.c_int,
]
_lib.bus_quick_sort.restype = None

# ---------------------------------------------------------------------------
# Public Python wrappers
# ---------------------------------------------------------------------------

# Maximum elements allowed to safely prevent recursive stack overflow in C
MAX_SAFE_ELEMENTS = 10_000

def bus_bubble_sort(bus_lines: list[BusLine]) -> list[BusLine]:
    """
    Sorts a list of BusLine objects by NAME in-place using the C Bubble Sort.
    Returns the same list sorted.
    """
    n = len(bus_lines)
    if n <= 1:
        return bus_lines
    if n > MAX_SAFE_ELEMENTS:
        raise ValueError(
            f"Cannot sort {n} elements: exceeds maximum safe limit ({MAX_SAFE_ELEMENTS}) "
            "to prevent C recursion stack overflow."
        )

    ArrayType = BusLine * n
    arr = ArrayType(*bus_lines)
    _lib.bus_bubble_sort(arr, ctypes.byref(arr[n - 1]))
    return list(arr)


def bus_quick_sort(bus_lines: list[BusLine], sort_type: SortType) -> list[BusLine]:
    """
    Sorts a list of BusLine objects by the given SortType
    using the C Quick Sort.
    Returns the same list sorted.
    """
    if not isinstance(sort_type, (SortType, int)) or sort_type not in (
        SortType.DISTANCE,
        SortType.DURATION,
        SortType.FREQUENCY,
    ):
        raise ValueError(f"Invalid sort_type: {sort_type}")

    n = len(bus_lines)
    if n <= 1:
        return bus_lines
    if n > MAX_SAFE_ELEMENTS:
        raise ValueError(
            f"Cannot sort {n} elements: exceeds maximum safe limit ({MAX_SAFE_ELEMENTS}) "
            "to prevent C recursion stack overflow."
        )

    ArrayType = BusLine * n
    arr = ArrayType(*bus_lines)
    _lib.bus_quick_sort(arr, ctypes.byref(arr[n - 1]), ctypes.c_int(int(sort_type)))
    return list(arr)
