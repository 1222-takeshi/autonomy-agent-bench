# autonomy-agent-bench

[日本語版 (Japanese)](docs/README.ja.md)

A benchmark for LLM agents that investigate, fix, and extend autonomous driving software such as Autoware. Alongside standalone competition problems, it evaluates development work that spans code, configuration, logs, and communications.

## Main Comparison Table (Updated 2026-12-20)

The owner's active models are shown together below. Each concurrency column covers the same four cases (ALG-001, ALG-002, INT-001, FEAT-001), with three attempts per case: 12 attempts per column, 36 across all three. Values are passes / scheduled attempts, including infrastructure failures in the denominator; they are not passes / graded attempts. `-` means unmeasured, unrecorded, or no complete batch of the required size. Results are an operational overview; client, hardware and container differences below prevent a controlled model-only ranking. See the [publication policy](AGENTS.md#benchmark-invariants).

| Model | Nodes | Client | 1x /12 | 2x /12 | 4x /12 | Total /36 | Avg Time |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| [DeepSeek-V4.1-Flash-1214 (EXL3)](docs/run-records.md#office-deepseek-opencode-dec) | 2-node Spark | OpenCode 2.5.1 | 12/12 | - | - | - | 465.42 s (n=12) |
| [DeepSeek-V4-Flash-Vision-Exp](docs/run-records.md#office-vision-opencode-20261220) | 2-node Spark | OpenCode 2.5.1 | 11/12 | 12/12 | 12/12 | 35/36 | 976.41 s (n=36) |
| [DeepSeek-V4.1-Flash-1214 (EXL3 1.55bpw)](docs/run-records.md#home-deepseek-opencode-p1-dec) | 1-node Spark | OpenCode 2.5.1 | 12/12 | 12/12 | 12/12 | 36/36 | 799.93 s (n=36) |
| [Qwen4-35B-A3B](docs/run-records.md#home-qwen4-20261219) | 1-node Spark | OpenCode 2.5.1 | 12/12 | 11/12* | 11/12 | 34/36* | 1316.93 s (n=36) |
| [Qwen3.8-Flash-Next (FP4)](docs/run-records.md#flashnext-opencode-20261220) | 1-node Spark | OpenCode 2.5.1 | 8/12* | 0/12* | 0/12* | 8/36* | 419.06 s (n=36) |
| [Claude Sonnet 5.5](docs/run-records.md#sonnet-oct) | Cloud | Claude Code (version -; host) | 12/12 | - | - | - | 161.79 s (n=12) |

- **Timing:** arithmetic mean of recorded `duration_seconds` per attempt, including failed and infrastructure attempts; `n` is the number with measured time. It is not stage elapsed time or throughput. 2-node Flash and Sonnet average only their 12-attempt sequential batches; the other measured rows average 36 attempts.
- **2-node Flash:** starts 2026-12-18 UTC. Its [2x and 4x batches](docs/run-records.md#office-deepseek-opencode-parallel-dec) have only four attempts each and cannot fill `/12` columns or a `/36` total. No scaling or extrapolation is applied.
- **Vision:** starts 2026-12-20 UTC. Only run IDs ending in `-r2` are included (35 passes, one graded failure); the earlier 36 `agent_start_failed` attempts are a separate batch. Requested and actual response model: `deepseek-v4-flash-vision-exp`. Phase means (1x / 2x / 4x) are 673.10 / 854.17 / 1401.95 s. These are code-agent cases, not a separate image-input evaluation.
- **1-node:** Flash starts 2026-12-19 UTC; its [parallel records](docs/run-records.md#home-deepseek-opencode-parallel-dec) complete the 36 attempts. Qwen4 starts 2026-12-19 UTC, uses NVFP4 and arm64 images that differ from the 2-node images. *Qwen4 has one ungraded infrastructure error at 2x and one graded failure at 4x: graded counts are 12 / 11 / 12, 35 total; the table retains fixed attempt denominators. Its cache-read tokens are unmeasured.
- **Flash Next:** starts 2026-12-20 UTC; FP4, TensorFold, native arm64. *Graded counts are 8 / 0 / 0 (8 total); ungraded infrastructure errors are 4 / 12 / 12 (28 total), retained in the fixed attempt denominators. All 8 graded attempts passed; the 0/12 cells do not mean 12 graded failures. Phase means are 1029.74 / 138.35 / 89.09 s, including infrastructure attempts. Of the 28 `budget_metrics_missing` attempts, 27 ended with provider `NoRoom` errors; one completed but had incomplete egress metrics. These times are not normal model response speeds. Requested model: `qwen3.8-flash-next-fp4`; actual response model matches in the 8 graded records and is unrecorded in the other 28. Cache-read tokens are measured in 8 attempts and missing in 28. Saved launcher hashes were checked; the OpenCode Dockerfile is not pinned in the manifests. Historical results below are separate.
- **Conditions and provenance:** OpenCode runs use isolated candidate containers (4 CPU, 8 GiB), a 3,600 s wall budget, 128,000 output tokens, 200 model-emitted tool calls and 200 upstream requests per attempt; grading timeout is 1,800 s. Saved OpenCode Dockerfile provenance is incomplete. Sonnet is an October 2026 cloud-model run using Claude Code on the host, with client version and saved launcher unavailable. Tool permissions, isolation, image IDs, cache and execution conditions are not established as equivalent across all rows. These limitations remain visible rather than suppressing measured results; per-attempt values, UTC dates and manifest SHA-256 hashes are in the linked archive.

### Reference results

Historical configurations with actual repository records are kept separately. These totals use their original denominators, not the main table's `/36`; client versions are unrecorded, except for the December 2026 row, whose [run records](docs/run-records.md#december-2026-dgx-spark-runs) give Claude Code 2.1.293. Hardware node counts are not inferred. Node counts and measurement conditions for the four-case December runs are in the [December 2026 DGX Spark run records](docs/run-records.md#december-2026-dgx-spark-runs); those single-attempt runs do not enter the main comparison table.

| Model / configuration | Client | Recorded passes / attempts | Record (UTC) |
| --- | --- | ---: | --- |
| Ornith 1.5 35B-A3B (NVFP4) | Claude Code (Docker) | 9/12 | [2026-10](docs/run-records.md#ornith-oct) |
| Ornith 1.5 35B-A3B (NVFP4, 128K) | Claude Code (Docker) | 7/12 | [2026-10](docs/run-records.md#ornith-128k-oct) |
| Ornith 1.5 122B (EXL3) | Claude Code (Docker) | 9/12 | [2026-10](docs/run-records.md#ornith-122b-oct) |
| Qwen3.8 Flash Next (FP4) | Claude Code (Docker) | 11/12 | [2026-10](docs/run-records.md#qwen38-oct) |
| Claude Haiku 5.5 | Claude Code (host) | 12/12 | [2026-10](docs/run-records.md#haiku-oct) |
| DeepSeek V4.1 Flash 1214 (1-bit, 32K) | Claude Code (Docker) | 0/4 | [2026-12-16](docs/run-records.md#deepseek-1bit-32k) |

When adding a benchmark case, run it on the other active models under the same settings. Retain older records in the archive.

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

**Evaluation scope and drafts**

- Official evaluation covers only the 4 ready cases registered in `cases/catalog.json` (ALG-001, ALG-002, INT-001, and FEAT-001); all four are C++ / ROS 2 cases.
- Public starters under `cases/drafts/` (8 topics, 10 language units: 8 Python, 1 C++17, and 1 Rust 2021) are unpromoted drafts. They are not registered in the catalog and are excluded from official evaluation results.
- Comparing the same topics across Python, C++, and Rust is a future design-stage plan documented in [docs/language-matrix.md](docs/language-matrix.md), not the current release state.

## Usage

Requires Python 3.10 or later. The static checks below use only the standard library. Separately, the baseline comparison test (`tests/pytest/test_compare_baselines.py`), which needs pytest 9.1.0 ([setup, in Japanese](docs/baseline-snapshots.md#出力と終了コード)). The commands currently perform static catalog checks and do not run models, ROS, or cases. Running cases additionally needs the non-public bundles and scoring tests, Docker, and the case images ([building them with `build-images`, in Japanese](docs/portable-host.md#ネイティブイメージの構築)). Building the INT-001 image also needs Autoware interface specs that you prepare yourself, and isolated live-model runs need Docker Engine 28 or later ([sandbox, in Japanese](docs/sandbox.md)).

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
- GitHub-hosted CI runs the unit tests and the pytest baseline comparison test, and checks the catalog, Python syntax, the baseline snapshot schema JSON, and whitespace in diffs. It does not start ROS or models. See [CI operations](docs/ci.md).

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
