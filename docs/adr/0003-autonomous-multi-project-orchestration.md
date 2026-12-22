# ADR-0003: Autonomous multi-project orchestration

## Status

Accepted architecture for Issue #85 under the [Owner-approved assurance contract](https://github.com/danielbyon/development-process/issues/85#issuecomment-7861352466). This implementation does not merge, publish, promote, install, activate, or adopt the amendment.

## Context

The previous process required individual Owner approval for each ticket's assurance contract and merge, with serial execution as the normal scheduling path. That model did not scale across independent projects even when Owner had already approved a clear portfolio boundary. At the same time, a standing merge authority creates new failure modes: stale assignments, group-wide conflicts, ambiguous acceptance chronology, self-qualified compatibility evidence, mixed Skill inventories, and attempted retrospective readiness.

The release system also needs to move from three Skills to five without weakening historical release verification. Existing releases, the #82 acceptance identity, the unchanged #83 preparation record, v1.1.2, the #84 promotion, and existing task pins must remain verifiable.

## Decision

### 1. Bound authority in existing task evidence

Use five task-scoped roles: Owner, Orchestrator, Planner, Implementor, and Independent Reviewer. Add Planner as the read-only planning role and Independent Reviewer as the named non-authoring review role. Keep role assignment and transfer in existing task records.

A standing mandate identifies assigned projects, accepted work, permitted operations, conditions and exclusions, effective policy and threat-model identities, source approval, and revocation state. Orchestrator may establish conforming assurance contracts, approve delegated plans, schedule work, and integrate final `READY` changes only within that record. Owner retains material decisions, substantive exceptions, unmandated or exceptional integration, and prospective revocation. No component can create or broaden its own authority.

### 2. Separate assurance, threat, and evidence identities

Under a valid mandate, Orchestrator establishes a conforming Threat Model & Qualification Strategy without duplicate Owner approval. Work outside the mandate and material expansion or relaxation still require Owner approval.

The universal threat model is versioned with the policy and identified by release tag, resolved policy revision, and Git blob SHA. Approved project overrides contribute their amendment identities to the effective model. Missing established overrides or unresolved contradictions block affected decisions. External guarantees are reassessed only on credible contradiction or after credible, relevant, reasonably testable first-party explanations and remedies are exhausted.

### 3. Schedule with supersession and group-wide checks

Concurrent implementation is the default under a valid mandate. Orchestrator inspects the whole proposed group for assignments, interfaces, files, migrations, mutable resources, shared tests, infrastructure, hardware, and integration order. Pairwise checks are insufficient. Only affected work is serialized when conflicts or unverified compatibility require it.

One current assignment governs each conflicting operation. Supersession explicitly replaces prior implementation, merge, or cleanup authority. Before resumed mutation, the successor establishes that the former execution stopped writing or isolates resources it could still modify.

### 4. Enforce readiness before integration and verify it afterward

Protocol-2 acceptance binds exact base, head, tree, review, Orchestrator inspection, required CI and checks, compatibility evidence, inventory, threat-model identity where applicable, lifecycle resolution, and mandatory-feedback disposition. It is an append-only Orchestrator-authored comment identified by comment ID and SHA-256 of the exact body. The authenticated account and existing task assignment establish Orchestrator authority; the Owner account alone does not.

A `READY` verdict records technical readiness under the applicable merge authorization. A `READY WITH EXPLICIT EXCEPTION` verdict is a separate Owner decision outside standing merge authority and is valid only with exact unedited Owner `exception_authorization` and `integration_authorization` records preceding the acceptance and binding the same base, head, and tree.

Holds may precede acceptance and may be target-scoped or acceptance-scoped. Revocations reference an existing acceptance. Same-head/base reissuance applies only to unchanged targets and explicitly supersedes the prior acceptance and resolves every applicable hold or revocation. A changed head, base, tree, inventory, threat model, or compatibility reference starts a new integration identity and requires fresh readiness evidence. Exactly one final unrevoked, unsuperseded acceptance applies.

Protocol-2 acceptance requires `created_at == updated_at <= merged_at`. Comment IDs order comments but not comments against a merge. Equal timestamps need exact merge-bound acceptance or lifecycle evidence. No waiting period or timestamp tolerance is introduced. Protocol-1 historical verification is unchanged.

For new releases, `production-pending` records an unverified host obligation. Live discovery follows catalog selection and does not gate merge, publication or promotion. Preserve historical checks, known failures, holds and revocations. Verify the immutable tag, package, same-release links, attestation and catalog before promotion.

An unresolved pre-merge hold blocks integration. A post-merge hold needs an authorized hold release and a still-valid original pre-merge acceptance. Post-merge revocation blocks autonomous release. Recovery uses a new Owner-authorized revert and re-land through normal review, CI, and fresh pre-merge acceptance. Historical merge and revocation evidence remains unchanged.

Orchestrator enforces these conditions immediately before integration. A final fetch alone does not protect the accepted base through the merge operation; strict up-to-date checks, a merge queue, or shared serialization where those mechanisms are insufficient protect it, and an unresolved external race blocks integration. The release controller performs retrospective verification and cannot independently prevent an unauthorized substantive merge.

### 5. Preserve release lineage across inventory versions

`three-v1` retains the historical three Skills. `five-v2` requires all five Skills and the same-release universal threat model. Source, candidate, protected base, bridge, and catalog-referenced release inventories are resolved independently. Candidate matches source; bridge matches protected base. Inventory authority is acceptance, the canonical declaration, and exact package contents, not a directory listing.

`native-skill-release-record-v1` remains supported for historical verification. `native-skill-release-record-v2` adds inventories, threat-model identity, and compatibility-reference evidence. All marker consumers share strict version-aware recognition: mechanical integration classification, candidate CI evidence, recovery, draft validation, and release-note protection. Mixed, duplicate, malformed, unknown, and unsupported records fail closed.

Historical acceptance identities retain their exact serialized form, including the digest. In particular, PR #82 remains:

```text
issuecomment-7849028684:000874e7e4099d03fdb2b13b32737c699ee700a15626d64285270b4e7afa544d
```

The unchanged #83 preparation record, v1.1.2 release, and #84 promotion must continue to verify end to end.

### 6. Authenticate compatibility references

A reusable reference is an exact prior integrated commit with authenticated, previously qualified discovery evidence. Verification binds its revision, tree, inventory, threat model, affected hosts, baseline, and observations. Self-references, unqualified references, substituted references, incomplete observations, cyclic inheritance, and non-prior references are rejected.

The affected-host set is the union of detected contract changes and explicitly declared `affected_hosts`. Identical files do not override a reported host failure. `RELEASE_COMPATIBILITY_HOLD` remains an independent promotion block. Focused requalification covers only affected hosts, and unaffected hosts inherit only contract-equivalent evidence from a qualified baseline.

The earlier isolated observation gate could not establish what users receive. Bind pending to the reviewed head without qualifying it. Only actual results from a selected release can establish new five-ID production evidence. Record each host on Issue #59. A failure stops distribution until an authorized newer release addresses it. See the [assurance delta](../production-discovery.md).

### 7. Keep cleanup and adoption bounded

Cleanup follows assigned role, provenance, artifacts, current authority, and capability. Generic approval is not repeated inside a valid mandate. Exact-target verification, integration, enrollment reconciliation, protected resources, primary-main synchronization, guarded removal, and artifact containment remain mandatory. Standing authority adds no machine-wide discovery or deletion, primary-checkout file deletion, broad process termination, history rewriting, or MCP lifecycle authority.

A qualified immutable release is not adoption. One explicit Owner action may adopt the amendment for named active tasks after immutable release. Existing task-bound evidence records the covered active tasks, approval, immutable amendment revision, effective scope, and each generic gate or repeated generic requirement the adoption supersedes. Only the named superseded generic rules change. Original pins, provenance, independently imposed restrictions, accepted obligations, failures, unverified results, substantive exceptions, prior amendments unless expressly superseded, and unfinished work remain. There is no implicit migration, retroactive authority, or reopening of completed work.

## Alternatives considered

| Alternative | Reason for rejection |
| --- | --- |
| Permanent blanket assurance approval | Loses project, operation, threat-model, restriction, and revocation boundaries. |
| Per-ticket Owner approval inside a valid mandate | Recreates handoff delay without improving evidence or material control. |
| Candidate-supplied compatibility self-reference | Creates apparent compatibility without a genuine prior authenticated observation. |
| Metadata-only affected-host detection | Misses real host failures when discovery files do not change. |
| Timestamp tolerance at the merge boundary | Allows post-merge acceptance to masquerade as pre-merge evidence and introduces arbitrary waiting. |
| Controller-only merge prevention | Retrospective evidence cannot prevent the merge. Orchestrator enforcement and repository protection remain necessary. |
| Directory-derived inventory | Allows omitted or substituted files to redefine the package contract. |
| Automatic migration of historical tasks | Rewrites pins, restrictions, amendments, and evidence. Adoption must be explicit and task-scoped. |
| Multiple independently active governance PRs | Exposes partial authority and incompatible verification states. One atomic PR keeps unimplemented governance inactive. |
| A test-only orchestration engine | Tests a simulation instead of production logic. Existing suites can exercise maintained production code and policy contracts. |
| Empirical agent-compliance testing | Excluded by the approved assurance contract and unnecessary for the machine-checkable invariants. |

## Failure modes

- Missing or overbroad mandate fields, stale revocation state, or broader generic rules overriding a narrower Owner restriction.
- Planner self-approval, reviewer-authored corrections presented as independent, or Implementor readiness and merge authority.
- Pairwise-independent scheduling that misses a conflict across the whole group, or a superseded writer continuing to mutate a shared resource.
- Unlinked, duplicate, branched, future, self-referential, cross-PR, edited, post-merge, revoked, or ambiguous-order acceptance evidence.
- Holds resolved without proving the hold existed and applied, or post-merge revocation treated as retrospective readiness.
- Self-qualified, unqualified, substituted, incomplete, or contradictory compatibility evidence.
- Inventory inferred from a directory, release records mixed across versions, or historical acceptance identity normalized away.
- Cleanup authority used to bypass exact-target, protected-resource, enrollment, primary-main, or process safeguards.
- Publication, activation, or release qualification treated as implicit historical-task adoption.

## Invariants

1. Confirmed in-scope or candidate-introduced P0/P1 defects remain non-waivable, and material in-scope P2 findings must be corrected.
2. Independent non-authoring review and direct Orchestrator inspection remain distinct and cumulative.
3. Every role acts only within recorded authority. No tool, credential, Skill, or test expands that authority.
4. Whole-group scheduling and assignment supersession precede concurrent mutation.
5. Acceptance and lifecycle evidence binds exact integration identity and unambiguous ordering.
6. Pre-merge enforcement remains separate from retrospective verification.
7. Historical protocol-1, `three-v1`, release, acceptance, and task-pin evidence retain their original meaning.
8. Compatibility reuse never overrides credible contradictory host evidence.
9. Cleanup authority never weakens exact-target, protected-resource, or owner-only lifecycle safeguards.
10. Results, failures, provenance, and unperformed obligations remain truthful.
11. Publication, activation, and adoption remain separate Owner-controlled decisions.
12. Issue #85 cannot authorize its own implementation, merge, release, activation, or adoption.

## Consequences

Owner can delegate a bounded portfolio without approving every routine handoff. Orchestrator assumes a larger assurance and scheduling responsibility and must maintain current mandate, assignment, lifecycle, and evidence state. Qualification shifts toward executable release logic, negative and mutation cases, policy-contract fixtures, and semantic inspection. No second orchestration service, scheduler, task-record schema, or test-only engine is introduced.

The package becomes five Skills while the release controller continues to verify three-Skill historical sources and mixed source/base lineages. Initial five-Skill host qualification and any affected requalification remain post-selection support obligations. `v1.2.0` is the provisional release recommendation. Release, catalog promotion, activation, and adoption require separate authorization after implementation.

## Hourly portfolio reporting amendment — Issue #89

Under a standing mandate, use the existing hourly schedule and correct unattended work as soon as it becomes actionable. Preserve whole-group conflict checks, supersession and writer isolation. A missing observation cannot establish that a writer stopped. A reporting label, clock or host capability grants no authority.

[PROCESS §§1, 2 and 4](../PROCESS.md#hourly-portfolio-report) define one task row, separate decision counts and independent clocks. Use existing mandate, tracker, handoff, execution, PR and delivery evidence. Only successful delivery advances the comparison baseline. Preserve unseen changes across interruptions and never replay a completed operation to recover reporting. This avoids a second source of truth and keeps the architecture and adoption boundaries above intact.

## Action before reporting and explicit selection — Issue #93

One active Orchestrator coordinates compatible work. At each observable trigger, reconcile the group and prior attempts, act within authority and verify the result before preparing the hourly snapshot. Check the final rendered message independently. Treat Task closed as release of capacity after verified obligations. Delivery controls retirement only. A zero Running count calls for investigation even when every prior row had a constraint. Evidence can justify inactivity.

[PROCESS §§2 and 4](../PROCESS.md#concurrent-scheduling-and-assignment-supersession) separate selection, admission and execution. Require explicit selection delegation for an independent choice. Preserve valid prior choices through dependency changes. Record a delegated use before admission and resume the same choice on recovery. This preserves progress without allowing tracking, assurance or a failed delivery to confer new authority. Standalone discovery stays terminal. See the [decision history](../DECISIONS.md#action-before-reporting-and-explicit-selection--issue-93) for the superseded rules.

## Amendment · Delivery and recovery within a task

A worker can finish before the first observation, accept work without starting it or disappear just after a mutation. A batch barrier also leaves useful capacity idle while an unrelated operation runs. Apply [PROCESS §§1 and 4](../PROCESS.md#4-worktrees-and-delegation-v3) to each operation on ordinary wakes and material changes. The sole Orchestrator schedules the group and owns recovery. Its assigned session coordinates read-only planning and separate independent review close to the source. A request for manual coordination changes delivery for that invocation alone.

Use the existing tracker and assignments. A second scheduler, parallel task database or separately installed agent profiles would introduce another source of state without proving delivery. Task-wide prerequisites survive decomposition. Reconcile side effects and isolate former writers before reassignment. An exact artifact or shared interface can enable parallel work, but a stale output or predecessor's acknowledgment cannot authorize a consumer.

Keep assignment, activity, terminal output and verification distinct. These observations explain decisions within existing portfolio states. They cannot confer permission, waive a gate or prove live compliance from an example. Apply prospectively through normal adoption.
