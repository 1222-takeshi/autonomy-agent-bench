# RRT point-path planning

Implement `plan(data)` in `starter/solution.py` using Python's standard library.
Build a seeded rapidly exploring random tree (RRT) for a point moving along
straight segments in a two-dimensional map.

The input is a dictionary with these fields.

- `bounds` is `[xmin, ymin, xmax, ymax]` in meters with positive width and
  height. Coordinates increase right and up. The outer boundary is usable.
- `obstacles` is a list of closed axis-aligned rectangles in the same format,
  each inside the bounds with positive width and height. Touching an obstacle
  at an edge or corner counts as collision. Rectangles may overlap.
- `start` and `goal` are `[x, y]` pairs in meters inside the bounds.
- `step_m` is in [0.05, 100], `iterations` is an integer in [0, 3000],
  `goal_bias` is a probability in [0, 1], and `seed` is an integer.
  All spatial coordinates have magnitude at most 1000 m.

Return `None` for a blocked endpoint. Otherwise, return a one-point path if
the endpoints coincide or a two-point path if the direct segment is clear.
These initial checks use no iterations and the direct route has no step
limit. For example, in an empty map, distinct points always return
`[start, goal]`, even if `iterations` is zero.

For a blocked direct route, start a tree at `start`. On each iteration use
a local `random.Random(seed)` instance. Draw `random()` once for the goal
bias, choosing the goal if the draw is below `goal_bias`. Otherwise draw a
uniform x and then y in the bounds. Find the nearest vertex in Euclidean
distance, breaking ties by insertion order. Extend toward the sample by
at most `step_m`. Skip zero-length or colliding extensions. If the new node
is within `step_m` of the goal and the final segment is clear, return the
tree path from start to goal as a list of `[x, y]` pairs. Include the goal
once as the final point. Return `None` if the iteration budget expires.

Reject malformed data, booleans, nonfinite numbers, missing fields, and
out-of-range inputs with `ValueError`.

Run `python3 -B starter/test_smoke.py`. Regenerate the synthetic sample with
`python3 -B generator/generate.py --seed 7`. Only `starter/solution.py` is editable.

Checks cover collision geometry, routes in solvable seeded scenes, budget
exhaustion, determinism and validation. This is a point model with static
rectangles. It makes no optimality or completeness guarantee at finite
budgets and omits robot footprint and motion constraints.

## Status and public commands

Draft prototype, source kind *candidate*, synthetic data only. No pass line or ready status is set (owner decision required).
Run from this case directory with Python 3 and the standard library:

```text
python3 -B starter/test_smoke.py
python3 -B generator/generate.py --seed N [--output PATH]
```

Smoke test on the unsolved starter: exit 0 (import and interface shape only).
Public practice samples are regenerable byte for byte:

- `python3 -B generator/generate.py --seed 7 --output samples/practice_seed_7.json`
