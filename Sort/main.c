#include <stdlib.h>
#include <ctype.h>
#include <stdio.h>
#include <stdbool.h>
#include <string.h>


#include "sort_bus_lines.h"
// #include "test_bus_lines.h"

/** Expected number of arguments */
#define ARGS_NUMBER 2
/** Number of possible modes */
#define MODES_NUMBER 5
/** Expected length of input line */
#define INPUT_LINE_LENGTH 60
/** Base number */
#define NUM_BASE 10
/** Test mode argument */
#define TEST_MODE "test"
/** Min valid number of lines */
#define MIN_LINES 1
/** Max valid length of name */
#define MAX_LINES 2147483647
/** Min valid length of name */
#define MIN_NAME_LENGTH 0
/** Max valid length of name */
#define MAX_NAME_LENGTH 20
/** Min valid distance value */
#define MIN_DISTANCE 0
/** Max valid distance value */
#define MAX_DISTANCE 1000
/** Min valid duration value */
#define MIN_DURATION 10
/** Max valid duration value */
#define MAX_DURATION 100
/** Min valid frequency value */
#define MIN_FREQUENCY 1
/** Max valid frequency value */
#define MAX_FREQUENCY 50
/** Max length of input */
#define INPUT_LENGTH 21
/** Min ASCII value for digit */
#define DIG_MIN '0'
/** Max ASCII value for digit */
#define DIG_MAX '9'
/** Min ASCII value for lower case letter */
#define AB_MIN 'a'
/** Max ASCII value for lower case letter */
#define AB_MAX 'z'
/** Message for failure in distance test*/
#define DISTANCE_TEST_MSG "Not sorted by distance"
/** Message for failure in duration test*/
#define DURATION_TEST_MSG "Not sorted by duration"
/** Message for failure in frequency test*/
#define FREQUENCY_TEST_MSG "Not sorted by frequency"
/** Message for failure in name test*/
#define NAME_TEST_MSG "Not sorted by name"
/** Message for failure in is_iqual test*/
#define CHANGE_TEST_MSG "Array has been changed"
/** Message for success in a test*/
#define NO_ERRORS "No errors"
/** Message invalid name*/
#define NAME_ERROR "Error: bad name\n"
/** Message invalid number*/
#define NUMBER_ERROR "Error: bad number\n"
/** Message invalid duration*/
#define DURATION_ERROR "Error: bad duration\n"
/** Message invalid distance*/
#define DISTANCE_ERROR "Error: bad distance\n"
/** Message invalid frequency*/
#define FREQUENCY_ERROR "Error: bad frequency\n"
/** Zero char*/
#define ZERO_CHAR '\0'
/** Line char*/
#define LINE_CHAR '\n'
/** Number of tests*/
#define TEST_NUMBER 8
/** Message invalid arguments*/
#define ARGS_ERROR "Usage: invalid number of args\n"
/** Message invalid mode*/
#define MODE_ERROR "Usage: invalid mode\n"
/** Duration mode*/
#define DUR_MODE "duration"
/** Name mode*/
#define NAME_MODE "name"
/** Distance mode*/
#define DIS_MODE "distance"
/** Frequency mode*/
#define FREQ_MODE "frequency"
/** Get info message*/
#define INFO_MSG "Enter line info. Then enter\n"
/** Get number of line message*/
#define LINE_NAME_MSG "Enter number of lines. Then enter\n"



/**
 * @brief Categories for input number validation.
 */
typedef enum Values
{
    NUMBER_OF_LINES,
    DURATION_VAL,
    FREQUENCY_VAL,
    DISTANCE_VAL
} Values;

/**
 * Makes sure the arguments given are valid.
 * @param argc - number of arguments.
 * @param argv - array of arguments.
 * @return 1 if valid, else 0.
 **/
int are_valid_args(int argc, char *argv[])
{
    if (argc != ARGS_NUMBER) {
        printf(ARGS_ERROR);
        return false;
    }
    const char *modes[MODES_NUMBER] = {
        DUR_MODE,
        DIS_MODE,
        FREQ_MODE,
        NAME_MODE,
        TEST_MODE
    };
    for (int i=0; i<MODES_NUMBER; i++) {
        if (strcmp(argv[1], modes[i]) == 0) {
            return true;
        }
    }
    printf(MODE_ERROR);
    return false;
}

/**
 * Makes sure the number given are valid for the category.
 * @param num - input number.
 * @param value - category of the number.
 * @return 1 if valid, else 0.
 **/
int is_num_valid(const char num[], Values value)
{
    if (num == NULL || num[0] == ZERO_CHAR)
    {
        return false;
    }
    const size_t len = strlen(num);
    for (size_t i = 0; i < len; i++)
    {
        if (!isdigit (num[i]) || (num[i] == LINE_CHAR))
        {
            return false;
        }
    }
    char *end_pointer;
    const int output = strtol(num, &end_pointer, NUM_BASE);
    int min_val = 0, max_val = 0;
    switch (value) {
        case NUMBER_OF_LINES:
            min_val = MIN_LINES;
            max_val = MAX_LINES;
            break;
        case DURATION_VAL:
            min_val = MIN_DURATION;
            max_val = MAX_DURATION;
            break;
        case DISTANCE_VAL:
            min_val = MIN_DISTANCE;
            max_val = MAX_DISTANCE;
            break;
        case FREQUENCY_VAL:
            min_val = MIN_FREQUENCY;
            max_val = MAX_FREQUENCY;
            break;
    }
    if (output > max_val || output < min_val)
    {
        return false;
    }
    return true;
}

/**
 * Makes sure the line specs given are valid.
 * @param name - name given.
 * @param duration - duration given - int.
 * @param dis - distance given - char[].
 * @param freq - duration given - char[].
 * @return 1 if all valid, else 0.
 **/
int are_specs_valid(char name[], int duration, char dis[], char freq[])
{
    size_t length = strlen(name);
    if (length > MAX_NAME_LENGTH || length == MIN_NAME_LENGTH) {
        printf(NAME_ERROR);
        return false;
    }
    for (int i = 0; i < (int)length; i++) {
        char n = name[i];
        if (!((n >= DIG_MIN && n <= DIG_MAX) || (n >= AB_MIN && n <= AB_MAX))) {
            printf(NAME_ERROR);
            return false;
        }
    }
    if (!is_num_valid(dis, DISTANCE_VAL)) {
        printf(DISTANCE_ERROR);
        return false;
    }
    if (!is_num_valid(freq, FREQUENCY_VAL)) {
        printf(FREQUENCY_ERROR);
        return false;
    }
    if (duration > MAX_DURATION || duration < MIN_DURATION) {
        printf(DURATION_ERROR);
        return false;
    }
    return true;
}

/**
 * Switch for the relevant sorting mode.
 * @param input - sorting mode.
 * @return desired SortType.
 */
SortType input_to_mode(char input[])
{
    if (strcmp(input, DUR_MODE) == 0) {
        return DURATION;
    }
    if (strcmp(input, DIS_MODE) == 0) {
        return DISTANCE;
    }
    return FREQUENCY;
}

/**
 * Fills a table of data with the users lines input.
 * @param table - pointer to array of all lines.
 * @param number_of_lines int.
 * @return 1 upon success, else 0.
 */
int table_filler(BusLine *table, int number_of_lines)
{
    char *endptr;
    for (int i = 0; i < number_of_lines; i++) {
        printf(INFO_MSG);
        char in_line[INPUT_LINE_LENGTH];
        if (fgets(in_line, INPUT_LINE_LENGTH, stdin) == NULL) {
            return false;
        }
        in_line[strcspn(in_line, "\n")] = '\0';
        char name[INPUT_LENGTH], dis[INPUT_LENGTH], freq[INPUT_LENGTH];
        int dur;
        if (sscanf(in_line, "%20[^,],%20[^,],%d,%20s", name, dis, &dur, freq) != 4) {
            return false;
        }
        if (!are_specs_valid(name, dur, dis, freq)) {
            i--;
            continue;
        }
        int temp_distance = (int)strtol(dis, &endptr, NUM_BASE);
        int temp_frequency = (int)strtol(freq, &endptr, NUM_BASE);
        BusLine new_line;
        new_line.distance= temp_distance;
        new_line.duration = dur;
        new_line.frequency = temp_frequency;
        strcpy(new_line.name, name);
        table[i] = new_line;
    }
    return true;
}

/**
 * Prints results of a test.
 * @param result - int indicates success or fail.
 * @param ind - int index of test.
 */
void result_printer(int result, int ind, char *msg) {
    if (!result) {
        printf("TEST %d FAILED: %s\n", ind+1, msg);
    }
    else {
        printf("TEST %d PASSED: %s\n", ind+1, NO_ERRORS);
    }
}

/**
 * Runs all tests one by one and prints results.
 * @param start_org - pointer to the first line in the table.
 * @param end_org - pointer to the last line in the table.
 * @return 1 upon success, else 0.
 */
int tester(const BusLine *start_org, const BusLine *end_org)
{
    int array_size = (int)(end_org - start_org + 1);
    BusLine *temp_table = malloc(array_size * sizeof(BusLine));
    if (temp_table == NULL) {
        free(temp_table);
        return false;
    }
    memcpy(temp_table, start_org, array_size * sizeof(BusLine));
    BusLine *start_temp = temp_table;
    BusLine *end_temp = temp_table + array_size - 1;
    int index = 1;
    bus_quick_sort(start_temp, end_temp, DISTANCE);
    int first_res = is_sorted_by_distance(start_temp, end_temp);
    result_printer(first_res, index, DISTANCE_TEST_MSG);
    index++;
    int second_res = is_equal(start_temp, end_temp, start_org, end_org);
    result_printer(second_res, index, CHANGE_TEST_MSG);
    index++;
    memcpy(temp_table, start_org, array_size * sizeof(BusLine));
    bus_quick_sort(start_temp, end_temp, DURATION);
    first_res = is_sorted_by_duration (start_temp, end_temp);
    result_printer(first_res, index, DURATION_TEST_MSG);
    index++;
    second_res = is_equal (start_temp, end_temp, start_org,end_org);
    result_printer(second_res, index, CHANGE_TEST_MSG);
    index++;
    memcpy(temp_table, start_org, array_size * sizeof(BusLine));
    bus_quick_sort(start_temp, end_temp, FREQUENCY);
    first_res = is_sorted_by_frequency (start_temp, end_temp);
    result_printer(first_res, index, FREQUENCY_TEST_MSG);
    index++;
    second_res = is_equal (start_temp, end_temp, start_org,end_org);
    result_printer(second_res, index, CHANGE_TEST_MSG);
    index++;
    memcpy(temp_table, start_org, array_size * sizeof(BusLine));
    bus_bubble_sort(start_temp, end_temp);
    first_res = is_sorted_by_name (start_temp, end_temp);
    result_printer(first_res, index, NAME_TEST_MSG);
    index++;
    second_res = is_equal (start_temp, end_temp, start_org,end_org);
    result_printer(second_res, index, CHANGE_TEST_MSG);
    index++;
    free(temp_table);
    return true;
}

/**
 * Gets CLI and lines info, then sorts / runs tests.
 * @param argc - number of arguments.
 * @param argv - array of arguments.
* @return EXIT_FAILURE if any error occurs,
 *         EXIT_SUCCESS if successful execution.
 */
int main (int argc, char *argv[])
{
    if (!are_valid_args(argc, argv)) {
        return EXIT_FAILURE;
    }
    char input[INPUT_LINE_LENGTH];
    while (1) {
        printf(LINE_NAME_MSG);
        if (fgets(input, INPUT_LINE_LENGTH, stdin) == NULL) {
            return EXIT_FAILURE;
        }
        input[strcspn(input, "\n")] = '\0';
        if (is_num_valid(input, NUMBER_OF_LINES)) {
            break;
        }
        printf(NUMBER_ERROR);
    }
    char *end_pointer;
    long int number_of_lines = strtol(input, &end_pointer, NUM_BASE);
    BusLine *table = malloc(number_of_lines * sizeof(BusLine));
    if (table == NULL) {
        return EXIT_FAILURE;
    }
    if (!table_filler(table, (int)number_of_lines)) {
        free(table);
        return EXIT_FAILURE;
    }
    if (strcmp(argv[1], TEST_MODE) == 0) {
        if (!tester(table, table + number_of_lines - 1)) {
            free(table);
            return EXIT_FAILURE;
        }
        free(table);
        return EXIT_SUCCESS;
    }
    if (strcmp(argv[1], NAME_MODE) == 0) {
        bus_bubble_sort(&table[0], &table[number_of_lines - 1]);
    }
    else {
        SortType mode = input_to_mode(argv[1]);
        bus_quick_sort(&table[0], &table[number_of_lines - 1], mode);
    }
    for (int i = 0; i < (int) number_of_lines; i++) {
        int p_dur = table[i].duration;
        int p_freq = table[i].frequency;
        printf("%s,%d,%d,%d\n", table[i].name, table[i].distance, p_dur, p_freq);
    }
    free(table);
    return EXIT_SUCCESS;
}