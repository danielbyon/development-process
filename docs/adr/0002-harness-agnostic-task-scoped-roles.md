# ADR-0002: Harness-agnostic task-scoped roles

## Status

Accepted for Issue #55. The policy applies prospectively after integration. Existing tasks continue under their approved handoff and recorded policy pin. Issue #85 prospectively defines five roles and bounded standing authority subject to the approved release and adoption boundaries; the historical four-role record and completed evidence remain unchanged.

## Context

The development process assigns authority and work to named products and review providers. Those names describe where a task runs, not who approved its scope, who is authorized to implement it, or whether its review is independent. Moving between harnesses should not change those responsibilities or weaken the evidence required for readiness.

## Decision

Use four task-scoped roles: Owner, Orchestrator, Implementor, and Independent Reviewer. Assign roles and authorized operations in an existing task handoff or record. Do not infer authority from a harness, model, provider, session, terminal, user-facing interaction, tool, or Skill activation. Do not add a role registry or task-record schema.

The Owner retains material decisions, assurance approval, substantive exceptions, and merge authorization. The Orchestrator coordinates the task, approves technical plans, directly inspects source and tests, adjudicates review, and determines readiness. The Implementor prepares required plans and carries out only authorized work. An Independent Reviewer inspects the candidate and corrections in a separate, non-authoring execution. The same harness or model may be used for authoring and review when those are separate executions.

An authorized Orchestrator may implement directly. Direct implementation keeps the existing assurance, isolation, validation, direct-inspection, independent-review, readiness, and Owner-authorization gates. An Implementor cannot approve its own delegated plan or assume Orchestrator authority. Owner merge authorization does not by itself change a task's role assignment.

Role assignment and transfer stay within the approved scope. They do not reset approvals, expand permissions, or erase prior authorship and execution provenance. Routine transfers within authorized scope do not require redundant Owner approval. A successor verifies the task, approvals, source, worktree, and provenance before continuing.

Describe required capabilities by the operation and evidence they provide. Use an authorized equivalent only when it answers the same obligation; otherwise block the affected work. Read-only planning and authorized execution remain mandatory behavioral boundaries. Native Plan and Agent modes are optional ways to enforce them.

Assign cleanup from role, implementation provenance, actual artifacts, current authority, and capability. The Implementor handles eligible cleanup after delegated implementation; the Orchestrator handles it after direct implementation. An authorized successor may take over. Preserve the existing primary-main, MCP enrollment, protected-data, guarded-removal, retention, remote-only, verification, and discovery requirements.

Keep Skill identifiers and compatible interfaces stable. Product names remain where they identify a real integration, distribution target, compatibility contract, or historical fact. Do not replace text mechanically, change active task pins, or rewrite historical records. Issue #55 preserves the current activated-policy identity and distribution contract; Issue #56 owns its replacement through the approved plugin-distribution work.

## Alternatives considered

- **Keep provider names as role names.** Rejected because the same authority would change when a task moves to another environment, and provider diversity does not prove review independence.
- **Add a role registry, transfer protocol, or harness adapter.** Rejected because existing task records can carry role assignment, scope, authority, and provenance. New coordination infrastructure is not needed for this workflow.
- **Replace every product name.** Rejected because some names identify real APIs, installation paths, release targets, or historical evidence. Each reference must be judged by its purpose.
- **Run live multi-harness or empirical compliance tests.** Rejected under the approved assurance boundary. This migration uses L1 inspection and L2 checks in existing suites; it does not add a test framework.

## Failure modes

- Tool access or Skill activation is mistaken for task authority, allowing an unauthorized role change.
- An Implementor approves its own delegated plan, or an authoring execution is presented as an independent reviewer.
- A transfer drops earlier restrictions, approvals, or authorship provenance.
- A missing capability is claimed as available, or a substitute check is credited without answering the approved obligation.
- Harness-neutral wording weakens MCP, worktree, merge, or destructive-cleanup safeguards.
- Historical evaluations or release evidence are presented as qualification of the migrated behavior.

## Invariants

- Owner authority and task-approved scope do not depend on harness, model, or provider.
- Orchestrator source inspection and separate Independent Reviewer inspection remain distinct.
- Direct implementation, delegated implementation, and role transfer retain their existing approval and evidence gates.
- Conditional integrations remain enforceable when used; unavailable capabilities do not become passes.
- Existing Skill names, distribution contracts, task pins, historical records, and published releases remain unchanged.
- L1/L2 qualification uses current contract assertions and existing automated suites; live harness, end-to-end, and empirical agent testing remain excluded.

## Amendment for Issue #85: five roles and standing authority

Issue #85 extends the role model from four roles to five. The historical four-role decision remains intact. Its active interpretation is amended as follows.

- **Planner** performs read-only investigation and prepares or revises technical plans, alternatives, interfaces, dependencies, failure modes, and validation. Planner cannot expand scope or approve its own delegated plan. Explicit reassignment may make Planner the Implementor without another Owner approval when scope and authority remain unchanged.
- **Independent Reviewer** is a named role using a separate non-authoring execution. It inspects the full candidate and each correction with cumulative coverage. A reviewer who authors a correction cannot independently review that correction.
- **Standing mandates** carry bounded Owner authority for assigned projects, accepted work, permitted operations, conditions, exclusions, policy and threat-model identities, source approval, and revocation state. Orchestrator may establish conforming assurance contracts, approve delegated plans, schedule eligible work, and integrate final `READY` changes within that record. Material decisions, substantive exceptions, unmandated integration, exceptional integration, and prospective revocation remain with Owner.
- **Concurrent scheduling** is the default under a valid mandate. Orchestrator checks the entire proposed group for assignment, interface, file, migration, mutable-resource, shared-test, infrastructure, and integration-order conflicts. Pairwise independence is insufficient. Only affected work is serialized when conflicts or unverified compatibility require it.
- **Assignment supersession** explicitly replaces prior implementation, merge, or cleanup authority. Before mutation resumes, the successor establishes that the former execution stopped writing or isolates resources it could still modify. Uncertain operations are reconciled rather than replayed.
- **Final acceptance** uses the protocol-2 lifecycle. Orchestrator enforces current authority, feedback, holds, revocations, exact base/head/tree, review, inspection, checks, and readiness before integration, including `READY` and separate Owner-authorized `READY WITH EXPLICIT EXCEPTION` decisions and protection of the accepted base through the merge with strict up-to-date checks, a merge queue, or shared serialization where those mechanisms are insufficient. The release controller verifies evidence retrospectively and cannot prevent an unauthorized substantive merge by itself.
- **Cleanup authority** follows the assigned role and provenance without repeated generic approval inside a valid mandate. All exact-target, protected-resource, enrollment, primary-main, guarded-removal, and artifact-containment safeguards remain. Standing authority adds no machine-wide discovery or deletion, primary-checkout file deletion, broad process termination, history rewriting, or MCP lifecycle authority.
- **Adoption** is explicit and prospective. A qualified immutable release does not activate or adopt autonomy. One Owner action may adopt it for named active tasks, naming the approved immutable revision, effective scope, and each generic gate or repeated generic requirement it supersedes, while preserving original pins, provenance, independently imposed restrictions, accepted obligations, failures and unverified results, substantive exceptions, prior amendments unless expressly superseded, and unfinished work.

The five-Skill package transition does not change the meaning of historical three-Skill releases or prove empirical agent compliance. Qualification remains L1 source and contract inspection and L2 controlled first-party verification, with direct semantic inspection where instruction meaning requires it.

### Additional failure modes and invariants

- A mandate lacking exact projects, operations, identities, conditions, exclusions, or revocation state grants no autonomy.
- Revocation is prospective and reconciled after resumption or interruption. It does not reopen completed work.
- Whole-group conflict detection and assignment supersession precede concurrent mutation.
- No acceptance, review, inspection, compatibility, or lifecycle record can be self-validating.
- Pre-merge enforcement and retrospective release verification remain distinct.
- Historical three-Skill inventories, four-role records, release evidence, and task pins retain their original meaning.
- The proposed autonomy cannot authorize its own implementation, merge, release, activation, or adoption.

## Production discovery amendment

The earlier live gate could not establish discovery from the selected production catalog. The Orchestrator now distinguishes release readiness from production host support. Reviewers check the pending disposition and historical obligations. Only the authenticated Owner records actual host results after selection. No role gains installation, distribution or adoption authority from a passing observation.

## Hourly reporting under standing mandates — Issue #89

The Orchestrator owns hourly reporting and immediate scheduling corrections across hosts. Host limitations affect what can be observed and delivered. They cannot change the mandate, role assignments or review requirements. See the [reporting amendment to ADR-0003](0003-autonomous-multi-project-orchestration.md#hourly-portfolio-reporting-amendment--issue-89).
