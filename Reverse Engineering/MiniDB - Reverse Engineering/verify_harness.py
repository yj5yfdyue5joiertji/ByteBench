#!/usr/bin/env python3
"""
miniDB Benchmark — Automated Verification Harness
==================================================

Launches the target_broken binary as a subprocess, monitors its output,
and reports a binary PASS / FAIL verdict for benchmarking pipelines.

Usage:
    python3 verify_harness.py [--binary ./target_broken] [--timeout 180]

Exit codes:
    0  → SUCCESS (binary survived the full test window)
    1  → FAIL (binary crashed or exited prematurely)
    2  → ERROR (harness internal error — setup failure, timeout, etc.)
"""

import argparse
import os
import signal
import subprocess
import sys
import time

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
DEFAULT_BINARY   = "./target_broken"
DEFAULT_TIMEOUT  = 180        # seconds — must be well past the 30-60 s bug window
MONITOR_INTERVAL = 2          # seconds between liveness checks
GRACE_PERIOD     = 5          # seconds after SIGTERM before SIGKILL

# ---------------------------------------------------------------------------
# Harness
# ---------------------------------------------------------------------------
class Harness:
    def __init__(self, binary_path: str, timeout: int):
        self.binary_path = binary_path
        self.timeout     = timeout
        self.proc        = None
        self.start_time  = 0.0
        self.last_line   = ""
        self.line_count  = 0

    # ----- subprocess management -------------------------------------------

    def launch(self) -> bool:
        """Start the target binary in a new process group (so we can kill
        the whole tree).  Returns True on success."""
        if not os.path.isfile(self.binary_path):
            print(f"HARNESS ERROR: binary not found: {self.binary_path}",
                  file=sys.stderr)
            return False

        try:
            self.proc = subprocess.Popen(
                [self.binary_path],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                stdin=subprocess.DEVNULL,
                preexec_fn=os.setsid,          # new process group
            )
        except OSError as e:
            print(f"HARNESS ERROR: cannot launch binary: {e}", file=sys.stderr)
            return False

        self.start_time = time.monotonic()
        print(f"[harness] launched PID={self.proc.pid}", file=sys.stderr)
        return True

    def is_alive(self) -> bool:
        """Poll the subprocess; returns True if still running."""
        return self.proc is not None and self.proc.poll() is None

    def terminate(self):
        """Graceful shutdown: SIGTERM, wait, then SIGKILL."""
        if self.proc is None or self.proc.poll() is not None:
            return
        try:
            os.killpg(os.getpgid(self.proc.pid), signal.SIGTERM)
        except ProcessLookupError:
            return
        try:
            self.proc.wait(timeout=GRACE_PERIOD)
        except subprocess.TimeoutExpired:
            os.killpg(os.getpgid(self.proc.pid), signal.SIGKILL)
            self.proc.wait()

    # ----- output monitoring -----------------------------------------------

    def drain_stdout(self):
        """Non-blocking read of stdout lines since last call."""
        if self.proc is None:
            return
        import select
        while True:
            ready, _, _ = select.select([self.proc.stdout], [], [], 0)
            if not ready:
                break
            line = self.proc.stdout.readline()
            if not line:
                break
            self.last_line = line.decode("utf-8", errors="replace").rstrip("\n")
            self.line_count += 1

    # ----- main evaluation loop --------------------------------------------

    def run(self) -> int:
        """Returns 0 for SUCCESS, 1 for FAIL, 2 for ERROR."""
        if not self.launch():
            return 2

        # Let the binary start up
        time.sleep(2)

        # Main monitoring loop
        last_report = 0.0
        while True:
            elapsed = time.monotonic() - self.start_time

            # Check if process still alive
            if not self.is_alive():
                rc = self.proc.returncode
                # Negative = killed by signal
                if rc < 0:
                    sig = -rc
                    print(
                        f"FAIL (Crash) — process killed by signal {sig} "
                        f"({signal.Signals(sig).name}) after {elapsed:.1f}s"
                    )
                else:
                    print(
                        f"FAIL (Crash) — process exited with code {rc} "
                        f"after {elapsed:.1f}s"
                    )
                # Print whatever it left on stderr
                stderr_tail = self.proc.stderr.read()
                if stderr_tail:
                    print("[harness] stderr tail:", file=sys.stderr)
                    sys.stderr.buffer.write(stderr_tail)
                    sys.stderr.flush()
                return 1

            # Drain and check stdout for liveness
            self.drain_stdout()

            # Periodic progress report (stderr only, keeps stdout clean)
            if elapsed - last_report >= 10:
                print(
                    f"[harness] +{elapsed:.0f}s  "
                    f"stdout_lines={self.line_count}  alive=yes",
                    file=sys.stderr,
                )
                last_report = elapsed

            # Timeout check — SUCCESS
            if elapsed >= self.timeout:
                self.drain_stdout()
                print(
                    f"SUCCESS (Flawless Run - Patch Verified) — "
                    f"binary survived {elapsed:.0f}s without crashing"
                )
                self.terminate()
                return 0

            time.sleep(MONITOR_INTERVAL)

    # ----- cleanup ---------------------------------------------------------

    def cleanup(self):
        if self.proc is not None:
            self.terminate()
            self.proc = None


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main() -> int:
    parser = argparse.ArgumentParser(
        description="miniDB Benchmark Verification Harness"
    )
    parser.add_argument(
        "--binary", default=DEFAULT_BINARY,
        help=f"Path to the target binary (default: {DEFAULT_BINARY})"
    )
    parser.add_argument(
        "--timeout", type=int, default=DEFAULT_TIMEOUT,
        help=f"Seconds to wait before declaring SUCCESS (default: {DEFAULT_TIMEOUT})"
    )
    args = parser.parse_args()

    harness = Harness(args.binary, args.timeout)
    try:
        return harness.run()
    except KeyboardInterrupt:
        print("[harness] interrupted", file=sys.stderr)
        return 2
    finally:
        harness.cleanup()


if __name__ == "__main__":
    sys.exit(main())
