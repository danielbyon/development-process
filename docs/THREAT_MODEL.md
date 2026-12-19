# Universal Development Threat Model

## Identity and authority

This document is the universal threat model for tasks governed by the Unified Development Process. It becomes effective through an immutable policy release and explicit adoption. The effective identity is the release tag, resolved policy revision, and Git blob SHA of this file recorded in task evidence.

The Owner approves this model, its material amendments, and any project-specific replacement. A task, session, model, routine dependency update, or Skill release does not reopen threat modeling by itself.

## Boundaries and default dispositions

| Rule ID | Boundary | Default disposition |
| --- | --- | --- |
| TM-FIRST-PARTY-CORRECTNESS | First-party correctness, API use, documented preconditions, and documented limitations | Validate. |
| TM-BOUNDARY-INPUTS | Invalid boundary inputs and credible concurrency or lifecycle failures | Defend against. |
| TM-EXTERNAL-FAILURES | Documented external failure modes | Validate first-party handling. |
| TM-EXTERNAL-GUARANTEES | Documented guarantees on supported configurations | Trust initially and reassess when warranted. |
| TM-EXTERNAL-VIOLATIONS | External contract violations and undocumented external behavior | Exclude general provider qualification. Investigate credible contradictions and verify first-party reliance on unsupported assumptions. |
| TM-TRUSTED-INFRASTRUCTURE | Compromised OS or trusted infrastructure, malicious dependency changes, and hypothetical failures without a credible first-party path | Exclude. |

An Owner-approved amendment may change these boundaries. An approved design revision does not excuse a confirmed defect or waive a governance invariant.

## Reassessing an external guarantee

Reassess a relevant external guarantee when either condition holds:

1. Credible evidence contradicts the guarantee.
2. Credible, relevant, reasonably testable first-party explanations and remedies have been exhausted.

Before reassessing, verify the actual supported version, configuration, documented contract, and caller preconditions. Use a focused reproduction or other sufficient evidence. Stop circular retries.

Targeted causal investigation is within standing authority. Fix confirmed first-party defects. A confirmed external defect permits an authorized in-scope workaround. Unresolved causality retains the actual failed or unverified result. Record the evidence and disposition.

Reserve material boundary expansion, new security assumptions, and substantive exceptions for the Owner.

## Project overrides

A project may establish docs/THREAT_MODEL_OVERRIDES.md and link it from AGENTS.md. The override document must use readable Markdown and include for each entry:

- Stable descriptive override ID.
- Inherited rule ID and universal-model revision.
- Add or Replace operation.
- Scope, disposition, rationale, assumptions, and limits.
- Owner approval reference and amendment revision.
- Relevant rejected alternatives.
- Supersession or withdrawal state.

An exclusion requires an explicit Replace Exclude disposition. An override supersedes only the approved rule within its stated scope. All other rules, invariants, and authority limits remain in force.

Verified absence of the override document means inheritance. A missing or inaccessible previously established override cannot silently withdraw that override. Resolve overlapping contradictory entries explicitly. Treat withdrawal or material modification as an Owner-approved amendment.

Bind the effective model to the universal revision and every approved project amendment identity. Reassess only obligations affected by a change. Preserve unaffected evidence and historical pins. Pause only unresolved affected decisions.
