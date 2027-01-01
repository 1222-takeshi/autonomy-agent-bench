# compound_plan_control_localize

Status: **draft prototype**, source kind *candidate*, synthetic data only. No pass
line or ready status is set (owner decision required).

## Task

Drive a disc robot through a walled 2D map to a goal. Implement `Navigator` in
`starter/navigator.py` so that it, inside one `step` call, (1) estimates the pose
from drifting odometry and landmark measurements, (2) plans around the obstacles
and (3) tracks the plan. The placeholder never moves. The algorithms are free.

## Interface

Entry point: `navigator.Navigator` (Python 3, standard library only).

```python
Navigator(config)
Navigator.step(observation) -> {"v": float, "omega": float,
                                "estimate": (x, y, theta), "done": bool}
```

Frame: world, metres, seconds, radians; `theta` counter-clockwise from +x.

| `config` key | Meaning |
|---|---|
| `bounds` | outer boundary `[xmin, ymin, xmax, ymax]` |
| `obstacles` | list of axis-aligned rectangles in the same format |
| `landmarks` | list of known `[x, y]`; the list index is the landmark `id` |
| `start_pose` | exact initial pose `[x, y, theta]` |
| `goal`, `goal_tolerance` | target `[x, y]` and success radius |
| `robot_radius` | disc radius |
| `sensor_range` | maximum landmark distance that is measured |
| `dt`, `max_steps` | step length and step budget |

`observation` is `{"odom": {"v", "omega"}, "landmarks": [{"id", "range",
"bearing"}, ...]}`. `odom` is the measured forward speed and yaw rate of the
motion **since the previous call** (zero on the first call). `bearing` is
relative to the true heading, positive to the left. `landmarks` may be empty.

The output `v` is the forward speed command (clipped to `[0, 1.0]` m/s), `omega`
the yaw-rate command (clipped to `[-1.5, 1.5]` rad/s), `estimate` the pose at the
time of this observation, and `done` declares arrival. All numbers must be
finite. When no collision-free path to the goal exists, keep returning
`done: False` without collision.

Invalid input raises `ValueError`: in the constructor a missing `config` key,
a non-finite number, a non-positive `dt`, `max_steps`, `robot_radius`,
`sensor_range` or `goal_tolerance`, or a `start_pose` or `goal` in collision;
in `step` a non-finite number, a negative range or an unknown landmark `id`.
Values of the wrong type are not graded.

## Fixed step contract

Each step, in this order (`run_episode` in `starter/sim2d.py`):

1. The true pose is measured: odometry of the last motion and every landmark
   within `sensor_range` (no occlusion), with Gaussian noise.
2. `step` is called once with that observation.
3. If `done` is true the episode ends; it succeeds when the **true** position is
   within `goal_tolerance` of the goal. The command of this step is ignored.
4. Otherwise the command is clipped, disturbed by per-episode actuator errors
   (speed and yaw-rate scale, yaw drift) and applied for `dt` (midpoint
   unicycle). Both commands zero means no motion.
5. The disc touching an obstacle or the boundary is a collision and ends the run.

The odometry also has per-episode scale errors, so neither the commands nor the
odometry alone give the true pose. Magnitudes are in `starter/sim2d.py`.

## Files and editable paths

| Path | Role |
|---|---|
| `starter/navigator.py` | **editable** - the file to implement |
| `starter/sim2d.py`, `starter/test_smoke.py` | read-only (hashes in `meta/meta.json`) |
| `generator/generate.py` | seeded scenario generator (`VERSION` string inside) |
| `samples/` | public practice scenarios (seeds 0 and 1) |
| `meta/meta.json` | version, provenance, tolerance policy, hashes |

## What is graded (category level)

Closed-loop arrival without collision on seeded two-wall maps (including held-out
seeds); edge scenarios (start at goal, unreachable goal, sparse landmarks, narrow
gap); position estimate error; rejection of invalid input; the public smoke test.
Only outputs and the simulated true pose are graded. The candidate must not read
the simulator's internal state or random seed.

## Limitations

- Static rectangles, disc robot, no acceleration limits or latency.
- Known landmark identities, no occlusion, no outliers, exact start pose.
- `run_episode` runs the navigator in the same process, so it does not stop a
  navigator from inspecting the simulator. It is a practice aid; a grader needs
  its own isolation.
- Metrics carry no thresholds; estimate-error limits are not decided.

## Public commands

Run from this case directory with Python 3 and the standard library:

```text
python3 -B starter/test_smoke.py
python3 -B generator/generate.py --seed N [--edge NAME] [--output PATH]
```

The smoke test checks interface shape only and exits 0 on the unsolved starter.
To try a practice sample, run this from `starter/`:

```text
python3 -B -c "import json; from sim2d import *; from navigator import *; print(run_episode(Navigator, json.load(open('../samples/practice_seed_0.json'))))"
```
