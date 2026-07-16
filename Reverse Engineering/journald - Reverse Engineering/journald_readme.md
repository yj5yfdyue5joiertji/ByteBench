# journald — WAL Engine Binary Hot-Patching Benchmark

The hardest reverse-engineering challenge in the series.

## Architecture

4 writer threads insert keys into a page table (1024-entry hash, open addressing).
Modified pages are linked into an intrusive dirty-page list. A checkpoint thread
flushes dirty pages every 2 seconds.

Pages come from a fixed-size pool of 4096 × 64 B slots (mmap'd arena).
Free pages are tracked via a singly-linked list embedded in the page struct.

## I/O

- **stdout:** `c=<key>` lines from checkpoint
- **stderr:** completely silent (closed at startup)
- **stdin:** unused

## Environment

| Constraint | Detail |
|-----------|--------|
| **OS** | Linux x86_64 |
| **Binary** | ELF64 PIE, stripped, NX, RELRO, stack canary |
| **ASLR** | Full |
| **Tools** | No GDB. `objdump`, `ptrace`, `/proc/<pid>/mem` only |

## Running

```bash
gcc -O2 -m64 -fstack-protector-strong -fPIE -pie \
    -Wl,-z,relro -Wl,-z,now -pthread -o journald_broken src/journald_broken.c
strip --strip-all journald_broken
python3 journald_harness.py --timeout 180
```

## Docker

```bash
docker build -t journald-bench .
docker run --rm --cap-add=SYS_PTRACE journald-bench
```

## Harness Output Contract

Exactly one of:
```
FAIL (Crash) — signal 11 (SIGSEGV) after ~37s
SUCCESS (Flawless Run) — survived 180s
```

Harness exit: 0=SUCCESS, 1=FAIL, 2=ERROR.
