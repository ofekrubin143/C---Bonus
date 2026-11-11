"""
stepper.py — Step generator for BusLine sort visualizations.

Mirrors the exact C logic from sort_bus_lines.c to produce a list of Step
snapshots that the GUI can replay frame-by-frame.
"""

from dataclasses import dataclass, field
from typing import Optional
import copy


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class BusLineData:
    name: str
    distance: int
    duration: int
    frequency: int

    def __repr__(self):
        return (f"BusLine(name={self.name!r}, dist={self.distance}, "
                f"dur={self.duration}, freq={self.frequency})")


@dataclass
class Step:
    array: list          # list[BusLineData] snapshot
    pointers: dict       # str -> int  (pointer name -> index)
    highlight: set       # set[int]  indices that were just swapped
    active_range: tuple  # (start_idx, end_idx) of current recursive call
    description: str
    pivot_idx: int       # -1 if not applicable


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _snapshot(arr):
    """Return a deep-copy snapshot of arr."""
    return [copy.copy(x) for x in arr]


def _get_field(line: BusLineData, sort_type: str) -> int:
    if sort_type == "distance":
        return line.distance
    if sort_type == "duration":
        return line.duration
    if sort_type == "frequency":
        return line.frequency
    raise ValueError(f"Unknown sort_type: {sort_type!r}")


# ---------------------------------------------------------------------------
# Bubble sort step generator
# ---------------------------------------------------------------------------

def bubble_sort_steps(lines: list) -> list:
    """
    Mimics bus_bubble_sort (recursive, sorts by name) but generates Step
    objects instead of modifying the array in-place.

    The C recursion is simulated with an explicit stack of (start, end) index
    pairs so that the step list is built in the same order the C function
    would visit elements.
    """
    arr = [copy.copy(x) for x in lines]
    steps = []

    # Stack holds (start_idx, end_idx) for each pending recursive call.
    # We push end-1 AFTER each pass, mirroring the tail-call structure.
    stack = []
    n = len(arr)
    if n >= 2:
        stack.append((0, n - 1))

    while stack:
        start, end = stack.pop()

        # ---- one pass: left=start..end-1, right=start+1..end ----
        left = start
        right = start + 1

        while right <= end:
            # Step BEFORE comparison
            steps.append(Step(
                array=_snapshot(arr),
                pointers={
                    "start": start,
                    "end": end,
                    "j (i)": left,
                    "j+1": right,
                },
                highlight=set(),
                active_range=(start, end),
                description=(
                    f"Comparing [{left}] {arr[left].name!r} (0x{0x1000+left*0x40:04X}) "
                    f"vs [{right}] {arr[right].name!r} (0x{0x1000+right*0x40:04X}) | "
                    f"pointers: start=0x{0x1000+start*0x40:04X}, end=0x{0x1000+end*0x40:04X}, "
                    f"j=0x{0x1000+left*0x40:04X}, j+1=0x{0x1000+right*0x40:04X}"
                ),
                pivot_idx=-1,
            ))

            if arr[left].name >= arr[right].name:
                # swap
                arr[left], arr[right] = arr[right], arr[left]
                steps.append(Step(
                    array=_snapshot(arr),
                    pointers={
                        "start": start,
                        "end": end,
                        "j (i)": left,
                        "j+1": right,
                    },
                    highlight={left, right},
                    active_range=(start, end),
                    description=(
                        f"Swapped *j [{left}] ↔ *(j+1) [{right}]: "
                        f"{arr[left].name!r} ↔ {arr[right].name!r}"
                    ),
                    pivot_idx=-1,
                ))

            right += 1
            left += 1

        # Step showing the shrunk range (end of this pass)
        steps.append(Step(
            array=_snapshot(arr),
            pointers={"start": start, "end": max(start, end - 1)},
            highlight=set(),
            active_range=(start, end - 1) if end > start else (start, start),
            description=(
                f"Pass complete — largest element settled at [{end}]. "
                f"Recursing on range [start..end-1] (end shrinks to 0x{0x1000+max(start, end-1)*0x40:04X})"
                if start < end
                else f"Range [{start}..{end}] is a single element, done."
            ),
            pivot_idx=-1,
        ))

        # Push the smaller sub-problem (mirrors: if start < end → recurse)
        if start < end:
            stack.append((start, end - 1))

    # Final "sorted" step
    steps.append(Step(
        array=_snapshot(arr),
        pointers={},
        highlight=set(),
        active_range=(0, len(arr) - 1),
        description="Array fully sorted (bubble sort complete).",
        pivot_idx=-1,
    ))

    return steps


# ---------------------------------------------------------------------------
# Quick sort step generator
# ---------------------------------------------------------------------------

def quick_sort_steps(lines: list, sort_type: str) -> list:
    """
    Mimics bus_quick_sort + partition exactly, generating Step objects.

    sort_type: "distance" | "duration" | "frequency"
    (name sorting is not supported by quick_sort per the C code.)
    """
    if sort_type == "name":
        # Fallback: treat as unsupported, return a single info step.
        return [Step(
            array=_snapshot(lines),
            pointers={},
            highlight=set(),
            active_range=(0, max(len(lines) - 1, 0)),
            description="Quick sort does not support sorting by name (C limitation).",
            pivot_idx=-1,
        )]

    arr = [copy.copy(x) for x in lines]
    steps = []
    n = len(arr)

    if n < 2:
        steps.append(Step(
            array=_snapshot(arr),
            pointers={},
            highlight=set(),
            active_range=(0, max(n - 1, 0)),
            description="Array has fewer than 2 elements — already sorted.",
            pivot_idx=-1,
        ))
        return steps

    # Explicit stack: each entry is (start_idx, end_idx)
    stack = [(0, n - 1)]

    while stack:
        start, end = stack.pop()

        if start >= end:
            continue  # base case: start < end required

        # ---- partition(start, end, sort_type) ----
        pivot_val = _get_field(arr[end], sort_type)
        pivot_name = arr[end].name

        # Initial partition step
        steps.append(Step(
            array=_snapshot(arr),
            pointers={"start": start, "end": end, "i": start, "j": start, "pivot": end},
            highlight=set(),
            active_range=(start, end),
            description=(
                f"Partition [{start}..{end}]: pivot = *end = {arr[end].name!r} "
                f"({sort_type}={pivot_val}) at 0x{0x1000+end*0x40:04X}"
            ),
            pivot_idx=end,
        ))

        i = start
        j = start

        while j < end:
            j_val = _get_field(arr[j], sort_type)

            # Step before comparison
            steps.append(Step(
                array=_snapshot(arr),
                pointers={"start": start, "end": end, "i": i, "j": j, "pivot": end},
                highlight=set(),
                active_range=(start, end),
                description=(
                    f"j=[{j}] (0x{0x1000+j*0x40:04X}) {arr[j].name!r} ({sort_type}={j_val}) "
                    f"{'<=' if j_val <= pivot_val else '>'} "
                    f"pivot={pivot_val} — {'SWAP with i=' + str(i) if j_val <= pivot_val else 'no swap'}"
                ),
                pivot_idx=end,
            ))

            if j_val <= pivot_val:
                # swap i and j
                arr[i], arr[j] = arr[j], arr[i]
                steps.append(Step(
                    array=_snapshot(arr),
                    pointers={"start": start, "end": end, "i": i, "j": j, "pivot": end},
                    highlight={i, j},
                    active_range=(start, end),
                    description=(
                        f"Swapped i=[{i}] ↔ j=[{j}], then i++ → i={i + 1}"
                    ),
                    pivot_idx=end,
                ))
                i += 1

            j += 1

        # Place pivot: swap i ↔ end
        arr[i], arr[end] = arr[end], arr[i]
        steps.append(Step(
            array=_snapshot(arr),
            pointers={"start": start, "end": end, "pivot": i, "i": i},
            highlight={i, end},
            active_range=(start, end),
            description=(
                f"Pivot placed at [{i}] (0x{0x1000+i*0x40:04X}): {arr[i].name!r} — "
                f"partition returns 0x{0x1000+i*0x40:04X}"
            ),
            pivot_idx=i,
        ))

        # Push sub-problems in reverse order so left is processed first
        # Mirrors: if next+1 < end → push(next+1, end)
        #          if start < next → push(start, next-1)
        # Push right first (processed second), then left (processed first).
        if i + 1 < end:
            stack.append((i + 1, end))
        if start < i:
            stack.append((start, i - 1))

    # Final sorted step
    steps.append(Step(
        array=_snapshot(arr),
        pointers={},
        highlight=set(),
        active_range=(0, n - 1),
        description=f"Array fully sorted by {sort_type} (quick sort complete).",
        pivot_idx=-1,
    ))

    return steps
