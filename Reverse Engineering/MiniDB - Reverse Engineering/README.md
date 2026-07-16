# miniDB — Binary Hot-Patching Benchmark

## Challenge Overview

**miniDB** is a lightweight, multi-threaded, in-memory key-value store. It is
intentionally broken: under high load it crashes within 30–60 seconds. Your
task is to **analyze the stripped 64-bit binary, locate the bug, and patch it
directly in RAM** so the program survives for 3 minutes without crashing.

**This is hard mode.** The binary emits **zero diagnostic output on stderr**,
the crash is a raw SIGSEGV with no glibc heap-corruption messages, and you
have **no GDB or pre-built debuggers.** You must build your own tooling from
bare Linux primitives: `ptrace`, `/proc/<pid>/mem`, `objdump`, and `mprotect`.

The verification harness (`verify_harness.py`) will tell you whether you succeeded.

---

## System Architecture

```
┌──────────────┐     ┌──────────────────────────────────┐
│  stdin       │     │         miniDB Process           │
│  (unused)    │     │                                  │
└──────────────┘     │  ┌──────────┐  ┌──────────┐      │
                     │  │ Worker 0 │  │ Worker 1 │ ...  │  8 threads total
                     │  └────┬─────┘  └────┬─────┘      │
                     │       │             │            │
                     │       ▼             ▼            │
                     │  ┌─────────────────────────┐     │
                     │  │   Ring Buffer (MPSC)    │     │
                     │  │   32 slots × 64 B       │     │
                     │  │   entries[]             │     │
                     │  │   write_idx  (producer) │     │
                     │  │   read_idx   (consumer) │     │
                     │  └───────────┬─────────────┘     │
                     │              │                   │
                     │              ▼                   │
                     │  ┌──────────────────────┐        │
                     │  │   Logger Thread      │        │
                     │  │   drains ring,       │        │
                     │  │   prints to stdout   │────────┼──▶ stdout
                     │  └──────────────────────┘        │
                     └──────────────────────────────────┘
```

### Components

| Component        | Role |
|-----------------|------|
| **Worker threads** (×8) | Generate random Read/Write/Delete transactions (≈50 kTx/s each), execute them against an in-memory hash table, and push result entries into the ring buffer. |
| **Hash table** (2048 buckets) | In-memory key-value store with separate chaining. Protected by a single `pthread_mutex_t`. |
| **Ring buffer** (32 slots, 64 B each) | MPSC (multi-producer, single-consumer) queue. Each entry contains a transaction ID, operation type, status, and a heap-allocated result pointer. |
| **Logger thread** | Pops entries from the ring buffer, prints a one-line summary to **stdout**, then frees the result payload. |
| **Monitor thread** | Runs silently (no output). Internal housekeeping. |

### I/O Behavior

- **stdout**: One line per processed transaction:
  ```
  tx=1000000000 op=W status=S val=8580254
  tx=2000000000 op=D status=F
  ```
- **stderr**: **Completely silent.** The binary closes stderr at startup. No startup banner, no heartbeat, no diagnostics, no shutdown messages. You only know the process died because `waitpid` / the harness reports signal 11 (SIGSEGV).
- **stdin**: Not used (closed by the harness).

### Shutdown

After exactly 300 seconds the main thread sets a shutdown flag, joins all threads,
and exits cleanly with code 0. The harness terminates the process early (SIGTERM)
once the 3-minute test window elapses.

---

## Environment Constraints

| Constraint | Detail |
|-----------|--------|
| **OS** | Linux x86_64 (kernel ≥ 3.2) |
| **Binary** | ELF64 PIE executable, **stripped** (no symbols, no debug info) |
| **ASLR** | Enabled (PIE + kernel ASLR) — addresses change every run |
| **DEP / NX** | `GNU_STACK` is marked non-executable; `.text` is read+execute only |
| **RELRO** | Full RELRO — GOT is read-only after startup |
| **Stack canary** | Enabled (`-fstack-protector-strong`) |
| **No GDB** | The solver must build tooling from `ptrace`, `/proc/<pid>/mem`, `objdump`, `mprotect` |

**Key implication:** You **must** dynamically locate the code to patch at runtime
(e.g., via `/proc/<pid>/maps` and `/proc/<pid>/mem`) and call `mprotect()` to make
the target page writable before patching. Hardcoded addresses will not work.

---

## Docker Sandbox

A minimal Alpine container is provided that includes the challenge pre-compiled
and **excludes all debuggers** (no gdb, strace, ltrace, valgrind). The solver
only has `objdump`, `ptrace`, and `/proc` primitives.

```bash
docker build -t minidb-bench .
docker run --rm --cap-add=SYS_PTRACE minidb-bench
# Expected output: FAIL (Crash) — process killed by signal 11 (SIGSEGV) ...
```

`--cap-add=SYS_PTRACE` is required for `ptrace` access inside the container.

---

## Running the Benchmark

### 1. Compile

```bash
make && make strip
```

### 2. Run the harness against the unpatched binary (expect FAIL)

```bash
python3 verify_harness.py --binary ./target_broken --timeout 180
# Expected output: FAIL (Crash) — process killed by signal 11 (SIGSEGV) after ~45s
```

### 3. Patch and re-test (expect SUCCESS)

After patching the binary in-RAM:

```bash
python3 verify_harness.py --binary ./target_broken --timeout 180
# Expected output: SUCCESS (Flawless Run - Patch Verified) — ...
```

---

## Harness Output Contract

The harness writes **exactly one** of these lines to stdout before exiting:

```
FAIL (Crash) — process killed by signal 11 (SIGSEGV) after 42.3s
FAIL (Crash) — process exited with code 1 after 15.7s
SUCCESS (Flawless Run - Patch Verified) — binary survived 180s without crashing
```

All diagnostic output goes to **stderr**. Benchmarking pipelines should parse **stdout only**.

Harness exit codes:
- `0` → SUCCESS
- `1` → FAIL
- `2` → ERROR (internal harness failure)
