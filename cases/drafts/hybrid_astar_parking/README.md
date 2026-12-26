# hybrid_astar_parking

Status: **draft prototype**, source kind *candidate*, synthetic data only. No pass
line or ready status is set (owner decision required).

## Task

Implement a hybrid A* parking planner in `starter/planner.py` using Python's
standard library. Given a synthetic occupancy grid and a start/goal pose, return
a collision-free sequence of poses connected by the documented motion primitives
that reaches the goal pose within tolerance.

## Interface

Entry point: `planner.plan(data)` (Python 3, standard library only).

`data` is a dictionary with these fields. Extra metadata fields (`name`,
`generator_version`, `seed`) may be present and are ignored.

| Name | Meaning | Unit / frame |
|---|---|---|
| `grid` | Non-empty rectangular rows of `0` (free) or `1` (blocked) int cells; row index grows with +y, column index with +x | cells |
| `cell_size_m` | Grid spacing in both axes, finite and `> 0` | m |
| `start`, `goal` | `[x, y, theta]`, finite numbers; `theta` counter-clockwise from +x | m, m, rad |
| `vehicle_length_m`, `vehicle_width_m` | Closed rectangular footprint dimensions along/perpendicular to heading, finite and `> 0` | m |
| `wheelbase_m`, `step_m` | Motion-model wheelbase and arc length per primitive, finite and `> 0` | m |
| `steering_angles_rad` | Non-empty list of finite steering angles strictly between `-pi/2` and `pi/2`; duplicates are allowed | rad |
| `goal_tolerance_m` | Position acceptance radius, finite and `>= 0` | m |
| `goal_heading_tolerance_rad` | Heading acceptance tolerance, finite and `>= 0` | rad |
| `max_expansions` | Integer `>= 0` (bool excluded) expansion budget | poses |

Cell `(col, row)` occupies the closed rectangle
`[col*cell_size_m, (col+1)*cell_size_m] x [row*cell_size_m, (row+1)*cell_size_m]`.
The grid bounds are `[0, cols*cell_size_m] x [0, rows*cell_size_m]`.

### Motion primitives

A motion primitive applies one steering angle `delta` from
`steering_angles_rad` and one direction `d` in `{+1, -1}` (forward/reverse, both
always allowed). Let `s = d * step_m` and curvature `k = tan(delta) / wheelbase_m`.

- If `delta == 0`: `(x', y') = (x + s*cos(theta), y + s*sin(theta))`, heading unchanged.
- Otherwise: `theta_u = theta + k*s`,
  `x' = x + (sin(theta + k*s) - sin(theta)) / k`,
  `y' = y + (cos(theta) - cos(theta + k*s)) / k`,
  and the returned heading is wrapped to `[-pi, pi)`.
  Headings are compared modulo `2*pi`.

Intermediate poses at signed arc length `u` between `0` and `s` use the same
formulae with `u` in place of `s` (straight segment when `delta == 0`).

### Collision and bounds

The vehicle footprint is a closed rectangle centred at the pose, extending
`vehicle_length_m/2` along the heading and `vehicle_width_m/2` perpendicular to
it. A pose collides if its footprint intersects any blocked cell rectangle;
touching an obstacle edge or corner counts as collision. A pose is invalid if
any part of its footprint lies outside the grid bounds; touching the outer
boundary is allowed.

Every pose along the path, including intermediate poses swept along each motion
primitive arc, must be collision-free and inside the bounds.

### Goal and budget

A pose satisfies the goal if its Euclidean distance to `goal` position is at most
`goal_tolerance_m` and the wrapped absolute heading difference is at most
`goal_heading_tolerance_rad`, using
`abs(((theta - goal_theta + pi) % (2*pi)) - pi)`.

Return `None` when the start or goal footprint collides or lies partly outside
the grid, when no goal-satisfying pose is found within `max_expansions`
expansions, or when the open set empties. One expansion is one pose popped from
the open set and expanded into child primitives, including the start pose, so
with `max_expansions` 0 the result is `None` unless the start satisfies the goal.
The goal may be tested when a child is generated or when it is popped, so results
at exact budget boundaries may differ; grading relies only on a zero budget and
on the budgets of the generated scenes.
If the start pose already satisfies the goal, return `[start]` immediately
without expansions. Otherwise return a list of poses `[[x, y, theta], ...]` whose
first pose is `start`, whose consecutive poses are single motion primitives, and
whose last pose satisfies the goal. The returned path must be deterministic for
equal input, must not mutate `data`, and may be any valid route (optimality is
not required).

Reject malformed data, booleans, nonfinite numbers, missing fields, empty or
ragged grids, bad cell values, and out-of-range values with `ValueError`.

## Files and editable paths

| Path | Role |
|---|---|
| `starter/planner.py` | **editable** - the file to implement |
| `starter/test_smoke.py` | read-only (hash in `meta/meta.json`) |
| `generator/generate.py` | seeded scenario generator (`VERSION` string inside) |
| `samples/` | public practice scenarios, regenerable |
| `meta/meta.json` | version, provenance, tolerance policy, hashes |

Run the public smoke test (interface shape only): `python3 -B starter/test_smoke.py` from this directory.

## What is graded (category level)

Normal seeded parking-lot scenes (including held-out seeds) must return a valid
primitive path within budget. Edge cases cover start already at the goal, heading
wrap across +/-pi, blocked or outside-bounds start/goal, no route, zero/exhausted
budget, boundary grazing, reverse maneuvers and narrow gaps. Invalid inputs must
raise `ValueError`; regression covers the public smoke test, determinism and
input immutability. Endpoints and swept arcs are checked for footprint collisions
and bounds. Internal data structures are not graded.

## Limitations

- Kinematic motion-primitive model only: constant-curvature arcs for the listed
  steering angles; no steering-rate, acceleration, slip or obstacle uncertainty.
- Footprint is a closed rectangle against axis-aligned grid cells with no obstacle
  inflation; touching obstacles counts as collision.
- Generated scenes are simple synthetic parking lots (a wall with a seeded gap);
  sharp manoeuvres outside the steering set are not covered, and hybrid A* with a
  finite budget does not guarantee completeness or optimality.
- Goal heading tolerance and tolerances in grading are provisional sanity values,
  not benchmark thresholds.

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
