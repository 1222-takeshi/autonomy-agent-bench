# Extrinsic calibration from paired 3D points

Implement `calibrate(data)` in `starter/solution.py` using Python's standard
library. A sensor and the vehicle base observe the same calibration targets.
Estimate the rigid transform from the sensor frame to the base frame:
`p_base = R * p_sensor + t`.

## Input

A dictionary with these fields. Other keys are ignored.

- `sensor_points_m`: list of N points `[x, y, z]` in the sensor frame, metres.
- `base_points_m`: list of N points `[x, y, z]` in the base frame, metres.
  Entry `i` of both lists is the same physical target.

N is in [3, 1000]. Coordinates are ints or floats with magnitude at most
1000 m. Do not modify the input.

## Output

A dictionary with exactly these keys.

- `rotation`: `R` as three rows of three floats. It must be a proper rotation
  (orthonormal, determinant +1), never a reflection.
- `translation_m`: `t` as three floats, metres.
- `rms_residual_m`: `sqrt(sum_i |R*s_i + t - b_i|^2 / N)`, where `s_i` and
  `b_i` are entry `i` of the sensor and base lists.

`R` and `t` are the unweighted least-squares solution: they minimize that
residual over all proper rotations and all translations. There is no outlier
rejection. The measurements are noisy, so the residual is normally not zero
and the answer differs slightly from the transform that produced the data.
All targets may lie in one plane; this is a valid input.

## Errors

Raise `ValueError` for: input that is not a dictionary, missing fields,
non-list point collections or points, a point without exactly three
coordinates, different list lengths, N outside [3, 1000], booleans or other
non-numbers, nonfinite values, out-of-range values, and degenerate geometry.

Geometry is degenerate when either point list has all its points on one line
or at one place, because the rotation is then not determined. Precisely, look
at the RMS distance of a list's points from its best-fit line: below 1e-6 m
must be rejected, and at least 0.01 m in both lists must be accepted.
Behaviour between those two values is not graded. Degeneracy is graded only
with coordinates of magnitude at most 50 m.

## Accuracy

Numerical results are graded to an absolute tolerance of 1e-6 for each element
of `rotation`, each component of `translation_m` (m) and `rms_residual_m` (m).
This applies only to well-conditioned inputs: coordinates of magnitude at most
50 m, an RMS distance from the best-fit line of at least 0.1 m in both lists,
and a least-squares solution that is clearly unique. Such inputs are a rigid
transform of the sensor points plus small noise, or mirrored point sets with a
clearly unique best proper rotation. Larger or thinner inputs must still follow
the input and error rules, but their numerical accuracy is not graded.

## Editable paths

`starter/solution.py` only. `starter/test_smoke.py` is read-only.

## Graded (category level)

Numerical accuracy of the transform and residual on normal scenes, edge
geometry and large rotations, invalid input handling, and the public smoke
behaviour.

Graders may hand-build scenes (for example planar targets or large tilts)
that the public generator does not produce.

## Limitations

- Point correspondences are given; target detection, camera models and time
  synchronization are not part of the task.
- No outliers, per-point weights or uncertainty output.
- The generated noise is independent Gaussian noise (0.01 m per axis) on the
  base points only, and is not a model of any real sensor.
- Known shortcuts: the public smoke test passes on the unsolved starter, so it
  is not evidence of a solution, and this directory has no mechanical check of
  the standard-library-only rule.

## Status and public commands

Draft prototype, source kind *candidate*, synthetic data only. No pass line or
ready status is set (owner decision required). Run from this case directory
with Python 3 and the standard library:

```text
python3 -B starter/test_smoke.py
python3 -B generator/generate.py --seed N [--output PATH]
```

Smoke test on the unsolved starter: exit 0 (interface shape and identity only).
The public practice sample is regenerable byte for byte:

- `python3 -B generator/generate.py --seed 7 --output samples/practice_seed_7.json`
