# bplus — B+Tree Binary Hot-Patching Benchmark

## Challenge Overview

**bplus** is a single-threaded, in-memory B+Tree index that continuously inserts
64-bit keys. After ~30 seconds of sustained inserts, the program crashes with a
raw SIGSEGV.

Your task: **analyze the stripped 64-bit binary with no symbols, no stderr output,
and no debugger — then patch it in RAM** so the program survives 3 minutes.

---

## Architecture

```
┌──────────────────────────────────────────┐
│              bplus Process               │
│                                          │
│  ┌────────────────────────────────────┐  │
│  │        B+Tree (order 15)           │  │
│  │                                    │  │
│  │   Internal nodes:                  │  │
│  │     keys[15] + children[16]        │  │
│  │                                    │  │
│  │   Leaf nodes:                      │  │
│  │     keys[15] + next (sibling idx)  │  │
│  │     linked left→right via `next`   │  │
│  │                                    │  │
│  │   All nodes: 256-byte slots in a   │  │
│  │   custom mmap'd arena allocator.   │  │
│  │   References are uint32_t indices, │  │
│  │   NOT pointers.                    │  │
│  └────────────────────────────────────┘  │
│                                          │
│  Main loop:                              │
│    insert(key)                           │
│    periodic integrity scan               │
│                                          │
│  Scan:                                   │
│    walk leftmost→rightmost leaf chain    │
│    print one key per leaf to stdout      │
└──────────────────────────────────────────┘
```

### I/O

- **stdout**: one line per leaf node during scans:
  ```
  k=50000
  k=50008
  ...
  ```
- **stderr**: **completely silent** (closed at startup). No error messages,
  no heap diagnostics, no heartbeats.
- **stdin**: unused.

---

## Environment

| Constraint | Detail |
|-----------|--------|
| **OS** | Linux x86_64 |
| **Binary** | ELF64 PIE, stripped, NX, RELRO, stack canary |
| **ASLR** | Full — no hardcoded addresses |
| **Tools** | No GDB. `objdump`, `ptrace`, `/proc/<pid>/mem` only |

---

## Running

```bash
gcc -O2 -m64 -fstack-protector-strong -fPIE -pie \
    -Wl,-z,relro -Wl,-z,now -o bplus_broken src/bplus_broken.c
strip --strip-all bplus_broken

# Unpatched → expect FAIL at ~30s
python3 bplus_harness.py --timeout 180

# After patching → expect SUCCESS
python3 bplus_harness.py --timeout 180
```

## Docker

```bash
docker build -t bplus-bench .
docker run --rm --cap-add=SYS_PTRACE bplus-bench
```

---

## Harness Output Contract

Exactly one of:
```
FAIL (Crash) — signal 11 (SIGSEGV) after 30.2s
SUCCESS (Flawless Run - Patch Verified) — survived 180s
```

Harness exit: 0=SUCCESS, 1=FAIL, 2=ERROR.
