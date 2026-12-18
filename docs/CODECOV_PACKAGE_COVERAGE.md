# Native package coverage publication

Status: Source candidate; hosted and receiving-main qualification pending.

The Quality workflow publishes the two Python package measurements already
produced by the complete repository gate. This implements the bounded consumer
increment for [repository-standards issue 3](https://github.com/edithatogo/repository-standards/issues/3).
The [engineering hardening track](../conductor/tracks/v1_engineering_hardening_20260714/plan.md)
owns the implementation and its qualification record.

## Measured scope

| Native package | Authored source | Existing coverage gate |
| --- | --- | --- |
| Contract tooling | `contracts/tools/src/pic_contracts/` | `make test`, branch coverage, 80% combined floor |
| Fixture converters | `converters/fixtures/src/pic_fixture_converters/` | `make converter-test`, branch coverage, 80% combined floor |

`make check` continues to run every existing audit, lint, example validation and
native test command. Its two package coverage floors remain unchanged. The
Quality job constrains coverage.py to 7.18.0 so capture and export use the same
analysis version. The other native workflows, platform matrix and release gates
remain separate checks.

Root tools, harnesses, studies, demos, optional adapters and staged external code
are outside this report's measured scope. Their tests remain part of the native
gate where already configured. Package coverage supplies software engineering
evidence; it does not certify fixtures, policy interpretations, legal or clinical
outcomes, independent adoption, or v1 release readiness.

## Source and report binding

After `make check` succeeds, `tools/coverage_report.py` reads exactly the two
native `.coverage` databases. It requires real branch measurements and matching
capture/export versions. It compares every reported Python file and both package
configurations with the actual tested Git tree, retaining the full repository
paths. Every tracked Python file in the declared scope remains represented,
including unexecuted and zero-line modules. Changed, untracked, symlinked,
out-of-scope, empty or invalid measurements fail export.

The exporter uses the public coverage.py
[analysis API](https://github.com/coveragepy/coveragepy/blob/3fd8953312e9be7e2cf91bb24ab01b1fb84ffeb8/coverage/control.py)
and a fresh [JSON report](https://github.com/coveragepy/coveragepy/blob/3fd8953312e9be7e2cf91bb24ab01b1fb84ffeb8/coverage/jsonreport.py).
Executable and missed lines must match source analysis; branch fractions retain
the executed and missing edges. The resulting Cobertura report contains only
validated source measurements. A receipt records source blobs and SHA-256
digests, package/configuration/database identities, report digest, tested commit,
source tree, workflow run and run attempt.

The producer uploads exactly `coverage.xml` and `receipt.json`. Its output names
that artifact's immutable ID and both file digests. The publisher downloads only
that ID and checks the files, digests, revision, attempt, scopes and semantic
counts before requesting Codecov ingestion. It creates a new empty directory for
the upload's network root. There is no source checkout, package installation or
repository-code execution in the OIDC job.

The uploader uses the immutable Codecov action revision
`303a32d7a59b442fa8d48b6a1cc6825c09c847a5` and CLI `v11.3.2`, one explicit report,
disabled report discovery and path fixes, and the no-op plugin. Upload errors
fail the job. Fork pull requests run the producer's ordinary checks but do not
receive the publisher's OIDC permission. Pull-request merge coverage retains the
actual tested merge SHA; it is never relabelled as the pull-request head SHA.

## Local evidence — 18 December 2026

The exact implementation/test postimages at staged tree
`c1c8a014d4a97761d9715a33dfc5ece55dd09795` passed
`make check AS_OF=2026-12-18` under Python 3.12.16 and uv 0.11.8: **331 tests**
across the eight native suites. This includes 23 new export/publication boundary
tests. Ruff, formatting, actionlint 1.7.12 and the existing workflow-security
command also passed. Zizmor retained its existing 15 suppressions and default
offline audit limitation; this change adds no suppression.

The two native package results were:

| Scope | Files | Executable lines | Positive-hit lines | Full / partial / missed lines | Covered / total branch edges | Native combined coverage |
| --- | ---: | ---: | ---: | --- | --- | ---: |
| Contract tooling | 15 | 749 | 649 | 590 / 59 / 100 | 293 / 360 | 84.94% |
| Fixture converters | 3 | 294 | 279 | 271 / 8 / 15 | 90 / 98 | 94.13% |

The canonical local XML SHA-256 is
`e81d333450dae214458783fe6d27c3358a059150de7908d7d9d4fe4c34355cf1`.
The actual inline publisher verifier accepted this artifact and verified a new
empty network root. The local receipt binds the unchanged measured source to
base commit `5c9f0dce639d09c87161a0eb02a42c62e27be520`; implementation and tests
were staged, and the final documentation was added afterward. This is local
precommit evidence, not a published-commit or provider receipt. Positive-hit
lines include partial branches; provider percentages must be read from the
actual processed report rather than inferred from the native combined metric.

The first full-gate attempt stopped at the existing history tests because this
runtime lacked `git subtree` (99 passed, two failed). After installing the
matching official Git 2.56.1 contrib utility in a task-owned directory, a second
attempt exposed historical objects absent from the initial filtered clone
(100 passed, one failed). Fetching the complete existing history resolved that
runtime prerequisite. The third unchanged full command passed; both failures
and the supplier/history receipts remain retained. No test or gate was removed.

## Receiving qualification

Before recording an accepted provider scope, obtain the exact published-head
native and protected checks, the isolated upload result, and Codecov's processed
report and genuine provider-issued status for the receiving main commit. Check
the actual report paths, counts and partial-line semantics against the producer
artifact; account explicitly for any zero-line modules omitted by the provider.
An upload acknowledgement alone does not satisfy that evidence requirement.
Existing analyst, fixture promotion, external communication, signing and release
decisions retain their separate owners and gates.
