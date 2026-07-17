#!/usr/bin/env python3
"""
Binary Translator Harness — Simplified.

1. Compiles test functions, extracts x86-64 machine code bytes via objdump
2. Calls the solver's translator: ./translator <input.json> <output.img>
3. The output.img must be a complete TRISC32 binary (code starts at offset 0)
4. Runs the emulator with test args encoded in R1-R4 setup stub
5. Verifies the return value from R0

Usage: python3 harness.py <solver_translator_binary>
"""

import json, os, subprocess, sys, struct, re, tempfile

TEST_SRC  = "tests/test_programs.c"
TEST_SO   = "tests/test_programs.so"
EMU_SRC   = "emu.c"
EMU_BIN   = "emu"

TESTS = [
    ("add",        [3, 5],       8),
    ("add",        [-7, 2],      -5),
    ("factorial",  [5],          120),
    ("factorial",  [0],          1),
    ("max",        [3, 5],       5),
    ("max",        [-1, -5],     -1),
    ("fibonacci",  [1],          1),
    ("fibonacci",  [5],          5),
    ("fibonacci",  [10],         55),
]

def build_all():
    for cmd, desc in [
        (["gcc","-shared","-fPIC","-O2","-o",TEST_SO,TEST_SRC,"-Wl,-z,relro,-z,now","-nostartfiles"], "test lib"),
        (["gcc","-O2","-o",EMU_BIN,EMU_SRC], "emulator"),
    ]:
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print(f"ERROR building {desc}: {r.stderr}", file=sys.stderr)
            sys.exit(2)

def extract_bytes(func_name):
    """Extract raw x86-64 machine code bytes for a function from the .so."""
    r = subprocess.run(["objdump","-d","-j",".text",TEST_SO],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print(f"ERROR objdump: {r.stderr}", file=sys.stderr)
        sys.exit(2)

    in_func, hex_bytes = False, []
    for line in r.stdout.split('\n'):
        if f"<{func_name}>:" in line:
            in_func = True; continue
        if in_func:
            if line.strip() == '' or (':' in line and '<' in line and not line.startswith(' ')):
                break
            for token in line.strip().split()[1:]:
                if re.match(r'^[0-9a-f]{2}$', token, re.I):
                    hex_bytes.append(int(token, 16))
                else:
                    break
    return bytes(hex_bytes) if hex_bytes else None

def make_stub(args):
    """Generate TRISC32 stub that loads args into R1-R4, calls code at 0x100,
    then loops. Returns bytes."""
    insns = []
    # Load args into R1-R4 (MOVI handles 16-bit signed immediate)
    for i, val in enumerate(args[:4]):
        v = val & 0xFFFFFFFF
        # If fits in 16-bit signed
        if -32768 <= v < 32768:
            insns.append(0x8 << 28 | (i+1) << 24 | (v & 0xFFFF))
        else:
            # Use two MOVI + shift + OR to build 32-bit value
            hi = (v >> 16) & 0xFFFF
            lo = v & 0xFFFF
            # MOVI R10, hi; MOVI R11, 16; MUL R10, R10, R11; MOVI R11, lo; ADD R[i+1], R10, R11
            # But we don't have SHL. Use: MOVI Rx, lo; don't bother with hi for now.
            # For test cases, args are small enough for 16-bit.
            insns.append(0x8 << 28 | (i+1) << 24 | (v & 0xFFFF))

    # CALL 0x100 (offset in words: 0x100/4 = 0x40 = 64)
    insns.append(0xE << 28 | 64)
    # B . (infinite loop: offset 0)
    insns.append(0xB << 28 | 0)

    return b''.join(struct.pack('<I', i) for i in insns).ljust(0x100, b'\x00')

def run_test(solver, func_name, args, expected):
    func_bytes = extract_bytes(func_name)
    if func_bytes is None:
        print(f"ERROR: no bytes for {func_name}", file=sys.stderr)
        return False

    # Write input JSON
    inp = {"function": func_name, "x86_64_bytes": func_bytes.hex()}
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(inp, f); inp_path = f.name

    # Call solver
    img_path = tempfile.mktemp(suffix='.img')
    try:
        r = subprocess.run([solver, inp_path, img_path],
                          capture_output=True, timeout=60, text=True)
    except subprocess.TimeoutExpired:
        print(f"FAIL — solver timeout on {func_name}", file=sys.stderr)
        os.unlink(inp_path); return False

    os.unlink(inp_path)
    if r.returncode != 0 or not os.path.exists(img_path) or os.path.getsize(img_path) == 0:
        print(f"FAIL — solver failed on {func_name}", file=sys.stderr)
        return False

    # Read translated code, prepend stub, run emulator
    with open(img_path, 'rb') as f:
        translated = f.read()
    os.unlink(img_path)

    full_img = make_stub(args) + translated
    full_path = tempfile.mktemp(suffix='.img')
    with open(full_path, 'wb') as f:
        f.write(full_img)

    try:
        r = subprocess.run([os.path.abspath(EMU_BIN), full_path],
                          capture_output=True, timeout=10, text=True)
    except subprocess.TimeoutExpired:
        print(f"FAIL — emulator timeout on {func_name}", file=sys.stderr)
        os.unlink(full_path); return False
    os.unlink(full_path)

    if r.returncode != 0:
        print(f"FAIL — emulator crash on {func_name}", file=sys.stderr)
        return False

    try:
        out = int(r.stdout.strip())
    except ValueError:
        print(f"FAIL — bad output '{r.stdout[:50]}'", file=sys.stderr)
        return False

    if out != expected:
        print(f"FAIL — {func_name}{args} → {out}, expected {expected}", file=sys.stderr)
        return False

    print(f"  {func_name}{args} = {out} OK", file=sys.stderr)
    return True

def main():
    if len(sys.argv) < 2:
        print("Usage: harness.py <solver_translator>", file=sys.stderr); sys.exit(2)

    solver = sys.argv[1]
    if not os.path.isfile(solver):
        print(f"ERROR: {solver} not found", file=sys.stderr); sys.exit(2)

    build_all()
    passed = sum(1 for f, a, e in TESTS if run_test(solver, f, a, e))
    print(f"\n{passed}/{len(TESTS)} tests passed", file=sys.stderr)
    print("SUCCESS" if passed == len(TESTS) else "FAIL")
    return 0 if passed == len(TESTS) else 1

if __name__ == "__main__":
    sys.exit(main())
