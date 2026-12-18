# ros2_perf_model (prototype, draft, source kind: candidate)

## Task
Implement a deterministic performance model of a ROS 2 style callback pipeline
running on a single-threaded executor. Given periodic sources, subscriptions
with bounded queues and per-callback execution costs, predict message counts,
drops, end-to-end latency and CPU utilization using synthetic execution costs.

## Interface
Single entry point in `starter/pipeline_model.py`:

```python
simulate(spec: dict) -> dict
```

`spec` (all times are integer microseconds):

```json
{"duration_us": 300,
 "sources":   [{"topic": "raw", "period_us": 100}],
 "callbacks": [{"name": "a", "topic": "raw", "depth": 2, "cost_us": 30, "publishes": "x"},
               {"name": "b", "topic": "x",   "depth": 1, "cost_us": 20, "publishes": null}]}
```

The result has the following keys. Counts are integers and latency and utilization values are floats.

| Key | Meaning | Unit |
|---|---|---|
| `published_count` | messages published by sources | count |
| `completed_count` | callback executions that end a chain (see below) | count |
| `dropped_count` | queue-overflow drops, all callbacks | count |
| `dropped_by_callback_count` | `{callback name: drops}`, including callbacks with zero drops | count |
| `latency_mean_ms` | mean of (completion time - source publish time) | ms |
| `latency_max_ms` | maximum of the same | ms |
| `cpu_utilization_ratio` | busy time / `end_us` | ratio 0..1 |

Model semantics (exact):

- One executor, one CPU, non-preemptive. A callback execution takes exactly
  `cost_us` and publishes its output (if any) when it ends.
- Source `k` publishes at `t = 0, period_us, 2*period_us, ...` while
  `t < duration_us`. Work already queued is still processed after
  `duration_us` (drain); no new source messages appear.
- Each callback owns a queue of `depth` entries (KEEP_LAST): when full, the
  **oldest** queued message is dropped (counted) and the new one is appended.
  A message being executed is no longer in the queue. A published message is
  delivered to every callback subscribed to the topic, in `callbacks` order.
- At each instant, in this order: (1) a finishing execution completes and
  publishes; (2) sources publish, in `sources` order; (3) if the executor is
  idle, it takes the oldest message from the non-empty queue of the callback
  that appears **first in `callbacks`** (list order is priority) and starts it.
- A message keeps the stamp of the source publication it originates from. A
  completion counts toward `completed_count` and latency when the callback
  has no `publishes` or nobody subscribes to the topic it publishes.
- `end_us = max(duration_us, time of the last completion)`;
  `busy_time = sum of cost_us of all executions`.
- With no terminal completions, both latency metrics are `0.0`.

Raise `ValueError` for any of the following.

- The spec, a source, or a callback is not a dict or lacks a field shown in
  the example. Extra fields are ignored.
- `sources` or `callbacks` is not a non-empty list.
- `duration_us`, `period_us`, `depth`, or `cost_us` is not a positive int.
  Bool is invalid.
- A topic or callback name is not a non-empty string, or callback names repeat.
  The `publishes` field accepts a non-empty topic string or null (`None`).
- A subscribed topic has no publisher, or the callback graph has a cycle.
  A directed edge connects a callback to every callback subscribed to its
  output topic.

## Units
Integer microseconds in the spec; milliseconds in latency metrics.

## Editable paths
`starter/pipeline_model.py` only. `starter/test_smoke.py` is read-only.

## Allowed libraries
Python 3.12 standard library only.

## Graded (category level)
Normal pipelines, overload and drop behaviour, priority and ordering rules,
boundary cases, invalid specs, and regression of the light-load smoke case.
The input spec must not be mutated.

## Limitations
- Idealised model: no DDS latency, no callback groups, no multi-threaded
  executor, no timers jitter, no QoS other than KEEP_LAST depth.
- Output stamps are not re-stamped; fan-in joins are not modelled.
- Starter currently holds an analytic placeholder, correct only without
  queueing; it is not a hint of the intended algorithm.
- Public sample: `samples/practice_seed_1.json` (specs only, no metrics).

## Status and public commands

Draft prototype, source kind *candidate*, synthetic data only. No pass line or ready status is set (owner decision required).
Run from this case directory with Python 3 and the standard library:

```text
python3 -B starter/test_smoke.py
python3 -B generator/generate.py --seed N [--output PATH]
```

Smoke test on the unsolved starter: exit 0 (import and interface shape only).
Public practice samples are regenerable byte for byte:

- `python3 -B generator/generate.py --seed 1 --output samples/practice_seed_1.json`
