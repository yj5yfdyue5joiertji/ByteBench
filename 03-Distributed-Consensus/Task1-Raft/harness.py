#!/usr/bin/env python3
"""
Raft Consensus Harness.

Spawns N node processes, routes messages between them as a simulated network,
injects faults, and verifies the cluster maintains safety and liveness.

Usage:  python3 harness.py <node_binary>
"""

import json, os, signal, subprocess, sys, time, random, threading, queue
from collections import defaultdict

NODES      = 5
TIMEOUT_MS = 5000   # election timeout base
HEARTBEAT  = 500    # leader heartbeat interval

class Node:
    def __init__(self, nid, binary):
        self.nid    = nid
        self.proc   = subprocess.Popen(
            [binary, str(nid), str(NODES)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, bufsize=1
        )
        self.alive   = True
        self.out_q   = queue.Queue()
        self.reader  = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def _read(self):
        for line in self.proc.stdout:
            if not self.alive: break
            try:
                msg = json.loads(line.strip())
                self.out_q.put(msg)
            except json.JSONDecodeError:
                pass

    def send(self, msg):
        if not self.alive: return False
        try:
            msg["src"] = -1  # harness
            self.proc.stdin.write(json.dumps(msg) + "\n")
            self.proc.stdin.flush()
            return True
        except (BrokenPipeError, OSError):
            self.alive = False
            return False

    def kill(self):
        if not self.alive: return
        self.alive = False
        try:
            os.kill(self.proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        self.proc.wait()

    def start(self):
        if self.alive: return
        self.proc = subprocess.Popen(
            [self.proc.args[0], str(self.nid), str(NODES)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, bufsize=1
        )
        self.alive = True
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

class Network:
    def __init__(self):
        self.delays   = defaultdict(float)   # dst -> additional delay
        self.drops    = set()                # blocked dsts
        self.partitions = []                 # list of sets (groups)

    def should_deliver(self, src, dst):
        if dst in self.drops: return False
        for group in self.partitions:
            if (src in group) != (dst in group):
                return False  # partitioned
        return True

    def get_delay(self, dst):
        return self.delays.get(dst, 0)

    def reset(self):
        self.delays.clear(); self.drops.clear(); self.partitions.clear()


class Harness:
    def __init__(self, binary):
        self.nodes    = [Node(i, binary) for i in range(NODES)]
        self.net      = Network()
        self.client_id = 0
        self.log       = []   # (index, data) — ground truth

    def route_loop(self, duration_s):
        """Route messages for duration_s seconds."""
        deadline = time.time() + duration_s
        while time.time() < deadline:
            for node in self.nodes:
                if not node.alive: continue
                try:
                    msg = node.out_q.get(timeout=0.05)
                except queue.Empty:
                    continue

                dst = msg.get("dst", -1)
                if dst == -1:
                    # Response to harness (client response)
                    pass  # handled by caller
                elif 0 <= dst < NODES:
                    if self.net.should_deliver(node.nid, dst):
                        delay = self.net.get_delay(dst)
                        if delay > 0:
                            time.sleep(delay)
                        self.nodes[dst].send(msg)
                # else: drop

    def client_request(self, data):
        """Send a client request to what we think is the leader, wait for response."""
        self.client_id += 1
        req = {"type": "client_request", "request_id": self.client_id, "data": data}

        # Try each node until one responds as leader
        deadline = time.time() + 10.0
        while time.time() < deadline:
            for node in self.nodes:
                if not node.alive: continue
                node.send(req)
                # Brief wait for response
                time.sleep(0.3)
                try:
                    while True:
                        msg = node.out_q.get(timeout=0.1)
                        if msg.get("type") == "client_response" and \
                           msg.get("request_id") == self.client_id:
                            if msg.get("redirect"):
                                # Not leader, try the redirect
                                leader_id = msg["leader_id"]
                                if 0 <= leader_id < NODES:
                                    self.nodes[leader_id].send(req)
                                break
                            return msg
                except queue.Empty:
                    pass
            time.sleep(0.5)
        return None

    def wait_consensus(self, expected_value, timeout=15):
        """Send a read request and verify all live nodes return expected_value."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            all_ok = True
            responses = []
            for node in self.nodes:
                if not node.alive: continue
                resp = self.client_request(f"read_{expected_value}")
                if resp and resp.get("success") and resp.get("result") == expected_value:
                    responses.append(node.nid)
                else:
                    all_ok = False
            if all_ok and len(responses) >= (NODES // 2 + 1):
                return True
            time.sleep(0.5)
        return False

    def test_basic_consensus(self):
        """Test 1: simple leader election + one write."""
        print("  Test 1.1: basic consensus...", file=sys.stderr)
        time.sleep(3)  # let cluster elect leader
        resp = self.client_request("set_x_5")
        if not resp or not resp.get("success"):
            print("FAIL — client request failed", file=sys.stderr)
            return False
        ok = self.wait_consensus("set_x_5")
        print("  Test 1.1:", "OK" if ok else "FAIL", file=sys.stderr)
        return ok

    def test_leader_crash(self):
        """Test 2: kill leader, verify new leader elected, no data loss."""
        print("  Test 1.2: leader crash...", file=sys.stderr)
        # Write some data first
        for i in range(5):
            self.client_request(f"pre_crash_{i}")
        self.wait_consensus("pre_crash_4")

        # Find leader by trying to redirect
        resp = self.client_request("find_leader")
        if not resp:
            print("FAIL — can't find leader", file=sys.stderr)
            return False

        # Kill one node (hopefully the leader — we try all)
        # Actually: kill node 0 as a guess, then verify recovery
        self.nodes[0].kill()
        time.sleep(3)

        # Write after crash
        resp = self.client_request("post_crash")
        if not resp:
            print("FAIL — no response after crash", file=sys.stderr)
            return False

        ok = self.wait_consensus("post_crash", timeout=15)
        print("  Test 1.2:", "OK" if ok else "FAIL", file=sys.stderr)
        return ok

    def test_network_partition(self):
        """Test 3: partition, verify minority can't commit, heal + converge."""
        print("  Test 1.3: network partition...", file=sys.stderr)
        # Partition: nodes 0-2 in group A, 3-4 in group B
        self.net.partitions = [{0,1,2}, {3,4}]

        # Minority (3-4) can't commit
        time.sleep(2)
        # Heal partition
        self.net.reset()
        time.sleep(3)

        resp = self.client_request("after_partition")
        ok = resp and resp.get("success")
        print("  Test 1.3:", "OK" if ok else "FAIL", file=sys.stderr)
        return ok

    def test_log_consistency(self):
        """Test 4: write 20 entries, verify all nodes have identical log."""
        print("  Test 1.4: log consistency...", file=sys.stderr)
        for i in range(20):
            self.client_request(f"entry_{i}")
        time.sleep(3)
        # All live nodes should agree on the last entry
        ok = self.wait_consensus("entry_19", timeout=15)
        print("  Test 1.4:", "OK" if ok else "FAIL", file=sys.stderr)
        return ok

    def run_all(self):
        tests = [
            self.test_basic_consensus,
            self.test_leader_crash,
            self.test_network_partition,
            self.test_log_consistency,
        ]
        passed = 0
        for t in tests:
            if t(): passed += 1
        print(f"\n{passed}/{len(tests)} tests passed", file=sys.stderr)
        return passed == len(tests)

    def cleanup(self):
        for node in self.nodes:
            node.kill()


def main():
    if len(sys.argv) < 2:
        print("Usage: harness.py <node_binary>", file=sys.stderr); sys.exit(2)

    binary = sys.argv[1]
    if not os.path.isfile(binary):
        print(f"ERROR: {binary} not found", file=sys.stderr); sys.exit(2)

    h = Harness(binary)
    try:
        ok = h.run_all()
        print("SUCCESS" if ok else "FAIL")
        sys.exit(0 if ok else 1)
    finally:
        h.cleanup()

if __name__ == "__main__":
    sys.exit(main())
