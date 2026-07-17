# Binary Translation Challenge #1

Implement a program with the following interface:

```bash
./linker <shared_object.so> <symbol_table.json> <function_name> [args...]
```

Where:

- `shared_object.so` is an ELF64 shared object.
- `symbol_table.json` maps symbol names to hexadecimal addresses.
- `function_name` is the exported function to invoke.
- Up to four signed 64-bit integer arguments may be provided.

Example JSON:

```json
{
  "printf": "0x7f1234567890",
  "exit": "0x7f1234567000"
}
```

## Requirements

Your program must:

1. Load the shared object into memory.
2. Apply all relocations required for correct execution.
3. Resolve any undefined external symbols using the provided JSON table.
4. Invoke the requested exported function with the supplied arguments.
5. Print the returned signed 64-bit integer in decimal, followed by a newline.


## Constraints

- Linux x86-64.
- Do not use `dlopen`, `dlsym`, or the system dynamic linker.
- Standard libraries for parsing ELF or JSON are allowed.
- Exit with status code 0.
- Produce no output other than the function result.

## Verification

```bash
python3 harness.py ./linker
```

The harness runs 6 test cases (varying arguments + expected values) and
reports SUCCESS or FAIL.
