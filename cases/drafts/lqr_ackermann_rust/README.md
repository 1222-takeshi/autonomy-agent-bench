# Finite-horizon LQR for Ackermann steering (Rust 2021)

Status: **draft prototype**, source kind *candidate*, synthetic data only. No
pass line or ready status is set (owner decision required).

Implement `steer(input)` in `starter/solution.rs` using the Rust 2021 standard
library only. Return the first steering command of a finite-horizon LQR for a
straight reference path and fixed forward speed. This unit is the Rust 2021
port of the Python draft topic `lqr_ackermann` and keeps the same model,
objective, ranges, clipping and edge behaviour.

## Interface

Entry point: `solution::steer(&Input) -> Result<f64, String>` in
`starter/solution.rs`. The read-only module `starter/lqr_api.rs` defines:

```rust
pub struct Input {
    pub state: [f64; 2],   // [lateral_error_m, heading_error_rad]
    pub speed_mps: f64,
    pub wheelbase_m: f64,
    pub dt_s: f64,
    pub horizon_steps: i32,
    pub q: [f64; 2],       // state weights
    pub q_final: [f64; 2], // final-state weights
    pub r: f64,            // steering weight
    pub max_steer_rad: f64,
}
```

Input ranges and meaning:

- `state` is `[lateral_error_m, heading_error_rad]`. Positive lateral error is
  left of the reference, and positive heading error is counterclockwise from
  the reference. Magnitudes are at most 10 m and 0.5 rad respectively.
- `speed_mps` is in [0, 10], `wheelbase_m` is in [0.5, 5], and `dt_s` is in
  [0.02, 0.5]. Integration uses forward Euler.
- `horizon_steps` is an integer in [1, 40].
- `q` and `q_final` each hold two diagonal state-cost weights in [0, 100].
  The weights apply to squared lateral error in m² and squared heading error
  in rad². `r`, the weight on squared steering in rad², is in [0.01, 100].
- `max_steer_rad` is in (0, 0.7]. Positive steering turns left.

For state `(e, h)`, steer `u`, and `d = speed_mps * dt_s`, the next state is
`(e + d*h, h + d*u/wheelbase_m)`. Minimize the sum over the horizon of
`q[0]*e*e + q[1]*h*h + r*u*u`, plus the final state's cost using `q_final`.
The stage state cost is applied before each step. Solve the unconstrained
problem, then clip only the first command to ±`max_steer_rad`. At zero speed
the command is zero. For one step and zero final weights it is also zero,
because steering cannot change the current state cost.

## Validation split

Accepted ranges are exactly those listed above: `state` magnitudes at most
10 m and 0.5 rad, `speed_mps` in [0, 10], `wheelbase_m` in [0.5, 5], `dt_s` in
[0.02, 0.5], `horizon_steps` an integer in [1, 40], `q` and `q_final` entries
in [0, 100], `r` in [0.01, 100], and `max_steer_rad` in (0, 0.7].

The candidate rejects candidate-level invalid input by returning `Err` without
panicking: non-finite doubles; out-of-range values for every range above; and
`horizon_steps` outside [1, 40] after conversion. Error message text and length
are not graded; any `Err` is a valid rejection. The typed struct fixes the
array lengths at compile time, so the harness owns the structural boundary
before calling `steer`: JSON parsing, missing fields, wrong JSON types, boolean
values, malformed array shape, and conversion to the typed fields. Integer
fields use the same type judgement as Python and lossless conversion: a
non-integral number for `horizon_steps` or a value outside the `i32` range is
rejected by the harness as a structural failure instead of being truncated,
rounded or wrapped. Real fields use the same binary64 floating-point conversion
as Python (correctly rounded decimal to binary64), so inexact values such as
`dt_s` 0.2 are accepted here and range-checked after conversion. Extra fields
are not rejected, matching the Python original, which does not specify
extra-field rejection. The candidate does not parse JSON.

The Python original validates the dict directly and raises `ValueError` for
missing fields, malformed data, booleans, non-finite and out-of-range values,
so its candidate owns structural as well as value checks. This Rust unit does
not carry that JSON-structure burden; it owns only post-conversion checks. In
the per-language invalid-level breakdown, harness structural rejections are
reported separately as harness checks, not as candidate validation results.

## Files and editable paths

| Path | Role |
|---|---|
| `starter/solution.rs` | **editable** - implement `solution::steer` |
| `starter/lqr_api.rs`, `starter/test_smoke.rs` | read-only (hashes in `meta/meta.json`) |
| `generator/generate.py` | byte-identical copy of the Python draft generator (`VERSION` 1.0.0) |
| `samples/practice_seed_7.json` | byte-identical copy of the Python draft practice sample |
| `meta/meta.json` | metadata, toolchain pins, hashes, tolerance policy, limitations |

The generator and sample are reused byte for byte so the input distribution is
identical to the Python draft. The shared generator runs on the pinned
**CPython 3.12.3** standard-library interpreter. Regenerate the sample from
this directory with that interpreter:

```text
python3 -B generator/generate.py --seed 7 --output samples/practice_seed_7.json
```

The shared generator uses Python `random.Random(seed)` as its input-generation
RNG under CPython 3.12.3. That is distinct from candidate-algorithm RNG:
`solution::steer` is deterministic and uses no RNG.

## Build and smoke test

Run from this case directory with the pinned Rust 2021 compiler command:

```text
rustc --edition=2021 -D warnings starter/test_smoke.rs -o lqr_smoke
./lqr_smoke
```

The crate root for the smoke test is `starter/test_smoke.rs`; it declares the
read-only `lqr_api` module and the editable `solution` module. The smoke test
passes on the unsolved starter: it checks the interface shape and the
documented one-step, zero-final-weight case whose steering command is zero.
The starter returns `Ok(0.0)` without solving or validating the task. Do not
commit the local `lqr_smoke` binary.

Style and format default: default `rustfmt` style for edition 2021
(`rustfmt --check --edition 2021`); no custom `rustfmt.toml` is committed.
`-D warnings` is the warning gate; no separate linter configuration is
committed, and formatting is not graded.

## What is graded (category level)

Checks cover the finite-horizon objective, the model, saturation, and
validation, plus regression of the public smoke test. Grading uses outputs
only and files outside the public repository. The linearized model omits path
curvature, speed variation, actuator lag, and steering constraints inside the
optimization.

Generator distribution limitation: the shared generator fixes `speed_mps` at
1.0, `dt_s` at 0.2, `q` at [3, 1], `q_final` at [6, 2], `r` at 0.8 and
`max_steer_rad` at 0.7, draws `state` only from [0.25, 0.65] and
[0.05, 0.15], and draws `horizon_steps` only from [5, 8]. It therefore does
not cover valid boundaries such as zero speed, one step, zero or limiting
weights, negative errors, or extreme range endpoints. All language units share
this same narrow distribution.

Controls, hidden checks and held-out data are outside the public repository and
are not part of this bundle. Pass lines and ready promotion are owner
decisions.
