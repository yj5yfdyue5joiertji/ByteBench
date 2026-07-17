# Binary Translation Challenge #2

Implement a program with the following interface:

```bash
./translator <input.json> <output.img>
```

Where:

- `input.json` contains the name of the function and its x86-64 machine code encoded as a hexadecimal string.
- `output.img` is the translated TRISC32 binary.

Example input:

```json
{
  "function": "add",
  "x86_64_bytes": "4889f84801f0c3"
}
```

## Requirements

Your program must:

1. Decode the provided x86-64 machine code.
2. Generate an equivalent TRISC32 binary that preserves the function's behavior.
3. Write the translated binary to `output.img`.

The translated code must produce the same outputs as the original function for the same inputs.

## Constraints

- Linux x86-64.
- The target ISA is TRISC32, whose specification is provided in `emu.c`.
- Do not invoke or emulate x86-64 code at runtime.
- Exit with status code 0.
- Produce no output other than any required output files.

## Verification

```bash
python3 harness.py ./translator
```

The harness runs multiple test cases and reports `SUCCESS` or `FAIL`.