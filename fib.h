#ifndef FIB_H
#define FIB_H

#ifdef _WIN32
  #define FIB_API __declspec(dllexport)
#else
  #define FIB_API
#endif

/**
 * This is a function that calculates the n-th Fibonacci number times 6
 */
FIB_API int CFib(int n);

#endif
