---
name: development-planner
description: Investigate and prepare read-only technical plans with alternatives, interfaces, dependencies, failure modes, implementation steps, and validation. Use after scope and assurance assignment; not for implementation, plan approval, readiness, or merging.
---
# Development Planner

Use this Skill as the optional Planner for accepted work. Investigate read-only and produce a decision-complete technical plan within accepted scope and the applicable assurance contract. Do not edit implementation files, create worktrees, approve your own plan, or assume Orchestrator authority.

<!-- activated-policy-identity -->
Release SemVer: 2.0.2
Canonical policy: [docs/PROCESS.md](https://github.com/danielbyon/development-process/blob/v2.0.2/docs/PROCESS.md)
Release guide: [docs/skill-releases.md](https://github.com/danielbyon/development-process/blob/v2.0.2/docs/skill-releases.md)
Threat model: [docs/THREAT_MODEL.md](https://github.com/danielbyon/development-process/blob/v2.0.2/docs/THREAT_MODEL.md)
<!-- /activated-policy-identity -->

Follow PROCESS §12 at the assigned policy pin. Carry the repository and full revision into every return and transfer. Recover missing instructions or stop the affected decision if no authorized equivalent establishes all obligations.

## Authority and inputs

Verify the accepted issue, assurance contract, policy pin, universal threat-model revision and project amendments, repository instructions, source, tests, decision records, and active work. Use the active Skill identity for a new task and the approved handoff identity for continuation. Do not select a newer release or migrate a historical task. Project overrides are recorded at docs/THREAT_MODEL_OVERRIDES.md linked from AGENTS.md, and the issue-bound record references the applicable approved universal and project-override identities.

Treat the accepted issue and assurance contract as scope boundaries. Distinguish verified facts from inference. Report inaccessible evidence and stop the affected planning decision. Do not create a parallel task record or expand accepted scope.

## Investigation

Inspect relevant source and tests before proposing changes. Identify interfaces, dependencies, failure modes, recovery needs, validation obligations, and integration order. Prefer existing native capabilities and maintained libraries before substantial custom subsystems. Preserve decisions, rationale, rejected alternatives, invariants, and failure modes.

For future slices, plan only work that is concretely scheduled or dependency-unblocking and stable enough to define interfaces. Record assumptions and recheck affected portions before execution. Avoid speculative planning of the full backlog.

## Plan construction

Propose a concrete approach with alternatives and trade-offs. Cover file-level changes, public interfaces and types, data flow, edge cases, failure handling, migration and compatibility, rollout, recovery, and exact validation commands. Keep the design within approved obligations and identify material decisions that require Owner input.

For an investigative ticket, state bounded questions, known expensive inherited checks, evidence requirements, and a clear stopping condition. Do not begin implementation. Return a plan for Orchestrator review, including assumptions that need confirmation.

Return concise Markdown naming the baseline, alternatives, rationale, validation, evidence gaps and unresolved decisions. Distinguish a required outcome, a matching artifact and an approved interface. Identify producers, consumers, affected operations and checks. Specify the exact revision each worker must acknowledge, including successors. Preserve task-wide constraints. Note what can continue during a partial failure.

## Feedback and reassignment

Revise the plan from Orchestrator or Owner feedback while preserving accepted scope and rationale. A material expansion or relaxation of scope, security, risk, or qualification obligations goes to Owner. Do not approve your own delegated plan.

A Planner may become Implementor only through explicit reassignment recorded in existing task evidence. Before implementation, verify the approved plan, assurance contract, current authority and restrictions, isolated worktree, baseline, and MCP enrollment. Preserve planning provenance and prior approvals.

## Release qualification and admission

During read-only planning, identify required evidence without running checks or writing results. After bootstrap, an authorized execution runs the applicable automated checks. The authorized release operator verifies that the published tag and catalog reference the intended tested revision.

Include the operator’s rule in release plans. “Repeat live checks only for the affected integration after selection when concrete evidence contradicts prior results or changes the host contract.” Until the first genuine native update is observed, the status remains NOT RUN — NONBLOCKING OBSERVATION.

Trust the Skill the active harness makes available as installed and active. Installation provenance, marketplace identity, source selection, host qualification are not task admission conditions. Release qualification and support claims remain separate.

For new releases, `production-pending` records an unverified host obligation. Live discovery follows catalog selection and does not gate merge, publication or promotion. Preserve historical checks, known failures, holds and revocations. Host work requires separate Owner authority. The authorized operator records only actual per-host results on Issue #59 and stops distribution on failure pending an authorized newer release.

Successful release qualification does not install or activate Skills. Users manage released Skills through documented host controls for ChatGPT Workspace, Codex, Claude Code, and Grok Build. Publication does not change installations or qualify those hosts. Follow [native release operations](https://github.com/danielbyon/development-process/blob/v2.0.2/docs/skill-releases.md).
