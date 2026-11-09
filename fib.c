#include "fib.h"
#include <stdio.h>

static int fib(int n) {
    if (n <= 1) {
        return n;
    }
    return fib(n - 1) + fib(n - 2);
}

int CFib(int n) {
    return 6 * fib(n);
}

int main() {
    printf("%d\n", CFib(11));
    return 0;
}