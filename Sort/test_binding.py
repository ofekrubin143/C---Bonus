"""
test_binding.py
---------------
Unit tests for the sort_bus_lines Python binding and bus_app validation.

Covers:
  - Security vulnerability prevention (Unicode bypasses, invalid types, DoS/recursion guards)
  - Correctness of all 4 sort modes (name, distance, duration, frequency)
  - Edge cases (empty array, single element, already sorted, reverse sorted, duplicates)
  - Data integrity (no elements lost, all fields preserved after sort)
  - Strict input validation matching C semantics (name, distance, duration, frequency)
  - DLL/binding sanity checks

Run with:
    python test_binding.py
"""

import unittest

from sort_bus_lines_binding import (
    BusLine,
    SortType,
    bus_bubble_sort,
    bus_quick_sort,
    MAX_SAFE_ELEMENTS,
)
from bus_app import (
    is_valid_name,
    is_valid_int,
    MIN_DISTANCE, MAX_DISTANCE,
    MIN_DURATION,  MAX_DURATION,
    MIN_FREQUENCY, MAX_FREQUENCY,
    MIN_LINES,     MAX_LINES,
)


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def make_bus_line(name: str, distance: int, duration: int, frequency: int) -> BusLine:
    bl = BusLine()
    bl.name      = name.encode('ascii')
    bl.distance  = distance
    bl.duration  = duration
    bl.frequency = frequency
    return bl


# ---------------------------------------------------------------------------
# 1. DLL / Binding sanity & Security limits
# ---------------------------------------------------------------------------

class TestBindingSanityAndSecurity(unittest.TestCase):
    """Verifies that the DLL loaded correctly and binding guards are active."""

    def test_dll_loaded(self):
        """sort_bus_lines.dll must load without raising an exception."""
        import sort_bus_lines_binding as b
        self.assertIsNotNone(b._lib)

    def test_busline_struct_has_correct_fields(self):
        """BusLine struct must expose name, distance, duration, frequency."""
        bl = make_bus_line("test1", 10, 20, 5)
        self.assertEqual(bl.name,      b"test1")
        self.assertEqual(bl.distance,  10)
        self.assertEqual(bl.duration,  20)
        self.assertEqual(bl.frequency, 5)

    def test_sorttype_enum_values(self):
        """SortType enum must match the C enum order."""
        self.assertEqual(int(SortType.DISTANCE),  0)
        self.assertEqual(int(SortType.DURATION),  1)
        self.assertEqual(int(SortType.FREQUENCY), 2)

    def test_busline_name_max_length(self):
        """BusLine name field must accept exactly 20 characters."""
        bl = make_bus_line("a" * 20, 0, 10, 1)
        self.assertEqual(bl.name, b"a" * 20)

    def test_empty_list_handling(self):
        """Sorting empty lists should gracefully return without error."""
        self.assertEqual(bus_bubble_sort([]), [])
        self.assertEqual(bus_quick_sort([], SortType.DISTANCE), [])

    def test_invalid_sort_type_rejected(self):
        """Passing an invalid sort_type must raise ValueError instead of UB in C."""
        lines = [make_bus_line("a1", 10, 20, 5)]
        with self.assertRaises(ValueError):
            bus_quick_sort(lines, 999)  # Non-existent enum value

    def test_max_safe_elements_guard(self):
        """Attempting to sort more than MAX_SAFE_ELEMENTS must raise ValueError to protect stack."""
        mock_oversized = [make_bus_line("a1", 10, 20, 5)] * (MAX_SAFE_ELEMENTS + 1)
        with self.assertRaises(ValueError):
            bus_bubble_sort(mock_oversized)
        with self.assertRaises(ValueError):
            bus_quick_sort(mock_oversized, SortType.DISTANCE)


# ---------------------------------------------------------------------------
# 2. Bubble Sort — by name
# ---------------------------------------------------------------------------

class TestBubbleSortByName(unittest.TestCase):

    def _names(self, lst):
        return [bl.name.decode('ascii') for bl in lst]

    def test_basic_sort_by_name(self):
        lines = [
            make_bus_line("zebra",  100, 20, 5),
            make_bus_line("apple",  200, 30, 3),
            make_bus_line("mango",   50, 15, 8),
        ]
        result = bus_bubble_sort(lines)
        self.assertEqual(self._names(result), ["apple", "mango", "zebra"])

    def test_already_sorted_by_name(self):
        lines = [
            make_bus_line("alpha", 10, 10, 1),
            make_bus_line("beta",  20, 20, 2),
            make_bus_line("gamma", 30, 30, 3),
        ]
        result = bus_bubble_sort(lines)
        self.assertEqual(self._names(result), ["alpha", "beta", "gamma"])

    def test_reverse_sorted_by_name(self):
        lines = [
            make_bus_line("z1", 10, 10, 1),
            make_bus_line("m1", 20, 20, 2),
            make_bus_line("a1", 30, 30, 3),
        ]
        result = bus_bubble_sort(lines)
        self.assertEqual(self._names(result), ["a1", "m1", "z1"])

    def test_duplicate_names(self):
        lines = [
            make_bus_line("bus", 10, 10, 1),
            make_bus_line("bus", 20, 20, 2),
            make_bus_line("aaa", 30, 30, 3),
        ]
        result = bus_bubble_sort(lines)
        names = self._names(result)
        self.assertEqual(names[0], "aaa")
        self.assertIn("bus", names[1])
        self.assertIn("bus", names[2])

    def test_single_element_name(self):
        lines = [make_bus_line("only1", 50, 50, 10)]
        result = bus_bubble_sort(lines)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].name, b"only1")

    def test_name_sort_preserves_all_fields(self):
        """After sort, every original BusLine must still be present in full."""
        original = [
            make_bus_line("zz", 999, 99, 48),
            make_bus_line("aa",   0, 10,  1),
        ]
        result = bus_bubble_sort(original)
        result_set = {(bl.name, bl.distance, bl.duration, bl.frequency) for bl in result}
        for bl in original:
            self.assertIn((bl.name, bl.distance, bl.duration, bl.frequency), result_set)


# ---------------------------------------------------------------------------
# 3. Quick Sort — by distance
# ---------------------------------------------------------------------------

class TestQuickSortByDistance(unittest.TestCase):

    def test_basic_sort_by_distance(self):
        lines = [
            make_bus_line("c1", 300, 20, 5),
            make_bus_line("c2",  50, 30, 3),
            make_bus_line("c3", 150, 15, 8),
        ]
        result = bus_quick_sort(lines, SortType.DISTANCE)
        distances = [bl.distance for bl in result]
        self.assertEqual(distances, sorted(distances))

    def test_already_sorted_distance(self):
        lines = [make_bus_line(f"l{i}", i * 100, 20, 5) for i in range(1, 6)]
        result = bus_quick_sort(lines, SortType.DISTANCE)
        distances = [bl.distance for bl in result]
        self.assertEqual(distances, sorted(distances))

    def test_reverse_sorted_distance(self):
        lines = [make_bus_line(f"l{i}", 500 - i * 100, 20, 5) for i in range(5)]
        result = bus_quick_sort(lines, SortType.DISTANCE)
        distances = [bl.distance for bl in result]
        self.assertEqual(distances, sorted(distances))

    def test_duplicate_distances(self):
        lines = [
            make_bus_line("a1", 100, 20, 5),
            make_bus_line("b1", 100, 30, 3),
            make_bus_line("c1",  50, 15, 8),
        ]
        result = bus_quick_sort(lines, SortType.DISTANCE)
        distances = [bl.distance for bl in result]
        self.assertEqual(distances, sorted(distances))

    def test_distance_sort_no_elements_lost(self):
        lines = [make_bus_line(f"x{i}", i * 50, 10 + i, 1 + i) for i in range(5)]
        result = bus_quick_sort(lines, SortType.DISTANCE)
        self.assertEqual(len(result), 5)
        orig_set = {(bl.name, bl.distance) for bl in lines}
        res_set  = {(bl.name, bl.distance) for bl in result}
        self.assertEqual(orig_set, res_set)


# ---------------------------------------------------------------------------
# 4. Quick Sort — by duration
# ---------------------------------------------------------------------------

class TestQuickSortByDuration(unittest.TestCase):

    def test_basic_sort_by_duration(self):
        lines = [
            make_bus_line("d1", 100, 90, 5),
            make_bus_line("d2", 200, 10, 3),
            make_bus_line("d3",  50, 50, 8),
        ]
        result = bus_quick_sort(lines, SortType.DURATION)
        durations = [bl.duration for bl in result]
        self.assertEqual(durations, sorted(durations))

    def test_single_element_duration(self):
        lines = [make_bus_line("solo", 0, 10, 1)]
        result = bus_quick_sort(lines, SortType.DURATION)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].duration, 10)

    def test_duration_sort_preserves_all_fields(self):
        lines = [
            make_bus_line("zz", 999, 99, 48),
            make_bus_line("aa",   0, 10,  1),
        ]
        result = bus_quick_sort(lines, SortType.DURATION)
        result_set = {(bl.name, bl.distance, bl.duration, bl.frequency) for bl in result}
        for bl in lines:
            self.assertIn((bl.name, bl.distance, bl.duration, bl.frequency), result_set)


# ---------------------------------------------------------------------------
# 5. Quick Sort — by frequency
# ---------------------------------------------------------------------------

class TestQuickSortByFrequency(unittest.TestCase):

    def test_basic_sort_by_frequency(self):
        lines = [
            make_bus_line("f1", 100, 20, 48),
            make_bus_line("f2", 200, 30,  1),
            make_bus_line("f3",  50, 15, 25),
        ]
        result = bus_quick_sort(lines, SortType.FREQUENCY)
        freqs = [bl.frequency for bl in result]
        self.assertEqual(freqs, sorted(freqs))

    def test_duplicate_frequencies(self):
        lines = [
            make_bus_line("r1", 100, 20, 10),
            make_bus_line("r2", 200, 30, 10),
            make_bus_line("r3",  50, 15,  5),
        ]
        result = bus_quick_sort(lines, SortType.FREQUENCY)
        freqs = [bl.frequency for bl in result]
        self.assertEqual(freqs, sorted(freqs))


# ---------------------------------------------------------------------------
# 6. Input Validation — is_valid_name (Strict ASCII validation)
# ---------------------------------------------------------------------------

class TestNameValidation(unittest.TestCase):

    def test_valid_name_lowercase(self):
        self.assertTrue(is_valid_name("bus1"))

    def test_valid_name_digits_only(self):
        self.assertTrue(is_valid_name("123"))

    def test_valid_name_max_length(self):
        self.assertTrue(is_valid_name("a" * 20))

    def test_invalid_name_empty(self):
        self.assertFalse(is_valid_name(""))

    def test_invalid_name_too_long(self):
        self.assertFalse(is_valid_name("a" * 21))

    def test_invalid_name_uppercase(self):
        self.assertFalse(is_valid_name("BusLine"))

    def test_invalid_name_special_chars(self):
        self.assertFalse(is_valid_name("bus-line"))

    def test_invalid_name_spaces(self):
        self.assertFalse(is_valid_name("bus line"))

    def test_invalid_name_hebrew(self):
        self.assertFalse(is_valid_name("קו1"))

    def test_invalid_name_unicode_accents(self):
        """Security: Non-ASCII characters (e.g. café) must be strictly rejected."""
        self.assertFalse(is_valid_name("café"))
        self.assertFalse(is_valid_name("über"))
        self.assertFalse(is_valid_name("mañana"))


# ---------------------------------------------------------------------------
# 7. Input Validation — is_valid_int (distance / duration / frequency / lines)
# ---------------------------------------------------------------------------

class TestNumberValidation(unittest.TestCase):

    # --- distance ---
    def test_valid_distance_min(self):
        self.assertTrue(is_valid_int(str(MIN_DISTANCE), MIN_DISTANCE, MAX_DISTANCE))

    def test_valid_distance_max(self):
        self.assertTrue(is_valid_int(str(MAX_DISTANCE), MIN_DISTANCE, MAX_DISTANCE))

    def test_invalid_distance_negative(self):
        self.assertFalse(is_valid_int("-1", MIN_DISTANCE, MAX_DISTANCE))

    def test_invalid_distance_above_max(self):
        self.assertFalse(is_valid_int(str(MAX_DISTANCE + 1), MIN_DISTANCE, MAX_DISTANCE))

    def test_invalid_distance_float(self):
        self.assertFalse(is_valid_int("10.5", MIN_DISTANCE, MAX_DISTANCE))

    def test_invalid_distance_text(self):
        self.assertFalse(is_valid_int("abc", MIN_DISTANCE, MAX_DISTANCE))

    def test_invalid_distance_empty(self):
        self.assertFalse(is_valid_int("", MIN_DISTANCE, MAX_DISTANCE))

    # --- Unicode digit bypass protection ---
    def test_invalid_unicode_superscript(self):
        """Security: Unicode superscripts like '²' or '¹⁰' must be rejected safely."""
        self.assertFalse(is_valid_int("²", MIN_DISTANCE, MAX_DISTANCE))
        self.assertFalse(is_valid_int("¹⁰", MIN_DISTANCE, MAX_DISTANCE))
        self.assertFalse(is_valid_int("½", MIN_DISTANCE, MAX_DISTANCE))
        self.assertFalse(is_valid_int("٣", MIN_DISTANCE, MAX_DISTANCE))  # Eastern Arabic numeral

    # --- duration ---
    def test_valid_duration_min(self):
        self.assertTrue(is_valid_int(str(MIN_DURATION), MIN_DURATION, MAX_DURATION))

    def test_valid_duration_max(self):
        self.assertTrue(is_valid_int(str(MAX_DURATION), MIN_DURATION, MAX_DURATION))

    def test_invalid_duration_below_min(self):
        self.assertFalse(is_valid_int(str(MIN_DURATION - 1), MIN_DURATION, MAX_DURATION))

    def test_invalid_duration_above_max(self):
        self.assertFalse(is_valid_int(str(MAX_DURATION + 1), MIN_DURATION, MAX_DURATION))

    # --- frequency ---
    def test_valid_frequency_min(self):
        self.assertTrue(is_valid_int(str(MIN_FREQUENCY), MIN_FREQUENCY, MAX_FREQUENCY))

    def test_valid_frequency_max(self):
        self.assertTrue(is_valid_int(str(MAX_FREQUENCY), MIN_FREQUENCY, MAX_FREQUENCY))

    def test_invalid_frequency_zero(self):
        self.assertFalse(is_valid_int("0", MIN_FREQUENCY, MAX_FREQUENCY))

    def test_invalid_frequency_above_max(self):
        self.assertFalse(is_valid_int(str(MAX_FREQUENCY + 1), MIN_FREQUENCY, MAX_FREQUENCY))

    # --- number of lines ---
    def test_valid_lines_count(self):
        self.assertTrue(is_valid_int("5", MIN_LINES, MAX_LINES))

    def test_invalid_lines_zero(self):
        self.assertFalse(is_valid_int("0", MIN_LINES, MAX_LINES))

    def test_invalid_lines_above_safe_limit(self):
        self.assertFalse(is_valid_int(str(MAX_LINES + 1), MIN_LINES, MAX_LINES))


# ---------------------------------------------------------------------------
# 8. Cross-sort consistency
# ---------------------------------------------------------------------------

class TestCrossSortConsistency(unittest.TestCase):
    """Sorts the same dataset multiple ways and checks all sorts are correct."""

    def setUp(self):
        self.lines = [
            make_bus_line("delta",  300, 60,  5),
            make_bus_line("alpha",   50, 10, 50),
            make_bus_line("gamma",  700, 90, 20),
            make_bus_line("beta",   200, 40, 35),
            make_bus_line("epsilon",100, 20, 10),
        ]

    def test_all_four_sorts_correct(self):
        import copy

        by_name = bus_bubble_sort(copy.deepcopy(self.lines))
        self.assertEqual(
            [bl.name.decode('ascii') for bl in by_name],
            sorted(bl.name.decode('ascii') for bl in self.lines)
        )

        for attr, sort_type in [("distance", SortType.DISTANCE),
                                 ("duration", SortType.DURATION),
                                 ("frequency", SortType.FREQUENCY)]:
            result = bus_quick_sort(copy.deepcopy(self.lines), sort_type)
            vals = [getattr(bl, attr) for bl in result]
            self.assertEqual(vals, sorted(vals), f"Failed sort by {attr}")

    def test_original_list_unchanged_after_sort(self):
        """The Python list passed to sort must not be mutated."""
        original_snapshot = [(bl.name, bl.distance, bl.duration, bl.frequency)
                             for bl in self.lines]
        bus_quick_sort(self.lines, SortType.DISTANCE)
        after_snapshot = [(bl.name, bl.distance, bl.duration, bl.frequency)
                          for bl in self.lines]
        self.assertEqual(original_snapshot, after_snapshot)

    def test_element_count_preserved_across_all_sorts(self):
        import copy
        for sort_type in SortType:
            result = bus_quick_sort(copy.deepcopy(self.lines), sort_type)
            self.assertEqual(len(result), len(self.lines))
        result = bus_bubble_sort(copy.deepcopy(self.lines))
        self.assertEqual(len(result), len(self.lines))


if __name__ == "__main__":
    unittest.main(verbosity=2)
