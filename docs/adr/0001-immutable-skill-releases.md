# ADR-0001: Immutable Skill release authority

## Status

Accepted for immutable packaging and publication under Issue #28. The release trust boundary in the original decision was superseded by the owner-approved Issue #32 decision on 2026-11-17. Real publication and live activation remain separate owner actions.

## Context

New tasks need an inspectable immutable release while existing tasks retain stable policy and Skill identities. The sole maintainer treats a commit merged into authenticated `main` as trusted for release. Reconstructing local reviewer executions and prior PR evidence at release time does not strengthen that boundary.

## Decision

The owner dispatches the release workflow on `main`. The workflow uses the authenticated run's exact `github.sha` as both source and builder, then confirms that commit remains in authenticated `main` history at preflight and before publication. It derives the policy revision separately and checks its committed bytes against the source. The release controller does not require PR receipts or a promotion PR. Independent review, ChatGPT inspection, required CI and owner merge authorization remain pre-merge requirements.

Run all six release qualification suites, build the package twice, and compare the outputs. Publish eight verified assets from an owned draft. A dedicated job signs the verified release manifest with GitHub artifact attestation. Publication verifies the signature and manifest before mutation. Only the attestation job receives OIDC token write and Attestations write; publication receives Attestations read. The workflow uses Contents write for publication. `RELEASE_ADMIN_READ_TOKEN` is used only to check the immutable-release capability endpoint. No Workflows-write escalation is used.

Draft-first publication establishes ownership before source-tag creation and allows complete asset verification. Tag-first adds an orphan-tag window without a documented universal permission exemption. Ordinary publication uses Contents write. The earlier conditional Workflows-write escalation, which required necessity and separate owner authorization, is superseded by Issue #32 and is not active behavior. Administration-read verification access remains pending owner provisioning and verification. Optional tag update/deletion protection reduces the prepublication mutation window.

Release discovery verifies numeric CalVer candidates and fails closed on an unverifiable newest eligible release. Historical signed releases remain verifiable with their frozen evidence. Existing task pins and installed-payload compatibility checks remain unchanged. Publication never activates Skills or changes MCP state.

## Consequences

Merged code can be released without reconstructing its review history. Historical evidence formats remain available only for verifying signed releases that already contain them. The controller still reconciles interrupted remote mutations and preserves unknown state. Published corrections require a new version.

GitHub mutable presentation metadata requires repeated resolver checks. Repository administrators can change protections; prepublication checks do not eliminate that authority. Reproducibility is qualified within a recorded toolchain. Live environment qualification and installation remain separate work.

## Amendment for Issue #42 (2026-11-20)

A successful owner-triggered release workflow on merged `main`, followed by immutable publication, is sufficient release qualification. The workflow retains its six suites, deterministic packaging, provenance, signed attestation and publication checks. Ordinary new-task resolution matches the published manifest, tag, sidecars and successful workflow identity. It does not run `verify-release`, reconstruct attestations or require hosted installation and session-revision evidence. The explicit full audit remains available. Existing SHA and CalVer pins retain their recorded identities. The user installs and updates Skills manually; release publication does not install or activate them.

## Amendment for Issue #49 (2026-11-26)

Task policy follows the identity embedded in the Skill active when the task begins. Each distributed Skill records its release CalVer and source, policy, and builder revisions, and links to the canonical policy at the recorded policy revision. Read that exact policy file. Do not select a newer published release or require release-asset, workflow-attempt, or attestation retrieval for ordinary task admission. Missing or conflicting identity references block policy-dependent work.

This amendment changes task admission only. Keep release qualification, immutable publication, provenance, signed attestation, all six qualification suites, and explicit `verify-release` audits. Preserve an existing task's pin and provenance during continuation. `resolve-task --existing-pin` remains a pass-through; explicit Codex installation verification is a separate local safety check. A manual Codex execution does not require resolver admission. Publication never installs or activates a Skill.

## Supersession for Issue #56

Issue #56 supersedes the generated CalVer/ZIP packaging, controller, resolver, attestation, and publication mechanism with the portable native package and tag-pinned catalogs described in [native release operations](../skill-releases.md) and policy §12. The package keeps one canonical copy of each Skill and relies on the host's documented native installation guarantee. Its embedded release SemVer and policy URL identify the claimed release and policy. The historical Issue #56 task-admission rule required a qualified native source or an Owner-authorized, host-qualified manual tagged fallback; Issue #70 supersedes that runtime source requirement.

The initial production catalogs remain empty while isolated candidate checks, immutable release publication, and final-tag compatibility qualification take place. A separate reviewed catalog change promotes the qualified tag. This sequence avoids exposing unqualified content to ordinary users and keeps publication separate from compatibility qualification and activation. The release procedure requires GitHub native immutability and release attestation, the exact reviewed and CI-qualified integrated commit, separate Owner publication authorization, native release notes, and no custom assets. Stop publication if GitHub cannot provide the required guarantees.

Development loading provides candidate checks only. It does not qualify a release, host path, final-tag installation, or catalog promotion. Task admission trusts the active installed Skill and uses its declared policy identity. Do not add a custom resolver, payload verification, cache inspection, or per-task attestation.

The Owner controls migration: install the qualified unified plugin, verify discovery of the three canonical Skills, then remove or disable the standalone copies. The initial native update qualification remains `NOT RUN — DEFERRED` under Issue #59. Do not claim automatic updates until a later genuine release passes tag-to-tag qualification. Historical decisions and task pins retain their meaning. Publication does not install or activate Skills.

## Amendment: reuse unchanged host compatibility evidence (2026-12-10)

The Owner-approved amendment in [Issue #59](https://github.com/danielbyon/development-process/issues/59) supersedes the recurring host-qualification and native-update gates above. Keep the initial ChatGPT/Codex qualification as evidence for the unchanged distribution mechanism. Routine releases rely on reviewed source, applicable automated checks, and verification that the published immutable tag and catalog select the intended tested revision. A new version or ordinary Skill/policy text edit alone does not require live requalification.

Repeat only an affected integration check when package discovery, installation, source selection, or another relevant host contract changes, a new supported host/path is introduced, or concrete evidence contradicts prior observations. This avoids repeating a host experiment that the change cannot invalidate while retaining a response to credible integration failures.

Observe the first genuine native update during normal authorized use; until observed, record `NOT RUN — NONBLOCKING OBSERVATION`. It does not block ordinary releases using the documented supported installation or refresh operation. Keep automatic updates distinct from explicit refresh and manual replacement, and investigate actual failures. No dedicated qualification environment or test-only release is required. Preserve independent review, CI, release identity checks, separate Owner authorizations, immutable history, existing task pins, and the deferred host scope. See [the decision and rejected alternatives](../DECISIONS.md#reuse-host-compatibility-across-routine-releases-issue-59) and [current release operations](../skill-releases.md).

## Amendment for Issue #70 (2026-12-12)

The active harness's installed Skill is trusted for task admission. New tasks use its declared release identity to resolve the canonical policy; approved tasks keep their recorded handoff pin. No task requires source or marketplace verification, host-qualification evidence, plugin-management inspection, a catalog comparison, cache or package inspection, payload verification, attestation, warning acknowledgment, or manual-continuation exception. Missing or unresolved policy references and actual material instruction conflicts remain actionable.

This amendment supersedes the runtime source-admission rules recorded above. It leaves release qualification, immutable publication, host compatibility evidence, catalog promotion, and Owner-controlled activation in place. Historical releases, task records, pins, and evaluation results retain their original meaning.
