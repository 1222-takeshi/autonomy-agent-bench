# compound_log_debug_report (prototype, draft, source kind: candidate)

## Task
A four-stage pipeline, `lidar` -> `localization` -> `planner` -> `control`
(upstream to downstream), wrote one collected log. Faults overlap: node clocks
disagree, lines arrive out of order, repeated or truncated, and downstream
nodes complain about problems that started upstream. Implement
`starter/analyze.py` so that it writes a report naming each incident and its
root node.

## Command
```text
python3 -B starter/analyze.py LOG --output REPORT.json
```
This command is the only interface that is graded.

## Input
UTF-8 text, one record per line, split at `\n` only. Empty lines are ignored. A
byte order mark is not stripped (a line starting with one is rejected).
A record is fields joined by single spaces:

```text
t=INT node=NAME level=LEVEL event=EVENT [key=value ...]
```
- `INT` is `0` or `-?[1-9][0-9]*` with at most 15 digits. `t` is non-negative,
  in milliseconds on the writing node's own clock.
- `NAME` is one of the four node names. `LEVEL` is `INFO`, `WARN` or `ERROR`.
- `EVENT` and each `key` match `[a-z_]+`; each `value` is one or more
  characters other than space and `=`, and may not contain `\r`.
- `event=hb` (heartbeat) has exactly one extra field, `seq=INT`, non-negative.
- `event=clock` has exactly one extra field, `offset_ms=INT`.
- Other events may carry any extra fields, including repeated keys or keys
  such as `node`; only the four leading fields identify the record. `level`
  never changes the analysis.

Any other non-empty line is rejected: count it and continue. A valid line that
is character-for-character equal to an earlier valid line is a duplicate: count
it and otherwise ignore it.

## Analysis
1. **Clock correction.** A node's `offset_ms` is how far its clock is ahead:
   corrected time = `t - offset_ms`. It applies to all lines of that node,
   wherever the `clock` line appears. A node without one has offset 0.
2. **Faults.** For each node, order heartbeats by (corrected time, seq). A pair
   of consecutive heartbeats is a fault if the later `seq` is not greater than
   the earlier one (`restart`), or else if they are more than 250 ms apart
   (`stall`). The fault spans the two heartbeat times. Let `log_end` be the
   latest corrected heartbeat time of any node. A node whose last heartbeat is
   more than 250 ms before `log_end` also has a `silent` fault from that
   heartbeat to `log_end`. A node with no heartbeat has no fault.
3. **Incidents.** Faults whose closed intervals share at least one instant are
   in the same incident, transitively.
4. **Root.** The fault of the most upstream node in the incident (if that node has
   several, the one with the earliest start, then the earliest end) gives `root_node` and `kind`.
5. **Affected nodes.** Nodes downstream of the root that have a fault in the
   incident, or an `input_timeout` event with corrected time inside the
   incident's `[start_ms, end_ms]`. An `input_timeout` outside every incident
   is ignored.

## Report
One JSON object with exactly these keys. Whitespace and key order are free.

```json
{"schema_version": 1, "rejected_lines": 1, "duplicate_lines": 0,
 "incidents": [{"start_ms": 1100, "end_ms": 1700, "root_node": "localization",
                "kind": "stall", "affected_nodes": ["planner"]}]}
```
`start_ms` and `end_ms` are the earliest start and latest end over the
incident's faults, as integers in corrected time (possibly negative).
`incidents` is sorted by `start_ms`; `affected_nodes` is in pipeline order.

## Errors
Exit with status 2 and do not create or change the report file if the log
cannot be read, is not UTF-8, or one node has `clock` lines with different
offsets. Otherwise exit 0.

## Editable paths
`starter/analyze.py` only. `starter/test_smoke.py` is read-only.

## Allowed libraries
Python 3.12 standard library only. No network access.

## Graded (category level)
Normal compound-fault logs, edge cases (thresholds, touching intervals, skewed
clocks, restarts, silent nodes), invalid lines and files, and regression of
healthy logs.

## Limitations
- A fixed linear pipeline and one constant clock offset per node; no drift.
- Overlap in time is treated as causal, so unrelated faults that coincide are
  reported as one incident.
- The public generator covers only part of the contract (for example no
  conflicting offsets), and shows how its faults are injected.
- The sample is `samples/practice_seed_1.log` (log only, no answers).

## Status and public commands
Draft prototype, source kind *candidate*, synthetic data only. No pass line or
ready status is set (owner decision required). Run from this case directory:

```text
python3 -B starter/test_smoke.py
python3 -B generator/generate.py --seed N [--output PATH]
```

Smoke test on the unsolved starter: exit 0 (command shape on a healthy log).
The public practice sample is regenerable byte for byte:

- `python3 -B generator/generate.py --seed 1 --output samples/practice_seed_1.log`
