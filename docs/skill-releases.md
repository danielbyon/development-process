# Native Skill release operations

## 1. Package and authority

The portable package lives at `plugins/development-process/`. Its root `plugin.json` declares the development version. The catalog can still select an earlier qualified release. The `skills/` directory contains one copy of each stable Skill ID: `development-orchestrator`, `development-review`, and `delegation-executor`. Each Skill keeps its `agents/openai.yaml` presentation metadata. Tests and scenario evaluations stay outside the package.

Each Skill records the manifest SemVer and links to the canonical policy and release guide at that version’s immutable tag. The package does not generate source, policy, or builder placeholders. The tag must exist and resolve before policy-dependent use. Merging the implementation does not publish the tag.

Issue #55's task-scoped roles and authority remain in force. The Owner authorizes material decisions and merges. The Orchestrator approves plans, inspects source and tests, adjudicates reviews, and determines readiness. Installation does not assign roles, approve plans, waive assurance obligations, or authorize merges.

## 2. Catalog sources and promotion

The production catalogs use the stable marketplace identity `danielbyon-development-process`:

1. OpenAI/Codex: `.agents/plugins/marketplace.json`.
2. Claude: `.claude-plugin/marketplace.json`.

Both production marketplace sources track the repository's `main` branch. Final-tag qualification passed for the initial `v1.0.0` support scope, ChatGPT Workspace and Codex, as recorded in [Issue #56](https://github.com/danielbyon/development-process/issues/56). The initial OpenAI/Codex catalog promotion added one `development-process` entry pinned to immutable tag `v1.0.0`; the Claude catalog remains empty. Claude Code and Grok Build are `NOT RUN — DEFERRED` under [Issue #61](https://github.com/danielbyon/development-process/issues/61). Issue #70 does not expand their release or support claims. These statuses do not create a source check for a Skill already active in a harness. The immutable Skills include general procedures for additional hosts; these references do not qualify those hosts.

The catalog source and plugin source serve different purposes: `main` carries reviewed catalog changes, while each plugin entry selects an immutable qualified release tag. Keep the marketplace source on `main` so it can receive reviewed catalog promotions. Do not submit the package to a public marketplace. Grok Build's documented local import does not qualify Grok marketplace distribution or automatic updates.

The initial qualified entry used `git-subdir`, repository URL `https://github.com/danielbyon/development-process.git`, path `./plugins/development-process`, and ref `v1.0.0`. Keep the entry name `development-process`. The catalog metadata must agree with the package at the selected ref even if `main` contains a newer development version. OpenAI entries also require the host's installation and authentication policy and category fields. Later release promotions require reviewed source, applicable automated checks, verification of the published revision, and a reviewed catalog change. Reuse established host evidence under §3; repeat live checks only for an affected integration.

The formats follow [OpenAI's portable package and catalog documentation](https://developers.openai.com/plugins/build/plugins) and [Claude's marketplace reference](https://code.claude.com/docs/en/plugins/marketplace-reference). Format checks establish repository consistency; they do not establish that a host can load the package.

### 2a. Native release controller

Routine preparation, publication, and OpenAI/Codex catalog promotion use the controller in `.github/workflows/native-skill-release-controller.yml`. The Owner starts an operation by dispatching that workflow from protected `main` and selecting the operation, exact final SemVer, and either `main` or an explicitly selected integrated branch/full commit SHA. A blank source selects the protected `main` revision checked by that run. Only the Owner's original dispatch is accepted; the controller rejects reruns and execution from another ref.

Before writing, the controller verifies current `main`, the active strict ruleset and required checks, absence of bypass actors, read-only Actions token defaults, immutable-release availability, and the installed App's exact approved permissions. Its privileged job runs only from the trusted workflow revision behind the main-restricted `release-administration` environment. The App can read administration settings, write checks, and write pull requests; it cannot write repository contents. A job-scoped `GITHUB_TOKEN` with `contents:write` creates release branches, performs protected PR merges, and manages native releases. Repository defaults remain read-only. No token bypasses required protection.

The controller reads the selected Git objects as data. The release commit has the selected source as its only parent. A bridge with parents `[candidate, current-main]` updates only the same four metadata files on current main. The App opens the preparation PR. Read-only PR CI checks the exact candidate with the current manifest schema, package inventory, Skill validator and policy-link rules. It also runs the existing suites on the proposed integration. The App records the result on the candidate only after the bridge CI succeeds. If the base moves, the controller can replace the PR once while keeping the selected candidate.

#### Source acceptance and compatibility

1. Select an integration on the first-parent history of main. The reviewed head must contain the base and match the merged tree. For substantive work, verify the Owner merge and the Orchestrator’s acceptance. For PRs #60, #62, #63, #64, #66, #68 and #71, the controller pins the existing acceptance text, location, author, merge SHA and final CI job. For example, [Issue #67’s closeout](https://github.com/danielbyon/development-process/issues/67#issuecomment-7653180830) identifies the reviewed head and final passing run for PR #68. No retrospective review is required. A contradictory surviving record blocks release.
2. For future substantive integrations in this repository, the Orchestrator includes one machine-readable line in its normal **READY** PR comment using the authorized repository account before merge. Begin the line with `Accepted integration: ` followed by one JSON object on that line. Include `verdict` (`READY`), full `base` and `head` SHAs, checked integration `tree`, `independent_review` and `orchestrator_inspection` (both `accepted`), `required_ci` (`passed`), `checks` (the array from `gh pr checks <number> --required --json name,state,bucket,link,workflow`), and `compatibility` as described below. Refresh the report if the head or base changes. Do not edit the accepted comment after merge. The Owner’s existing merge authorization still applies. No separate Owner review or release-time reconstruction is needed.
3. Mechanical merges inherit the last substantive acceptance. The controller follows the first parents, verifies the App PR and Actions merge identity, compares the protected merge message’s evidence digest with the PR body, and reconstructs the permitted tree. The promotion record includes the publication authority and the checked PR head, base, tree and CI results.
4. For a pinned historical integration, the accepted release contract at that revision governs reuse. For later integrations, record `reuse` for unchanged host contracts. The controller compares the manifest apart from version, discovery metadata, catalog sources apart from the pin, and operator instructions with the accepted Issue #70 baseline. For a changed integration, record `focused-pass:issuecomment-<id>` pointing to the Owner’s actual result in #59. Its first line is `Compatibility PASS <substantive-tree> <scope>`, followed by the observation and its limits. Use the review’s `affected_hosts` array to flag additional affected paths, including observed failures. Shared contract changes require both supported hosts. A change confined to one host’s installation section requires that host. Changes limited to the deferred Claude Code and Grok Build instructions do not affect either supported path. Shared migration instructions still apply. The result must cover the combined scope exactly. Scope is `ChatGPT Workspace`, `Codex` or `ChatGPT Workspace and Codex`. Check only affected paths. Set the repository variable `RELEASE_COMPATIBILITY_HOLD` to the unresolved failure reference when contradictory evidence arises. A nonempty hold blocks promotion. Stop any in-flight promotion before changing the hold because Actions resolves variables at run start.
5. Configure nonsecret repository variables `RELEASE_APP_ID` and `RELEASE_APP_SLUG` for both CI and the controller. Keep `RELEASE_APP_PRIVATE_KEY` only in the main-restricted environment. The sandbox also needs `QUALIFIED_FIXTURE_SHA` for its synthetic comparison. Production uses the fixed baseline. In the authorized qualification repository, preserve `qualification-required-ci` in `Qualification CI` at `.github/workflows/qualification-ci.yml`. Its synthetic fixture must run the same integration, candidate-validation and catalog-verification steps. The Stage 1 placeholder cannot qualify a release. Production uses `Validate committed PR integration diff` in `CI` at `.github/workflows/ci.yml`. The controller verifies the App installation manifest separately from the repository list visible to its restricted token. PR CI never receives the App key or installation token.

#### Publication and promotion

Before opening the catalog PR, the App records the exact release ID, tag, target, preparation PR and check, catalog head and publication route in a Check Run on that head. Required CI independently reads that record and checks the original Owner dispatch and App publication authorization, the Owner release relay and trusted controller, or the exact D17 dispatch. Recovery must also prove the original route. Missing, ambiguous or contradictory publication authority blocks CI even for an immutable, correctly prepared release. The controller repeats this check before integration and seals the verified identities in the merge record.

The requested version must be an unused final SemVer above the source, current main, existing final tags/releases, and current catalog tag. Release notes come from GitHub's native generator using the highest applicable final SemVer tag on the selected source history; `.github/release.yml` excludes the mechanical administration labels. The controller records the preparation PR, passing source and preparation checks, the App-authored Check Run, Owner dispatch identity, candidate and bridge trees, and previous tag in the preparation PR and workflow-generated draft. It preserves each required check's result and link, the App Check Run's ID and successful conclusion on the candidate SHA and tree, and the dispatch event, branch, workflow path, and workflow SHA. The promotion PR records the actual publication route and its Owner dispatch or release-event run, including the triggering actor.

After publication, verification compares the immutable release record with the merged preparation PR and surviving source, commit, tag, and attestation identities. It can verify a release after GitHub removes its old Actions run or check records. The record must still establish the checked trees and passing qualification results; missing or conflicting evidence blocks promotion. Open preparations require live evidence. Once integrated, a matching protected merge digest and the accepted PR evidence can survive native retention. Only HTTP 404 or 410 permits a missing run, job or check. Permission errors, conflicting surviving results and incomplete acceptance stop the operation.

For `draft`, the workflow creates a native draft against the exact candidate and stops. For `publish`, the workflow publishes that draft, then uses the shared verifier to require the exact release ID/tag/target, a final (non-prerelease) SemVer, GitHub's immutable flag, no custom assets, a complete preparation record, and a successful native release attestation. GitHub suppresses a new release-event workflow when the controller uses `GITHUB_TOKEN`, so the same trusted job calls the verifier and promotion path directly after publication.

Promotion changes only `.agents/plugins/marketplace.json`; `.claude-plugin/marketplace.json` remains byte-for-byte unchanged. The controller opens a catalog PR, waits for the same required checks, and immediately rechecks the release, attestation, source ancestry, current catalog tag, exact PR head, base revision, and strict protection before merging. Required catalog CI rejects SemVer downgrades, disconnected targets, and tags without a matching immutable release, durable preparation record, and verified attestation. It uses a job-scoped `GITHUB_TOKEN` with read access to Actions, checks, contents, pull requests and attestations. Stale open PRs cannot bypass qualification or anti-rollback checks. A repository-wide `queue: max` concurrency group serializes dispatches and publication relays without cancelling the active run. The controller resumes one exact prepared release or open promotion PR after interruption and fails closed on conflicting state. A source behind or divergent from the current catalog release may be published at a higher unused version, but its catalog promotion is blocked.

GitHub's current production `main` ruleset has strict status checks disabled. The controller will refuse production mutations while this condition remains. Any production settings correction requires separate Owner authorization; this implementation does not change production settings or provision production credentials.

#### Attestation availability

The controller runs `gh release verify <tag> --repo <repository> --format json` immediately after publication. Only the initial verification gate may retry. Retry eligibility requires exit status 1, empty standard output, and stderr exactly `no attestations for tag <tag> (sha1:<full target SHA>)`, with at most one trailing newline. The command uses the validated repository and final tag, and the controller matches the diagnostic against the release's full target SHA.
GitHub CLI can surface this diagnostic for underlying retrieval failures, so it does not prove that an attestation is absent. It is only the bounded retry signal; a retry never authorizes promotion. Promotion still requires successful native `gh release verify` and the independent identity, preparation, protection, and catalog checks.

Match the native release-tag subject by its expected PURL URI, then require its SHA-1 digest to equal the full target SHA. Release assets may appear as separate `name` subjects with other digests; they do not identify the release tag.
The verifier accepts only GitHub release predicate types `https://in-toto.io/attestation/release/v0.1` and `https://in-toto.io/attestation/release/v0.2`. In v0.2 and current v0.1 statements, `databaseId` identifies the specific release; legacy v0.1 statements without it use `releaseId`, which current v0.1 uses for the stable repository ID. The verifier checks the repository, release ID, final tag, PURL, and release-tag subject digest in both the native verification result and its signed bundle payload.

The controller waits ten seconds between eligible retries and enforces one five-minute monotonic deadline, including subprocess execution and evidence processing. Each command timeout is capped by the time remaining. Catalog CI and the pre-merge promotion recheck retain independent, single-attempt native verification.

If an ordinary `publish` operation times out, the immutable release stays published and the catalog pin remains unchanged. Recovery requires a fresh Owner-authorized `publish` dispatch from trusted `main` with `source_ref` set to the original full source SHA and `version` set to the same final SemVer. A workflow job rerun does not provide recovery authorization. A D17 timeout follows the separate `reconcile` procedure in §2b, using the exact `release_id`, `tag`, `target_sha`, `preparation_pr`, and `check_run_id` for the existing release and preparation.

### 2b. Manual publication and D17 recovery

The Releases UI cannot run controller preflight before the Owner selects **Publish release**. Publish the prepared draft, or create a release directly against the exact qualified candidate if no draft occupies the version. For direct creation, select the final tag and candidate from the merged preparation PR. The Owner may use GitHub’s Generate release notes option. The verifier looks up the unique App-authored preparation by tag and target, then checks the protected merge and its evidence. It never rewrites the Owner’s notes. Conflicting embedded evidence blocks this path.

The controller uses GitHub’s [generate-notes endpoint](https://docs.github.com/en/rest/releases/releases#generate-release-notes-content-for-a-release) before creating a draft. An untagged draft binds to the exact target commitish. Only after publication does the verifier require the immutable tag. Immediately before publication the controller checks current protection, capability, source and preparation evidence, predecessor, version floor, tag availability and the exact native draft again. A UI action can still race a write. If the observed state differs, stop and reconcile the exact native identities. Never move a tag or overwrite another draft.

Before publication, confirm that it targets the exact integrated commit selected as the release candidate, immutable releases are enabled, and it has no custom release assets. Verify the final SemVer, release ID, tag target, preparation PR, App-authored Check Run, and durable record. The UI can publish the release even when the release-event relay does not start; do not promote it until its identity and preparation evidence pass verification.

When the relay runs, it has no token, secret, or checkout. The privileged `workflow_run` controller executes from trusted `main`, checks the relay's release ID, tag, target, and Owner actor records, then uses the same publication verifier as the automated route. D17 handles historical event-delivery failures: obtain fresh Owner authorization for the exact existing release ID, final tag, target SHA, preparation PR, and App Check Run ID, then dispatch `operation=reconcile` from trusted `main` with those values. If the attestation wait times out during D17, recovery uses another separately authorized `reconcile` dispatch with the same exact inputs. The reconciliation run verifies the preparation, immutable release, and native attestation before opening or resuming the protected catalog PR. The Owner dispatch supplies new authorization; it does not establish who originally published the release.

If D17 stops with an open catalog PR, obtain fresh Owner authorization for the same release and preparation before dispatching again. The controller verifies both dispatches on the unchanged base and records both run IDs in the protected merge. A draft with an existing automated publication authorization requires reconciliation before another attempt.

D17 applies only to earlier sources with missing relay delivery or publisher provenance. A known unauthorized event blocks recovery. To resume ordinary promotion after an interruption, dispatch `publish` with the original full source SHA and final version. For an existing publication, the controller requires the prior automated publication authorization or a successful Owner relay. The App records the exact release ID, tag, candidate, publish dispatch and controller revision in a dedicated authorization Check Run within the same job. This covers a draft prepared by an earlier dispatch. The check establishes authorization only. The native release and attestation establish publication. Missing or ambiguous authorization stops recovery. The protected promotion record preserves the prior authority separately from the recovery dispatch and the verifier checks each surviving run and check independently. It rechecks the immutable release and resumes promotion without issuing another publication request. A recovered catalog branch must have the current base as its only parent and match the exact generated tree.

Both routes use [`gh release verify <tag>`](https://cli.github.com/manual/gh_release_verify) and GitHub's [release integrity procedure](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/verify-release-integrity). A failed identity, immutable flag, attestation, preparation, CI, or forward-source check stops promotion. Do not substitute a custom signature, tag ruleset, bypass, or artifact verifier. Publication and catalog promotion do not install or activate a Skill.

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

1. Complete independent review, direct Orchestrator source/test inspection, required CI, and Owner authorization to merge the implementation into `main`. Bind the intended release to that reviewed and tested integrated revision.
2. Assess whether the changes affect a host integration contract. Reuse accepted compatibility evidence when it remains applicable and identify that evidence and rationale in the existing release or PR record. Do not create a new receipt schema, per-task attestation, or compatibility database. A routine release requires no temporary qualification branch, repeated host installation, or repeated conversational invocation.
3. Directly dispatch the trusted controller from protected `main` with the exact version and selected integrated source. Choose `draft` to stop after preparation or `publish` to run preparation, native publication verification, and protected catalog promotion. Never move a published tag to repair a release; use a new version.
4. Confirm the native workflow summary and PR/release records bind the published tag, candidate, source, passing CI, App Check Run, Owner dispatch, and catalog PR to the intended revision. Verify the package version, stable Skill identities, policy links, immutable flag, and native attestation. Reuse applicable PR tests; this does not require loading the plugin again in each host.
5. If step 2 identifies an affected or new integration, complete the focused check in §3a before promotion. Preserve a known failure and its diagnosis; old passing evidence cannot override concrete contradictory evidence. Unaffected host evidence remains usable.
6. Keep activation under separate Owner control. A successful publication and automated catalog promotion do not install or activate the plugin in an existing session.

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
