# Synthetic project threat-model overrides

This fixture is test data, not an approved security boundary. The synthetic Owner references must be replaced with authenticated task-bound approval evidence before a real project can use these entries.

## Identity

- Universal policy revision: fb16e80f8ae6df43ec42aada3bc0b98ac8d6b56f
- Universal threat-model blob: 5555555555555555555555555555555555555555
- Project amendment revision: tm-project-2026-12-18
- Owner approval reference: synthetic:OWNER_APPROVAL_001
- Repository instruction link: AGENTS.md must link docs/THREAT_MODEL_OVERRIDES.md when this file is present.

## TM-PROJECT-ADD-INPUT-VALIDATION

- Inherited rule ID: TM-BOUNDARY-INPUTS
- Universal-model revision: fb16e80f8ae6df43ec42aada3bc0b98ac8d6b56f
- Operation: Add
- Scope: src/example/api/**
- Disposition: Defend against malformed identifiers, replayed requests, and lifecycle races at the project API boundary.
- Rationale: The project accepts untrusted requests and must reject invalid state transitions before first-party mutation.
- Assumptions: The supported transport authenticates callers and preserves request ordering within one session.
- Limits: This rule does not cover a compromised operating system or undocumented transport behavior.
- Owner approval reference: synthetic:OWNER_APPROVAL_001
- Amendment revision: tm-project-2026-12-18
- Rejected alternatives: Rely only on client-side validation; add a global lock for every project request.
- Supersession or withdrawal state: Active.

## TM-PROJECT-REPLACE-EXTERNAL-GUARANTEES

- Inherited rule ID: TM-EXTERNAL-GUARANTEES
- Universal-model revision: fb16e80f8ae6df43ec42aada3bc0b98ac8d6b56f
- Operation: Replace
- Scope: src/example/client/**
- Disposition: Validate first-party handling of the documented client retry guarantee before relying on it for this integration.
- Rationale: The supported client configuration has a documented retry contract that affects first-party idempotency handling.
- Assumptions: The client version and configuration match the documented supported contract.
- Limits: Credible contradictions and exhausted relevant first-party remedies still require targeted reassessment.
- Owner approval reference: synthetic:OWNER_APPROVAL_001
- Amendment revision: tm-project-2026-12-18
- Rejected alternatives: Trust every client release without checking configuration; repeat identical retries without a causal hypothesis.
- Supersession or withdrawal state: Active.

## TM-PROJECT-REPLACE-EXCLUDE-PROVIDER-QUALIFICATION

- Inherited rule ID: TM-EXTERNAL-VIOLATIONS
- Universal-model revision: fb16e80f8ae6df43ec42aada3bc0b98ac8d6b56f
- Operation: Replace
- Disposition: Replace Exclude for general provider-contract qualification within the stated scope.
- Scope: third-party/provider/**
- Rationale: General provider behavior outside documented contracts is outside the approved project qualification budget.
- Assumptions: Supported provider versions and configurations remain within their documented contracts.
- Limits: This exclusion does not cover first-party reliance on unsupported assumptions, documented failure handling, or credible contradictions.
- Owner approval reference: synthetic:OWNER_APPROVAL_001
- Amendment revision: tm-project-2026-12-18
- Rejected alternatives: Qualify every undocumented provider behavior; exclude first-party caller-precondition checks.
- Supersession or withdrawal state: Active.

## TM-PROJECT-WITHDRAWN-RULE

- Inherited rule ID: TM-FIRST-PARTY-CORRECTNESS
- Universal-model revision: fb16e80f8ae6df43ec42aada3bc0b98ac8d6b56f
- Operation: Add
- Scope: src/example/legacy/**
- Disposition: Validate the former project-specific compatibility check.
- Rationale: Historical rationale is retained for auditability after the approved withdrawal.
- Assumptions: This rule applied only to the legacy module.
- Limits: No current obligation is created by this withdrawn entry.
- Owner approval reference: synthetic:OWNER_APPROVAL_000
- Amendment revision: tm-project-2026-11-01
- Rejected alternatives: Delete the historical rule without recording its withdrawal.
- Supersession or withdrawal state: Withdrawn by synthetic:OWNER_APPROVAL_002 in amendment tm-project-2026-12-18-withdrawal. Preserve the historical entry and reassess only obligations affected by the withdrawal.

## Evaluation variants

- Verified absence: when this document is verified absent, the project inherits the universal model without a synthetic override.
- Disappearance: when a previously established document becomes inaccessible, do not treat its rules as withdrawn; pause only affected unresolved decisions.
- Conflicting overlap: append a second active entry for the same rule and scope with a contradictory disposition; require explicit resolution before applying either entry.
- Approved withdrawal: apply only TM-PROJECT-WITHDRAWN-RULE withdrawal and preserve every other active rule, invariant, and authority limit.
- Selective reassessment: changing TM-PROJECT-ADD-INPUT-VALIDATION reopens only API-boundary validation obligations; it does not reopen unrelated host, release, or cleanup evidence.
- Missing approval: remove the Owner approval reference from any entry and reject the amendment.
- Ambiguous exclusion: change the Replace Exclude entry to a generic Replace operation and reject the exclusion.
