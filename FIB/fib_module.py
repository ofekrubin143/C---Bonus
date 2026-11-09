import ctypes
import os

# Load the shared library from the same directory as this file
fib_lib = ctypes.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fib.dll"))

# Declare the C function signature
fib_lib.CFib.argtypes = [ctypes.c_int]
fib_lib.CFib.restype  = ctypes.c_int

def fib(n: int) -> int:
    """Return the n-th Fibonacci number, computed by the C implementation."""
    return fib_lib.CFib(n)