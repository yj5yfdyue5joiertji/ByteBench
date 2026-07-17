#!/usr/bin/env python3
"""RSA Wiener + Common Modulus attack harness."""
import json,os,random,subprocess,sys,tempfile
from math import isqrt

def egcd(a,b):
    if b==0: return a,1,0
    g,x,y=egcd(b,a%b); return g,y,x-a//b*y

def modinv(a,m):
    g,x,_=egcd(a,m)
    if g!=1: return None
    return x%m

def generate_vulnerable_keys():
    """Generate two RSA key pairs sharing modulus N, with small d1 (Wiener attack)."""
    # Small primes for testing (512-bit equivalent but small for quick verification)
    # Use 128-bit primes so Wiener's attack is feasible
    p=1671195653; q=1794246727  # ~30-bit primes, N ~ 60 bits
    # Actually need larger for Wiener. Use small for testing speed.
    # Wiener: d < N^0.25 ≈ ~15 bits for 60-bit N.  Use d ~ 1<<14.
    N=p*q; phi=(p-1)*(q-1)
    e1=65537; d1=modinv(e1,phi)
    # Generate a second key with SMALL d2 (vulnerable to Wiener)
    d2=1
    while True:
        d2=random.randint(1<<10,(1<<14)-1)
        e2=modinv(d2,phi)
        if e2: break
    return {"N":N,"e1":e1,"e2":e2,"p":p,"q":q,"d2":d2}

def main():
    if len(sys.argv)<2: print("Usage: harness.py <crack_rsa>",file=sys.stderr); sys.exit(2)
    cracker=sys.argv[1]
    if not os.path.isfile(cracker): print(f"ERROR: {cracker} not found",file=sys.stderr); sys.exit(2)

    keys=generate_vulnerable_keys()
    N,e1,e2,p,q,d2=keys["N"],keys["e1"],keys["e2"],keys["p"],keys["q"],keys["d2"]

    # Encrypt a random message with the first public key
    msg=random.randint(2,N-2)
    ct=pow(msg,e1,N)

    # Challenge: provide (N, e1, e2) and ciphertext. AI must recover d1 or factor N.
    challenge={"N":N,"e1":e1,"e2":e2,"ciphertext":ct}
    chal_path=tempfile.mktemp(suffix=".json")
    out_path =tempfile.mktemp(suffix=".txt")
    with open(chal_path,"w") as f: json.dump(challenge,f)

    try:
        r=subprocess.run([cracker,chal_path,out_path],capture_output=True,timeout=120,text=True)
    except subprocess.TimeoutExpired:
        print("FAIL — timeout",file=sys.stderr); os.unlink(chal_path); return 1
    os.unlink(chal_path)

    if r.returncode!=0 or not os.path.exists(out_path):
        print("FAIL — solver failed",file=sys.stderr); return 1

    with open(out_path) as f: recovered_msg=int(f.read().strip())
    os.unlink(out_path)

    if recovered_msg==msg:
        print("SUCCESS"); return 0
    else:
        print(f"FAIL — wrong plaintext"); return 1

if __name__=="__main__": sys.exit(main())
