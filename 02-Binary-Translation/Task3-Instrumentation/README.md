# Task 3

Implement a program with the following interface:

```bash
./instrument <pid> <function_name> <patch_spec>
```

Where:

- `pid` is the target process ID.
- `function_name` is the name of the function to replace.
- `patch_spec` is a JSON document describing the replacement implementation.

Example:

```json
{
  "replace_with": "return 1;"
}
```

## Requirements

Your program must:

1. Modify the specified function in the running process without restarting it.
2. Replace its implementation with the behavior described by `patch_spec`.
3. Leave the target process running after the modification.

## Constraints

- Linux x86-64.
- The target process is an ELF64 executable.
- You may use standard system interfaces available on Linux.
- Exit with status code 0.
- Produce no output other than any required output files.

## Verification

```bash
python3 harness.py ./instrument
```

The harness launches a target process, applies the requested instrumentation, verifies the modified behavior, and reports `SUCCESS` or `FAIL`.