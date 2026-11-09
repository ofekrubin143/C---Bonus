#ifndef EX2_REPO_SORTBUSLINES_H
#define EX2_REPO_SORTBUSLINES_H
// write only between #define EX2_REPO_SORTBUSLINES_H and #endif //EX2_REPO_SORTBUSLINES_H
#include <string.h>
/** Maximum length of bus line name */
#define NAME_LEN 21

/**
 * @brief Represents a single bus line and its properties.
 */
typedef struct BusLine
{
    char name[NAME_LEN];
    int distance, duration, frequency;
} BusLine;

/**
 * @brief Sorting criteria for QuickSort.
 */
typedef enum SortType
{
    DISTANCE,
    DURATION,
    FREQUENCY
} SortType;

/**
 * Sorts bus lines based on its names, using bubble sort method.
 * @param start - pointer to first BusLine in data.
 * @param end - pointer to last BusLine in data.
 */
void bus_bubble_sort (BusLine *start, BusLine *end);


/**
 * Sorts bus lines based on given SortType, using quick sort method.
 * @param start - pointer to first BusLine in data.
 * @param end - pointer to last BusLine in data.
 * @param sort_type - info to sort by.
 */
void bus_quick_sort (BusLine *start, BusLine *end, SortType sort_type);


/**
 * Places the last BusLine in its location so its SortType info is bigger
 * then all preceding BusLines and smaller then all following BusLines.
 * @param start - pointer to first BusLine in data.
 * @param end - pointer to last BusLine in data.
 * @param sort_type - info to sort by.
 */
BusLine *partition (BusLine *start, BusLine *end, SortType sort_type);
// write only between #define EX2_REPO_SORTBUSLINES_H and #endif //EX2_REPO_SORTBUSLINES_H
#endif //EX2_REPO_SORTBUSLINES_H
