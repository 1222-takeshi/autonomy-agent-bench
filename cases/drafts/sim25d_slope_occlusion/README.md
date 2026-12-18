# sim25d_slope_occlusion (prototype, draft, source kind: candidate)

## Task
Implement terrain line-of-sight on a 2.5D height grid: given a grid of ground
heights, an observer standing on one cell and a target height above ground,
return every cell whose target point is visible, taking occlusion by
intervening terrain (ridges, slopes, walls) into account.

## Interface
Single entry point in `starter/slope_occlusion.py`:

```python
visible_cells(heights_m, cell_size_m, observer_rc, observer_height_m,
              target_height_m, max_range_m) -> list[tuple[int, int]]
```

| Argument | Meaning | Unit |
|---|---|---|
| `heights_m` | Rectangular, non-empty list or tuple of rows (lists or tuples) of ground heights | m |
| `cell_size_m` | grid spacing in both axes, `> 0` | m |
| `observer_rc` | List or tuple of two ints `[row, col]` inside the grid | cells |
| `observer_height_m` | eye height above ground at the observer cell, `>= 0` | m |
| `target_height_m` | height of the target point above ground, `>= 0` | m |
| `max_range_m` | maximum horizontal range, inclusive, `>= 0` | m |

Frame: row index grows with +y, column index with +x; only grid indices matter.

Sampling rule (exact, so results are unambiguous):

1. A cell is in range if `(dr^2 + dc^2) * cell_size_m^2 <= max_range_m^2`.
2. The observer cell is always visible. Otherwise let `n = max(|dr|, |dc|)`.
   For `k = 1 .. n-1` the ray passes cell
   `(r0 + floor((2*dr*k + n) / (2n)), c0 + floor((2*dc*k + n) / (2n)))`
   at fraction `k/n` of the way to the target.
3. Eye elevation is `heights[r0][c0] + observer_height_m`; target elevation is
   `heights[r][c] + target_height_m`; the sight line is linear between them.
4. A passed cell blocks if its ground height exceeds the sight-line elevation
   at its fraction by more than `1e-9` m. Equal height (grazing) does not block.
   The target cell's own ground never blocks itself.

Output: list of `(row, col)` tuples sorted ascending (row-major).

Length and elevation values must be finite ints or floats, excluding bool.
Ground elevations may be negative. Raise `ValueError` for bad argument
types, empty or ragged grids, out-of-grid observer indices, or values outside
the bounds above. Bool is also invalid as an index. Preserve the inputs.

For example, `visible_cells([[0, 2, 0]], 1, [0, 0], 1, 0, 2)` returns
`[(0, 0), (0, 1)]`.

## Units
Metres for all lengths; indices are unitless cells.

## Editable paths
`starter/slope_occlusion.py` only. `starter/test_smoke.py` is read-only.

## Allowed libraries
Python 3.12 standard library only.

## Graded (category level)
Normal terrain scenes, edge cases (boundaries, grazing, range limit, tiny grids),
invalid input handling, and regression of existing behaviour.

## Limitations
- Generated ground heights are multiples of 0.25 m, so the exact checker and
  the epsilon rule agree on those scenes. A separate hand check exercises the
  clearance tolerance with finer heights.
- Visibility is point-to-point on cell centres; no cell footprint or Earth
  curvature; the ray rounding rule is a convention, not a physical truth.
- Generated terrain is value noise plus walls and is not real terrain.
- Public sample: `samples/practice_seed_1.json` (practice, regenerate with
  `python3 -B generator/generate.py --seed 1`). Ground truth is not published.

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
