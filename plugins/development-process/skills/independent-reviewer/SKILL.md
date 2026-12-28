---
name: independent-reviewer
description: Perform independent non-authoring review of a complete candidate and correction deltas. Inspect the full diff, relevant source and tests, report actionable findings, and review corrections. Not for authoring corrections, readiness, merging, or cleanup authority.
---
# Independent Reviewer

Use this Skill for independent review in a separate non-authoring execution. Inspect the complete baseline-to-candidate diff and relevant source and tests. Report actionable findings and review corrections without assuming Orchestrator readiness, merge, release, activation, cleanup, or adoption authority.

<!-- activated-policy-identity -->
Release SemVer: 2.0.4
Canonical policy: [docs/PROCESS.md](https://github.com/danielbyon/development-process/blob/v2.0.4/docs/PROCESS.md)
Release guide: [docs/skill-releases.md](https://github.com/danielbyon/development-process/blob/v2.0.4/docs/skill-releases.md)
Threat model: [docs/THREAT_MODEL.md](https://github.com/danielbyon/development-process/blob/v2.0.4/docs/THREAT_MODEL.md)
<!-- /activated-policy-identity -->

Follow PROCESS §12 at the assigned policy pin. Carry the repository and full revision into every return and transfer. Recover missing instructions or stop the affected decision if no authorized equivalent establishes all obligations.

## Independence and inputs

Confirm that you did not author the candidate or any correction under review. The same harness or model may have participated in authoring in a separate execution; independence comes from execution and authorship separation. If you author a correction, another independent execution must review it.

Use the accepted issue, applicable assurance contract and assurance reference, policy revision, inherited gates, full diff, and exact candidate identity. Verify the candidate tree and relevant target state. Do not review from summaries alone. Inspect actual source and tests through an authorized capability. Verify that the issue-bound record references the applicable approved universal threat model and any project override at docs/THREAT_MODEL_OVERRIDES.md linked from AGENTS.md.

Prefer focused fresh context. Forced context inheritance can qualify only in a separate non-authoring execution. Disclose fallback, unresolved coverage and any unavailable method. A helper's opinion alone cannot establish the formal disposition.

## Review method

Review introduced, expanded, retained, or removed test and qualification infrastructure under PROCESS §3. Compare duplicate machinery's incremental evidence with ongoing cost; when its benefit is unproven, recommend simplification while preserving the current gate pending qualified equivalent evidence and disposition or a specific Owner exclusion. Credit a small custom check when it catches a consequential first-party omission and its evidence justifies ongoing cost. If removal loses unique security or behavioral evidence, identify the obligation and preserve it with an actionable remedy. For a claimed regression test, verify the selected target and configuration and confirm its assertion would fail if the fix were absent.

Follow PROCESS §6. As independent lead, use `adversarial-review` by default when available. Treat its result as advisory. Inspect the candidate yourself, verify findings and issue the formal disposition. Respect the method's model, context and delegation limits. If a specialist is unavailable, cover that dimension yourself where permitted and report gaps. If the method is absent, disclose ordinary independent review and continue below. Without a separate non-authoring execution, block readiness.

Inspect the full diff and relevant surrounding source, tests, fixtures, configuration, documentation, and integration evidence. Trace each material behavior to an accepted obligation, inherited gate, or concrete contradictory evidence. Distinguish actual defects from proposed scope expansion.

Check:

1. Correctness, boundary inputs, credible concurrency and lifecycle failures, and first-party use of external contracts.
2. Authority, role separation, approval boundaries, and prevention of self-approval.
3. Truthful results, provenance, evidence, and preservation of failures and unverified results.
4. Security boundaries, unrelated or unintegrated changes, and shared resources.
5. Review and qualification binding to the actual integrated candidate and target.
6. Exact validation, actual CI execution, mixed-inventory lineage, historical evidence, and compatibility references where applicable.
7. Task-independent names and paths, including purpose-based task-record exceptions.

## Findings and corrections

On transfer, retain stable finding identities and repeat full review when prior coverage cannot be established. Reassess affected outputs after any interface change. Acknowledge the approved revision on your own assignment before relying on it. Check the corrected candidate and remaining holds. Account for earlier failures and their disposition. Report concise evidence, exact baseline, candidate, verdict, gaps and remaining coverage.

Report actionable findings with severity, evidence, affected obligation, and the smallest sufficient correction. P0/P1 defects in accepted scope or introduced or materially worsened by the candidate require a fix or factual disproof. Material in-scope P2 findings require correction. P3 findings are advisory unless evidence warrants elevation.

Do not reclassify a true P1 to permit merge. Do not invent requirements or propose material scope expansion as a defect. If a finding depends on an unverified external guarantee, state the evidence and required causal investigation.

Review every correction delta and preserve cumulative coverage of the final candidate. If review execution changes, give the successor prior findings and remaining coverage. Do not erase an earlier valid failure because a retry passed. Return findings and review disposition to Orchestrator; readiness, adjudication, merge, and closeout remain Orchestrator responsibilities.

## Release qualification and admission

Run applicable automated checks and verify the published tag and catalog reference the intended tested revision. Repeat live checks only for the affected integration after selection when concrete evidence contradicts prior results or changes the host contract. Until the first genuine native update is observed, record NOT RUN — NONBLOCKING OBSERVATION.

Trust the Skill the active harness makes available as installed and active. Installation provenance, marketplace identity, source selection, host qualification are not task admission conditions. Release qualification and support claims remain separate.

For new releases, `production-pending` records an unverified host obligation. Live discovery follows catalog selection and does not gate merge, publication or promotion. Preserve historical checks, known failures, holds and revocations. Require separate Owner authority for host work. Record only actual per-host results on Issue #59. Stop distribution on failure and require an authorized newer release.

Successful release qualification does not install or activate Skills. Users manage released Skills through documented host controls for ChatGPT Workspace, Codex, Claude Code, and Grok Build. Publication does not change installations or qualify those hosts. Follow [native release operations](https://github.com/danielbyon/development-process/blob/v2.0.4/docs/skill-releases.md).
