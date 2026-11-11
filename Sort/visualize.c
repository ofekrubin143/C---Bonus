/*
 * visualize.c
 * Visualizes bus_bubble_sort and partition step-by-step.
 * Memory addresses shown vertically. Pointers shown inline.
 * Compile: gcc -Wall -Wextra visualize.c -o visualize
 * Run:     ./visualize
 */

#include <stdio.h>
#include <string.h>

/* -------------------------------------------------------------------------
 * Constants
 * ---------------------------------------------------------------------- */
#define STRUCT_SIZE 0x40   /* sizeof(BusLine) = 64 bytes */
#define BASE        0x1000
#define MAX_N       5
#define NAME_LEN    21
#define LABEL_LEN   24

/* -------------------------------------------------------------------------
 * Data
 * ---------------------------------------------------------------------- */
typedef struct {
    char name[NAME_LEN];
} Cell;

/* A pointer label: which index this pointer points to and what its name is */
typedef struct {
    int   index;
    char  label[LABEL_LEN];
} PtrLabel;

/* -------------------------------------------------------------------------
 * Helpers
 * ---------------------------------------------------------------------- */
static unsigned int addr(int i)
{
    return (unsigned int)(BASE + i * STRUCT_SIZE);
}

/* Draw the array vertically.
 * ptrs      : array of PtrLabel
 * n_ptrs    : length of ptrs
 * highlight : bitmask — bit k set means index k is marked with ***
 * n         : number of cells in array
 */
static void draw(Cell array[], int n,
                 PtrLabel ptrs[], int n_ptrs,
                 unsigned int highlight)
{
    printf("\n");
    for (int idx = 0; idx < n; idx++) {
        /* Collect labels for this index */
        char arrow[128] = "";
        int first = 1;
        for (int p = 0; p < n_ptrs; p++) {
            if (ptrs[p].index == idx) {
                if (first) {
                    snprintf(arrow, sizeof(arrow), "  <-- %s", ptrs[p].label);
                    first = 0;
                } else {
                    char tmp[64];
                    snprintf(tmp, sizeof(tmp), ", %s", ptrs[p].label);
                    strncat(arrow, tmp, sizeof(arrow) - strlen(arrow) - 1);
                }
            }
        }
        const char *marker = (highlight & (1u << idx)) ? "  ***" : "";
        printf("  0x%04X  |  %-12s%s%s\n",
               addr(idx), array[idx].name, arrow, marker);
    }
    printf("\n");
}

static void step_divider(const char *title)
{
    printf("\n#######################################################\n");
    printf("  %s\n", title);
    printf("#######################################################\n");
}

static void sub_step(const char *msg)
{
    printf("\n  >>> %s\n", msg);
}

static void result(const char *msg)
{
    printf("      => %s\n", msg);
}

static void next_step(const char *title)
{
    printf("\n-------------------------------------------------------\n");
    if (title && title[0])
        printf("  -- %s\n", title);
}

/* Swap two cells */
static void swap_cells(Cell *a, Cell *b)
{
    Cell tmp = *a;
    *a = *b;
    *b = tmp;
}

/* Make a Cell from a string */
static Cell make_cell(const char *s)
{
    Cell c;
    strncpy(c.name, s, NAME_LEN - 1);
    c.name[NAME_LEN - 1] = '\0';
    return c;
}

/* -------------------------------------------------------------------------
 * PART 1 — Memory Layout
 * ---------------------------------------------------------------------- */
static void show_memory_layout(void)
{
    step_divider("PART 1: Memory Layout");
    printf("\n"
           "  sizeof(BusLine) = 64 bytes = 0x40\n"
           "\n"
           "  The struct contains:\n"
           "    char name[21]  = 21 bytes\n"
           "    int  distance  =  4 bytes\n"
           "    int  duration  =  4 bytes\n"
           "    int  frequency =  4 bytes\n"
           "    padding        = 31 bytes  (compiler alignment)\n"
           "    total          = 64 bytes\n"
           "\n"
           "  So each cell is exactly 0x40 bytes after the previous one.\n"
           "\n");

    Cell array[3] = {
        make_cell("Dan"),
        make_cell("Alice"),
        make_cell("Charlie")
    };

    printf("  Memory layout:\n");
    PtrLabel ptrs[] = {
        {0, "start"},
        {2, "end"}
    };
    draw(array, 3, ptrs, 2, 0);

    printf("  When j is a BusLine* and j = 0x1000:\n"
           "    j + 1  =>  0x1000 + sizeof(BusLine)   =  0x1040  (\"Alice\")\n"
           "    j + 2  =>  0x1000 + 2*sizeof(BusLine) =  0x1080  (\"Charlie\")\n"
           "\n"
           "  If j were a char* (1 byte per step):\n"
           "    j + 1  =>  0x1001  (inside \"Dan\"'s name field -- meaningless!)\n"
           "\n"
           "  The TYPE of the pointer determines the step size.\n"
           "\n");
}

/* -------------------------------------------------------------------------
 * PART 2 — bus_bubble_sort
 * ---------------------------------------------------------------------- */
static void show_bubble_sort(void)
{
    step_divider("PART 2: bus_bubble_sort (sort by name)");

    Cell array[3] = {
        make_cell("Dan"),
        make_cell("Alice"),
        make_cell("Charlie")
    };

    printf("\n"
           "  Algorithm:\n"
           "    left and right start at the beginning of the array.\n"
           "    They move right together. If *left >= *right => swap.\n"
           "    After each pass: the largest element has \"bubbled\" to the end.\n"
           "    Recursive call with end-1 shrinks the range by one.\n"
           "\n");

    {
        PtrLabel ptrs[] = {{0, "start / left"}, {2, "end"}};
        draw(array, 3, ptrs, 2, 0);
    }

    /* ---- Pass 1 ---- */
    next_step("Pass 1 -- range: 0x1000 to 0x1080");

    sub_step("left=0x1000 ('Dan')   right=0x1040 ('Alice')");
    result("strcmp('Dan','Alice') > 0  =>  SWAP");
    swap_cells(&array[0], &array[1]);
    {
        PtrLabel ptrs[] = {{0, "left"}, {1, "right"}};
        draw(array, 3, ptrs, 2, (1u<<0)|(1u<<1));
    }

    sub_step("left=0x1040 ('Dan')   right=0x1080 ('Charlie')");
    result("strcmp('Dan','Charlie') > 0  =>  SWAP");
    swap_cells(&array[1], &array[2]);
    {
        PtrLabel ptrs[] = {{1, "left"}, {2, "right"}};
        draw(array, 3, ptrs, 2, (1u<<1)|(1u<<2));
    }

    sub_step("right passed end  =>  end of pass 1");
    result("'Dan' (largest) has sunk to the last cell. end shrinks to 0x1040.");
    {
        PtrLabel ptrs[] = {{0, "start"}, {1, "new end"}};
        draw(array, 3, ptrs, 2, 0);
    }

    /* ---- Pass 2 ---- */
    next_step("Pass 2 -- range: 0x1000 to 0x1040");

    sub_step("left=0x1000 ('Alice')   right=0x1040 ('Charlie')");
    result("strcmp('Alice','Charlie') < 0  =>  no swap");
    {
        PtrLabel ptrs[] = {{0, "left"}, {1, "right"}};
        draw(array, 3, ptrs, 2, 0);
    }

    sub_step("right passed end  =>  end of pass 2");
    result("Range has only one cell. Stop.");

    next_step("Final result");
    {
        PtrLabel ptrs[] = {{0, "start"}, {2, "end"}};
        draw(array, 3, ptrs, 2, 0);
    }
}

/* -------------------------------------------------------------------------
 * PART 3 — bus_quick_sort + partition  on [8, 2, 5, 4, 6] by distance
 * ---------------------------------------------------------------------- */

/* Build a "dist=N" cell name */
static Cell dist_cell(int d)
{
    Cell c;
    snprintf(c.name, NAME_LEN, "dist=%d", d);
    return c;
}

static void show_quicksort(void)
{
    step_divider("PART 3: bus_quick_sort + partition  (sort by distance)");

    printf("\n"
           "  Input array (distance values):  [8, 2, 5, 4, 6]\n"
           "\n"
           "  Algorithm -- bus_quick_sort:\n"
           "    1. Call partition(start, end) to place the LAST element (pivot)\n"
           "       in its correct position.\n"
           "    2. Recursively sort the LEFT  sub-array  [start .. pivot-1]\n"
           "    3. Recursively sort the RIGHT sub-array  [pivot+1 .. end]\n"
           "       (only if the sub-array has >= 2 elements)\n"
           "\n"
           "  Algorithm -- partition:\n"
           "    pivot = *end   (value copy of last element)\n"
           "    i = start      (boundary: left of i is <= pivot)\n"
           "    j = start      (scanner: walks the full range)\n"
           "    For each j: if dist[j] <= pivot => swap(i,j), i++\n"
           "    After loop:  swap(i, end) => pivot lands in correct slot.\n"
           "\n");

    int dist[MAX_N] = {8, 2, 5, 4, 6};
    Cell array[MAX_N];
    for (int k = 0; k < MAX_N; k++) array[k] = dist_cell(dist[k]);

    /* ----------------------------------------------------------------
     * CALL 1: quick_sort(0, 4)  =>  partition(0, 4), pivot=6
     * ---------------------------------------------------------------- */
    next_step("CALL 1: bus_quick_sort( start=0x1000, end=0x1100 )");
    sub_step("start < end  =>  call partition(start=0x1000, end=0x1100)");
    printf("  pivot = *end = %d  (distance of element at 0x1100)\n", dist[4]);
    {
        PtrLabel ptrs[] = {{0, "i / j"}, {4, "end (pivot=6)"}};
        draw(array, MAX_N, ptrs, 2, 0);
    }

    int i = 0, j = 0;
    const int pivot_val = 6;

    /* partition steps for call 1 */
    for (int step = 0; step < 4; step++) {
        int d = dist[j];
        int cmp = (d <= pivot_val);
        char title[64];
        snprintf(title, sizeof(title),
                 "  partition step %d: j=0x%04X  val=%d  |  i=0x%04X",
                 step + 1, addr(j), d, addr(i));
        next_step(title);

        char msg[128];
        snprintf(msg, sizeof(msg),
                 "dist[j]=%d <= pivot=%d ?  %s  =>  %s",
                 d, pivot_val,
                 cmp ? "True" : "False",
                 cmp ? "SWAP(i,j), i++" : "no swap");
        sub_step(msg);

        if (cmp) {
            /* swap in dist[] and array[] */
            int tmp_d = dist[i]; dist[i] = dist[j]; dist[j] = tmp_d;
            swap_cells(&array[i], &array[j]);
            i++;
        }
        j++;

        int disp_j = (j < MAX_N) ? j : MAX_N - 1;
        PtrLabel ptrs[] = {{i, "i"}, {disp_j, "j"}};
        draw(array, MAX_N, ptrs, 2, 0);
    }

    next_step("  partition: place pivot -- swap(i, end)");
    {
        char msg[128];
        snprintf(msg, sizeof(msg),
                 "swap( i=0x%04X, end=0x1100 )  =>  pivot 6 lands at index %d (0x%04X)",
                 addr(i), i, addr(i));
        result(msg);
    }
    int tmp_d = dist[i]; dist[i] = dist[4]; dist[4] = tmp_d;
    swap_cells(&array[i], &array[4]);
    {
        PtrLabel ptrs[] = {{0, "start"}, {i, "pivot(6)"}, {4, "end"}};
        draw(array, MAX_N, ptrs, 3, (1u << i));
    }
    printf("      => Array is now: [%d, %d, %d, %d, %d]\n",
           dist[0], dist[1], dist[2], dist[3], dist[4]);
    {
        char msg[128];
        snprintf(msg, sizeof(msg),
                 "partition returns 0x%04X  =>  'next' pointer in bus_quick_sort",
                 addr(i));
        result(msg);
    }

    int pivot_idx = i;   /* = 3 */

    /* ----------------------------------------------------------------
     * CALL 2: quick_sort(0, pivot-1=2)  =>  partition on [2,5,4]
     * ---------------------------------------------------------------- */
    next_step("CALL 2: bus_quick_sort( start=0x1000, end=0x1080 )  -- left sub-array");
    {
        char msg[128];
        snprintf(msg, sizeof(msg),
                 "Sub-array [start..pivot-1] = indices 0..%d = [%d, %d, %d]",
                 pivot_idx - 1, dist[0], dist[1], dist[2]);
        sub_step(msg);
    }
    printf("  start < end  =>  call partition(start=0x1000, end=0x%04X)\n",
           addr(pivot_idx - 1));
    int pivot2 = dist[pivot_idx - 1];   /* = 4 */
    printf("  pivot = *end = %d\n", pivot2);
    {
        PtrLabel ptrs[] = {
            {0,              "i / j"},
            {pivot_idx - 1, "end (pivot=4)"},
            {pivot_idx,     "FIXED(6)"},
            {4,             "FIXED(8)"}
        };
        draw(array, MAX_N, ptrs, 4, 0);
    }

    int i2 = 0, j2 = 0;
    for (int step = 0; step < pivot_idx - 1; step++) {
        int d = dist[j2];
        int cmp = (d <= pivot2);
        char title[64];
        snprintf(title, sizeof(title),
                 "  partition step %d: j=0x%04X  val=%d  |  i=0x%04X",
                 step + 1, addr(j2), d, addr(i2));
        next_step(title);

        char msg[128];
        snprintf(msg, sizeof(msg),
                 "dist[j]=%d <= pivot=%d ?  %s  =>  %s",
                 d, pivot2,
                 cmp ? "True" : "False",
                 cmp ? "SWAP(i,j), i++" : "no swap");
        sub_step(msg);

        if (cmp) {
            int tmp = dist[i2]; dist[i2] = dist[j2]; dist[j2] = tmp;
            swap_cells(&array[i2], &array[j2]);
            i2++;
        }
        j2++;

        PtrLabel ptrs[] = {{i2, "i"}, {j2, "j"}};
        draw(array, MAX_N, ptrs, 2, 0);
    }

    next_step("  partition: place pivot -- swap(i, end=0x1080)");
    {
        char msg[128];
        snprintf(msg, sizeof(msg),
                 "swap( i=0x%04X, end=0x%04X )  =>  pivot %d lands at index %d (0x%04X)",
                 addr(i2), addr(pivot_idx - 1), pivot2, i2, addr(i2));
        result(msg);
    }
    {
        int tmp = dist[i2]; dist[i2] = dist[pivot_idx-1]; dist[pivot_idx-1] = tmp;
        swap_cells(&array[i2], &array[pivot_idx - 1]);
    }
    {
        PtrLabel ptrs[] = {
            {0,          "start"},
            {i2,         "pivot(4)"},
            {pivot_idx,  "FIXED(6)"},
            {4,          "FIXED(8)"}
        };
        draw(array, MAX_N, ptrs, 4, (1u << i2));
    }
    printf("      => Array is now: [%d, %d, %d, %d, %d]\n",
           dist[0], dist[1], dist[2], dist[3], dist[4]);

    int pivot2_idx = i2;   /* = 1 */

    /* ----------------------------------------------------------------
     * CALL 3+: remaining sub-arrays all have <= 1 element
     * ---------------------------------------------------------------- */
    next_step("CALL 3+: remaining recursive calls");
    {
        char msg[128];
        snprintf(msg, sizeof(msg),
                 "Left  of pivot %d: indices 0..%d => only index 0 (single element, stop)",
                 pivot2, pivot2_idx - 1);
        sub_step(msg);
    }
    {
        char msg[128];
        snprintf(msg, sizeof(msg),
                 "Right of pivot %d: indices %d..%d => only index 2 (single element, stop)",
                 pivot2, pivot2_idx + 1, pivot_idx - 1);
        sub_step(msg);
    }
    {
        char msg[128];
        snprintf(msg, sizeof(msg),
                 "Right of pivot 6:  indices %d..4 => next+1 < end is 0x1100 < 0x1100 => False, no call",
                 pivot_idx + 1);
        sub_step(msg);
    }
    printf("\n");
    result("All sub-arrays have <= 1 element. Recursion ends.");

    /* ----------------------------------------------------------------
     * Final result
     * ---------------------------------------------------------------- */
    next_step("FINAL RESULT");
    printf("  Fully sorted by distance:\n");
    {
        PtrLabel ptrs[] = {{0, "start"}, {4, "end"}};
        draw(array, MAX_N, ptrs, 2, 0);
    }
}

/* -------------------------------------------------------------------------
 * main
 * ---------------------------------------------------------------------- */
int main(void)
{
    show_memory_layout();
    show_bubble_sort();
    show_quicksort();

    printf("\n#######################################################\n");
    printf("  Done.\n");
    printf("#######################################################\n");
    return 0;
}
