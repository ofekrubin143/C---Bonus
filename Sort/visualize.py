"""
visualize.py
Visualizes bus_bubble_sort and partition step-by-step.
Memory addresses shown vertically. Pointers shown inline.
Run:  python3 visualize.py
"""

STRUCT_SIZE = 0x40   # sizeof(BusLine) = 64 bytes
BASE        = 0x1000

def addr(i):
    return f"0x{BASE + i * STRUCT_SIZE:04X}"

# ---------------------------------------------------------------------------
# Draw the array vertically, with pointer arrows on each row
# ---------------------------------------------------------------------------
def draw(array, pointers: dict, highlight=None):
    """
    array    : list of name strings
    pointers : { ptr_name: index }   e.g. {"i": 0, "j": 1}
    highlight: set of indices to mark with *** (e.g. just swapped)
    """
    print()
    for idx, name in enumerate(array):
        a = addr(idx)
        ptrs = [p for p, i in pointers.items() if i == idx]
        arrow = "  <-- " + ", ".join(ptrs) if ptrs else ""
        marker = "  ***" if highlight and idx in highlight else ""
        print(f"  {a}  |  {name:<12}{arrow}{marker}")
    print()

def step_divider(title):
    print("\n" + "#" * 55)
    print(f"  {title}")
    print("#" * 55)

def sub_step(msg):
    print(f"\n  >>> {msg}")

def result(msg):
    print(f"      => {msg}")

def next_step(title=""):
    print("\n" + "-" * 55)
    if title:
        print(f"  -- {title}")

# ---------------------------------------------------------------------------
# PART 1 — Memory Layout
# ---------------------------------------------------------------------------
def show_memory_layout():
    step_divider("PART 1: Memory Layout")
    print("""
  sizeof(BusLine) = 64 bytes = 0x40

  The struct contains:
    char name[21]  = 21 bytes
    int  distance  =  4 bytes
    int  duration  =  4 bytes
    int  frequency =  4 bytes
    padding        = 31 bytes  (compiler alignment)
    total          = 64 bytes

  So each cell is exactly 0x40 bytes after the previous one.
""")
    array = ["Dan", "Alice", "Charlie"]
    print("  Memory layout:")
    draw(array, {"start": 0, "end": 2})

    print("""  When j is a BusLine* and j = 0x1000:
    j + 1  =>  0x1000 + sizeof(BusLine)   =  0x1040  ("Alice")
    j + 2  =>  0x1000 + 2*sizeof(BusLine) =  0x1080  ("Charlie")

  If j were a char* (1 byte per step):
    j + 1  =>  0x1001  (inside "Dan"'s name field — meaningless!)

  The TYPE of the pointer determines the step size.
""")

# ---------------------------------------------------------------------------
# PART 2 — bus_bubble_sort
# ---------------------------------------------------------------------------
def show_bubble_sort():
    step_divider("PART 2: bus_bubble_sort (sort by name)")

    array = ["Dan", "Alice", "Charlie"]
    print("""
  Algorithm:
    left and right start at the beginning of the array.
    They move right together. If *left >= *right => swap.
    After each pass: the largest element has "bubbled" to the end.
    Recursive call with end-1 shrinks the range by one.
""")
    draw(array, {"start / left": 0, "end": 2})

    # ---- Pass 1 ----
    next_step("Pass 1 — range: 0x1000 to 0x1080")

    sub_step("left=0x1000 ('Dan')   right=0x1040 ('Alice')")
    result("strcmp('Dan','Alice') > 0  =>  SWAP")
    array[0], array[1] = array[1], array[0]
    draw(array, {"left": 0, "right": 1}, highlight={0, 1})

    sub_step("left=0x1040 ('Dan')   right=0x1080 ('Charlie')")
    result("strcmp('Dan','Charlie') > 0  =>  SWAP")
    array[1], array[2] = array[2], array[1]
    draw(array, {"left": 1, "right": 2}, highlight={1, 2})

    sub_step("right passed end  =>  end of pass 1")
    result("'Dan' (largest) has sunk to the last cell. end shrinks to 0x1040.")
    draw(array, {"start": 0, "new end": 1})

    # ---- Pass 2 ----
    next_step("Pass 2 — range: 0x1000 to 0x1040")

    sub_step("left=0x1000 ('Alice')   right=0x1040 ('Charlie')")
    result("strcmp('Alice','Charlie') < 0  =>  no swap")
    draw(array, {"left": 0, "right": 1})

    sub_step("right passed end  =>  end of pass 2")
    result("Range has only one cell. Stop.")

    next_step("Final result")
    draw(array, {"start": 0, "end": 2})

# ---------------------------------------------------------------------------
# PART 3 — quick sort + partition on [8, 2, 5, 4, 6] by distance
# ---------------------------------------------------------------------------
def show_quicksort():
    """
    Traces bus_quick_sort + partition on distances [8, 2, 5, 4, 6].

    Addresses (5 elements x 0x40 each):
      index 0 -> 0x1000
      index 1 -> 0x1040
      index 2 -> 0x1080
      index 3 -> 0x10C0
      index 4 -> 0x1100
    """
    step_divider("PART 3: bus_quick_sort + partition  (sort by distance)")

    print("""
  Input array (distance values):  [8, 2, 5, 4, 6]

  Algorithm — bus_quick_sort:
    1. Call partition(start, end) to place the LAST element (pivot)
       in its correct position.
    2. Recursively sort the LEFT  sub-array  [start .. pivot-1]
    3. Recursively sort the RIGHT sub-array  [pivot+1 .. end]
       (only if the sub-array has >= 2 elements)

  Algorithm — partition:
    pivot = *end   (value copy of last element)
    i = start      (boundary: left of i is <= pivot)
    j = start      (scanner: walks the full range)
    For each j: if dist[j] <= pivot => swap(i,j), i++
    After loop:  swap(i, end) => pivot lands in correct slot.
""")

    # We display BusLine as "LineX" where X is the distance value
    def name(d): return f"dist={d}"

    # ----------------------------------------------------------------
    # CALL 1: quick_sort(0, 4)  =>  partition(0, 4), pivot=6
    # ----------------------------------------------------------------
    array = [8, 2, 5, 4, 6]
    n = 5

    next_step("CALL 1: bus_quick_sort( start=0x1000, end=0x1100 )")
    sub_step("start < end  =>  call partition(start=0x1000, end=0x1100)")
    print(f"  pivot = *end = {array[-1]}  (distance of element at 0x1100)")
    draw([name(d) for d in array],
         {"i / j": 0, "end (pivot=6)": 4})

    i, j = 0, 0
    for step in range(4):   # j goes 0..3  (< end=4)
        d = array[j]
        pivot_val = 6
        cmp = d <= pivot_val
        next_step(f"  partition step {step+1}: j={addr(j)}  val={d}  |  i={addr(i)}")
        sub_step(f"dist[j]={d} <= pivot={pivot_val} ?  {cmp}  =>  {'SWAP(i,j), i++' if cmp else 'no swap'}")
        if cmp:
            array[i], array[j] = array[j], array[i]
            i += 1
        j += 1
        draw([name(d) for d in array],
             {"i": i % n, "j": j % n if j < n else n - 1})

    next_step("  partition: place pivot — swap(i, end)")
    result(f"swap( i={addr(i)}, end=0x1100 )  =>  pivot 6 lands at index {i} ({addr(i)})")
    array[i], array[4] = array[4], array[i]
    draw([name(d) for d in array],
         {"pivot(6)": i, "start": 0, "end": 4}, highlight={i})
    result(f"Array is now: {array}")
    result(f"partition returns {addr(i)}  =>  'next' pointer in bus_quick_sort")

    pivot_idx = i   # = 3

    # ----------------------------------------------------------------
    # CALL 2: quick_sort(0, pivot-1=2)  =>  partition on [2,5,4]
    # ----------------------------------------------------------------
    next_step("CALL 2: bus_quick_sort( start=0x1000, end=0x1080 )  — left sub-array")
    sub_step(f"Sub-array [start..pivot-1] = indices 0..{pivot_idx-1} = {array[:pivot_idx]}")
    print(f"  start < end  =>  call partition(start=0x1000, end={addr(pivot_idx-1)})")
    pivot2 = array[pivot_idx - 1]   # = 4
    print(f"  pivot = *end = {pivot2}")
    draw([name(d) for d in array],
         {"i / j": 0, f"end (pivot={pivot2})": pivot_idx - 1,
          "FIXED": pivot_idx, "FIXED ": 4})

    i2, j2 = 0, 0
    for step in range(pivot_idx - 1):   # j goes 0..1  (< end=2)
        d = array[j2]
        cmp = d <= pivot2
        next_step(f"  partition step {step+1}: j={addr(j2)}  val={d}  |  i={addr(i2)}")
        sub_step(f"dist[j]={d} <= pivot={pivot2} ?  {cmp}  =>  {'SWAP(i,j), i++' if cmp else 'no swap'}")
        if cmp:
            array[i2], array[j2] = array[j2], array[i2]
            i2 += 1
        j2 += 1
        draw([name(d) for d in array],
             {"i": i2, "j": j2})

    next_step("  partition: place pivot — swap(i, end=0x1080)")
    result(f"swap( i={addr(i2)}, end={addr(pivot_idx-1)} )  =>  pivot {pivot2} lands at index {i2} ({addr(i2)})")
    array[i2], array[pivot_idx - 1] = array[pivot_idx - 1], array[i2]
    draw([name(d) for d in array],
         {f"pivot({pivot2})": i2, "start": 0, f"FIXED(6)": pivot_idx, "FIXED(8) ": 4},
         highlight={i2})
    result(f"Array is now: {array}")

    pivot2_idx = i2   # = 1

    # ----------------------------------------------------------------
    # CALL 3 (and beyond): all remaining sub-arrays have <= 1 element
    # ----------------------------------------------------------------
    next_step("CALL 3+: remaining recursive calls")
    sub_step(f"Left  of pivot {pivot2}: indices 0..{pivot2_idx-1} => only index 0 (single element, stop)")
    sub_step(f"Right of pivot {pivot2}: indices {pivot2_idx+1}..{pivot_idx-1} => only index 2 (single element, stop)")
    sub_step(f"Right of pivot 6:  indices {pivot_idx+1}..4 => next+1 < end is 0x1100 < 0x1100 => False, no call")
    print()
    result("All sub-arrays have <= 1 element. Recursion ends.")

    # ----------------------------------------------------------------
    # Final
    # ----------------------------------------------------------------
    next_step("FINAL RESULT")
    print("  Fully sorted by distance:")
    draw([name(d) for d in array],
         {"start": 0, "end": 4})

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    show_memory_layout()
    show_bubble_sort()
    show_quicksort()
    print("\n" + "#" * 55)
    print("  Done.")
    print("#" * 55)
