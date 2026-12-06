"""
stepper.py — Step generator for BusLine sort visualizations.

Mirrors the exact C logic from sort_bus_lines.c to produce a list of Step
snapshots that the GUI can replay frame-by-frame. Supports sorting by any
BusLine attribute ("name", "distance", "duration", "frequency") in both
Bubble Sort and Quick Sort.
"""

from dataclasses import dataclass, field
import copy


VALID_SORT_TYPES = ("name", "distance", "duration", "frequency")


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
    settled: set = field(default_factory=set)  # indices known to be in final sorted place


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _snapshot(arr):
    """Return a shallow-copy snapshot of BusLineData items in arr."""
    return [copy.copy(x) for x in arr]


def _validate_sort_type(sort_type: str) -> None:
    if sort_type not in VALID_SORT_TYPES:
        raise ValueError(f"Unknown sort_type: {sort_type!r}")


def _get_field(line: BusLineData, sort_type: str):
    if sort_type == "name":
        return line.name
    if sort_type == "distance":
        return line.distance
    if sort_type == "duration":
        return line.duration
    if sort_type == "frequency":
        return line.frequency
    raise ValueError(f"Unknown sort_type: {sort_type!r}")


def _format_val(line: BusLineData, sort_type: str) -> str:
    if sort_type == "name":
        return repr(line.name)
    if sort_type == "distance":
        return f"{line.distance} km"
    if sort_type == "duration":
        return f"{line.duration} m"
    if sort_type == "frequency":
        return f"{line.frequency}/h"
    raise ValueError(f"Unknown sort_type: {sort_type!r}")


def _addr(idx: int) -> str:
    return f"0x{0x1000 + idx * 0x40:04X}"


# ---------------------------------------------------------------------------
# Bubble sort step generator
# ---------------------------------------------------------------------------

def bubble_sort_steps(lines: list, sort_type: str = "name") -> list:
    """
    Mimics bus_bubble_sort (recursive) and generates Step snapshots.

    Supports all four attributes ("name", "distance", "duration", "frequency").
    When sort_type == "name", matches C's `strcmp(left->name, right->name) >= 0`.
    """
    _validate_sort_type(sort_type)

    arr = _snapshot(lines)
    n = len(arr)

    if n == 0:
        return [Step(
            array=[],
            pointers={},
            highlight=set(),
            active_range=(0, 0),
            description="No bus lines to sort.",
            pivot_idx=-1,
            settled=set(),
        )]

    if n == 1:
        return [Step(
            array=_snapshot(arr),
            pointers={},
            highlight=set(),
            active_range=(0, 0),
            description=f"Single element — already sorted by {sort_type}.",
            pivot_idx=-1,
            settled={0},
        )]

    steps = [Step(
        array=_snapshot(arr),
        pointers={"start": 0, "end": n - 1},
        highlight=set(),
        active_range=(0, n - 1),
        description=f"Ready to run Recursive Bubble Sort by {sort_type} on {n} bus lines.",
        pivot_idx=-1,
        settled=set(),
    )]

    settled = set()
    stack = [(0, n - 1)]

    while stack:
        start, end = stack.pop()

        if start >= end:
            settled.add(start)
            continue

        left = start
        right = start + 1

        while right <= end:
            left_val = _get_field(arr[left], sort_type)
            right_val = _get_field(arr[right], sort_type)
            should_swap = (left_val >= right_val) if sort_type == "name" else (left_val > right_val)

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
                    f"Compare [{left}] {arr[left].name} ({sort_type}={_format_val(arr[left], sort_type)}) "
                    f"vs [{right}] {arr[right].name} ({sort_type}={_format_val(arr[right], sort_type)}) — "
                    f"{'SWAP needed' if should_swap else 'in order'}"
                ),
                pivot_idx=-1,
                settled=set(settled),
            ))

            if should_swap:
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
                        f"Swapped [{left}] {_format_val(arr[left], sort_type)} ↔ "
                        f"[{right}] {_format_val(arr[right], sort_type)}"
                    ),
                    pivot_idx=-1,
                    settled=set(settled),
                ))

            right += 1
            left += 1

        settled.add(end)
        if end - 1 == start:
            settled.add(start)

        steps.append(Step(
            array=_snapshot(arr),
            pointers={"start": start, "end": max(start, end - 1)},
            highlight=set(),
            active_range=(start, max(start, end - 1)),
            description=(
                f"Pass complete — [{end}] {arr[end].name} ({_format_val(arr[end], sort_type)}) "
                f"locked in place. Recursing on [{start}..{end - 1}]."
                if end - 1 > start
                else f"Pass complete — remaining element [{start}] locked in place."
            ),
            pivot_idx=-1,
            settled=set(settled),
        ))

        if start < end - 1:
            stack.append((start, end - 1))

    steps.append(Step(
        array=_snapshot(arr),
        pointers={},
        highlight=set(),
        active_range=(0, n - 1),
        description=f"Array fully sorted by {sort_type} (Bubble Sort complete).",
        pivot_idx=-1,
        settled=set(range(n)),
    ))

    return steps


# ---------------------------------------------------------------------------
# Quick sort step generator
# ---------------------------------------------------------------------------

def quick_sort_steps(lines: list, sort_type: str = "distance") -> list:
    """
    Mimics bus_quick_sort + partition exactly, generating Step snapshots.

    Supports all four attributes ("name", "distance", "duration", "frequency").
    """
    _validate_sort_type(sort_type)

    arr = _snapshot(lines)
    n = len(arr)

    if n == 0:
        return [Step(
            array=[],
            pointers={},
            highlight=set(),
            active_range=(0, 0),
            description="No bus lines to sort.",
            pivot_idx=-1,
            settled=set(),
        )]

    if n == 1:
        return [Step(
            array=_snapshot(arr),
            pointers={},
            highlight=set(),
            active_range=(0, 0),
            description=f"Single element — already sorted by {sort_type}.",
            pivot_idx=-1,
            settled={0},
        )]

    steps = [Step(
        array=_snapshot(arr),
        pointers={"start": 0, "end": n - 1},
        highlight=set(),
        active_range=(0, n - 1),
        description=f"Ready to run Quick Sort (Lomuto Partition) by {sort_type} on {n} bus lines.",
        pivot_idx=-1,
        settled=set(),
    )]

    settled = set()
    stack = [(0, n - 1)]

    while stack:
        start, end = stack.pop()

        if start >= end:
            if 0 <= start < n:
                settled.add(start)
            continue

        pivot_val = _get_field(arr[end], sort_type)
        pivot_str = _format_val(arr[end], sort_type)

        steps.append(Step(
            array=_snapshot(arr),
            pointers={"start": start, "end": end, "i": start, "j": start, "pivot": end},
            highlight=set(),
            active_range=(start, end),
            description=(
                f"Partition [{start}..{end}]: pivot = *end = {arr[end].name} "
                f"({sort_type}={pivot_str}) at {_addr(end)}"
            ),
            pivot_idx=end,
            settled=set(settled),
        ))

        i = start
        j = start

        while j < end:
            j_val = _get_field(arr[j], sort_type)
            j_str = _format_val(arr[j], sort_type)
            take = j_val <= pivot_val

            steps.append(Step(
                array=_snapshot(arr),
                pointers={"start": start, "end": end, "i": i, "j": j, "pivot": end},
                highlight=set(),
                active_range=(start, end),
                description=(
                    f"j=[{j}] {arr[j].name} ({sort_type}={j_str}) "
                    f"{'<=' if take else '>'} pivot ({pivot_str}) — "
                    f"{f'SWAP i=[{i}] ↔ j=[{j}]' if take and i != j else ('stay & i++' if take else 'no swap')}"
                ),
                pivot_idx=end,
                settled=set(settled),
            ))

            if take:
                arr[i], arr[j] = arr[j], arr[i]
                hl = {i, j} if i != j else {i}
                steps.append(Step(
                    array=_snapshot(arr),
                    pointers={"start": start, "end": end, "i": i, "j": j, "pivot": end},
                    highlight=hl,
                    active_range=(start, end),
                    description=(
                        f"Swapped i=[{i}] ↔ j=[{j}], advancing i → {i + 1}"
                        if i != j
                        else f"Element [{i}] <= pivot (i == j, stays in place), advancing i → {i + 1}"
                    ),
                    pivot_idx=end,
                    settled=set(settled),
                ))
                i += 1

            j += 1

        # Place pivot at index i
        arr[i], arr[end] = arr[end], arr[i]
        settled.add(i)
        if start == i - 1:
            settled.add(start)
        if i + 1 == end:
            settled.add(end)

        pivot_hl = {i, end} if i != end else {i}
        steps.append(Step(
            array=_snapshot(arr),
            pointers={"start": start, "end": end, "pivot": i, "i": i},
            highlight=pivot_hl,
            active_range=(start, end),
            description=(
                f"Pivot {arr[i].name} ({sort_type}={_format_val(arr[i], sort_type)}) "
                f"placed at [{i}] ({_addr(i)}) — locked in final position."
            ),
            pivot_idx=i,
            settled=set(settled),
        ))

        if i + 1 < end:
            stack.append((i + 1, end))
        if start < i - 1:
            stack.append((start, i - 1))

    steps.append(Step(
        array=_snapshot(arr),
        pointers={},
        highlight=set(),
        active_range=(0, n - 1),
        description=f"Array fully sorted by {sort_type} (Quick Sort complete).",
        pivot_idx=-1,
        settled=set(range(n)),
    ))

    return steps
