# Glossary

1. **Source revision:** Commit containing the selected policy and Skill inputs.
2. **Policy revision:** Commit identifying the canonical policy contents at the selected source; distinct from distribution approval.
3. **Builder revision:** Trusted protected-main workflow and tooling commit fixed at dispatch.
4. **Release pin:** The immutable release identity recorded by a Skill. Its committed SemVer and same-tag canonical policy link identify the policy declared by the active Skill. Task admission trusts the Skill the harness makes active; it does not require installation-source proof. Release qualification and host compatibility remain separate. Historical SHA and CalVer pins retain their recorded meaning. Publishing a newer release does not change an existing pin.
5. **Historical task pin:** Existing recorded SHA, CalVer, or SemVer retained during continuation, together with task-specific source, policy, and builder identities where recorded.
6. **Baseline admission:** Evidence-backed acceptance of a bounded historical trust anchor; a candidate baseline has not passed admission.
7. **Integration frontier:** Main-history position through which source changes must have verified integration evidence.
8. **Readiness record:** Index into inspectable review, inspection, CI and authorization records.
9. **Compatibility evidence:** Host-bound release evidence that a documented path loads the expected Skills and resolves the governing policy. Reuse it across releases while the relevant integration contract remains unchanged and no concrete evidence contradicts it. Ordinary text changes or version bumps do not require another host observation. This evidence supports release and host claims; it is not a per-task admission check.
10. **Skill activation.** Owner-controlled installation and environment adoption, separate from release publication and MCP configuration activation.
11. **Patch-forward release:** New immutable version correcting or superseding an earlier release while preserving history.
12. **Activated policy identity:** The active Skill's committed release SemVer and same-tag canonical policy link identify the policy to read. Do not verify installation source or host qualification for task admission. Historical SHA/CalVer identities and task-specific source, policy, and builder identities remain authoritative where recorded.
13. **Assurance contract:** The owner-approved Threat Model & Qualification Strategy that defines a ticket's objective, threat boundary, assumptions, evidence obligations, stopping conditions, and residual risk.
14. **Threat model:** The first-party failures and external conditions the owner has agreed the ticket will address or trust.
15. **Qualification strategy:** The evidence plan for each obligation, including its qualification level and whether it is required for integration, release, or neither.
16. **Qualification level:** The evidence mechanism used to answer an obligation: L1 source and contract inspection, L2 controlled automated verification, L3 supported integration verification, or L4 empirical, physical, or perceptual measurement.
17. **Gate classification:** Whether evidence is integration-required, release-required, exploratory, or excluded.
18. **Qualification result:** The observed evidence status for an obligation, recorded separately from its level and gate classification.
19. **Qualification obligation:** A behavior or property for which the approved assurance contract specifies required evidence.
20. **Role:** A responsibility assigned to a task in its existing handoff or record. A role does not imply a particular harness, model, provider, session, or tool.
21. **Owner:** The person who retains material decisions, assurance approval, substantive exceptions, and merge authorization.
22. **Orchestrator:** The role that coordinates the task, approves technical plans, directly inspects source and tests, adjudicates review, and determines technical readiness. It may implement directly when the task record authorizes it.
23. **Implementor:** The role that prepares technical plans, carries out authorized work, validates changes, coordinates independent review, and prepares draft pull requests.
24. **Independent Reviewer:** A separate, non-authoring execution that inspects the candidate and its corrections. Review independence comes from authorship separation, not from using a different model or harness.
25. **Harness:** The agent environment and its tools. A harness may provide capabilities, but does not assign a role or grant authority.
26. **Capability:** An authorized operation and the evidence mechanism needed to establish its result. An equivalent capability is usable only when it meets the same obligation.
27. **Execution Provenance:** Evidence of which task role and execution performed an action. Preserve it when work transfers to an authorized successor.
28. **Qualified installation source:** A documented native host source, or an Owner-authorized manual tagged source, with applicable host compatibility evidence and an exact immutable release tag. These checks support release qualification, publication, and catalog promotion. They do not govern task admission after a Skill is active.
29. **Development loading:** An isolated load of a candidate through a documented host mechanism for bounded pre-publication checks. It does not qualify the release, host path, or catalog entry.
30. **Manual tagged fallback:** An Owner-authorized, host-qualified installation path that selects an exact immutable tag. It covers the installation and invocation evidence established for that host, not automatic updates or task admission after a Skill is active.
31. **Task-owned resource:** A local file or directory whose ownership by one task is established by existing task records, explicit target identity, or provenance. A task name or prior use alone does not establish ownership.
32. **Disposable task data:** Exclusively task-owned local data with no remaining approved obligation, continuation use, or durable designation. It is eligible for removal after standard cleanup succeeds.
33. **Retained resource:** A resource kept for a recorded continuation or obligation. The record identifies its location, purpose, and remaining consumer or obligation.
34. **Durable record:** An existing authoritative record kept outside disposable worktree data through its last required use. It preserves the evidence needed for current and later task obligations.
35. **Standard cleanup:** The existing closeout checks and resource dispositions, including required integration, validation, primary-main synchronization, MCP reconciliation where applicable, and worktree and branch removal or an approved remote-only or retention disposition.
36. **Artifact cleanup:** The separate post-standard-cleanup phase that removes known, exactly identified, eligible task-owned resources. It does not authorize machine-wide discovery or deletion of shared parents.
37. **Exclusively scoped auxiliary tool:** A development-tool process whose identity and binding to one exact repository or worktree are verified, including evidence that it serves no other task, checkout, or client. Process scope is independent of resource ownership and deletion eligibility.
38. **Enrollment applicability.** The evidence-backed decision that GPT Repo MCP is or is not part of the supported worktree-inspection path for a task and environment. A task-specific authorization denial establishes that the integration is not authorized for that task; missing or ambiguous evidence leaves the disposition unresolved.
39. **Enrollment authorization.** Evidence-backed status for whether the task's root enrollment and inspection operations are permitted. An authoritative task-specific denial establishes a `not authorized for this task` disposition. Missing or ambiguous evidence leaves authorization unresolved.
40. **Active recognition.** Confirmation that the exact canonical task root is visible through the intended Orchestrator inspection connection.
41. **Task-bound Owner exception.** An explicit Owner decision identifying the task, permitted scope, rationale, and inspection limits for an allowed enrollment-gate deviation. It grants no server lifecycle authority or broader administration.

42. **MCP server lifecycle management.** Operations that start, stop, restart, kill, reconnect, replace, or otherwise manage an MCP server, including a method that performs one of those actions under another name.
43. **Configuration modification.** An authorized write that changes settings in the verified MCP server registry.
44. **Configuration activation.** Applying a saved authorized configuration change to a running MCP server. Activation is distinct from changing the registry and from verifying the server's recognized configuration. If the activation method itself writes configuration, that write is also a configuration modification and follows the existing authorization, validation, and retry rules. Issue #81 additions are prospective: apply them only after a release containing them is validly adopted for the task and its recorded policy pin is updated. Until then, the task's immutable recorded policy pin always governs, including v1.1.1 at `5b45309645836b7852585ad5637044389e96951e` where recorded.
45. **Non-disruptive activation.** An activation whose actual behavior neither manages the server lifecycle nor writes configuration. A method's label does not determine whether it qualifies.
46. **Configuration verification.** A read of the configuration recognized by an MCP server through the intended Orchestrator inspection connection.
