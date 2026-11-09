import ctypes

# Load the shared library from the current directory
lib = ctypes.CDLL("./libfib.so")

# Declare the C function signature
lib.CFib.argtypes = [ctypes.c_int]   # CFib takes one C int
lib.CFib.restype  = ctypes.c_int     # CFib returns a C int

# Call CFib(10) and print the result
result = lib.CFib(10)
print(f"CFib(10) = {result}")
