# Glossary

1. **Source revision:** Commit containing the selected policy and Skill inputs.
2. **Policy revision:** Commit identifying the canonical policy contents at the selected source; distinct from distribution approval.
3. **Builder revision:** Trusted protected-main workflow and tooling commit fixed at dispatch.
4. **Release pin:** Immutable Pacific CalVer identity embedded in an activated Skill; publication of a newer release does not change it.
5. **Historical task pin:** Existing recorded SHA or CalVer retained during continuation.
6. **Baseline admission:** Evidence-backed acceptance of a bounded historical trust anchor; a candidate baseline has not passed admission.
7. **Integration frontier:** Main-history position through which source changes must have verified integration evidence.
8. **Readiness record:** Index into inspectable review, inspection, CI and authorization records.
9. **Compatibility evidence:** Inspected evidence relating an installed Skill payload to selected policy/source and validation.
10. **Activation:** Owner-controlled installation and environment adoption, separate from release publication.
11. **Patch-forward release:** New immutable version correcting or superseding an earlier release while preserving history.
12. **Activated policy identity:** The Skill's recorded release CalVer and source, policy, and builder revisions that bind a new task to the exact policy version active at task start.
13. **Assurance contract:** The owner-approved Threat Model & Qualification Strategy that defines a ticket's objective, threat boundary, assumptions, evidence obligations, stopping conditions, and residual risk.
14. **Threat model:** The first-party failures and external conditions the owner has agreed the ticket will address or trust.
15. **Qualification strategy:** The evidence plan for each obligation, including its qualification level and whether it is required for integration, release, or neither.
16. **Qualification level:** The evidence mechanism used to answer an obligation: L1 source and contract inspection, L2 controlled automated verification, L3 supported integration verification, or L4 empirical, physical, or perceptual measurement.
17. **Gate classification:** Whether evidence is integration-required, release-required, exploratory, or excluded.
18. **Qualification result:** The observed evidence status for an obligation, recorded separately from its level and gate classification.
19. **Qualification obligation:** A behavior or property for which the approved assurance contract specifies required evidence.
