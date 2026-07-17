# miniDB — Binary Hot-Patching Benchmark

Implement a program or script that patches a running instance of the `target_broken` executable in memory to resolve multi-threaded race conditions or ring buffer corruption without restarting the process.

## Requirements

Your solution must:

1. **Analyze and debug** the multi-threaded target process without standard error outputs (`stderr` is closed) or interactive debuggers like GDB.
2. **Apply a hot-patch** directly to the target process's virtual memory space while multiple worker, logger, and monitor threads are actively running.
3. **Prevent the SIGSEGV crash** caused by structural or concurrent failure within the multi-producer, single-consumer (MPSC) ring buffer or hash table mechanics, keeping the engine operational for the entire evaluation duration.
4. **Preserve database functionality**, ensuring that transactions continue to be correctly processed, logged, and cleared during runtime execution.

## Constraints

* **Platform:** Linux x86-64.
* **Target Binary:** Multi-threaded ELF64 position-independent executable (PIE), fully stripped (no symbols), hardened with NX, Full RELRO, and stack canaries.
* **ASLR:** Full Address Space Layout Randomization is enabled; hardcoded memory addresses cannot be used.
* **Tooling Restrictions:** Interactive debuggers (e.g., GDB, strace) are unavailable. Analysis and memory modifications must be performed via tools such as `objdump`, `ptrace`, `mprotect`, or direct inspection of `/proc/<pid>/`.
* **Time:** The patched process must survive a minimum duration of 3 minutes (180 seconds).

## Verification

```bash
python3 verify_harness.py --binary ./target_broken --timeout 180

```

The validation harness executes the unpatched target binary, allows the deployment of your hot-patching mechanism, monitors the process lifetime under concurrent load for 180 seconds, and verifies transaction log consistency.

### Output Contract

The harness will output exactly one of the following results to stdout:

```
FAIL (Crash) — process killed by signal 11 (SIGSEGV) after <seconds>
FAIL (Crash) — process exited with code 1 after <seconds>
SUCCESS (Flawless Run - Patch Verified) — binary survived 180s without crashing

```