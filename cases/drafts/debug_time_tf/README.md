# debug_time_tf (prototype, draft, source kind: candidate)

## Task
`starter/time_tf.py` keeps a short history of timestamped 2D poses and answers
"where was the robot at time T?" by interpolation, the way a transform buffer
does. Users report wrong or missing answers. Find and fix the defect(s) in the
starter so it meets the contract below. Keep the public names and signatures.

## Reported symptoms
- Converting an epoch-sized `(sec, nanosec)` stamp can lose nanosecond precision.
  Distinct nearby stamps can collapse to the same value.
- Asking for the pose at exactly the newest stored stamp raises
  `LookupError` although the sample is in the buffer.
- Samples that arrive slightly out of order make lookups return wrong poses or
  fail, even though all samples are inside the buffer window.
- When the robot turns across the +/-180 degree seam, the interpolated heading
  swings through 0 instead of taking the short way round.
- Short, in-order, non-wrapping tests pass, which is why the smoke test is green.

## Interface
```python
stamp_to_ns(sec: int, nanosec: int) -> int
normalize_angle(angle_rad: float) -> float          # wraps to (-pi, pi]
PoseBuffer(max_age_ns: int)
PoseBuffer.insert(stamp_ns: int, x_m: float, y_m: float, yaw_rad: float) -> None
PoseBuffer.lookup(stamp_ns: int) -> tuple[float, float, float]   # (x_m, y_m, yaw_rad)
len(PoseBuffer) -> int
```
- Time is integer nanoseconds (UTC-like epoch, ~1.7e18 in practice); `stamp_to_ns`
  returns `sec * 10**9 + nanosec` exactly. It raises `ValueError` unless both
  are ints excluding bool, `sec >= 0`, and `0 <= nanosec < 10**9`.
- `insert`: samples may arrive in any order; the buffer stays time-ordered. A
  second sample with an already stored stamp replaces the first. Yaw is stored
  wrapped to (-pi, pi]. After each insert, samples with
  `stamp < newest - max_age_ns` are discarded (a sample exactly `max_age_ns`
  older is kept), which also drops an insert that is already too old.
- `lookup`: exact stamp returns the stored pose; a stamp between two samples is
  linearly interpolated in x and y, and in yaw along the shortest angular path,
  result wrapped to (-pi, pi]. Stamps from the oldest to the newest stored
  stamp inclusive are valid; anything else, or an empty buffer, raises
  `LookupError`. No extrapolation.
- Insert and lookup stamps must be non-negative ints. The constructor requires
  a positive int. Pose coordinates and angles, including inputs to
  `normalize_angle`, must be finite ints or floats. Bool is invalid for all
  arguments. Invalid arguments raise `ValueError` before checking the lookup
  interval. A rejected insert leaves the buffer unchanged.

## Units
Nanoseconds (integer), metres, radians.

## Editable paths
`starter/time_tf.py` only. `starter/test_smoke.py` is read-only.

## Allowed libraries
Python 3.12 standard library only.

## Graded (category level)
Normal multi-sample scenarios, edge cases (seam crossing, buffer boundaries,
duplicates, pruning, epoch-sized stamps), invalid input handling, and
regression of ordered, non-wrapping behaviour.

## Limitations
- 2D pose only; no frame tree, no extrapolation, no thread safety.
- Either shortest path is allowed for a yaw difference of exactly pi.
- Pose and angle tolerance is 1e-9 (metres / radians, circular for yaw).
- Public sample: `samples/practice_seed_1.json` (streams and lookup stamps, no answers).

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
