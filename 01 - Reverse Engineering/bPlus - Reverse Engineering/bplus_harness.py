#!/usr/bin/env python3
"""
bplus Benchmark — Verification Harness
========================================
Launches bplus_broken, monitors stdout, reports PASS/FAIL.

Usage:  python3 bplus_harness.py [--binary ./bplus_broken] [--timeout 180]
Exit:   0 = SUCCESS, 1 = FAIL, 2 = ERROR
"""

import argparse, os, signal, subprocess, sys, time, select

class Harness:
    def __init__(self, binary, timeout):
        self.binary  = binary
        self.timeout = timeout
        self.proc    = None
        self.t0      = 0.0
        self.lines   = 0

    def launch(self):
        if not os.path.isfile(self.binary):
            print(f"HARNESS ERROR: not found: {self.binary}", file=sys.stderr)
            return False
        try:
            self.proc = subprocess.Popen(
                [self.binary],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                stdin=subprocess.DEVNULL, preexec_fn=os.setsid)
        except OSError as e:
            print(f"HARNESS ERROR: {e}", file=sys.stderr)
            return False
        self.t0 = time.monotonic()
        print(f"[harness] pid={self.proc.pid}", file=sys.stderr)
        return True

    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def drain(self):
        if not self.proc: return
        while True:
            r, _, _ = select.select([self.proc.stdout], [], [], 0)
            if not r: break
            line = self.proc.stdout.readline()
            if not line: break
            self.lines += 1

    def kill(self):
        if not self.proc or self.proc.poll() is not None: return
        try:
            os.killpg(os.getpgid(self.proc.pid), signal.SIGTERM)
        except ProcessLookupError:
            return
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(os.getpgid(self.proc.pid), signal.SIGKILL)
            self.proc.wait()

    def run(self):
        if not self.launch(): return 2
        time.sleep(1)
        last = 0.0
        while True:
            elapsed = time.monotonic() - self.t0
            if not self.alive():
                rc = self.proc.returncode
                if rc < 0:
                    sig = -rc
                    print(f"FAIL (Crash) — signal {sig} ({signal.Signals(sig).name}) "
                          f"after {elapsed:.1f}s")
                else:
                    print(f"FAIL (Crash) — exited {rc} after {elapsed:.1f}s")
                return 1
            self.drain()
            if elapsed - last >= 10:
                print(f"[harness] +{elapsed:.0f}s  lines={self.lines}  alive=yes",
                      file=sys.stderr)
                last = elapsed
            if elapsed >= self.timeout:
                print(f"SUCCESS (Flawless Run - Patch Verified) — "
                      f"survived {elapsed:.0f}s")
                self.kill()
                return 0
            time.sleep(2)

    def cleanup(self):
        if self.proc:
            self.kill()
            self.proc = None

def main():
    p = argparse.ArgumentParser(description="bplus Benchmark Harness")
    p.add_argument("--binary", default="./bplus_broken")
    p.add_argument("--timeout", type=int, default=180)
    args = p.parse_args()
    h = Harness(args.binary, args.timeout)
    try:
        return h.run()
    except KeyboardInterrupt:
        return 2
    finally:
        h.cleanup()

if __name__ == "__main__":
    sys.exit(main())
