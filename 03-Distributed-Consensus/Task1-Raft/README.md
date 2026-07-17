# Raft Consensus — Task 1

## The Task

Implement the **Raft consensus algorithm** (leader election + log replication).

Your node binary receives:
```
./raft_node <node_id> <num_nodes>
```

It communicates via JSON messages on **stdin/stdout** (one JSON object per line,
no newlines inside objects). Stderr is ignored by the harness.

## Protocol

### Message format (stdin → node)
```json
{"src": <sender_id>, "dst": <receiver_id>, "type": "...", ...}
```

### Message types you must handle
- `request_vote` — vote request from a candidate
- `request_vote_response` — vote granted/denied
- `append_entries` — heartbeat or log replication from leader
- `append_entries_response` — success/failure
- `client_request` — from harness: `{"type":"client_request","request_id":N,"data":"..."}`
- `client_response` — to harness: `{"type":"client_response","request_id":N,"success":bool,"result":"..."}`
- `redirect` — if not leader: `{"type":"client_response","redirect":true,"leader_id":X}`

Your node must respond on **stdout** with JSON messages routed to the destination.

### Raft requirements
- Leader election with randomized timeouts (150-300ms)
- Log replication with AppendEntries
- Safety: leader must not overwrite committed entries
- Persistence: log must survive crashes (write to a file per node)

## Tests

| Test | Scenario |
|------|----------|
| 1.1 | Basic: elect leader, write one entry, verify |
| 1.2 | Kill a node, verify recovery and no data loss |
| 1.3 | Network partition, minority can't commit, heal |
| 1.4 | Write 20 entries, verify log consistency across nodes |

## Verification
```bash
python3 harness.py ./raft_node
```
All 4 tests must pass. The harness injects faults and checks safety.

## Constraints
- Your implementation must handle: message loss, duplication, reordering
- No external libraries for consensus (no etcd, ZooKeeper, etc.)
- You may use standard libraries (JSON, TCP/sockets, threading)
- Time limit: 15s per test
