# debug_geometry_frames (prototype, draft, source kind: candidate)

## Task
`starter/frames.py` converts 3D points between a sensor frame and the world
frame through a body frame. Users report wrong results. Find and fix the
defect(s) in the starter so the module meets the contract below. Do not change
the public function names or signatures.

## Reported symptoms
- With the vehicle rotated (any yaw other than 0) and the sensor mounted away
  from the body origin, landmarks seen by the sensor land in the wrong place;
  the error grows with the mounting offset.
- A pure vehicle roll appears to tilt the scene the wrong way.
- Converting world points back into the sensor frame does not return the
  original sensor points once any rotation is present.
- Pure translation and the identity case look fine, which is why the
  existing smoke test still passes.

## Interface
```python
sensor_to_world(points_sensor_m, body_in_world, sensor_in_body) -> list[list[float]]
world_to_sensor(points_world_m, body_in_world, sensor_in_body) -> list[list[float]]
```
- A pose is a dict `{"x","y","z","yaw","pitch","roll"}`: metres and radians.
- `body_in_world` is the pose of the body frame expressed in the world frame;
  `sensor_in_body` is the pose of the sensor frame expressed in the body frame.
  A pose `T` maps child-frame coordinates to parent-frame coordinates:
  `p_parent = R @ p_child + t`.
- Frames are right-handed; x forward, y left, z up.
- Rotation convention: `R = Rz(yaw) @ Ry(pitch) @ Rx(roll)` (intrinsic ZYX,
  positive angles counter-clockwise about the positive axis).
- `sensor_to_world` returns `T_world_body ∘ T_body_sensor` applied to each
  point; `world_to_sensor` is its exact inverse.
- Pass a list of points, each a list of three coordinates. Pose values and
  coordinates are finite ints or floats, excluding bool. The output is a
  list of three-coordinate lists in input order. Preserve the inputs.
- Raise `ValueError` for a non-dict pose, missing pose field, invalid number,
  or malformed point list. Extra pose fields are ignored.

For example, with a body pose of
`{"x": 10, "y": 0, "z": 0, "yaw": 0, "pitch": 0, "roll": 0}` and an
identity sensor pose (all six fields zero), `sensor_to_world([[1, 2, 3]], ...)`
returns `[[11, 2, 3]]`. The inverse returns `[[1, 2, 3]]`.

## Units
Metres, radians. No angle wrapping is applied or required.

## Editable paths
`starter/frames.py` only. `starter/test_smoke.py` is read-only.

## Allowed libraries
Python 3.12 standard library only (no numpy).

## Graded (category level)
Normal mixed-pose scenes, edge poses (gimbal-adjacent pitch, large offsets,
empty point lists), invalid input handling, and regression of the cases the
smoke test already covers.

## Limitations
- The pose interface uses Euler angles. At pitch ±π/2 the same rotation
  formula applies.
- The prototype uses absolute tolerance 1e-9 m per coordinate. Generated pose
  translations are within ±50 m, with a hand case at ±10,000 m.
- Public sample: `samples/practice_seed_1.json` (poses and points only, no answers).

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
