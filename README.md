# autonomy-agent-bench

[日本語版 (Japanese)](docs/README.ja.md)

A benchmark for LLM agents that investigate, fix, and extend autonomous driving software such as Autoware. Alongside standalone competition problems, it evaluates development work that spans code, configuration, logs, and communications.

## Model Comparison & Operating Policy (Updated 26/12/18)

A comparison table requires at least two configurations that are reproducible from the original records, with complete grading and required metrics for all four cases. Per case, the candidate image IDs, inputs, candidate resource limits (including CPU and memory), isolation, grading inputs and environment, shared budget limits and counting units, and attempt counts must match. Each table shows the client name and version in a dedicated **Client** column. The original records must demonstrate equivalent effective tool permissions (available tools, allowed operations, and restrictions) and equivalent evaluation conditions across all configurations, including those using different clients. Configurations using the same client must use the same version. For an isolated launcher configuration, every attempt must record the same upstream response model, which the table must identify. See the [benchmark invariants](AGENTS.md#benchmark-invariants).

Use the [run records archive](docs/run-records.md) exclusively for runs with incomplete grading, missing measurements or records, stopped or failed preflight checks, unreproducible configurations, or no comparison partner with matching conditions and denominators. One pair currently qualifies for the comparison table: the isolated Claude Code runs of Claude Sonnet 5.5 and Claude Haiku 5.5 that started on 2026-12-17 (UTC).

### v1 comparison: isolated Claude Code runs

Both configurations used Claude Code 2.1.293 in the isolated sandbox launcher, with three attempts per case, run sequentially and alternating between the two models. The agent containers were limited to 4 CPUs and 8 GiB of memory. The budgets were 3,600 s of wall-clock time, 128,000 output tokens, 200 tool calls (counted as model-emitted calls), and 200 upstream requests. For each case, the candidate image ID, inputs, egress and grading image IDs, and grading tests were identical for both configurations. Each attempt recorded the requested model as its response model. The models were served by the hosted Anthropic API.

Each case column and the total column show passed attempts / graded attempts.

| Model configuration | Client | Start date (UTC) | ALG-001 | ALG-002 | INT-001 | FEAT-001 | Total | Records |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Claude Sonnet 5.5 (response model `claude-sonnet-5-5`) | Claude Code 2.1.293 | 2026-12-17 | 3/3 | 3/3 | 3/3 | 3/3 | 12/12 | [sonnet-isolated-dec](docs/run-records.md#sonnet-isolated-dec) |
| Claude Haiku 5.5 (response model `claude-haiku-5-5`) | Claude Code 2.1.293 | 2026-12-17 | 3/3 | 3/3 | 3/3 | 3/3 | 12/12 | [haiku-isolated-dec](docs/run-records.md#haiku-isolated-dec) |

### Other recorded runs

The following runs are kept only in the run records archive, because they do not meet the comparison-table requirements above.

- [Office DeepSeek-V4.1-Flash-1214 with OpenCode 2.5.1, v1 cases](docs/run-records.md#office-deepseek-opencode-dec): 12 of 12 attempts passed, starting 2026-12-18 (UTC). Its candidate image IDs differ from the Claude Code runs, the saved run copies do not include the OpenCode agent Dockerfile, and no second OpenCode configuration with matching conditions is recorded.
- [Draft v2 Python preview](docs/run-records.md#v2-python-preview-dec): six draft cases, starting 2026-12-18 (UTC). This is a different case set with local private-verifier grading, so it is not comparable with the v1 table.
- [December 2026 DGX Spark runs](docs/run-records.md#ornith-dec) with Claude Code in Docker, one attempt per case.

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
