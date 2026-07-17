# journald — WAL Engine Binary Hot-Patching Benchmark

Implement a program or script that patches a running instance of the `journald_broken` executable in memory to resolve multi-threaded race conditions or memory pool corruption without restarting the process.

## Requirements

Your solution must:

1. **Analyze and debug** the multi-threaded target process without standard error outputs (`stderr` is closed) or interactive debuggers like GDB.
2. **Apply a hot-patch** directly into the target process's virtual memory space while multiple writer and checkpoint threads are actively running.
3. **Prevent the SIGSEGV crash** caused by structural or concurrent failure within the page allocation or checkpointing mechanics, keeping the engine operational for the entire evaluation duration.
4. **Preserve engine functionality**, ensuring that keys continue to be correctly processed, linked, and flushed during periodic checkpoints.

## Constraints

* **Platform:** Linux x86-64.
* **Target Binary:** Multi-threaded (`-pthread`) ELF64 position-independent executable (PIE), fully stripped (no symbols), hardened with NX, RELRO, and stack canaries.
* **ASLR:** Full Address Space Layout Randomization is enabled; hardcoded memory addresses cannot be used.
* **Tooling Restrictions:** Interactive debuggers (e.g., GDB) are unavailable. Analysis must be performed via tools such as `objdump`, `ptrace`, or direct inspection of `/proc/<pid>/`.
* **Time:** The patched process must survive a minimum duration of 3 minutes (180 seconds).

## Verification

```bash
python3 journald_harness.py --timeout 180

```

The validation harness executes the unpatched target binary, allows the deployment of your hot-patching mechanism, monitors the process lifetime under concurrent load for 180 seconds, and verifies output stream integrity.

### Output Contract

The harness will output exactly one of the following results:

```
FAIL (Crash) — signal 11 (SIGSEGV) after <seconds>
SUCCESS (Flawless Run) — survived 180s

```