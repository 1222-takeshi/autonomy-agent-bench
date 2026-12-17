# autonomy-agent-bench

[日本語版 (Japanese)](docs/README.ja.md)

A benchmark for LLM agents that investigate, fix, and extend autonomous driving software such as Autoware. Alongside standalone competition problems, it evaluates development work that spans code, configuration, logs, and communications.

## Model Comparison & Operating Policy (Updated 26/12/17)

The table shows saved run outcomes by configuration. Each fraction is observed passes / terminal records. The [report CLI](docs/runner.md#集計) excludes infrastructure failures from its scored pass rate. — means the source has no result for that cell.

The records span different clients, environments, budgets, and repeat counts. Host and pilot results are reference only. Setup and file-only adapter results are diagnostics. A reproducible model comparison requires verified scoring boundaries and matched run settings. See the linked records for test totals, timing, and usage.

When a case is added, run it on the other active models under the same settings. Gradually archive older models and retain their results.

| Model | Run setup | Evidence use | ALG-001 | ALG-002 | INT-001 | FEAT-001 | Recorded total | Source |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Claude Haiku 5.5 | 2026-10 · Claude Code (host) | Reference only | 3/3 | 3/3 | 3/3 | 3/3 | 12/12 | [Record](docs/run-records.md#haiku-oct) |
| Claude Sonnet 5.5 | 2026-10 · Claude Code (host) | Reference only | 3/3 | 3/3 | 3/3 | 3/3 | 12/12 | [Record](docs/run-records.md#sonnet-oct) |
| Ornith 1.5 35B-A3B (NVFP4) | 2026-10 · Claude Code (Docker) | Recorded Docker runs | 2/3 | 3/3 | 2/3 | 2/3 | 9/12 | [Record](docs/run-records.md#ornith-oct) |
| Ornith 1.5 35B-A3B (NVFP4, 128K) | 2026-10 · Claude Code (Docker) | Recorded Docker runs | 3/3 | 2/3 | 2/3 | 0/3 | 7/12 | [Record](docs/run-records.md#ornith-128k-oct) |
| Ornith 1.5 122B (EXL3) | 2026-10 · Claude Code (Docker) | Recorded Docker runs | 3/3 | 3/3 | 3/3 | 0/3 | 9/12 | [Record](docs/run-records.md#ornith-122b-oct) |
| Qwen3.8 Flash Next (FP4) | 2026-10 · Claude Code (Docker) | Recorded Docker runs | 3/3 | 3/3 | 3/3 | 2/3 | 11/12 | [Record](docs/run-records.md#qwen38-oct) |
| Ornith 1.5 35B-A3B (NVFP4) | 2026-12-16 · Claude Code (Docker) | Recorded Docker runs | 1/1 | 1/1 | 1/1 | 0/1 | 3/4 | [Record](docs/run-records.md#ornith-dec) |
| Qwen3.8 Flash Next | 2026-12-16 · Claude Code (Docker) | Recorded Docker runs | 1/1 | 1/1 | 1/1 | 0/1 | 3/4 | [Record](docs/run-records.md#qwen38-dec) |
| DeepSeek V4.1 Flash 1214 (1-bit, 32K) | 2026-12-16 · Claude Code (Docker) | Recorded Docker runs | 0/1 | 0/1 | 0/1 | 0/1 | 0/4 | [Record](docs/run-records.md#deepseek-1bit-32k) |
| DeepSeek V4.1 Flash 1214 (2-bit) | 2026-12-16 · Claude Code (Docker) | Recorded Docker runs | 0/1 | 0/1 | 0/1 | 0/1 | 0/4 | [Record](docs/run-records.md#deepseek-2bit) |
| DeepSeek V4.1 Flash 1214 (Mia EXL3) | 2026-12-16 · Claude Code (Docker) | Recorded Docker runs | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 | [Record](docs/run-records.md#deepseek-mia) |
| DeepSeek V4.1 Flash 1214 (1-bit, 128K) | 2026-12-17 · Claude Code (Docker) | Recorded Docker runs | 1/1 | 1/1 | 0/1 | 0/1 | 2/4 | [Record](docs/run-records.md#deepseek-1bit-128k) |
| Qwen4 35B-A3B | 2026-12-16 · Claude Code (Docker) | Preflight only | — | — | — | — | — | [Record](docs/run-records.md#qwen4-smoke) |
| GPT-6 Luna | 2026-12-16 · Codex CLI (host) v1 | Reference only | 0/1 | 1/1 | 1/1 | 1/1 | 3/4 | [Record](docs/run-records.md#gpt-6-luna-aab) |
| GPT-6 Luna | 2026-12-16 · Codex CLI (host) v2 | Reference only | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 | [Record](docs/run-records.md#gpt-6-luna-aab2) |
| GPT-6.2 Sol | 2026-12-16 · Codex CLI (host) v1 | Reference only | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 | [Record](docs/run-records.md#gpt-62-sol-aab) |
| GPT-6.2 Sol | 2026-12-16 · Codex CLI (host) v2 | Reference only | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 | [Record](docs/run-records.md#gpt-62-sol-aab2) |
| Ornith 1.5 35B-A3B (NVFP4) | 2026-12-16 · File-only adapter | Diagnostic only | 0/1 | 0/1 | 0/1 | 0/1 | 0/4 | [Record](docs/run-records.md#ornith-file) |
| DeepSeek V4.1 Flash 1214 (1-bit) | 2026-12-16 · File-only adapter | Diagnostic only | 0/1 | 0/1 | 0/1 | 0/1 | 0/4 | [Record](docs/run-records.md#deepseek-file) |
| Qwen4 35B-A3B | 2026-12-16 · File-only adapter | Diagnostic only | 0/1 | 0/1 | 0/1 | 0/1 | 0/4 | [Record](docs/run-records.md#qwen4-file) |
| Qwen3.8 Flash Next | 2026-12-16 · File-only adapter | Diagnostic only | 0/1 | 0/1 | 0/1 | 0/1 | 0/4 | [Record](docs/run-records.md#qwen38-file) |
| DeepSeek V4.1 Flash 1214 (2-bit) | 2026-12-16 · File-only adapter | Diagnostic only | — | — | — | — | — | [Record](docs/run-records.md#deepseek-2bit-file) |
| Ornith 1.5 35B-A3B (NVFP4) | 2026-10-20 · Docker pilot | Reference only | 1/2 | — | — | — | 1/2 | [Record](docs/run-records.md#ornith-pilot) |
| Qwen3.8 Flash Next (FP4) | 2026-10 · Discarded setup attempts | Diagnostic only | 0/2 | 0/2 | 0/2 | 0/2 | 0/8 | [Record](docs/run-records.md#qwen38-discarded) |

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
Results for the initial set are reported by case. LiveCodeBench scores follow a separate evaluation protocol.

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
Live models run in sandbox containers. Before comparing models, the isolation checks (escaping child processes, timeouts, and tampering) and the run settings for the models being compared will be fixed.

## Data and sources

This repository is public. Third-party source, rosbags, maps, large generated artifacts, raw results, and reference solutions are not committed.
The source location, revision, license, and artifact SHA256 are recorded. Candidates receive only the snapshot needed for the problem.
For images not published to a registry, `runtime.image` records the local image ID after `@sha256:`. Load the archived tar with `docker load`. The tar's SHA256 is recorded in the verification records.
The evaluation excludes configuration changes to real vehicles and networks, as well as driving tests. Code and documentation are licensed under [Apache-2.0](LICENSE). Upstream source included in bundles follows each repository's license (`source.license` in the catalog). Check provenance and terms of use before adding third-party data.

- [Official Autoware installation instructions](https://docs.autoware.org/main/installation/autoware/source-installation/): select the ROS environment that matches the target revision and pin it for each case.
- [Official ROS 2 QoS documentation](https://github.com/ros2/ros2_documentation/blob/humble/source/Concepts/Intermediate/About-Quality-of-Service-Settings.rst): see the offered/requested compatibility rules and the behavior for late joiners.
