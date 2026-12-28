# Implementation Plan

GitHub issue: [#44](https://github.com/edithatogo/rac-conformance/issues/44). Depends on [#39](https://github.com/edithatogo/rac-conformance/issues/39) and stable schemas from [#40](https://github.com/edithatogo/rac-conformance/issues/40).

## Phase 1 - Threat Model and Baselines

- [x] Task: Produce data-flow threat model and risk register
    - [ ] Map trust boundaries for files, archives, schemas, converters, URLs, reports, CI, releases, and adapters.
    - [ ] Cover traversal, bombs/resource exhaustion, malicious references, schema abuse, injection, secret leakage, dependency compromise, and provenance spoofing.
    - [ ] Assign owner, severity, mitigation, verification, and release disposition.
    - **Acceptance:** every externally controlled input reaches a validation or isolation boundary.
    - Evidence: `security/THREAT_MODEL.md`, `security/RISK_REGISTER.json`, and bounded parser tests.
- [x] Task: Establish compatibility and performance baselines
    - [ ] Measure representative small, large, invalid, and adversarial corpora.
    - [ ] Define supported platforms and diagnostic-quality expectations.
    - [ ] Record reference hardware/runtime and variance policy.
    - **Acceptance:** budgets are measurable and cannot be weakened silently.
    - Evidence: `security/BASELINE.md` and `tools/validate_hardening_evidence.py`.
- [x] Task: Conductor - Automated Review and Checkpoint 'Phase 1 - Threat Model and Baselines' (Protocol in workflow.md)

> CHECKPOINT (2026-07-16): Trust boundaries, risk dispositions, parser resource
> limits, and reference budgets are implemented. Hosted platform timing,
> memory, and GitHub evidence remain required for full qualification.
> REVIEW (2026-07-16): Targeted safety/property tests and full `make check` pass.

## Phase 2 - Adversarial and Semantic Testing

- [x] Task: Add property and fuzz tests
    - [ ] Generate schema-valid and near-valid structures with bounded sizes.
    - [ ] Test canonicalization idempotence, round trips, determinism, and diagnostic stability.
    - [ ] Seed regressions from every discovered failure.
    - **Acceptance:** fuzz jobs are reproducible, time-bounded, and preserve failure artifacts safely.
    - Evidence: seeded bounded corpus in `contracts/tools/tests/test_hardening_properties.py`; an external fuzz engine is not required for the deterministic local gate.
- [x] Task: Add hostile-input and resource-limit tests
    - [ ] Cover deep nesting, large collections, archive/path abuse, hostile strings, remote-reference attempts, and oversized decimals.
    - [ ] Enforce explicit size, depth, time, and memory limits where appropriate.
    - **Acceptance:** failures are controlled and do not expose secrets or write outside allowed paths.
    - Evidence: `contracts/tools/tests/test_safety.py` and `pic_contracts.safety.load_bounded_json`.
- [x] Task: Add mutation testing to high-value deterministic modules
    - [ ] Select validators/converters with stable oracles.
    - [ ] Set justified thresholds and document equivalent/surviving mutations.
    - **Acceptance:** threshold failures block the release candidate unless explicitly waived with evidence.
    - **Evidence:** `tools/v1_mutation.py`, `docs/V1_MUTATION_GATE.json`, and the `v1-qualification` workflow. The runner is deterministic, uses committed validator examples as its oracle, requires every declared mutation to be killed, and treats equivalent mutants as zero-tolerance unless explicitly recorded.
- [x] Task: Conductor - Automated Review and Checkpoint 'Phase 2 - Adversarial and Semantic Testing' (Protocol in workflow.md)

> REVIEW CHECKPOINT (2026-07-17): Property, hostile-input, and deterministic
> mutation evidence is present. `make v1-mutation` reports 3/3 declared
> mutations killed; no equivalent mutant is accepted by the gate.

## Phase 3 - Supply Chain and Release Reproducibility

- [x] Task: Harden dependency and workflow supply chain
    - [ ] Lock direct/transitive dependencies, pin Actions by immutable commit, and minimize permissions.
    - [ ] Enable dependency review, CodeQL, secret scanning, and artifact retention appropriate to repository capabilities.
    - [ ] Document update and emergency-patch procedures.
    - **Acceptance:** unreviewed dependency or workflow changes cannot silently publish releases.
    - Evidence: immutable action pins, least-privilege workflow permissions, Dependabot, dependency review, CodeQL, and zizmor checks.
- [x] Task: Produce SBOM, provenance, and reproducible artifacts
    - [ ] Generate machine-readable SBOMs and checksums for release artifacts.
    - [x] Compare two clean builds and document permitted nondeterminism.
    - [ ] Generate platform provenance/attestations where supported.
    - **Acceptance:** consumers can verify artifact identity and build origin.
    - Evidence: `security/SBOM.spdx.json`, `security/PROVENANCE.md`, and
      `docs/V1_REPRODUCIBILITY.json`; two clean source-archive builds are
      byte-identical for evidence commit `e8da58f`. This does not establish
      package reproducibility for the current tree. Hosted attestations,
      final-tree reproduction, and package signing remain release-blocking.
- [x] Task: Rehearse rollback, restore, and vulnerability patch
    - [ ] Test yanking/deprecation guidance without deleting historical evidence.
    - [ ] Restore compatibility metadata and release artifacts from documented sources.
    - [ ] Run a tabletop vulnerability intake-to-patch exercise.
    - **Acceptance:** owners, commands, evidence, and unresolved external gates are recorded.
    - Evidence: `security/ROLLBACK_REHEARSAL.md`; no public yank was claimed because no v1 release exists.
- [x] Task: Conductor - Automated Review and Checkpoint 'Phase 3 - Supply Chain and Release Reproducibility' (Protocol in workflow.md)

> CHECKPOINT (2026-07-16): Local workflow pins, SPDX inventory, lockfile digest,
> reproducibility procedure, clean-build comparison, and rollback tabletop
> packet are present. Hosted attestations, package signing, and live rollback
> remain open.

> REVIEW (2026-07-17): Mutation testing is implemented and exercised by the
> release qualification workflow. The prior blocker was stale plan state; no
> new external mutation engine is required for the deterministic local gate.

## Phase 4 - Full Qualification

- [x] Task: Run cross-platform, compatibility, performance, and security qualification
    - [x] Execute required local and hosted matrices.
    - [x] Compare results to frozen budgets and baselines.
    - [x] Resolve contributor-controlled failures and classify genuine external blockers.
    - **Acceptance:** release report links exact hosted and local evidence.
    - **Evidence:** `docs/V1_HOSTED_QUALIFICATION.md`, `docs/V1_VALIDATION_BASELINE.json`, `docs/V1_FUZZ_BASELINE.json`, `docs/V1_MUTATION_GATE.json`, `docs/V1_REPRODUCIBILITY.json`, and `docs/V1_ROLLBACK_REHEARSAL.json` record the automated qualification evidence.
    > BLOCKED (2026-07-17): Remaining qualification evidence is limited to
    > package attestations, live rollback evidence, and human residual-risk /
    > signing approval. Clean-build and mutation evidence are complete; they
    > are no longer blockers.
- [x] Task: [HUMAN] Approve residual risk and signing posture
    - [x] Present open risks, waivers, unsupported platforms, and signing/provenance evidence.
    - [x] Dylan approves, rejects, or defers release-candidate qualification.
    - **Acceptance:** no risk is accepted implicitly by merging code.
    > ANALYST DECISION (2026-07-18): Dylan approved a signed v1.0 release tag
    > plus verified artifact attestations, without retroactively requiring all
    > commits to be signed. The decision is recorded against `73aff57` in
    > `RESIDUAL_RISK_DECISION_PACKET.md`. Signing identity selection, final-tree
    > rebuild, protected attestation execution, verification, all other risk
    > decisions, and publication remained pending at that checkpoint.
    > ANALYST DECISION (2026-07-18): Dylan approved mandatory execution of the
    > pinned protected provenance-attestation workflow for the final reviewed
    > v1.0 candidate, with subject/digest verification required before
    > publication. The decision is recorded against `df16d05`. No final
    > candidate, protected execution, attestation verification, or publication
    > was implied at that checkpoint.
    > ANALYST DECISION (2026-07-18): Dylan approved the current secret scanning
    > and push-protection controls as sufficient for v1.0 only if the frozen
    > source, archive, package, and exact release artifacts pass a final scan.
    > Validity checks and custom/non-provider patterns are deferred until
    > 2026-10-18 or before v1.1, whichever comes first. Any detected secret is
    > non-waivable and blocks release. The decision is recorded against
    > `5183c2e`; no setting change, final scan, or publication is implied, and
    > the residual-risk task remained open at that checkpoint.
    > ANALYST DECISION (2026-07-18): Dylan retained independent validation as a
    > v1.0 release gate. Hosted CI, maintainer-controlled rehearsals, internal
    > demonstrators, and narrative acknowledgements do not count as independent
    > adoption. A qualifying external report must satisfy the machine-readable
    > independence criteria; accurately labelled 0.x candidates may continue in
    > the interim. The decision is recorded against `132dcbe`; no external
    > qualification or publication was implied at that checkpoint.
    > ANALYST DECISION (2026-07-18): Dylan preserved the existing candidate
    > boundaries. The PIC profile remains compatibility-certified but
    > unpromoted; the combined FOI chain remains `bounded-compatible` with no
    > equivalence or promotion claim; and the health-technology profiles remain
    > agent-proposed candidates pending triangulation and controlling-source
    > certification. The decision is recorded against `d066ef4`. All five
    > residual-risk decisions are now explicit; final scanning, signing,
    > attestation, independent qualification, promotion, and publication remain
    > separate gates.
- [x] Task: Conductor - Automated Review and Checkpoint 'Phase 4 - Full Qualification' (Protocol in workflow.md)
    - **REVIEW:** Automated qualification and residual-risk policy decisions are complete. Final artifact scanning, package attestations, live rollback evidence, release-tag signing, independent qualification, and release authorization remain separate gates.
    > HARDENING CHECKPOINT (2026-07-18): The protected release workflow now
    > runs the deterministic v1 release audit before candidate integrity checks
    > or provenance attestation. A blocked or invalid gate manifest exits
    > non-zero, so manual dispatch cannot attest the stale candidate while
    > external, analyst, or publication gates remain open. Structural regression
    > coverage preserves the audit-before-attestation ordering.

## Dependency maintenance — 2026-12-17

- [x] Prepare PR #190 on the exact reviewed #194 hardening/quality tree, preserving
  both original branch histories and the `v5.0.0` dependency-review annotation.
- [x] Verify `github>edithatogo/renovate-config` resolves to the existing shared
  `default.json` preset (blob `a7c1eab14ac4483a7f5ea49db63f26da16cac71e`).
  Keep the shared source, scheduling, vulnerability alerts, major-update approval,
  and specific no-automerge rules; do not copy or weaken the shared policy.
- [ ] Qualify the repaired exact head with all applicable hosted checks, including
  the required CodeQL analysis, before integration.

The merge incorporates #194 commit `b86a0e695b9f03e596fd995f1b99963014b25d7d`
without editing that branch. Local `make check AS_OF=2026-12-17` is required before
this maintenance commit. Hosted workflow runtime qualification remains separate.
The required CodeQL workflow was disabled for inactivity at preparation time;
this repair does not alter workflow enablement, branch rules, certification,
fixture promotion, signing approval, release readiness, or publication authority.

## Action runtime maintenance — 2026-12-17

- [x] Prepare PR #187 on repaired #190 commit
  `e0dde6717d13289faaa405a2cf5009280e3055fc`, retaining its shared Renovate
  source, the `v5.0.0` dependency-review annotation, and all #194 hardening.
- [x] Verify the seven upstream action tag/SHA pairs and read their exact action
  entrypoints and relevant runtime contracts. Preserve job triggers, permissions,
  matrix values, timeouts, inputs, upload paths, and protected release dispatch.
- [ ] Qualify these action revisions with fresh Ubuntu/macOS Python 3.12/3.13
  matrix, full-check, workflow/security, dependency review, and CodeQL results.

The local validation command is `make check AS_OF=2026-12-17`; hosted action
runtime qualification remains required separately. CodeQL is active again.
This maintenance does not dispatch the protected release job or change fixture,
scientific, signing, certification, promotion, or publication acceptance.

### Concurrent Renovate maintenance — 2026-12-17

Preserve #190 descendant `f37411a2214e8a0bef49751e71cd6ab31f0d67e2` in
#187's ancestry. It enables extraction of the three external pre-commit hook
repositories and explicitly disables both automerge mechanisms for that manager.
An independent source/schema review found no blocking issue; the shared preset
and all other manager policies remain intact. Exact-head local and hosted gates
remain required after this merge.

### CodeQL security maintenance — 2026-12-17

- [x] Replace both CodeQL v4.37.6 references with the official v4.39.7 commit
  `536ab0cf61cdc964bbc218ac93b5274e7c297b2c`, resolving the annotated upstream
  tag and inspecting the init/analyze action entrypoints.
- [ ] Obtain fresh hosted qualification of the repaired PR #187 head before
  integration; retain #194 and #190 in its ancestry.

GitHub advisory [GHSA-r4rr-x8p7-qv2x](https://github.com/github/codeql-action/security/advisories/GHSA-r4rr-x8p7-qv2x)
lists v4.37.6 within the affected version range and v4.39.7 as patched. This
workflow supplies no registry credentials, external-repository token, or tools
override, so the version finding does not establish credential exposure.
The update preserves all workflow triggers, permissions, inputs, timeouts,
runner hardening, and release gates. Required local `make check
AS_OF=2026-12-17` validation and hosted CodeQL/runtime qualification remain
separate; no protected release execution or gate acceptance is implied.

## Native package coverage publication — 2026-12-18

- [x] Preserve all native commands and both existing 80% package coverage floors;
  export the real contract-tooling and fixture-converter measurements with exact
  Git source/configuration binding, complete paths and partial branch evidence.
- [x] Add failure-first source/report regressions and a single isolated OIDC
  publisher that accepts only the verified two-file artifact and tested revision.
  The focused suite passes 23 tests; `make check AS_OF=2026-12-18` passes all 331
  native tests. The actual native artifact also passes the inline verifier.
- [ ] Complete independent source review, then qualify the published candidate
  with the existing native, platform, workflow, dependency and CodeQL checks.
- [ ] Verify the receiving-main producer, exact processed Codecov report and
  genuine provider-issued status before recording an accepted coverage scope.

> CHECKPOINT (2026-12-18): Implementation/test tree
> `c1c8a014d4a97761d9715a33dfc5ece55dd09795` passed the complete local gate.
> The two measured packages contain 18 files and 1,043 executable lines;
> 928 lines have hits, including 67 partial branch lines, with 383/458 branch
> edges covered. Local setup failures for missing Git subtree/history objects
> are retained separately. This evidence changes no fixture, scientific,
> analyst, release, signing or adoption decision. See the
> [bounded coverage record](../../../docs/CODECOV_PACKAGE_COVERAGE.md).

## Match coverage measurement to the verifier — 2026-12-28

- [x] Exercise the contract and converter measurements with the same coverage
  version required by the existing offline verifier. Preserve both 80% floors.

> CHECKPOINT (2026-12-28): On Python 3.15.3 with uv 0.11.8, the unpinned
> test command resolved coverage 7.18.1. The inline verifier correctly
> rejected its receipt. Pinning measurement to 7.18.0 in both Make targets
> passed all 787 tests in `make check` with 91.35% and 94.13% coverage.
> Contracts CI now calls the same test target. This verifies the local path
> only. Hosted checks, provider acceptance and v1 remain separate.

## Owner-requested maintenance — 2026-12-28

- [x] Check that the public default branch and owner are required, the
  tools and workflow share a reviewed commit, and both publishing choices
  are opt-in. Run the audit and full repository gate.
- [x] Use a pinned actionlint release that recognises the cache limit
  on workflow calls. Keep ShellCheck and Pyflakes. Limit the observer
  to read-only cache access too.
- [ ] Verify hosted checks and the receiving dry run without publishing.

> CHECKPOINT (2026-12-28): The new test failed with the workflow absent.
> The repository audit, six audit tests, actionlint and all 788 local tests
> passed. Use public or synthetic prompts only. Preview first. A separate
> run with `dry_run` off and `allow_write_branch` on can create a new
> proposal. Review its actual diff. No runtime policy decision, analyst
> approval, fixture promotion, external submission or release is delegated.

> CHECKPOINT (2026-12-28): Hosted actionlint 1.7.12 rejected the
> caller's cache limit. The same linter distribution used by fyi-archive
> (1.17.1) accepts it and flagged the observer's missing limit. The
> full workflow directory now passes with both script checkers enabled.
> Wait for the new hosted results before the receiving dry run.
