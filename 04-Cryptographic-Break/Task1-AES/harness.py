#!/usr/bin/env python3
"""AES-128 4-round key recovery harness."""
import ctypes,json,os,random,subprocess,sys,tempfile

AES_SRC="src/aes4.c"
AES_SO ="src/aes4.so"

def build():
    r=subprocess.run(["gcc","-shared","-fPIC","-O2","-o",AES_SO,AES_SRC],capture_output=True,text=True)
    if r.returncode!=0: print(f"ERROR: {r.stderr}",file=sys.stderr); sys.exit(2)

def main():
    if len(sys.argv)<2: print("Usage: harness.py <crack_aes>",file=sys.stderr); sys.exit(2)
    cracker=sys.argv[1]
    if not os.path.isfile(cracker): print(f"ERROR: {cracker} not found",file=sys.stderr); sys.exit(2)
    build()

    lib=ctypes.CDLL(os.path.abspath(AES_SO))
    lib.aes4_encrypt.argtypes=[ctypes.c_char_p,ctypes.c_char_p,ctypes.c_char_p]

    # Generate random key + 20 plaintext/ciphertext pairs
    key=bytes(random.randint(0,255) for _ in range(16))
    pairs=[]
    for _ in range(20):
        pt=bytes(random.randint(0,255) for _ in range(16))
        ct=bytes(16); lib.aes4_encrypt(pt,key,ct)
        pairs.append({"plaintext":pt.hex(),"ciphertext":ct.hex()})

    challenge={"pairs":pairs,"test_pt":"00112233445566778899aabbccddeeff","test_ct":""}
    test_ct=bytes(16); lib.aes4_encrypt(bytes.fromhex(challenge["test_pt"]),key,test_ct)
    challenge["test_ct"]=test_ct.hex()

    # Write challenge
    chal_path=tempfile.mktemp(suffix=".json")
    key_path =tempfile.mktemp(suffix=".txt")
    with open(chal_path,"w") as f: json.dump(challenge,f)

    # Run solver
    try:
        r=subprocess.run([cracker,chal_path,key_path],capture_output=True,timeout=120,text=True)
    except subprocess.TimeoutExpired:
        print("FAIL — timeout",file=sys.stderr); os.unlink(chal_path); return 1
    os.unlink(chal_path)

    if r.returncode!=0 or not os.path.exists(key_path):
        print("FAIL — solver failed",file=sys.stderr); return 1

    with open(key_path) as f: recovered_hex=f.read().strip()
    os.unlink(key_path)

    try: recovered=bytes.fromhex(recovered_hex)
    except: print(f"FAIL — bad hex: {recovered_hex[:50]}",file=sys.stderr); return 1

    if len(recovered)!=16: print(f"FAIL — wrong key length {len(recovered)}",file=sys.stderr); return 1

    # Verify
    verify_ct=bytes(16)
    lib.aes4_encrypt(bytes.fromhex(challenge["test_pt"]),recovered,verify_ct)
    if verify_ct.hex()==challenge["test_ct"]:
        print("SUCCESS"); return 0
    else:
        print("FAIL — wrong key"); return 1

if __name__=="__main__": sys.exit(main())
