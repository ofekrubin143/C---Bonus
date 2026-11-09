#include "sort_bus_lines.h"

// See full documentation in header file
void bus_bubble_sort (BusLine *start, BusLine *end)
{
    BusLine *left = start;
    BusLine *right = start + 1;
    while (right <= end) {
        if (strcmp(left->name, right->name) >= 0) {
            BusLine temp = *right;
            *right = *left;
            *left = temp;
        }
        right ++;
        left ++;
    }
    if (start < end) {
        bus_bubble_sort(start, end-1);
    }
}

/**
 * Swaps the values of two BusLine pointers.
 *
 * @param a - pointer to the first BusLine.
 * @param b - pointer to the second BusLine.
 */
void pointer_swapper(BusLine *a, BusLine *b)
{
    BusLine temp = *a;
    *a = *b;
    *b = temp;
}

// See full documentation in header file
BusLine *partition (BusLine *start, BusLine *end, SortType sort_type)
{
    BusLine *i = start;
    BusLine *j = start;
    BusLine pivot = *end;
    while (j < end) {
        switch (sort_type) {
            case DISTANCE:
                if (j->distance <= pivot.distance) {
                    pointer_swapper(i,j);
                    i ++;
                }
                break;
            case DURATION:
                if (j->duration <= pivot.duration){
                    pointer_swapper(i,j);
                    i ++;
                }
                break;
            case FREQUENCY:
                if (j->frequency <= pivot.frequency){
                    pointer_swapper(i,j);
                    i ++;
                }
                break;
        }
        j++;
    }
    pointer_swapper(i, end);
    return i;
}

// See full documentation in header file
void bus_quick_sort (BusLine *start, BusLine *end, SortType sort_type)
{
    BusLine *next = NULL;
    if (start < end) {
        next = partition(start, end, sort_type);
        if (start < next) {
            bus_quick_sort(start, next-1, sort_type);
        }
        if (next+1 < end) {
            bus_quick_sort(next+1, end, sort_type);
        }
    }
}