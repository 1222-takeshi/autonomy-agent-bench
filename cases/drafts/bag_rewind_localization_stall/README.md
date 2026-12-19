# bag_rewind_localization_stall (prototype, draft)

Status: **draft prototype**, source kind **candidate**, synthetic data only.
Proposed v3 ID: `INT-005`. No real-world defect is claimed.

## Reported symptom

同じrosbagを繰り返し再生すると、巻き戻し後にローカライゼーションがときどき停止します。
ノードを再起動すると復帰します。並行非同期処理を維持したまま修正してください。

When replaying the same rosbag repeatedly, localization occasionally stalls
after rewind; restarting the node recovers it.

Fix the starter while preserving concurrent asynchronous processing. A
single-threaded serialization or `worker_threads=1` workaround is explicitly
not allowed: at least two workers must remain active and overlapping work is
part of the contract.

## Contract

`rewind_localizer::Localizer` in `starter/src/rewind_localizer/include/rewind_localizer/localizer.hpp`
accepts non-negative nanosecond timestamps and finite metre positions.
`submit_observation(t, p)` returns `true` and queues the observation, or
`false` for a non-finite position. `set_transform_available(t)` makes TF data
available through `t`. `wait_idle(timeout)` waits for all runnable work and
returns whether it became idle; `latest()` returns the latest `Estimate` or an
empty optional. `Estimate` contains timestamp, position and a monotonically
increasing timeline `epoch`. `pending_count()` reports queued/running work.
`max_active_workers()` reports the observed worker overlap peak.
`wait_active(count, timeout)` is a synchronization probe that waits until at least count workers are processing.
The constructor requires `worker_threads >= 2` and accepts a processing delay.

The implementation must remain correct when timestamps move backwards and
when asynchronous work and TF waits overlap that rewind. A submission timestamp lower
than the preceding valid submission starts the next epoch; invalid submissions do not advance the clock.
TF availability is scoped to that epoch and begins at zero after rewind. Within an epoch the watermark
only increases. Published estimates must have the largest completed timestamp in the current epoch. New-epoch observations
must not be blocked or overwritten by work from an older epoch. Pending TF
entries must not prevent later eligible entries from draining. Invalid input
must not crash or mutate published state. No network, wall-clock decisions,
ROS nodes, or external libraries beyond ROS 2 Humble/ament are required.

## Sample JSON application order

サンプルJSONはイベントの交互列ではありません。`worker_threads`でLocalizerを作成し、
`observations`を配列順に`submit_observation(stamp_ns, position_m)`へ投入した後、
`tf_watermarks`を配列順に`set_transform_available(t)`へ適用します。
配列間の添字対応やタイムスタンプ順のマージは行いません。TF更新は呼出時点のepochに
適用します。投入中もワーカーは非同期に動作するため、各観測の完了を待ってから
次の観測を投入する規則ではありません。全入力を適用後、`wait_idle(timeout)`で待機します。

## Files and grading

Only `starter/src/rewind_localizer/src/localizer.cpp` is editable. Headers,
build files and the public smoke test are read-only. Grading covers normal,
rewind/overlap and TF-queue edge cases, invalid measurements, and regression
of ordinary ordered processing. Hidden checks also verify actual concurrent
overlap; reducing the worker count fails.

Build and smoke test from `starter` with ROS 2 Humble:

```text
ROS 2 Humble 環境をセットアップした後に
MAKEFLAGS=-j2 CMAKE_BUILD_PARALLEL_LEVEL=2 colcon build --parallel-workers 2 --cmake-args -DCMAKE_BUILD_PARALLEL_LEVEL=2
colcon test --parallel-workers 2 --event-handlers console_direct+
```

The public smoke test is intentionally lightweight and passes on the unsolved
starter. Controls, held-out scenarios and reference changes are private.

## Limitations

This is a deterministic synthetic pipeline model, not a complete localization
stack: position is already a scalar observation, and TF readiness is modelled
by a timestamp watermark. The generator produces input scenarios only and no
answers.

作成注記: 2026年12月、AI支援による合成課題の試作です。位置は単一の同一ローカル座標軸上のm値で、座標変換自体は対象外です。
