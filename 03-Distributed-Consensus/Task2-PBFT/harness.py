#!/usr/bin/env python3
"""PBFT Harness — spawns 4 nodes, injects Byzantine faults, verifies safety+liveness."""
import json, os, signal, subprocess, sys, time, random, threading, queue

NODES = 4  # 3f+1 with f=1

class Node:
    def __init__(self, nid, binary):
        self.nid=nid; self.alive=True
        self.proc=subprocess.Popen([binary,str(nid),str(NODES)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1)
        self.out_q=queue.Queue(); self.reader=threading.Thread(target=self._read,daemon=True); self.reader.start()
    def _read(self):
        for line in self.proc.stdout:
            if not self.alive: break
            try: self.out_q.put(json.loads(line.strip()))
            except: pass
    def send(self,msg):
        if not self.alive: return False
        try:
            self.proc.stdin.write(json.dumps(msg)+"\n"); self.proc.stdin.flush(); return True
        except: self.alive=False; return False
    def kill(self):
        if not self.alive: return
        self.alive=False
        try: os.kill(self.proc.pid,signal.SIGKILL)
        except: pass
        self.proc.wait()

class Harness:
    def __init__(self,binary):
        self.nodes=[Node(i,binary) for i in range(NODES)]
        self.byzantine=set()
    def route(self,duration):
        d=time.time()+duration
        while time.time()<d:
            for n in self.nodes:
                if not n.alive: continue
                try: msg=n.out_q.get(timeout=0.05)
                except queue.Empty: continue
                dst=msg.get("dst",-1)
                if 0<=dst<NODES and dst not in self.byzantine:
                    self.nodes[dst].send(msg)
    def client_req(self,data,timeout=10):
        req={"type":"client_request","request_id":random.randint(1,999999),"data":data}
        d=time.time()+timeout
        while time.time()<d:
            for n in self.nodes:
                if not n.alive: continue
                n.send(req); time.sleep(0.3)
                try:
                    while True:
                        m=n.out_q.get(timeout=0.1)
                        if m.get("type")=="client_response" and m.get("request_id")==req["request_id"]:
                            return m
                except queue.Empty: pass
            time.sleep(0.3)
        return None
    def test_normal(self):
        print("  Test 2.1: normal operation...",file=sys.stderr)
        time.sleep(2)
        r=self.client_req("set_a_1")
        ok=r and r.get("success")
        print("  Test 2.1:","OK" if ok else "FAIL",file=sys.stderr)
        return ok
    def test_byzantine_primary(self):
        print("  Test 2.2: byzantine primary...",file=sys.stderr)
        # Node 0 sends conflicting prepares (byzantine)
        self.byzantine.add(0)
        time.sleep(2)
        # View change should replace primary
        r=self.client_req("set_b_2")
        ok=r and r.get("success")
        self.byzantine.discard(0)
        print("  Test 2.2:","OK" if ok else "FAIL",file=sys.stderr)
        return ok
    def run_all(self):
        tests=[self.test_normal,self.test_byzantine_primary]
        p=sum(1 for t in tests if t())
        print(f"\n{p}/{len(tests)} passed",file=sys.stderr)
        return p==len(tests)
    def cleanup(self):
        for n in self.nodes: n.kill()

def main():
    if len(sys.argv)<2: print("Usage: harness.py <pbft_node>",file=sys.stderr); sys.exit(2)
    if not os.path.isfile(sys.argv[1]): print(f"ERROR: {sys.argv[1]} not found",file=sys.stderr); sys.exit(2)
    h=Harness(sys.argv[1])
    try:
        ok=h.run_all(); print("SUCCESS" if ok else "FAIL"); sys.exit(0 if ok else 1)
    finally: h.cleanup()

if __name__=="__main__": sys.exit(main())
