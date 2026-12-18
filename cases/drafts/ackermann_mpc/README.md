# ackermann_mpc

Status: **draft prototype**, source kind *candidate*, synthetic data only. No pass
line or ready status is set (owner decision required).

## Task

Implement a receding-horizon (sampling-based) path tracker with obstacle avoidance for
an Ackermann (bicycle-model) vehicle in `starter/mpc.py`. The placeholder
`SamplingMPC.compute` never moves the vehicle. At each control step the controller
chooses a speed and a steering target that follow the reference path, respect the
actuator limits as modelled by the simulator, stay clear of circular obstacles and stop
inside the goal tolerance.

## Interface

Entry point: `mpc.SamplingMPC.compute` (Python 3, standard library only).

```python
SamplingMPC(path, obstacles=(), wheelbase=2.6, dt=0.05, horizon=16, max_speed=3.0,
            max_steer=0.55, max_steer_rate=1.2, goal_tolerance=0.35, robot_radius=0.35)
SamplingMPC.compute(pose, current_steer) -> (speed, steer_target, reached)
```

| Name | Meaning | Unit / frame |
|---|---|---|
| `path` | reference polyline `[(x, y), ...]`, >= 2 finite points | m, world frame |
| `obstacles` | `[(x, y, radius), ...]`, finite, radius >= 0 | m |
| `wheelbase`, `dt`, `max_speed`, `max_steer`, `max_steer_rate` | vehicle/step parameters, > 0, finite | m, s, m/s, rad, rad/s |
| `horizon` | prediction steps, integer >= 1 (excluding bool) | steps |
| `goal_tolerance`, `robot_radius` | finite and >= 0 | m |
| `pose` | `sim2d.Pose(x, y, theta)` | m, m, rad |
| `current_steer` | present steering angle | rad |
| `speed` | `abs(speed) <= max_speed` | m/s |
| `steer_target` | `abs(steer_target) <= max_steer`; the simulator additionally limits the change per step to `max_steer_rate * dt` | rad |
| `reached` | `True` iff within `goal_tolerance` of the last path point (then return `(0.0, 0.0, True)`) | bool |

Behaviour: no collision means the distance from the vehicle position to every obstacle
edge stays above `robot_radius`. Invalid input (bad path, obstacle, parameters, or a
non-finite pose/steer) raises `ValueError`. `compute` is repeatable for equal input.

`starter/sim2d.py` provides `Pose`, `bicycle_advance`, `wrap_angle`, `clip` and the
`Ackermann` simulator used for closed-loop grading; `starter/mpc.py` also provides a
`nearest_on_path` helper.

## Files and editable paths

| Path | Role |
|---|---|
| `starter/mpc.py` | **editable** - the file to implement |
| `starter/sim2d.py`, `starter/test_smoke.py` | read-only (hashes in `meta/meta.json`) |
| `generator/generate.py` | seeded scenario generator (`VERSION` string inside) |
| `samples/` | public practice scenarios, regenerable: `python3 -B generator/generate.py --seed 0` |
| `meta/meta.json` | version, provenance, tolerance policy, hashes |

Run the public smoke test (interface shape only): `python3 -B starter/test_smoke.py` from this directory.

## What is graded (category level)

Closed-loop simulation (limit 600 steps) on seeded slalom scenarios including held-out
seeds, and on edge scenarios (off-path misaligned start, obstacle partly blocking the path,
tight slalom, start at the goal); command limits; invalid-input rejection; regression of
the public smoke test. No wall-clock budget is part of the grade in this prototype; a
reference run takes about one second per scenario.

## Limitations

- Kinematic model; no tyre slip, acceleration or braking limits, noise or delay.
- Scenarios are straight reference paths with two or three offset obstacles. An obstacle
  centred exactly on the path (head-on) is deliberately not required: the sampling
  approach used in the prototype does not solve it.
- A controller tuned to the generator's obstacle ranges may not generalise.
- Grading margins are provisional sanity values, not benchmark thresholds.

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
