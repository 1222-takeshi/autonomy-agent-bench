# Case conventions

Common conventions for every new case, so quality, naming, structure and test
level stay uniform across many authors. This is a proposal that supports
the roadmap in issue #62; it does not change
[cases/catalog.json](../cases/catalog.json), [protocol.md](protocol.md),
scoring, pass lines or ready status. Numeric limits and promotion rules are
**owner decision required**; none are set here.

## Layout

Each case keeps its public materials in one directory with a fixed shape:

```text
<case-dir>/
  README.md        task statement, interface, allowed libraries, limits
  starter/         code the candidate edits, plus its public tests
  generator/       seeded data generator and its version
  samples/         small public sample inputs (regenerable)
  meta/            case metadata, provenance, hashes, tolerance policy
```

Bundles, hidden tests, reference fixes, controls, raw results and verification
records are not in this layout; they stay outside the public repository (see
[Outside the public repository](#outside-the-public-repository)).

## Naming

- **Cases:** a stable ID `<track>-<number>` (for example `ALG-001`), assigned
  only when the case is adopted. Provisional roadmap IDs are not reused as
  catalog IDs without an owner decision.
- **Files and directories:** lowercase, words separated by underscores,
  descriptive of content; no spaces, no dates, no author or tool names.
- **Functions and modules:** lowercase with underscores; the public entry point
  named in the README is the only name graders may rely on.
- **Metrics:** lowercase with underscores, unit as a suffix
  (`cross_track_error_m`, `solve_time_s`), one meaning per name, same name across
  cases when the meaning is the same. Counts and ratios say so in the name.
- **Seeds and variants:** `seed_<n>`; public practice variants are labelled
  `practice`, never `held_out`.

## Language and dependencies

- Standard library first. Add a dependency only when the task is pipeline
  work rather than library replacement, and state it in the README.
- Every dependency is pinned to an exact version, license-reviewed and listed in
  the case metadata. No network access at run time and no downloads in tests.
- The allowed-library list is part of the contract; a case that forbids a
  library (for example SLAM from scratch) says so and has a mechanical check.
- One language per case unless the task is explicitly about integration.

## Determinism, seeds and generators

- Every generator takes an explicit seed, has a version string, and produces
  byte-identical output for the same seed and version on the pinned environment.
- No dependence on wall-clock time, host load, locale, unordered iteration or
  hash randomization; tie-breaking is deterministic.
- Held-out seeds are produced by the same generator but are never committed.
  Public samples are regenerated from public seeds and checked by hash.
- Generated data is synthetic only (see the synthetic data policy in the
  roadmap). Ground truth is written separately from the candidate-visible sample.
- Floating-point tolerance and its rationale live in the case metadata.

## Interface contract

- The README states inputs, outputs, units, coordinate frames, error behaviour
  and the single entry point. Formats are plain text, JSON or similar and have a
  schema or worked example.
- Grading uses outputs only: files, return values, published messages, saved
  state. Internal names, private helpers and call order are not graded.
- Invalid input behaviour is specified (reject, ignore or report) and checked.
- Editable paths are listed; everything else in the starter is read-only for the
  candidate and verified by hash.

## Test levels and controls

Every case has grader-owned checks at four levels:

| Level | Purpose |
|---|---|
| normal | Intended behaviour on the public sample |
| edge | Boundaries, limits, degenerate inputs, held-out seeds or scenes |
| invalid | Inputs that must be rejected, ignored or reported without crashing |
| regression | Existing tests and adjacent behaviour still hold |

And four controls, run before adoption:

| Control | Expectation |
|---|---|
| baseline | Unmodified starter fails the intended check |
| reference | A maintained correct change passes all four levels |
| wrong patch | A plausible but incorrect change fails at least one check |
| regression control | The reference change keeps existing behaviour |

Controls are repeated as the protocol requires and compared for stability.
Tests are deterministic, offline, and finish well inside the grading budget. A
flaky check is fixed or removed, never retried until it passes.

## Code style and size

- Readable, conventional style for the language; a formatter or linter
  configuration is committed with the starter where one exists.
- Small, single-purpose functions; clear names over comments; no dead code, no
  generated or minified code in the starter.
- Keep starters and tests small enough to review in one sitting. Size limits per
  case type are **owner decision required**; split a case rather than grow it
  past what a reviewer can read.
- Pull requests follow the repository rule: a minimal coherent change, split
  when large.

## Documentation each case ships

- README with task statement, interface contract, allowed libraries, editable
  paths and what is graded at category level (not the hidden checks).
- Metadata: version, source kind (candidate until verified), tolerance policy,
  generator version, seed policy, budgets, dependency pins.
- Limitations of the generator and of the case, including known shortcuts.
- A short public authoring note with assistance and date categories. Record
  exact tool and model identifiers and dates privately.

## Outside the public repository

Never commit: reference fixes or solutions, hidden tests, held-out seeds or
scenes, candidate bundles, other solutions, raw results, large or generated
artifacts, third-party data, secrets or credentials, real host names, user names
or absolute paths. Record hashes and generator versions instead. Issues, pull
requests and logs are public and follow the same rule.

## Review checklist

Mechanical verification:

- [ ] Repository test suite and catalog check pass; syntax, JSON and relative
      links valid; `git diff --check` clean.
- [ ] Secret, host and path scan of the diff is clean.
- [ ] Generators reproduce public samples by hash; two runs give identical output.
- [ ] All four test levels exist; all four controls behave as expected.
- [ ] Dependencies pinned; no network use; candidate writes stay within the
      allowed workspace paths, and the external controller keeps grading
      artifacts outside the workspace.

Independent review by a different model or a human maintainer. Apply the
repository requirement for 2–4 read-only reviewers before merge:

- [ ] Task statement is unambiguous and solvable from the public material alone.
- [ ] Hidden checks are fair: they test the stated contract, not unstated
      choices.
- [ ] No leakage of reference solutions, hidden tests or held-out data in the
      starter, metadata, issue or pull request.
- [ ] Shortcuts (hard-coded outputs, reading grader paths, branching on the
      environment) are considered and detected or prevented.
- [ ] Naming, layout and documentation follow this document.

Resolve all BLOCKING and IMPORTANT findings before merge.

## Definition of done by maturity level

| Level | Done when |
|---|---|
| Prototype | Layout, README and generator exist; public sample reproduces; normal check runs; marked draft with source kind candidate; no claim about real-world origin |
| Verified candidate | All four levels are exercised and each control produces its expected outcome; determinism shown across repeated runs; mechanical review checklist complete; independent review done with no blocking findings; still draft |
| Ready candidate | Verified candidate plus the protocol's repeated reproduction evidence and required ready metadata, including an eligible verified source kind, documented tolerances and budgets, and confirmation that no sensitive or private material is public |

Ready promotion is an **owner decision required**. The owner reviews execution evidence
separately from the static metadata check before promotion. A catalog containing drafts is expected to fail a ready-only
check; drafts are never rewritten as ready to make it pass.
