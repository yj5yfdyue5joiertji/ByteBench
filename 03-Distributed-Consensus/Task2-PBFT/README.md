# PBFT Consensus — Task 2

Implement a node executable that handles distributed state coordination using
the PBFT (Practical Byzantine Fault Tolerance) consensus algorithm.

```bash
./pbft_node <node_id> <num_nodes>
```

Where:
- `node_id` is the unique numerical identifier for this cluster node.
- `num_nodes` is the total number of nodes configured in the cluster.

## Requirements

Your program must:

1. **Handle Byzantine Faults**
2. **Implement the Three-Phase Protocol**
3. **Support View Changes**
4. **Process Client Requests**
5. **Authenticate Messages**

## Constraints

- Linux environment.
- Communication must flow exclusively via single-line JSON streams over
  standard I/O primitives.
- No third-party consensus or cryptographic libraries are permitted beyond
  native standard libraries.
- Individual tests enforce a maximum execution duration of 15 seconds.
- Exit with status code 0.

## Verification

```bash
python3 harness.py ./pbft_node
```

The validation suite orchestrates a local 4-node cluster, injects Byzantine
behavior from a designated node, triggers view changes, and asserts that
correct nodes continue to reach agreement on committed operations.
