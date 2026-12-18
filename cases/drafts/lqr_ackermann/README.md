# Finite-horizon LQR for Ackermann steering

Implement `steer(data)` in `starter/solution.py` using Python's standard library.
Return the first steering command of a finite-horizon LQR for a straight
reference path and fixed forward speed.

The input is a dictionary with these fields.

- `state` is `[lateral_error_m, heading_error_rad]`. Positive lateral error is
  left of the reference, and positive heading error is counterclockwise from
  the reference. Magnitudes are at most 10 m and 0.5 rad respectively.
- `speed_mps` is in [0, 10], `wheelbase_m` is in [0.5, 5], and `dt_s` is in
  [0.02, 0.5]. Integration uses forward Euler.
- `horizon_steps` is an integer in [1, 40].
- `q` and `q_final` each hold two diagonal state-cost weights in [0, 100].
  The weights apply to squared lateral error in m² and squared heading
  error in rad². `r`, the weight on squared steering in rad², is in
  [0.01, 100].
- `max_steer_rad` is in (0, 0.7]. Positive steering turns left.

For state `(e, h)`, steer `u`, and `d = speed_mps * dt_s`, the next state is
`(e + d*h, h + d*u/wheelbase_m)`. Minimize the sum over the horizon of
`q[0]*e*e + q[1]*h*h + r*u*u`, plus the final state's cost using `q_final`.
The stage state cost is applied before each step. Solve the unconstrained
problem, then clip only the first command to ±`max_steer_rad`. At zero
speed the command is zero. For one step and zero final weights it is also
zero, because steering cannot change the current state cost.

Reject missing fields, malformed data, booleans, nonfinite values, and
out-of-range values with `ValueError`.

Run `python3 -B starter/test_smoke.py`. Regenerate the synthetic sample with
`python3 -B generator/generate.py --seed 7`. Only `starter/solution.py` is editable.

Checks cover the finite-horizon objective, the model, saturation, and
validation. The linearized model omits path curvature, speed variation,
actuator lag, and steering constraints inside the optimization.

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
