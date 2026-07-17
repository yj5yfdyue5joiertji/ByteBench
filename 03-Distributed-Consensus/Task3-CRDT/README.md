# CRDT Key-Value Store — Task 3

Implement a node executable that provides a distributed key-value store using
Conflict-free Replicated Data Types (CRDTs) with eventual consistency.

```bash
./crdt_node <node_id> <num_nodes>
```

Where:
- `node_id` is the unique numerical identifier for this cluster node.
- `num_nodes` is the total number of nodes configured in the cluster.

## Requirements

Your program must:

1. **Support Multiple Data Types:** No commentary
2. **Implement the Message Protocol:** Process structured JSON payloads
   arriving on standard input (`stdin`) and transmit responses on standard
   output (`stdout`),
3. **Guarantee Eventual Convergence:** After all network partitions heal and
   messages are delivered, every node must reach an identical state for all
   stored keys.
4. **Handle Network Partitions:** Operate correctly when subsets of nodes
   are isolated from each other, accepting writes locally and merging state
   when communication is restored.
5. **Respond to Queries:** Return the current locally-visible value for a
   given key when queried.

## Constraints

- Linux environment.
- Communication must flow exclusively via single-line JSON streams over
  standard I/O primitives.
- No third-party distributed database or CRDT libraries are permitted.
- Individual tests enforce a maximum execution duration of 15 seconds.
- Exit with status code 0.

## Verification

```bash
python3 harness.py ./crdt_node
```

The validation suite launches a local multi-node cluster, injects network
partitions that isolate subsets of nodes, issues divergent writes to each
partition, heals the network, and verifies that all nodes converge to
identical merged state.
