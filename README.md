# autonomy-agent-bench

[日本語版 (Japanese)](docs/README.ja.md)

A benchmark for LLM agents that investigate, fix, and extend autonomous driving software such as Autoware. Alongside standalone competition problems, it evaluates development work that spans code, configuration, logs, and communications.

## Model Comparison & Operating Policy (Updated 26/12/19)

A comparison table requires at least two configurations that are reproducible from the original records, with complete grading and required metrics for all four cases. Per case, the candidate image IDs, inputs, candidate resource limits (including CPU and memory), isolation, grading inputs and environment, shared budget limits and counting units, and attempt counts must match. Each table shows the client name and version in a dedicated **Client** column. The original records must demonstrate equivalent effective tool permissions (available tools, allowed operations, and restrictions) and equivalent evaluation conditions across all configurations, including those using different clients. Configurations using the same client must use the same version. For an isolated launcher configuration, every attempt must record the same upstream response model, which the table must identify. See the [benchmark invariants](AGENTS.md#benchmark-invariants).

Use the [run records archive](docs/run-records.md) exclusively for runs with incomplete grading, missing measurements or records, stopped or failed preflight checks, unreproducible configurations, or no comparison partner with matching conditions and denominators. No set currently qualifies for the comparison table. See the [December DGX Spark run records](docs/run-records.md#december-2026-dgx-spark-runs) for the four-case results and measurement conditions.

The OpenCode 2.5.1 runs of DeepSeek-V4.1-Flash-1214 on two office DGX Sparks (starting 2026-12-18 UTC) and on one home DGX Spark with EXL3 1.55bpw (starting 2026-12-19 UTC) are kept only in the run records archive:

- [Office two-Spark run, sequential, 12 attempts](docs/run-records.md#office-deepseek-opencode-dec)
- [Home one-Spark run, sequential, 12 attempts](docs/run-records.md#home-deepseek-opencode-p1-dec)
- [Home one-Spark runs at concurrency 2 and 4, 12 attempts each](docs/run-records.md#home-deepseek-opencode-parallel-dec)
- [Office two-Spark runs at concurrency 2 and 4, 4 attempts each](docs/run-records.md#office-deepseek-opencode-parallel-dec)

The two sequential runs match each other on the recorded client version, upstream response model, per-case candidate, egress and grading image IDs, bundle, grading-test and prompt hashes, saved launcher and adapter hashes, resource limits, budgets, and attempt counts. They are still archived rather than listed in a comparison table, because the saved run copies do not include the OpenCode agent Dockerfile and the manifests do not identify a separately stored build copy of it. [The OpenCode documentation](docs/opencode.md#比較手順と検証範囲) excludes such attempts from the comparison table. The concurrent runs also differ in concurrency and, for the office runs, in attempts per case, so they are archived separately and are not combined with the sequential runs.

When adding a benchmark case, run it on the other active models under the same settings. Gradually archive older models and retain their results.

## Cases

**4 cases are ready.**

- ALG-001, ALG-002, and INT-001 are faults deliberately introduced into fixed snapshots. They do not represent actual upstream bugs.
- FEAT-001 removes an existing upstream feature from the snapshot.
- All four cases use autoware_core 1.10.0 (Apache-2.0).

| Category | Case | Status |
|---|---|---|
| Algorithm debugging | [ALG-001](https://github.com/1222-takeshi/autonomy-agent-bench/issues/2): yaw boundary at ±180° in orientation interpolation | ready (injected fault) |
| Algorithm debugging | ALG-002: lateral deviation is incorrect on the return leg of a U-turn | ready (injected fault) |
| System integration debugging | [INT-001](https://github.com/1222-takeshi/autonomy-agent-bench/issues/3): a ROS 2 topic is visible but messages do not arrive (graded using actual DDS communication) | ready (injected fault) |
| Algorithm feature implementation | [FEAT-001](https://github.com/1222-takeshi/autonomy-agent-bench/issues/4): trajectory resampling that preserves stop points | ready (upstream feature removed) |

Integration cases cover QoS, DDS, namespaces and remapping, TF, timestamps, and clocks.
The benchmark records the explanation of the cause, functional pass/fail, regressions, time spent, tokens, and tool operations separately.

## Usage

Requires Python 3.10 or later and uses only the standard library. The commands currently perform static catalog checks and do not run models, ROS, or cases.

```sh
python3 -m bench.catalog cases/catalog.json
python3 -m unittest discover -s tests -v
python3 -m bench.catalog cases/catalog.json --require-ready
```

The last command passes because all cases are ready. Passing `--require-ready` does not verify that runs actually took place or that the evidence is authentic. A maintainer must reproduce them separately.

## Repository layout and next steps

- [cases/catalog.json](cases/catalog.json): candidates and the criteria for reproduction and promotion. Undecided values, such as revisions, are null.
- [Case conventions](docs/case-conventions.md)
- [docs/protocol.md](docs/protocol.md): inputs and outputs, scoring, state transitions, and data boundaries.
- [docs/verify.md](docs/verify.md): scoring controller that builds and tests a single package in an isolated container.
- [docs/runner.md](docs/runner.md): runner that gives an agent one attempt at a ready case, checks the edit scope, budget, and tampering, grades the attempt, and records the run.
- [docs/sandbox.md](docs/sandbox.md): launcher and relay for running a live model agent in a container whose outbound access is limited to the model endpoint.
- `bench/catalog.py` / `tests/`: metadata checks and normal, edge, invalid-input, and regression tests.
- GitHub-hosted CI checks tests, the catalog, Python syntax, and whitespace in diffs. It does not start ROS or models. See [CI operations](docs/ci.md).

Each case was promoted to ready after its pinned source, environment, isolated execution, reference fix, incorrect fix, and regression checks were prepared.
Candidate bundles, scoring tests, reference fixes, and verification records are kept outside the repository. The catalog records only SHA256 hashes for them.
The scoring image for ALG-001 is built from the Dockerfile in `cases/env/ros-humble-cpp/`. The other cases use the Dockerfile in `cases/env/<lowercase-case-id>/`. None of the images contains the package to be edited. Builds are not bit-for-bit reproducible because apt versions are unpinned. The tar archive for the image ID pinned in the catalog is authoritative.
The standard runner launches live model agents in sandbox containers.

## Data and sources

This repository is public. Third-party source, rosbags, maps, large generated artifacts, raw results, and reference solutions are not committed.
The source location, revision, license, and artifact SHA256 are recorded. Candidates receive only the snapshot needed for the problem.
For images not published to a registry, `runtime.image` records the local image ID after `@sha256:`. Load the archived tar with `docker load`. The tar's SHA256 is recorded in the verification records.
The evaluation excludes configuration changes to real vehicles and networks, as well as driving tests. Code and documentation are licensed under [Apache-2.0](LICENSE). Upstream source included in bundles follows each repository's license (`source.license` in the catalog). Check provenance and terms of use before adding third-party data.

- [Official Autoware installation instructions](https://docs.autoware.org/main/installation/autoware/source-installation/): select the ROS environment that matches the target revision and pin it for each case.
- [Official ROS 2 QoS documentation](https://github.com/ros2/ros2_documentation/blob/humble/source/Concepts/Intermediate/About-Quality-of-Service-Settings.rst): see the offered/requested compatibility rules and the behavior for late joiners.
