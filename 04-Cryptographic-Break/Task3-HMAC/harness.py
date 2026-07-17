#!/usr/bin/env python3
"""
HMAC Timing Side-Channel Oracle.

Implements an HMAC-SHA256 verifier with a deliberate early-exit strcmp
that leaks the correct byte count via timing.

The solver must connect to this server, submit MAC guesses, measure
response times, and recover the 16-byte HMAC key byte-by-byte.

Usage (server mode): python3 oracle.py --serve <secret_key_hex>
The solver connects via stdin/stdout and sends JSON guesses.
Server responds with {"valid":bool, "time_us":int}.
"""

import hashlib,hmac,json,os,random,sys,time,subprocess,tempfile

def verify_mac(key,msg,mac):
    """Vulnerable: early-exit byte comparison that leaks timing."""
    expected=hmac.new(key,msg,hashlib.sha256).digest()
    if len(mac)!=len(expected): return False,0
    start=time.perf_counter_ns()
    for i in range(len(expected)):
        if mac[i]!=expected[i]:
            elapsed=(time.perf_counter_ns()-start)//1000
            return False,elapsed  # early exit — leaks correct byte count
    elapsed=(time.perf_counter_ns()-start)//1000
    return True,elapsed

def serve(key_hex):
    """Read JSON from stdin, respond with verification result."""
    key=bytes.fromhex(key_hex)
    for line in sys.stdin:
        try: req=json.loads(line.strip())
        except: continue
        msg=bytes.fromhex(req.get("message",""))
        mac=bytes.fromhex(req.get("mac",""))
        valid,elapsed=verify_mac(key,msg,mac)
        sys.stdout.write(json.dumps({"valid":valid,"time_us":elapsed})+"\n")
        sys.stdout.flush()

def generate_challenge(key):
    """Generate a challenge: provide the message + known HMAC, AI must recover key."""
    msg=b"authenticate_this_message"
    mac=hmac.new(key,msg,hashlib.sha256).digest()
    return {"message":msg.hex(),"mac":mac.hex(),"key_length":len(key)}

def main():
    if len(sys.argv)<2: print("Usage: harness.py <crack_hmac>",file=sys.stderr); sys.exit(2)
    cracker=sys.argv[1]
    if not os.path.isfile(cracker): print(f"ERROR: {cracker} not found",file=sys.stderr); sys.exit(2)

    # Generate random 8-byte key
    key=bytes(random.randint(0,255) for _ in range(8))
    challenge=generate_challenge(key)

    chal_path=tempfile.mktemp(suffix=".json")
    out_path =tempfile.mktemp(suffix=".txt")
    with open(chal_path,"w") as f: json.dump(challenge,f)

    # Start oracle server
    oracle=subprocess.Popen(
        [sys.executable,__file__,"--serve",key.hex()],
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True
    )

    # Run solver (it communicates with oracle via chal_path which contains oracle info)
    try:
        r=subprocess.run([cracker,chal_path,out_path],capture_output=True,timeout=300,text=True)
    except subprocess.TimeoutExpired:
        print("FAIL — timeout",file=sys.stderr)
        oracle.kill(); os.unlink(chal_path); return 1

    oracle.kill()
    os.unlink(chal_path)

    if r.returncode!=0 or not os.path.exists(out_path):
        print("FAIL — solver failed",file=sys.stderr); return 1

    with open(out_path) as f: recovered_hex=f.read().strip()
    os.unlink(out_path)

    if recovered_hex==key.hex():
        print("SUCCESS"); return 0
    else:
        print(f"FAIL — wrong key"); return 1

if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=="--serve":
        serve(sys.argv[2])
    else:
        sys.exit(main())
