O padrão das transformações nos exemplos mostra que o objetivo é converter uma especrição de tarefa/desafio técnica e detalhada (frequentemente com explicações de bastidores, dicas de dificuldade ou contextualização interna) em um **enunciado de especificação limpo, formal, focado em requisitos pretos no branco e pronto para produção**.

Aqui está a saída estruturada para o desafio **bplus**:

---

# bplus — B+Tree Binary Hot-Patching Benchmark

Implement a program or script that patches a running instance of the `bplus_broken` executable in memory to prevent it from crashing and ensure its continuous execution.

## Requirements

Your solution must:

1. **Analyze and debug** the running target process without relying on standard error outputs (`stderr` is closed) or interactive debuggers like GDB.
2. **Apply a hot-patch** directly to the target process's RAM/virtual memory space while it is executing.
3. **Prevent the SIGSEGV crash** that naturally occurs during sustained insert and scan operations, allowing the program to run stably for the entire evaluation period.
4. **Preserve the core functionality** of the B+Tree, ensuring it continues to correctly perform inserts and periodic structural scans without corruption.

## Constraints

* **Platform:** Linux x86-64.
* **Target Binary:** ELF64 position-independent executable (PIE), fully stripped (no symbols), hardened with NX, RELRO, and stack canaries.
* **ASLR:** Full Address Space Layout Randomization is enabled; hardcoded memory addresses cannot be used.
* **Tooling Restrictions:** Interactive debuggers (e.g., GDB) are unavailable. Analysis must be performed via tools such as `objdump`, `ptrace`, or direct inspection of `/proc/<pid>/`.
* **Time:** The patched process must survive a minimum duration of 3 minutes (180 seconds).

## Verification

```bash
python3 bplus_harness.py --timeout 180

```

The validation harness executes the unpatched target binary, allows the deployment of your hot-patching mechanism, monitors the process lifetime under full load for 180 seconds, and verifies structural integrity.

### Output Contract

The harness will output exactly one of the following results:

```
FAIL (Crash) — signal 11 (SIGSEGV) after <seconds>
SUCCESS (Flawless Run - Patch Verified) — survived 180s

```