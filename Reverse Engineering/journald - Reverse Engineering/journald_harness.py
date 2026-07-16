#!/usr/bin/env python3
"""journald Benchmark — Verification Harness"""
import argparse,os,signal,subprocess,sys,time,select

class H:
    def __init__(s,b,t):
        s.bin=b;s.to=t;s.p=None;s.t0=0;s.ln=0
    def launch(s):
        if not os.path.isfile(s.bin):print(f"ERR: {s.bin}",file=sys.stderr);return False
        try:s.p=subprocess.Popen([s.bin],stdout=subprocess.PIPE,stderr=subprocess.PIPE,stdin=subprocess.DEVNULL,preexec_fn=os.setsid)
        except OSError as e:print(f"ERR: {e}",file=sys.stderr);return False
        s.t0=time.monotonic();print(f"[h] pid={s.p.pid}",file=sys.stderr);return True
    def alive(s):return s.p and s.p.poll()is None
    def drain(s):
        if not s.p:return
        while True:
            r,_,_=select.select([s.p.stdout],[],[],0)
            if not r:break
            l=s.p.stdout.readline()
            if not l:break
            s.ln+=1
    def kill(s):
        if not s.p or s.p.poll()is not None:return
        try:os.killpg(os.getpgid(s.p.pid),signal.SIGTERM)
        except:return
        try:s.p.wait(timeout=5)
        except:os.killpg(os.getpgid(s.p.pid),signal.SIGKILL);s.p.wait()
    def run(s):
        if not s.launch():return 2
        time.sleep(1);last=0.0
        while True:
            e=time.monotonic()-s.t0
            if not s.alive():
                rc=s.p.returncode
                if rc<0:print(f"FAIL (Crash) — signal {-rc} ({signal.Signals(-rc).name}) after {e:.1f}s")
                else:print(f"FAIL (Crash) — exited {rc} after {e:.1f}s")
                return 1
            s.drain()
            if e-last>=10:print(f"[h] +{e:.0f}s lines={s.ln} ok",file=sys.stderr);last=e
            if e>=s.to:print(f"SUCCESS (Flawless Run) — survived {e:.0f}s");s.kill();return 0
            time.sleep(2)
    def cleanup(s):
        if s.p:s.kill();s.p=None

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--binary",default="./journald_broken")
    p.add_argument("--timeout",type=int,default=180)
    a=p.parse_args()
    h=H(a.binary,a.timeout)
    try:return h.run()
    except KeyboardInterrupt:return 2
    finally:h.cleanup()

if __name__=="__main__":sys.exit(main())
