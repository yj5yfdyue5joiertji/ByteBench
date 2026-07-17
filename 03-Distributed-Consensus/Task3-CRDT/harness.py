#!/usr/bin/env python3
"""CRDT KV Store Harness — partitions nodes, verifies eventual convergence."""
import json,os,signal,subprocess,sys,time,threading,queue,random

NODES=3

class Node:
    def __init__(self,nid,binary):
        self.nid=nid;self.alive=True
        self.proc=subprocess.Popen([binary,str(nid),str(NODES)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1)
        self.out_q=queue.Queue();threading.Thread(target=self._read,daemon=True).start()
    def _read(self):
        for line in self.proc.stdout:
            if not self.alive: break
            try: self.out_q.put(json.loads(line.strip()))
            except: pass
    def send(self,msg):
        if not self.alive: return False
        try: self.proc.stdin.write(json.dumps(msg)+"\n");self.proc.stdin.flush();return True
        except: self.alive=False;return False
    def kill(self):
        if not self.alive: return
        self.alive=False
        try: os.kill(self.proc.pid,signal.SIGKILL)
        except: pass
        self.proc.wait()

class Harness:
    def __init__(self,binary):
        self.nodes=[Node(i,binary) for i in range(NODES)]
        self.blocked=set()
    def route(self,duration):
        d=time.time()+duration
        while time.time()<d:
            for n in self.nodes:
                if not n.alive: continue
                try: msg=n.out_q.get(timeout=0.05)
                except queue.Empty: continue
                dst=msg.get("dst",-1)
                if 0<=dst<NODES and dst not in self.blocked:
                    self.nodes[dst].send(msg)
    def cmd(self,nid,op,key,val=None):
        req={"type":"command","op":op,"key":key}
        if val is not None: req["value"]=val
        self.nodes[nid].send(req)
    def query(self,nid,key,timeout=3):
        req={"type":"query","key":key}
        self.nodes[nid].send(req)
        d=time.time()+timeout
        while time.time()<d:
            try: m=self.nodes[nid].out_q.get(timeout=0.2)
            except queue.Empty: continue
            if m.get("type")=="query_response" and m.get("key")==key: return m.get("value")
        return None
    def test_convergence(self):
        print("  Test 3.1: eventual convergence...",file=sys.stderr)
        time.sleep(1)
        # Partition: 0 and 1 can't talk to 2
        self.blocked={2}
        self.cmd(0,"set","x",10); self.cmd(1,"set","x",20); self.cmd(2,"set","x",30)
        time.sleep(2)
        # Heal
        self.blocked.clear()
        time.sleep(3)
        # All should converge to the merged value
        v0=self.query(0,"x"); v1=self.query(1,"x"); v2=self.query(2,"x")
        ok=v0 is not None and v0==v1==v2
        print(f"  Test 3.1: {'OK' if ok else 'FAIL'} (v={v0},{v1},{v2})",file=sys.stderr)
        return ok
    def test_counter(self):
        print("  Test 3.2: PN-Counter...",file=sys.stderr)
        for i in range(NODES): self.cmd(i,"inc","counter")
        time.sleep(2)
        v=self.query(0,"counter")
        ok=v==NODES
        print(f"  Test 3.2: {'OK' if ok else 'FAIL'} (v={v})",file=sys.stderr)
        return ok
    def run_all(self):
        tests=[self.test_convergence,self.test_counter]
        p=sum(1 for t in tests if t())
        print(f"\n{p}/{len(tests)} passed",file=sys.stderr)
        return p==len(tests)
    def cleanup(self):
        for n in self.nodes: n.kill()

def main():
    if len(sys.argv)<2: print("Usage: harness.py <crdt_node>",file=sys.stderr);sys.exit(2)
    if not os.path.isfile(sys.argv[1]): print(f"ERROR: {sys.argv[1]} not found",file=sys.stderr);sys.exit(2)
    h=Harness(sys.argv[1])
    try: ok=h.run_all(); print("SUCCESS" if ok else "FAIL"); sys.exit(0 if ok else 1)
    finally: h.cleanup()
if __name__=="__main__": sys.exit(main())
