# stanley_control

Status: **draft prototype**, source kind *candidate*, synthetic data only. No pass
line or ready status is set (owner decision required).

## Task

Implement a Stanley path tracker for a bicycle-model vehicle in
`starter/stanley.py`. The placeholder `StanleyController.command` never moves the
vehicle. The controller must follow a polyline path, converge onto it from an
offset or misaligned start and bring the rear axle inside the goal tolerance.

## Interface

Entry point: `stanley.StanleyController.command` (Python 3, standard library only).

```python
StanleyController(path, wheelbase=2.6, gain=1.0, softening=0.5, speed=2.0,
                  max_steer=0.55, goal_tolerance=0.35)
StanleyController.command(pose, current_speed) -> (speed, steer, reached)
```

| Name | Meaning | Unit / frame |
|---|---|---|
| `path` | polyline `[(x, y), ...]`; consecutive duplicate points are allowed | m, world frame |
| `wheelbase` | rear axle to front axle, > 0 | m |
| `gain` | cross-track gain `k`, > 0 | 1/s |
| `softening` | low-speed softening `k_s`, > 0 | m/s |
| `speed` (argument) | target forward speed, > 0 | m/s |
| `max_steer` | steering limit, `0 < max_steer < pi/2` | rad |
| `goal_tolerance` | radius around the last path point, >= 0 | m |
| `pose` | `sim2d.Pose(x, y, theta)` of the **rear** axle; `theta` counter-clockwise from +x | m, m, rad |
| `current_speed` | measured forward speed, >= 0 | m/s |
| `steer` | front steering angle, positive to the left, `abs(steer) <= max_steer` | rad |
| `reached` | whether the rear axle is within `goal_tolerance` of the last path point | bool |

## Control law

1. If the rear axle is within `goal_tolerance` (inclusive) of the last path
   point, return `(0.0, 0.0, True)`.
2. Front axle: `front = (x + wheelbase*cos(theta), y + wheelbase*sin(theta))`.
3. Find the point `q` of the polyline nearest to `front`, searching every segment
   of non-zero length (projection clamped to the segment ends). On a tie take the
   earlier segment. `psi` is the direction of that segment.
4. Signed cross-track error: `e = dot(q - front, (-sin(psi), cos(psi)))`, positive
   when the path is to the left. Past either end of the path only this lateral
   component counts.
5. `delta = wrap(psi - theta) + atan2(gain * e, softening + current_speed)`, with
   `wrap` mapping to `[-pi, pi)`.
6. Return `(speed, clip(delta, -max_steer, max_steer), False)`.

`command` depends only on its arguments and the constructor arguments. The
controller does not model the steering-rate limit; the simulator applies it.

Invalid input raises `ValueError`: fewer than two points, non-finite coordinates,
zero total path length, a constructor number that is non-finite or outside the
range above, a non-finite pose, or a negative or non-finite `current_speed`.
Values of the wrong type are not graded.

## Simulator

`starter/sim2d.py` provides `Pose`, `wrap_angle`, `clip` and the `Bicycle`
simulator used for closed-loop grading: rear-axle kinematic bicycle, step 0.05 s,
speed limited to `[0, 3.0]` m/s, steering to 0.55 rad and 1.2 rad/s.

## Files and editable paths

| Path | Role |
|---|---|
| `starter/stanley.py` | **editable** - the file to implement |
| `starter/sim2d.py`, `starter/test_smoke.py` | read-only (hashes in `meta/meta.json`) |
| `generator/generate.py` | seeded scenario generator (`VERSION` string inside) |
| `samples/` | public practice scenarios (seeds 0 and 1) |
| `meta/meta.json` | version, provenance, tolerance policy, hashes |

## What is graded (category level)

Single-step commands against the control law; closed-loop simulation on seeded
S-curve scenarios (including held-out seeds) and on edge scenarios (large heading
error, path shorter than the wheelbase, duplicate points, start at the goal);
command limits; rejection of invalid input; the public smoke test.

## Limitations

- Kinematic model only: no tyre slip, acceleration limits, noise or delay.
- Smooth, gentle curves only; sharp corners and self-approaching paths are not
  covered (the global nearest-point search can pick the wrong branch).
- The speed command is constant until the goal is reached; speed planning,
  overshoot after the goal and goal heading are not part of the task.
- A vehicle that misses the goal circle is not turned back; it fails the run.
- Grading tolerances are provisional sanity values, not benchmark thresholds.

## Public commands

Run from this case directory with Python 3 and the standard library:

```text
python3 -B starter/test_smoke.py
python3 -B generator/generate.py --seed N [--edge NAME] [--output PATH]
```

The smoke test checks interface shape only and exits 0 on the unsolved starter.
Regenerate a practice sample byte for byte with
`python3 -B generator/generate.py --seed 0 --output samples/practice_seed_0.json`.
