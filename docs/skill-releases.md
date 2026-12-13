# Native Skill release operations

## 1. Package and authority

The portable package lives at `plugins/development-process/`. Its root `plugin.json` declares version `1.0.0`. The `skills/` directory contains one copy of each stable Skill ID: `development-orchestrator`, `development-review`, and `delegation-executor`. Each Skill keeps its `agents/openai.yaml` presentation metadata. Tests and scenario evaluations stay outside the package.

Each Skill records `Release SemVer: 1.0.0` and links to [the canonical policy at v1.0.0](https://github.com/danielbyon/development-process/blob/v1.0.0/docs/PROCESS.md). The package does not generate source, policy, or builder placeholders. The tag must exist and resolve before policy-dependent use. Merging the implementation does not publish the tag.

Issue #55's task-scoped roles and authority remain in force. The Owner authorizes material decisions and merges. The Orchestrator approves plans, inspects source and tests, adjudicates reviews, and determines readiness. Installation does not assign roles, approve plans, waive assurance obligations, or authorize merges.

## 2. Catalog sources and promotion

The production catalogs use the stable marketplace identity `danielbyon-development-process`:

1. OpenAI/Codex: `.agents/plugins/marketplace.json`.
2. Claude: `.claude-plugin/marketplace.json`.

Both production marketplace sources track the repository's `main` branch. Final-tag qualification passed for the initial `v1.0.0` support scope, ChatGPT Workspace and Codex, as recorded in [Issue #56](https://github.com/danielbyon/development-process/issues/56). The OpenAI/Codex catalog contains one `development-process` entry pinned to immutable tag `v1.0.0`; the Claude catalog remains empty. Claude Code and Grok Build are `NOT RUN — DEFERRED` under [Issue #61](https://github.com/danielbyon/development-process/issues/61). Issue #70 does not expand their release or support claims. These statuses do not create a source check for a Skill already active in a harness. The immutable Skills include general procedures for additional hosts; these references do not qualify those hosts.

The catalog source and plugin source serve different purposes: `main` carries reviewed catalog changes, while each plugin entry selects an immutable qualified release tag. Keep the marketplace source on `main` so it can receive reviewed catalog promotions. Do not submit the package to a public marketplace. Grok Build's documented local import does not qualify Grok marketplace distribution or automatic updates.

The qualified entry uses `git-subdir`, repository URL `https://github.com/danielbyon/development-process.git`, path `./plugins/development-process`, and ref `v1.0.0`. Keep the entry name `development-process`. The catalog metadata must agree with the package at the selected ref even if `main` contains a newer development version. OpenAI entries also require the host's installation and authentication policy and category fields. Later release promotions require reviewed source, applicable automated checks, verification of the published revision, and a reviewed catalog change. Reuse established host evidence under §3; repeat live checks only for an affected integration.

The formats follow [OpenAI's portable package and catalog documentation](https://developers.openai.com/plugins/build/plugins) and [Claude's marketplace reference](https://code.claude.com/docs/en/plugins/marketplace-reference). Format checks establish repository consistency; they do not establish that a host can load the package.

### 2a. Manual immutable GitHub Release publication

Publication is a separate, Owner-authorized operation. It follows implementation merge and precedes catalog promotion. Use §3 to determine whether existing host evidence remains applicable or a focused integration check is required.

1. Identify the exact integrated commit reviewed in the PR and qualified by required hosted CI. Confirm that it is on authenticated `main`. Record its full commit SHA and tree ID, the PR, and the passing CI run in the existing release or PR evidence. Reuse the accepted review and CI records rather than reconstructing historical release evidence.
2. Obtain separate Owner authorization to publish the named repository, SemVer tag, and commit. Merge authorization does not authorize publication.
3. Verify in repository or applicable organization settings that native immutable releases are enabled and apply to this repository. This procedure does not change those settings. Stop if the guarantee is unavailable or does not apply.
4. Choose the next unused, Owner-approved final SemVer tag. The published `v1.0.0` tag is immutable and must not be reused. Create a native GitHub draft release targeting the exact integrated commit. Use the GitHub Releases UI or:

   ```sh
   gh release create <tag> --target <full-commit-sha> --title <tag> --notes-file <path> --draft
   ```

   Do not target a moving branch. Put the release notes in GitHub's native release description. Attach no custom release assets.
5. Review the draft tag, target commit, title, and notes against the approved publication record. Publish the release through GitHub. GitHub applies immutability when the release is published.
6. Verify that GitHub marks the release **Immutable** and run `gh release verify <tag>`. Confirm that GitHub's native release attestation verifies the tag and integrated commit with [`gh release verify`](https://cli.github.com/manual/gh_release_verify). See GitHub's [release integrity procedure](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/verify-release-integrity). Stop if the release is mutable, the attestation is missing or fails, or the tag resolves elsewhere. Do not substitute a custom signature, tag ruleset, or artifact verifier.

Publication creates an immutable release record and binds it to the intended tested revision. Existing host compatibility evidence remains usable under §3. Publication does not install the plugin or promote a catalog; retain the separate authorization for those operations.

## 3. Routine release validation and evidence reuse

Existing host compatibility evidence remains applicable across releases unless a change affects package discovery, installation, source selection, or another relevant host integration contract, or concrete evidence contradicts it. Routine releases rely on reviewed source, applicable automated checks, and verification that the published tag and catalog reference the intended tested revision. Repeat live checks only for the affected integration. [Issue #59](https://github.com/danielbyon/development-process/issues/59) records the Owner-approved amendment.

The initial ChatGPT/Codex installation, actual Skill discovery, policy resolution, and representative invocation passed under Issue #56. The incorrect ChatGPT Path instruction was corrected to a repository-root import and the resulting deployment passed; the earlier procedure error is resolved. Retain those observations and their limits. A new version, ordinary Skill/policy text change, or catalog advance using the same source format, repository, package path, and host mechanism does not invalidate that evidence by itself.

| Change | Required verification |
| --- | --- |
| Skill wording, process instructions, examples, or policy content | PR review and applicable automated tests. |
| Version bump and corresponding policy/tag references | Automated consistency checks and verification of the published revision. |
| Catalog advancement using the same source format, repository, package path, and host mechanism | Validate the referenced release and catalog metadata. |
| Package location, manifest format, discovery metadata, installation instructions, source selection, or another relevant host-contract change | A focused live check on affected paths. |
| New supported host or installation path | Initial compatibility check for that path. |
| Observed installation/update failure or documented breaking host change | Investigate and repeat the affected check. |

For a routine release:

1. Complete independent review, direct Orchestrator source/test inspection, required CI, and explicit Owner merge authorization. Merge the approved implementation into `main`. Bind the intended release to that reviewed and tested integrated revision.
2. Assess whether the changes affect a host integration contract. Reuse accepted compatibility evidence when it remains applicable and identify that evidence and rationale in the existing release or PR record. Do not create a new receipt schema, per-task attestation, or compatibility database. A routine release requires no temporary qualification branch, repeated host installation, or repeated conversational invocation.
3. Obtain separate Owner publication authorization and publish the next immutable SemVer tag using §2a. Never move a published tag to repair a release; use a new version.
4. Verify that the published tag resolves to the intended reviewed and tested integrated commit. Check package version, stable Skill identities, policy references, and catalog metadata against the selected revision. Verify that the referenced policy is accessible at that tag. Reuse applicable PR tests; perform the publication identity checks on the actual published reference. This step does not require loading the plugin again in each host.
5. If step 2 identifies an affected or new integration, complete the focused check in §3a before promotion on that path. Preserve a known failure and its diagnosis; old passing evidence cannot override concrete contradictory evidence. Unaffected host evidence remains usable.
6. Prepare and review the catalog change selecting that immutable tag. The Owner separately authorizes its merge and production activation. Keep the existing production reference until the authorized promotion. Publication and catalog promotion do not install or activate the plugin in an existing session.

A version number or unrelated host-version change alone is not a requalification trigger. Review assesses the meaning of changed instructions; a single conversational smoke test does not establish general model compliance. Keep the original evidence's actual status and limitations instead of reporting a new live PASS. Required review, CI, source identity, Owner authorization, and the non-waivable defect rule remain in force.

### Pre-publication candidate loading

Use candidate loading only when an affected integration needs it, on each host in the approved scope that has a documented isolated loading path. It is not a routine release prerequisite. Scope the observation to the changed contract and reuse it when it answers the same final-source obligation. Do not repeat a full host matrix or both pre-publication and final-tag observations without a concrete evidence gap.

Select an exact candidate commit and use an authorized isolated profile, account, or workspace. A temporary candidate catalog must select that commit and remain unavailable to ordinary consumers. The production catalog stays unchanged. Documented paths include:

1. **Codex CLI/Desktop:** Register the candidate catalog with `codex plugin marketplace add danielbyon/development-process@<candidate-catalog-ref> --sparse .agents/plugins` in an isolated profile and install through Plugins Directory. The entry selects the exact candidate package commit. A local marketplace with a `source: local` entry is available for isolated Desktop checks.
2. **ChatGPT Workspace:** Import the temporary candidate catalog from the repository root, leave **Path** empty, and select the candidate catalog ref. ChatGPT resolves the repository-root marketplace manifest at `.agents/plugins/marketplace.json`. Restrict availability to evaluators; do not expose candidate content to a shared production workspace.

Claude Code and Grok Build are `NOT RUN — DEFERRED` under Issue #61. Their loaders in §5 document possible future host work and do not establish release support. A candidate-local policy read does not prove that a future tag resolves. Candidate loading does not qualify a release, host path, or catalog entry; verify the immutable published reference before promotion.

## 3a. Focused host compatibility checks

Run this procedure for a new supported host/path, an affected integration change, or concrete evidence invalidating an earlier observation. Do not run it solely because a release version or ordinary Skill/policy text changed. Initial support requires L3 evidence of the documented path; routine releases reuse that evidence under §3.

Before an affected-path observation, identify the host/path, changed contract or failure, exact source, required observation, and stopping boundary in the existing task or release record. Use the least costly bounded observation that answers that obligation. When publication is needed to exercise the path, select the approved immutable tag and verify its commit. Use pre-publication evidence when it covers the same obligation, refreshing only the gap tied to the actual published source.

If the check needs a temporary catalog, create it on a qualification branch in the existing repository and use it only in an authorized isolated host profile or workspace. Never merge this branch into production. Keep the prior production reference until the affected checks and authorized catalog promotion pass. Add only metadata for approved affected hosts. For example, substitute the selected immutable release tag in this source:

```json
{
  "source": "git-subdir",
  "url": "https://github.com/danielbyon/development-process.git",
  "path": "./plugins/development-process",
  "ref": "<approved-release-tag>"
}
```

The host selects the temporary **catalog ref** and the entry selects the immutable **package ref**. Record both identities. A temporary catalog must not supply development package bytes or silently change policy identity. Use these selectors for the affected supported path:

1. **Codex CLI/Desktop:** In the isolated profile, register `danielbyon/development-process@<qualification-ref>` with `codex plugin marketplace add ... --sparse .agents/plugins`, then install the entry through Plugins Directory. Use evaluator access to the catalog and package repository.
2. **ChatGPT Workspace:** In the isolated qualification workspace/account, import **Source** `https://github.com/danielbyon/development-process`, leave **Path** empty, and select `<qualification-ref>` as **Branch**. Restrict availability to evaluators and authorize the required GitHub read access. Do not import an unqualified path for ordinary or shared consumers.

For an initial host/path check, observe native installation, discovery of all three Skills, the selected release identity and governing-policy resolution, and one representative read-only invocation. For a later integration change, repeat only the affected observations. Record the selected source, tag/commit where applicable, host/version when exposed, access scope, actual result, and limitations. Do not require unavailable host build metadata or invent it.

If a required affected check fails or cannot run, leave that path's promotion blocked and preserve the actual result; continue unaffected work. Once a temporary experiment ends, remove only its authorized installation, marketplace registration/import and sync, and dispose of its exact temporary branch under the governing cleanup rules. Preserve identities and results in existing release evidence. Promote through the separately reviewed production catalog change. Routine release validation creates none of these temporary resources.

## 4. Native update observation

The Owner-approved amendment in [Issue #59](https://github.com/danielbyon/development-process/issues/59) replaces the earlier pre-promotion tag-to-tag update gate. Observe the first genuine native update during normal authorized use and investigate a failure. Until observed, record **`NOT RUN — NONBLOCKING OBSERVATION`**. It does not block ordinary releases using the documented supported installation or refresh operation and does not require a dedicated qualification environment, temporary marketplace, or manufactured release.

Use the native update or refresh operation documented for the host. Record the previous and new release identities, operation used, actual result, and relevant limitation in the existing issue or release record. Distinguish automatic updating, explicit refresh, and manual replacement. First installation, unchanged cached content, development reload, and manual replacement do not establish an observed automatic update. Trust documented native guarantees while keeping a documented expectation separate from a personally observed result.

An unobserved automatic-update path is not a failed check or a release blocker. A concrete failure is evidence: diagnose the affected first-party contract or host limitation, preserve the actual result, and do not present old evidence as passing the failed obligation. Use a documented supported refresh/installation path whose compatibility evidence remains applicable; a genuinely new path needs the focused initial check in §3a. Do not widen support to Claude Code or Grok Build, bypass host controls, or change the user's installation without authorization.

Issue #59 retains the superseded gate and the reason for changing it. Keep the pending observation visible without holding an otherwise valid release or promotion for it. Do not mark an unperformed update PASS. The separate Owner merge, publication, installation, and activation boundaries remain unchanged.

## 5. Operator installation and migration

Task admission trusts the Skill the active harness makes available as installed and active. Use its declared release identity to resolve the canonical policy; do not check installation provenance, source selection, marketplace identity, host qualification, plugin metadata, or catalog selection for task admission. Do not inspect caches or package contents, verify payloads, build a resolver, require an attestation or provenance field, or ask for an acknowledgment or manual exception. A missing or unresolved governing policy reference or an actual material instruction conflict still blocks the affected policy-dependent decision.

Installation, refresh, update, version selection, removal, and rollback are separate Owner-controlled operations. Follow the qualified paths below when performing them. The release and host qualification rules control publication, promotion, and support claims; they do not add a source check for a Skill already active in a harness.

The initial supported release paths are ChatGPT Workspace and Codex. These procedures cover installation, native refresh and update, version selection, removal, and rollback limits for those surfaces; they do not claim automatic-update qualification. Claude Code and Grok Build remain `NOT RUN — DEFERRED` under Issue #61, and this change does not qualify their release paths. A host's deferred status does not add a task-admission check for an already active Skill. Keep the Owner-controlled migration sequence at the end of this section.

### ChatGPT Workspace

After catalog promotion, a Workspace administrator imports the repository-root GitHub marketplace with **Source** `https://github.com/danielbyon/development-process`, an empty **Path**, and **Branch** `main`. ChatGPT resolves the repository-root marketplace manifest at `.agents/plugins/marketplace.json`; leave the **Path** field empty. The administrator configures repository access and the workspace's plugin availability policy. Members install the qualified plugin from the workspace's Plugins directory. See [OpenAI's import instructions](https://help.openai.com/en/articles/20001504-importing-and-syncing-plugin-marketplaces-from-github) for the Path field behavior.

To refresh the catalog, open **Admin Console > Workspace > Plugins > Marketplaces**, select the marketplace, and choose **Sync now**. If the imported plugin exposes **Refresh**, use it to refresh that plugin. Select a version only through a reviewed catalog change that points to a qualified tag. To roll back, review a catalog change that restores the previous qualified tag, then sync again. An administrator can disable the plugin or remove its catalog entry or marketplace. Do not assume an open conversation loads the changed version; use a new chat to observe the selected version.

Workspace does not document a local-directory fallback. If an isolated qualification workspace or production Workspace cannot establish a qualified marketplace source, its installation or refresh operation cannot proceed on that surface. This does not add a source check for a Skill already active in a harness.

### Codex CLI and Desktop

Add the production marketplace with `codex plugin marketplace add danielbyon/development-process --ref main --sparse .agents/plugins`. Install `development-process` from `danielbyon-development-process` in Plugins Directory at the Owner-selected scope. Refresh the catalog with `codex plugin marketplace upgrade danielbyon-development-process`, then install or refresh the promoted entry through Plugins Directory. The catalog entry's `source.ref` selects the plugin version and must name a qualified immutable tag.

Remove or disable the installed plugin through Plugins Directory or its documented project setting. Remove the marketplace registration separately with `codex plugin marketplace remove danielbyon-development-process` when it is no longer needed. To roll back, restore the previous qualified tag in a reviewed catalog change, upgrade the marketplace, and refresh the plugin. Existing sessions may keep the version they already loaded.

A qualified manual fallback can use a temporary local marketplace in an isolated Codex profile. Its `source: local` entry must point to a checkout of the exact qualified tag. Register it with `codex plugin marketplace add <local-marketplace-root>` and install through Plugins Directory. A development checkout is not a released fallback. To update or roll back, select another qualified tag manually and refresh the local source. Do not create or edit the user's marketplace configuration automatically.

### Claude Code

Claude Code is outside the initial `v1.0.0` support scope and remains `NOT RUN — DEFERRED` under Issue #61. No production version selection, refresh, or rollback path is qualified, so no release-support claim is made for this host. If a development or qualification copy is present, disable it with `claude plugin disable development-process@danielbyon-development-process` and remove it with `claude plugin uninstall development-process@danielbyon-development-process --scope user`; use the corresponding scope for project or local installations. The one-session `claude --plugin-dir <tag-checkout>/plugins/development-process` loader is a development-loading mechanism unless separately qualified as a tagged fallback. Candidate loading does not qualify a release or host path.

### Grok Build

Grok Build is outside the initial `v1.0.0` support scope and remains `NOT RUN — DEFERRED` under Issue #61. Its documented `grok plugin install <tag-checkout>/plugins/development-process --trust` command uses a local import and requires the administrator-controlled local-import setting. That manual route does not qualify Grok marketplace distribution or automatic updates. No production version selection, refresh, or rollback path is qualified, so no release-support claim is made for this host. Remove a development or qualification copy with `grok plugin uninstall development-process`. Do not bypass a disabled local-import control or substitute a development checkout.

### Owner-controlled migration from standalone Skills

The Owner controls migration to the qualified unified plugin:

1. Install the qualified unified plugin through the selected host's documented source.
2. Verify discovery of `development-orchestrator`, `development-review`, and `delegation-executor`.
3. Remove or disable the corresponding standalone Skills.

No Skill or release process changes global instructions, plugin configuration, or standalone installations automatically.

For a new task, use the identity embedded in the active Skill and read the canonical policy at its immutable tag. Do not investigate its installation source or require a marketplace, host-qualification, plugin-management, or catalog check. A missing, malformed, or unresolved policy reference or an actual material instruction conflict blocks the affected policy-dependent decision. Do not retrieve per-task release assets or workflow receipts.

For a continuing task, the approved handoff governs. Preserve its SHA, CalVer, or SemVer and any recorded source, policy, and builder identities. A different installed Skill version alone does not block continuation or repin the task. Stop material instruction conflicts for Owner adjudication. Do not force an installation or migrate active tasks.

## 6. Historical records and retired tooling

Issue #56 supersedes the generated CalVer/ZIP release mechanism, including the distribution manifest, packaging/staging commands, release controller, GitHub release adapter, their implementation-only evidence-verification modules, and the release workflow. The old commands are not available in the native pipeline. Historical operations can be inspected at their original repository revisions; do not run them as the current release procedure.

Historical SHA and CalVer task pins retain their meaning. Preserve release evidence fixtures, workflow fixtures, the Issue #42 review record, scenario evaluations, and ADR/decision history. Supersession changes the active distribution mechanism; it does not rewrite historical evidence or retrospectively qualify a release.

CI retains `Validate committed PR integration diff`, checks the synthetic merge parents and committed diff, and runs native package/catalog, workflow-contract, and primary-main fast-forward checks. These checks validate first-party contracts and run for routine releases. They do not fabricate a new host observation or publish a tag. Catalog checks read referenced Git objects; their older-tag/newer-checkout fixture stays test-only. Reuse applicable host evidence and verify publication identity as separate claims.
