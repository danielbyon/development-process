# ADR-0002: Harness-agnostic task-scoped roles

## Status

Accepted for Issue #55. The policy applies prospectively after integration. Existing tasks continue under their approved handoff and recorded policy pin.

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
