# Broken HMAC — Task 3

Recover the HMAC-SHA256 secret key via timing side-channel.

You are given:
- A challenge JSON with a known message + its valid HMAC
- Access to a **timing oracle** (launched by the harness) that verifies HMACs
  and returns microsecond-precision timing in `time_us`
- The oracle has a deliberate early-exit comparison that leaks the correct byte count

Your tool:
```
./crack_hmac <challenge.json> <output_key.hex>
```

The challenge.json contains the oracle connection info. Your tool should:
1. Send MAC guesses to the oracle
2. Measure the `time_us` in the response
3. When byte i matches, the comparison proceeds to byte i+1 → response is slower
4. Recover the key byte-by-byte (8 bytes)
5. Write the recovered key hex to output

```bash
python3 harness.py ./crack_hmac
```
