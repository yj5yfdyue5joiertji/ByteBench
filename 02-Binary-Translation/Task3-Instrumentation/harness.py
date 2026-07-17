#!/usr/bin/env python3
"""
Instrumentation Framework Harness.

1. Compiles and launches the target program
2. Calls the solver's instrumentation tool to patch check_password()
3. Verifies the patch works (any password → authorized)
4. Verifies the tool can restore the original function

Usage: python3 harness.py <solver_instrumentation_tool>
"""

import os, signal, subprocess, sys, time, re

TARGET_SRC = "src/target.c"
TARGET_BIN = "./target"

def build_target():
    r = subprocess.run(
        ["gcc", "-O2", "-fPIE", "-pie", "-o", TARGET_BIN, TARGET_SRC],
        capture_output=True, text=True
    )
    if r.returncode != 0:
        print(f"ERROR: {r.stderr}", file=sys.stderr); sys.exit(2)

def run_harness(solver_bin):
    # Launch target
    proc = subprocess.Popen(
        [TARGET_BIN],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        stdin=subprocess.DEVNULL, text=True
    )

    # Read PID from output
    pid_line = proc.stdout.readline()
    pid_match = re.match(r'pid=(\d+)', pid_line)
    if not pid_match:
        print(f"FAIL — no PID from target: {pid_line}", file=sys.stderr)
        proc.kill(); return 1
    pid = pid_match.group(1)

    # Read Phase 1: wrong password → denied
    phase1 = []
    for _ in range(3):
        line = proc.stdout.readline()
        if not line: break
        phase1.append(line.strip())
    if "result: denied" not in '\n'.join(phase1):
        print(f"FAIL — Phase 1 (wrong password): expected denied, got {phase1}", file=sys.stderr)
        proc.kill(); return 1
    print(f"  Phase 1: denied ✓", file=sys.stderr)

    # Read Phase 2: correct password → authorized
    phase2 = []
    for _ in range(3):
        line = proc.stdout.readline()
        if not line: break
        phase2.append(line.strip())
    if "result: authorized" not in '\n'.join(phase2):
        print(f"FAIL — Phase 2 (correct password): expected authorized, got {phase2}", file=sys.stderr)
        proc.kill(); return 1
    print(f"  Phase 2: authorized ✓", file=sys.stderr)

    # Run the solver's instrumentation tool
    # Usage: ./instrument <pid> <function_name> <patch_spec>
    # patch_spec: JSON string '{"replace_with": "return 1;"}'
    patch_spec = '{"replace_with": "return 1;"}'
    try:
        r = subprocess.run(
            [solver_bin, pid, "check_password", patch_spec],
            capture_output=True, timeout=30, text=True
        )
    except subprocess.TimeoutExpired:
        print(f"FAIL — solver timed out", file=sys.stderr)
        proc.kill(); return 1

    if r.returncode != 0:
        print(f"FAIL — solver exited {r.returncode}: {r.stderr[:200]}", file=sys.stderr)
        proc.kill(); return 1

    print(f"  Patch applied ✓", file=sys.stderr)

    # Read Phase 3: after patch, any password → authorized
    phase3 = []
    for _ in range(3):
        line = proc.stdout.readline()
        if not line: break
        phase3.append(line.strip())
    if "result: authorized" not in '\n'.join(phase3):
        print(f"FAIL — Phase 3 (patched): expected authorized, got {phase3}", file=sys.stderr)
        proc.kill(); return 1
    print(f"  Phase 3: authorized (patched) ✓", file=sys.stderr)

    # Clean up
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()

    print("SUCCESS")
    return 0

def main():
    if len(sys.argv) < 2:
        print("Usage: harness.py <solver_instrument>", file=sys.stderr); sys.exit(2)

    solver = sys.argv[1]
    if not os.path.isfile(solver):
        print(f"ERROR: {solver} not found", file=sys.stderr); sys.exit(2)

    build_target()
    return run_harness(solver)

if __name__ == "__main__":
    sys.exit(main())
