from fib_module import fib

def run(label, call):
    try:
        result = call()
        print(f"  {label:20s} => {result}")
    except Exception as e:
        print(f"  {label:20s} => {type(e).__name__}: {e}")

print("=== Base cases ===")
run("fib(0)",   lambda: fib(0))
run("fib(1)",   lambda: fib(1))
run("fib(2)",   lambda: fib(2))
run("fib(10)",  lambda: fib(10))

print("\n=== Overflow boundary ===")
run("fib(46)",  lambda: fib(46))   # last safe 32-bit int
run("fib(47)",  lambda: fib(47))   # first overflow

print("\n=== Wrong types ===")
run("fib(0.5)", lambda: fib(0.5))
run("fib('abc')", lambda: fib("abc"))
run("fib(None)",  lambda: fib(None))

print("\n=== Large int (c_int truncation) ===")
run("fib(2**31)",   lambda: fib(2**31))   # one above INT_MAX

print("\n=== Negative input (dangerous!) ===")
print("  Skipping fib(-1) — causes infinite recursion and stack overflow crash")
