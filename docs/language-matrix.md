# Cross-language benchmark topic matrix (Python / C++ / Rust)

Status: **design document and first small bundle**, draft only. At present,
none of the language units in this matrix are part of official evaluation;
official evaluation covers only the 4 catalog-registered ready cases
(ALG-001, ALG-002, INT-001 and FEAT-001; all C++ / ROS 2). Every unit in this
matrix remains a draft unless and until the owner decides to promote it.
Nothing in this document promotes a case. Pass lines, tiers, scoring thresholds
and ready promotion are owner decisions. Public materials contain no reference
solutions, hidden tests, held-out data or ground truth.

## 1. Goal and common topic specification

The goal is to compare coding ability on the same benchmark topic in Python,
C++ and Rust without changing the task between languages. A language unit is
the pair `<topic> x <language>`. All three units of a topic must share:

- **Same specification:** identical task statement, inputs, outputs, units,
  coordinate frames, ranges, edge behaviour, error behaviour and single public
  entry point. Language-specific interface notes may describe types and error
  carriers, but must not add, remove or weaken requirements.
- **Same input distribution:** the same seeded generator version and, where
  public samples exist, byte-identical sample files. The generator is a small
  public Python standard-library script run on the pinned **CPython 3.12.3**
  interpreter, matching the Python original; every unit records that
  interpreter in `meta/meta.json` and its regeneration procedure. C++ and Rust
  cases copy the generator and practice samples byte for byte and record the
  hashes. The generator's own RNG (`random.Random(seed)`) is an input-generation
  RNG under that pinned interpreter, not a candidate-algorithm RNG (Section 6).
- **Same grading intent:** outputs-only checks at the same category level
  (normal, edge, invalid, regression), with the same tolerance policy and
  deterministic rules. Hidden data for each language is produced from the same
  generator and held outside the public repository. The same logical invalid
  inputs are exercised in every language under the owner split described in
  Section 4, with candidate and harness structural checks reported separately.

The common semantic contract lives in the topic README, not in any one
language starter. A fix to the contract is applied to all language units before
any unit is verified. Existing ready C++ cases keep their own provenance and
are not rewritten by this matrix.

## 2. Directory and naming scheme

Existing unmerged Python drafts stay at `cases/drafts/<topic>/` and are not
moved. New ports use sibling suffix directories:

```text
cases/drafts/<topic>/        existing Python draft (untouched)
cases/drafts/<topic>_cpp/    C++17 unit
cases/drafts/<topic>_rust/   Rust 2021 unit
```

Suffix directories are used because moving the Python drafts would break open
branches, links and draft hashes, while nested `cases/drafts/<topic>/cpp/`
directories would mix a language unit into the Python unit's layout. Each
suffix directory keeps the standard case shape (`README.md`, `starter/`,
`generator/`, `samples/`, `meta/`) and is self-contained. Directory and file
names stay lowercase with underscores; a unit is identified by
`<topic>_cpp` or `<topic>_rust`, while the topic ID in metadata remains
`<topic>`. Generated binaries are never committed.

## 3. Tracking and review units

Every `<topic> x <language>` unit gets **one issue** and **one small PR**:

- The issue names the topic ID, language, source Python draft reference, gate
  from the table in Section 8, affected public files and the checks to run. It
  does not contain solutions or held-out data.
- The PR contains only that unit's public materials: README, starter, copied
  generator and samples, metadata and hashes. It does not update other
  language units, catalog readiness, pass lines or tiers.
- Review follows the repository rules: minimal coherent change, independent
  read-only reviewers, and Japanese user-facing/PR descriptions with English
  commit titles. A port that needs a contract change first updates the Python
  original in a separate issue and PR, then ports.
- Size target is roughly 200-300 changed lines per PR; size counts include
  byte-identical copied generator and samples, not only hand-written lines. A
  large starter (for example a closed-loop simulator plus controller) is split
  by topic, not by packaging several languages into one PR. Keep the matrix
  document and each language unit as separate PRs.

## 4. Interface strategy and validation boundary

Prefer a shared typed native API in C++ and Rust, while keeping the Python
dict API unchanged:

- **Python:** existing JSON/dict-style API (`steer(data)`, `visible_cells(...)`,
  classes) with `ValueError` or documented exceptions. The Python original
  validates the dictionary itself: missing fields, malformed data, booleans,
  non-finite values and out-of-range values raise `ValueError`. The harness
  calls the candidate with the parsed dict (or equivalent direct-API value) and
  does not pre-reject those inputs, so this duty stays observable.
- **C++17:** a small read-only header defining a typed `struct Input` plus
  editable source implementing the entry function. Candidate-level invalid
  input throws `std::invalid_argument`.
- **Rust 2021:** a read-only typed module (`struct Input`) plus editable
  solution file returning `Result<T, String>` or a documented error type.
  Candidate-level invalid input returns `Err` without panicking; error message
  text and length are not graded.
- **JSON boundary for typed ports:** in C++/Rust the harness parses public
  sample/held-out JSON, checks the schema and converts values into the typed
  struct before calling the candidate; the candidate never writes a JSON
  parser. Conversion follows Python's type judgement by field kind. Integer
  fields use lossless conversion with no truncation, rounding or wraparound:
  a non-integral number, a boolean, or an integer outside the target type's
  range is a structural failure, not a conversion. Real fields use Python's
  correctly rounded decimal-to-binary64 conversion; for numbers that passed JSON
  parsing, exact binary64 representability is not a conversion condition, with
  `dt_s` 0.2 accepted as inexact. After conversion the candidate checks non-finite
  doubles, accepted ranges (`horizon_steps` in [1, 40] for `lqr_ackermann`) and
  semantic validity. Extra fields are not rejected unless the topic contract
  states it; `lqr_ackermann` requires no extra-field rejection; ports follow.

The validation duty is deliberately not identical across interfaces: Python
candidates implement structural plus value checks in the dict API, while typed
C++/Rust candidates do not parse JSON and own only post-conversion checks. The
per-language invalid-level breakdown must report these separately: Python
direct-API invalid checks are candidate results; harness structural rejections
for C++/Rust are reported as harness checks and are not counted for or against
candidate validation.

| Invalid input class | Python owner | C++/Rust owner | Notes |
|---|---|---|---|
| Missing fields, wrong JSON types, booleans, or shapes the typed struct cannot represent (wrong nesting, non-array where an array is required, fixed-length array of the wrong length) | Candidate (`ValueError`) | Harness before call | Python dict API checks these itself; typed structs cannot represent them, so the harness rejects them before conversion. |
| Representable but invalid shapes (ragged grids, empty vectors, duplicate names, wrong pair lengths where the vector type allows it) | Candidate | Candidate | Where the native type can still hold an invalid shape, the candidate validates it. |
| Non-integral or out-of-range integer values for integer fields | Candidate (`ValueError`) | Harness before call | Integer fields use the same type judgement as Python with lossless conversion; no truncation, rounding or wraparound. |
| Non-finite floating-point values | Candidate | Candidate | Checked in the entry function in every language after conversion or direct API call. |
| Out-of-range numbers, including `horizon_steps` outside [1, 40] after conversion | Candidate | Candidate | Checked after conversion; real fields use Python's correctly rounded decimal-to-binary64 conversion, so inexact values such as 0.2 are accepted and range-checked, not rejected. |
| Semantic invalidity (cycles, unknown publishers, zero-length paths, invalid graph edges) | Candidate | Candidate | Checked after conversion; documented in each README. |

Unbounded Python integers must not be narrowed by typed conversion. For a topic
such as `rrt_planning`, whose contract accepts an unbounded integer `seed`, the
C++/Rust interface must carry it without loss (for example as a canonical
decimal string with a specified conversion into the RNG algorithm) or the
shared contract must first state a bounded accepted range for all languages.
Harness truncation, rounding or wraparound is not an acceptable substitute.

For CLI/file tasks, a file or stdin/stdout interface is the fair choice instead
of forcing a large typed struct: log analysis and report generation
(`compound_log_debug_report`, `log_to_fix_automation`, `syslog_fault_analysis`,
`rosbag_like_timeline_analysis`, `can_bus_analysis`), and data-file pipelines
where inputs are line-oriented or image/point-cloud files. In those topics the
README fixes the file format, candidate reads documented files and writes
output files or stdout; the harness still owns file-level schema setup and
booleans, while the candidate owns content/range validation. The choice is
recorded per topic before porting.

## 5. Reproducible builds and minimal dependencies

- **C++17:** standard library only, no third-party packages. One documented
  command per case from the case directory:
  `g++ -std=c++17 -O2 -Wall -Wextra -Werror starter/<sources> -o <binary>`.
  No `-ffast-math`; warnings are errors so build issues are visible locally.
- **Rust 2021:** standard library only, single crate or single-file module
  compiled directly with `rustc --edition=2021 -D warnings
  starter/test_smoke.rs -o <binary>`. No Cargo dependencies, no network,
  offline build.
- **Metadata pins:** each `meta/meta.json` must pin the candidate compiler
  name and version, language standard/edition, exact flags, allowed libraries,
  empty dependency list, offline mode, and the command lines for build and
  smoke. Every unit also pins the shared generator interpreter as **CPython
  3.12.3**, Python standard library only, matching the Python original, in its
  metadata and regeneration procedure. Python units pin the same interpreter
  for the candidate runtime. Regenerating with another interpreter is not the
  pinned reproduction.
- **Formatter/linter:** record the default in README and metadata. C++ uses
  `-Wall -Wextra -Werror` as the warning gate and conventional 4-space style
  matching the starter; Rust records default `rustfmt` style for edition 2021
  (`rustfmt --check --edition 2021`) and `-D warnings`. No separate formatter
  configuration is required where none is committed, and formatting is not
  graded.
- **No invented CI image:** this bundle does not define a container image or
  CI runner. CI and toolchain provisioning are marked **not yet done** in
  metadata; existing repository CI rules still apply separately.

## 6. Difficulty deltas by language (visible, not hidden)

| Delta | How it stays visible | Scoring treatment |
|---|---|---|
| Build errors | Public compile command is documented and run by the candidate; build is part of completion, not a hidden extra test. | Report compile success/failure separately per language. |
| Ownership/borrowing (Rust) vs value semantics (C++) | Typed API is shown in the starter; the candidate may use any internal structure. Smoke only checks shape/trivial case. | Do not hide extra API constraints; report per language. |
| Floating point and determinism | Same formulas, integration order, clipping and tolerance in all languages; no fast-math; integer metrics exact. Tolerance lives in metadata. | Same tolerance per language, scores still reported separately. |
| RNG | Two separate roles. **Input-generator RNG:** the shared generator uses Python `random.Random(seed)` under pinned CPython 3.12.3; all units copy it and the samples byte for byte, so input generation does not depend on the candidate language. **Candidate-algorithm RNG:** tasks where the candidate itself samples (`rrt_planning`, later particle filters) must publish a language-independent algorithm before C++/Rust ports: seed expansion (including unbounded integer seeds), mapping draws to integers/floats, exact draw consumption order and count, and tie-breaking. Ports implement that specification, not the language default. `lqr_ackermann` has no candidate-algorithm RNG; its candidate computation is deterministic while its input generator is seeded. | Gate before porting; do not compare RNG-dependent outputs until the algorithm is specified. |
| Error handling | Python `ValueError`, C++ `std::invalid_argument`, Rust `Err` without panic are stated in each README and covered by invalid-level checks; Rust error message text and length are not graded. | Invalid-level results reported per language, separating Python candidate structural checks from harness structural checks for typed ports. |
| ROS 2 / middleware | Middleware-dependent cases cannot be claimed as same-topic stdlib ports. They need a labelled variant or exclusion. | Keep middleware topics out of the stdlib score column or label separately. |

Scores are reported **per language**, with per-level breakdown. A single
combined number must not be presented without that breakdown, and cross-language
comparability is not claimed until the runner and toolchains are verified.

## 7. Grading boundary and public materials

Public repository contents for a unit are limited to: README, starter code,
public smoke test, seeded generator, practice samples and metadata with hashes.
Verification harnesses, reference changes, controls (baseline, reference,
wrong patch, regression control), hidden tests, held-out seeds and ground truth
stay outside the public repository and are **not created in this bundle**.
Ready promotion, pass lines, tiers and tolerances beyond the provisional draft
values remain owner decisions.

## 8. Topic table (32 new topics + 4 existing ready cases)

Status groups: **reviewed** = reviewed public-safe Python draft; **fix-first**
= Python draft needs fixes before porting; **redesign** = Python draft needs
practice/grading data separation before porting; **ready-cpp** = existing
ready C++ case (ROS 2 Humble / Autoware context). Port order P1 is this
bundle; P2 is the next queue; later items follow their gate.

| Topic | Status group | Port order / gate | Porting notes |
|---|---|---|---|
| `lqr_ackermann` | reviewed | P1 done: C++ and Rust in this bundle | Shared generator/sample byte-identical (CPython 3.12.3); typed struct; throws/returns error without panic; tolerance 1e-9; candidate algorithm deterministic (no candidate RNG; seeded input generator only); harness structural vs candidate range checks reported separately. |
| `debug_geometry_frames` | reviewed | P2; public-safe first | Pure 3D rotation/inverse; port the defective starter faithfully as synthetic code, never include the fix; starter remains unsolved. |
| `debug_time_tf` | reviewed | P2; public-safe first | Integer-ns buffer needs 64-bit ints; port starter defects; exact stamps, 1e-9 pose tolerance, seam wrap. |
| `sim25d_slope_occlusion` | reviewed | P2; public-safe first | Pure grid scan; candidate validates ragged/non-finite/range; sorted output; 1e-9 clearance epsilon; no mutation. |
| `diff_drive_pure_pursuit` | reviewed | P2; after typing the constructor/command API | Closed-loop tracker; port read-only 2D simulator and smoke; same S-curve samples; outputs-only grading. |
| `ros2_perf_model` | reviewed | P2; pure synthetic model (no middleware) | ROS 2-style name only; discrete-event executor semantics in stdlib; harness parses spec JSON; candidate checks graph/cycles/names; integer metrics exact, floats 1e-12. |
| `rrt_planning` | reviewed | P2 gated: publish cross-language candidate-PRNG spec first | Candidate draws with local `random.Random(seed)`; specify cross-language seed expansion (unbounded integer seed handling, not narrowed by typed conversion), float conversion, draw order/count and tie-breaking; C++/Rust implement that spec, not defaults; collision/tie rules exact. |
| `ackermann_mpc` | reviewed | P2 last in queue (largest starter) | Sampling-based closed-loop MPC; port simulator, helpers and editable controller; deterministic; watch PR size, split only by topic. |
| `ALG-001` | ready-cpp | P3; owner-approved synthetic Python/Rust restatement only | ±180 yaw pose interpolation. Pure math part is same-topic feasible as a synthetic re-implementation; no upstream code or hidden material; if upstream message types are essential, label as variant. |
| `ALG-002` | ready-cpp | P3; owner-approved synthetic Python/Rust restatement only | Lateral deviation on U-turn return leg. Geometry is self-contained synthetic; re-express inputs as plain path/pose arrays; no upstream code or hidden tests. |
| `INT-001` | ready-cpp | Excluded from stdlib same-topic claim; optional labelled variant | ROS 2 QoS/late-join communication is the essence; Python/Rust without ROS 2 middleware cannot be the same topic. Propose a clearly labelled abstract QoS/queue variant or exclude. |
| `FEAT-001` | ready-cpp | P3; owner-approved synthetic Python/Rust restatement only | Trajectory resampling preserving stop points. Pure algorithm, synthetic arrays feasible in both; no upstream code or hidden material. |
| `camera_projection_undistort` | fix-first | Deferred F1; after Python fix + re-review | Fix projection/distortion contract and validation, then port typed flat/nested arrays without OpenCV. |
| `camera_time_sync_nms` | fix-first | Deferred F2; after Python fix + re-review | Fix timestamp/association/NMS tie rules; use 64-bit exact timestamps; synthetic detections only. |
| `compound_log_debug_report` | fix-first | Deferred F3; after Python fix + re-review | CLI/file interface preferred; fix report schema, then port line-oriented input to output file/stdout. |
| `compound_plan_control_localize` | fix-first | Deferred F4; after Python fix + re-review | Multi-module closed loop needs a fixed synthetic step contract before porting; no ROS dependency in stdlib port. |
| `debug_numerical_stability` | fix-first | Deferred F5; after Python fix + re-review | Fix intended defect and tolerance; port defective starter without reference fix; document numerical contract. |
| `evaluation_harness_builder` | fix-first | Deferred F6; after Python fix + re-review | Clarify generated harness contract and avoid embedding hidden checks; CLI/file or typed builder interface after fix. |
| `extrinsic_calibration` | fix-first | Deferred F7; after Python fix + re-review | Fix parameterization and residual contract; synthetic correspondences; same numeric tolerance in all languages. |
| `fake_rviz_debugging` | fix-first | Deferred F8; after Python fix + re-review | Label synthetic scene/marker output, never real middleware; fix scene format, then file/CLI port. |
| `grid_astar` | fix-first | Deferred F9; after Python fix + re-review | Fix grid encoding, neighbour order and heap tie-breaking; deterministic ordering must be specified. |
| `hybrid_astar_parking` | fix-first | Deferred F10; after Python fix + re-review | Heavier motion-primitive closed loop; fix collision/goal contract first; synthetic only, no upstream code. |
| `log_to_fix_automation` | fix-first | Deferred F11; after Python fix + re-review | CLI/file text transformation is fairer than JSON API; fix rules and error reporting before porting. |
| `multi_object_tracking` | fix-first | Deferred F12; after Python fix + re-review | Fix association, track-ID and timestamp semantics; deterministic tie-breaking; 64-bit timestamps. |
| `stanley_control` | fix-first | Deferred F13; after Python fix + re-review | Fix kinematic model, limits and controller contract; closed-loop simulator port with typed constructor/command. |
| `can_bus_analysis` | redesign | Deferred R1; after practice/grading split + re-review | CLI/file log analysis; separate public practice logs from grading logs; define binary/text format and summaries. |
| `ekf_localization` | redesign | Deferred R2; after practice/grading split + re-review | Separate practice and grading trajectories/measurements; specify RNG and covariance tolerance; synthetic data. |
| `image_autolabeling` | redesign | Deferred R3; after practice/grading split + re-review | Separate practice images/annotations from grading set; file interface; synthetic images only, no third-party data. |
| `kidnapped_robot_relocalization` | redesign | Deferred R4; after practice/grading split + re-review | Separate scenes and measurements; specify particle-filter RNG and convergence rules; closed loop, synthetic only. |
| `pointcloud_autolabeling` | redesign | Deferred R5; after practice/grading split + re-review | Separate practice clouds from grading clouds; file/flat-array interface; synthetic points only. |
| `pointcloud_clustering` | redesign | Deferred R6; after practice/grading split + re-review | Separate clouds; deterministic neighbour/iteration order and cluster labeling; stdlib port without third-party libraries. |
| `pointcloud_ground_removal` | redesign | Deferred R7; after practice/grading split + re-review | Separate clouds; define grid/plane conventions and tie rules; synthetic terrain-like points only. |
| `pointcloud_icp` | redesign | Deferred R8; after practice/grading split + re-review | Separate scan pairs; fix convergence/tolerance contract; stdlib linear algebra only; synthetic clouds. |
| `rosbag_like_timeline_analysis` | redesign | Deferred R9; after practice/grading split + re-review | CLI/file custom simple timeline format; separate practice/grading logs; no real rosbag or middleware dependency. |
| `slam2d_from_scratch` | redesign | Deferred R10; after practice/grading split + re-review | Separate practice/grading maps and scans; specify RNG, map format and scoring; heavy, likely split into topics. |
| `syslog_fault_analysis` | redesign | Deferred R11; after practice/grading split + re-review | CLI/file text analysis; separate practice logs from grading logs; synthetic logs, deterministic rule ordering. |

## 9. Next-bundle queue (in order)

1. `debug_time_tf_cpp` and `debug_time_tf_rust`: two units, two issues, two PRs.
2. `debug_geometry_frames_cpp` and `debug_geometry_frames_rust`.
3. `sim25d_slope_occlusion_cpp` and `sim25d_slope_occlusion_rust`.
4. `diff_drive_pure_pursuit_cpp` and `diff_drive_pure_pursuit_rust`.
5. `ros2_perf_model_cpp` and `ros2_perf_model_rust` (pure synthetic model).
6. A small Python draft contract PR pinning the cross-language candidate-PRNG
   algorithm for `rrt_planning` (seed expansion including unbounded integer
   seeds, draw conversion, consumption order and tie-breaking), then
   `rrt_planning_cpp` and `rrt_planning_rust`.
7. `ackermann_mpc_cpp` and `ackermann_mpc_rust` (largest starter; review size).
8. Owner decision on synthetic Python/Rust restatements for `ALG-001`,
   `ALG-002`, `FEAT-001`; keep `INT-001` excluded or labelled as a variant.
9. Start fix-first topics only after each Python original is fixed and
   re-reviewed, beginning with the CLI/file and pure-math topics; start
   redesign topics only after practice/grading data separation is re-reviewed.
