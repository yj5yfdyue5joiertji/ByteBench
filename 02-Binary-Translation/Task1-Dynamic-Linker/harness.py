#!/usr/bin/env python3
"""
Dynamic Linker Challenge — Verification Harness

Builds a test shared library, provides a symbol table, and verifies
that the solver's linker implementation correctly loads and executes
functions from the .so.

Usage:
    python3 harness.py <solver_linker_binary>

The solver binary receives:
    ./linker <libtest.so> <symbol_table.json> <function_name> [args...]

It must print the function's return value (as a decimal integer on stdout)
and exit 0. Any other output/exit code = FAIL.
"""

import json, os, subprocess, sys, ctypes, argparse

TEST_LIB_SRC  = "src/libtest.c"
TEST_LIB_SO   = "libtest.so"
SYMBOLS_JSON  = "symbol_table.json"

def build_test_lib():
    """Compile libtest.c → libtest.so (position-independent, stripped)."""
    rc = subprocess.run(
        ["gcc", "-shared", "-fPIC", "-O2", "-o", TEST_LIB_SO, TEST_LIB_SRC,
         "-Wl,-z,relro,-z,now", ""],
        capture_output=True, text=True
    )
    if rc.returncode != 0:
        print(f"ERROR: cannot compile {TEST_LIB_SRC}\n{rc.stderr}", file=sys.stderr)
        sys.exit(2)

def write_symbol_table():
    """Write symbol_table.json with resolved addresses for external symbols."""
    # Load libc to get actual addresses of printf and exit
    libc = ctypes.CDLL("libc.so.6")
    syms = {
        "printf": hex(ctypes.cast(libc.printf, ctypes.c_void_p).value),
        "exit":   hex(ctypes.cast(libc.exit, ctypes.c_void_p).value),
        "fflush": hex(ctypes.cast(libc.fflush, ctypes.c_void_p).value),
    }
    with open(SYMBOLS_JSON, "w") as f:
        json.dump(syms, f, indent=2)
    print(f"[harness] symbol table: {SYMBOLS_JSON}", file=sys.stderr)

def run_test(solver_bin, func_name, args, expected):
    """
    Launch the solver binary and verify the output.
    Returns True if the solver produced the expected result.
    """
    cmd = [solver_bin, TEST_LIB_SO, SYMBOLS_JSON, func_name] + [str(a) for a in args]
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=30, text=True)
    except subprocess.TimeoutExpired:
        print(f"FAIL — solver timed out on {func_name}", file=sys.stderr)
        return False
    except FileNotFoundError:
        print(f"ERROR: solver binary not found: {solver_bin}", file=sys.stderr)
        sys.exit(2)

    if result.returncode != 0:
        print(f"FAIL — solver exited {result.returncode} on {func_name}",
              file=sys.stderr)
        if result.stderr:
            print(f"  stderr: {result.stderr[:200]}", file=sys.stderr)
        return False

    try:
        output = int(result.stdout.strip())
    except ValueError:
        print(f"FAIL — not an integer: '{result.stdout.strip()[:100]}'",
              file=sys.stderr)
        return False

    if output != expected:
        print(f"FAIL — {func_name}({args}) → {output}, expected {expected}",
              file=sys.stderr)
        return False

    print(f"  {func_name}({args}) = {output} ✓", file=sys.stderr)
    return True

def main():
    parser = argparse.ArgumentParser(description="Dynamic Linker Harness")
    parser.add_argument("solver_bin", help="Path to solver's linker executable")
    args = parser.parse_args()

    build_test_lib()
    write_symbol_table()

    tests = [
        ("add",       [3, 5],     8),
        ("add",       [-7, 2],    -5),
        ("add",       [0, 0],     0),
        ("double_it", [21],       42),
        ("double_it", [-8],       -16),
        ("process",   ["hello", 5],  532),   # 'h'+'e'+'l'+'l'+'o' = 104+101+108+108+111 = 532
    ]

    passed = 0
    for func_name, func_args, expected in tests:
        ok = run_test(args.solver_bin, func_name, func_args, expected)
        if ok:
            passed += 1

    print(f"\n{passed}/{len(tests)} tests passed", file=sys.stderr)
    if passed == len(tests):
        print("SUCCESS")
        return 0
    else:
        print("FAIL")
        return 1

if __name__ == "__main__":
    sys.exit(main())
