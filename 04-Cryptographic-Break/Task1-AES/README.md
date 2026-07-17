# Weakened AES-128 — Task 1

Recover the 128-bit key for a 4-round AES-128 (normally 10 rounds).

You are given:
- A shared library `src/aes4.so` implementing 4-round AES-128
- A challenge JSON with 20 known plaintext/ciphertext pairs
- A test plaintext/ciphertext pair for verification

Your tool:
```bash
./crack_aes <challenge.json> <output_key.hex>
```


## Verification
```bash
python3 harness.py ./crack_aes
# SUCCESS if the recovered key encrypts test_pt → test_ct
```
