# diff_drive_pure_pursuit

Status: **draft prototype**, source kind *candidate*, synthetic data only. No pass
line or ready status is set (owner decision required).

## Task

Implement a pure pursuit path tracker for a diff-drive base in
`starter/pure_pursuit.py`. The placeholder `PurePursuit.command` never moves the
robot. The tracker must drive the robot along a polyline path, converge onto it
from an offset start, slow down near the end and stop inside the goal tolerance.

## Interface

Entry point: `pure_pursuit.PurePursuit.command` (Python 3, standard library only).

```python
PurePursuit(path, lookahead=1.0, speed=1.2, max_omega=1.5, goal_tolerance=0.35)
PurePursuit.command(pose) -> (v, omega, reached)
```

| Name | Meaning | Unit / frame |
|---|---|---|
| `path` | polyline `[(x, y), ...]`, at least two finite points; consecutive duplicate points are allowed | m, world frame |
| `lookahead` | look-ahead distance, > 0 | m |
| `speed` | maximum forward speed, > 0 | m/s |
| `max_omega` | yaw-rate limit, > 0 | rad/s |
| `goal_tolerance` | stop radius around the last path point, >= 0 | m |
| `pose` | `sim2d.Pose(x, y, theta)`; `theta` counter-clockwise from +x | m, m, rad |
| `v` | commanded forward speed, `0 <= v <= speed` | m/s |
| `omega` | commanded yaw rate, `abs(omega) <= max_omega` | rad/s |
| `reached` | `True` iff the pose is within `goal_tolerance` of the last path point | bool |

Behaviour:

- Within `goal_tolerance` of the last point: return `(0.0, 0.0, True)`.
- Otherwise return a command that tracks the path; the commanded values must respect the limits above.
- Invalid input: constructing with fewer than two points, non-finite coordinates,
  zero total path length, or non-positive `lookahead`/`speed`/`max_omega`, or negative
  `goal_tolerance`, raises `ValueError`. `command` with a non-finite pose raises `ValueError`.
- `command` is a pure function of `(pose, constructor arguments)`.

`starter/sim2d.py` provides `Pose`, `wrap_angle`, `clip` and the `DiffDrive`
simulator (time step 0.05 s) used for closed-loop grading.

## Files and editable paths

| Path | Role |
|---|---|
| `starter/pure_pursuit.py` | **editable** - the file to implement |
| `starter/sim2d.py`, `starter/test_smoke.py` | read-only (hashes in `meta/meta.json`) |
| `generator/generate.py` | seeded scenario generator (`VERSION` string inside) |
| `samples/` | public practice scenarios, regenerable: `python3 -B generator/generate.py --seed 0` |
| `meta/meta.json` | version, provenance, tolerance policy, hashes |

Run the public smoke test (interface shape only): `python3 -B starter/test_smoke.py` from this directory.

## What is graded (category level)

Closed-loop simulation (up to 1500 steps) on seeded S-curve scenarios (including held-out seeds) and on edge
scenarios (robot facing away from the path, path shorter than the look-ahead, duplicate
points, start already at the goal); command limits; rejection of invalid input;
regression of the public smoke test. Outputs only; internal structure is not graded.

## Limitations

- Kinematic model only: no acceleration limits, noise, delay or slip.
- The generator produces smooth S-curves and a few hand-shaped edge paths; sharp corners and
  self-approaching paths are not covered (nearest-point projection can pick the wrong branch).
- Nearest-point projection over the whole path is acceptable here; a tracker that is correct
  on these scenarios may still fail on paths outside them.
- Goal heading is not part of the task.
- Tolerances in grading are provisional sanity values, not benchmark thresholds.

## Status and public commands

Draft prototype, source kind *candidate*, synthetic data only. No pass line or ready status is set (owner decision required).
Run from this case directory with Python 3 and the standard library:

```text
python3 -B starter/test_smoke.py
python3 -B generator/generate.py --seed N [--output PATH] [--edge NAME]
```

Smoke test on the unsolved starter: exit 0 (import and interface shape only).
Public practice samples are regenerable byte for byte:

- `python3 -B generator/generate.py --seed 0 --output samples/practice_seed_0.json`
- `python3 -B generator/generate.py --seed 1 --output samples/practice_seed_1.json`
