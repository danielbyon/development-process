# Native Skill release operations

## 1. Package and authority

The portable package lives at `plugins/development-process/`. Its root `plugin.json` declares version `1.0.0`. The `skills/` directory contains one copy of each stable Skill ID: `development-orchestrator`, `development-review`, and `delegation-executor`. Each Skill keeps its `agents/openai.yaml` presentation metadata. Tests and scenario evaluations stay outside the package.

Each Skill records `Release SemVer: 1.0.0` and links to [the canonical policy at v1.0.0](https://github.com/danielbyon/development-process/blob/v1.0.0/docs/PROCESS.md). The package does not generate source, policy, or builder placeholders. The tag must exist and resolve before policy-dependent use. Merging the implementation does not publish the tag.

Issue #55's task-scoped roles and authority remain in force. The Owner authorizes material decisions and merges. The Orchestrator approves plans, inspects source and tests, adjudicates reviews, and determines readiness. Installation does not assign roles, approve plans, waive assurance obligations, or authorize merges.

## 2. Catalog sources and promotion

The production catalogs use the stable marketplace identity `danielbyon-development-process`:

1. OpenAI/Codex: `.agents/plugins/marketplace.json`.
2. Claude: `.claude-plugin/marketplace.json`.

Both production marketplace sources track the repository's `main` branch. The catalog source and plugin source serve different purposes: `main` carries reviewed catalog changes, while each plugin entry selects an immutable qualified release tag. Pinning the marketplace itself to `v1.0.0` would prevent it from receiving later catalog promotions.

Keep both production catalogs' `plugins` arrays empty until the final-tag L3 obligations pass. Do not add a `v1.0.0` entry earlier or submit the package to a public marketplace. Grok Build's documented path uses a local plugin import. This plan does not add a Grok marketplace entry or claim that Grok marketplace distribution or automatic updates are qualified.

After qualification, a separate reviewed catalog PR may add a `git-subdir` entry with repository URL `https://github.com/danielbyon/development-process.git`, path `./plugins/development-process`, and ref `v1.0.0`. Keep the entry name `development-process`. The catalog metadata must agree with the package at the selected ref even if `main` contains a newer development version. OpenAI entries also require the host's installation and authentication policy and category fields. Use the applicable host schema when preparing the later catalog PR.

The formats follow [OpenAI's portable package and catalog documentation](https://developers.openai.com/plugins/build/plugins) and [Claude's marketplace reference](https://code.claude.com/docs/en/plugins/marketplace-reference). Format checks establish repository consistency; they do not establish that a host can load the package.

### 2a. Manual immutable GitHub Release publication

Publication is a separate, Owner-authorized operation. It follows implementation merge and precedes final-tag compatibility qualification and catalog promotion.

1. Identify the exact integrated commit reviewed in the PR and qualified by required hosted CI. Confirm that it is on authenticated `main`. Record its full commit SHA and tree ID, the PR, and the passing CI run in the existing Issue #56 evidence.
2. Obtain separate Owner authorization to publish the named repository, SemVer tag, and commit. Merge authorization does not authorize publication.
3. Verify in repository or applicable organization settings that native immutable releases are enabled and apply to this repository. This procedure does not change those settings. Stop if the guarantee is unavailable or does not apply.
4. Choose the next unused final SemVer tag, `v1.0.0`. Create a native GitHub draft release targeting the exact integrated commit. Use the GitHub Releases UI or:

   ```sh
   gh release create <tag> --target <full-commit-sha> --title <tag> --notes-file <path> --draft
   ```

   Do not target a moving branch. Put the release notes in GitHub's native release description. Attach no custom release assets.
5. Review the draft tag, target commit, title, and notes against the approved publication record. Publish the release through GitHub. GitHub applies immutability when the release is published.
6. Verify that GitHub marks the release **Immutable** and run `gh release verify <tag>`. Confirm that GitHub's native release attestation verifies the tag and integrated commit with [`gh release verify`](https://cli.github.com/manual/gh_release_verify). See GitHub's [release integrity procedure](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/verify-release-integrity). Stop if the release is mutable, the attestation is missing or fails, or the tag resolves elsewhere. Do not substitute a custom signature, tag ruleset, or artifact verifier.

Publication creates an immutable release record. It does not establish host compatibility, install the plugin, or promote a catalog. Complete those operations separately.

## 3. Release qualification sequence

1. Complete independent review, direct Orchestrator source and test inspection, required CI, and explicit Owner merge authorization. Merge the approved implementation into `main`.
2. Run bounded pre-publication candidate checks on each host with a documented isolated loading path. Record the selected source and candidate commit. These checks do not qualify ordinary released installation.
3. Obtain separate Owner publication authorization and publish the final immutable SemVer tag using §2a. Record the commit resolved from the tag. Never move a published tag to repair a release; use a new SemVer.
4. Qualify the exact final-tag package at L3 on every supported production distribution path: ChatGPT Workspace, Codex, Claude Code, and Grok Build. Record the host and version, tag and commit, installation and loading observations, all three stable Skill IDs, presentation metadata, pinned policy resolution, authority behavior, and limitations in the existing Issue #56 qualification record. Record failures and unsupported behavior. Schema validation or evidence from another host does not establish compatibility for a path.
5. Qualify each manual tagged fallback that will be supported against the exact final tag and host path. Record its limits before relying on it.
6. After every applicable supported production path passes, prepare and review a separate catalog promotion PR. The Owner separately authorizes its merge and production activation. Publication and catalog promotion do not install or activate the plugin in an existing session.

Reuse pre-publication evidence when the candidate bytes, host version, and configuration satisfy the same obligation. Candidate checks cannot establish installation from immutable `v1.0.0` or resolution of the policy at that tag. Repeat only observations needed to bind the final tag, loaded package, and governing policy. Contract tests do not replace host qualification. Merging the implementation does not establish installation, publication, compatibility, or activation. Keep each existing distribution and live-qualification obligation open until it passes or is formally transferred.

### Pre-publication candidate loading

Run candidate checks only in an isolated profile, account, or workspace. Select and record the exact candidate commit. Do not expose a temporary catalog or local source to ordinary consumers. Use these documented paths:

1. **Codex CLI/Desktop:** Register a temporary candidate catalog revision with `codex plugin marketplace add danielbyon/development-process@<candidate-catalog-ref> --sparse .agents/plugins`. Its plugin entry must select the candidate package by exact commit SHA. Install only in an isolated Codex profile through Plugins Directory. A local marketplace directory with a `source: local` entry is also available for isolated Desktop checks. Keep the production catalog empty.
2. **Claude Code:** Run `claude --plugin-dir <candidate-checkout>/plugins/development-process` in an isolated Claude Code profile. This documented flag loads the directory for one session. Do not add the candidate to an ordinary marketplace or project settings.
3. **ChatGPT Workspace:** An administrator imports a temporary candidate catalog from the existing GitHub repository, sets **Path** to `.agents/plugins`, and selects the candidate catalog branch. The catalog entry pins the package to the exact candidate commit. Use a separate qualification workspace and limit access to evaluators. Marketplace imports can make valid entries available across a workspace and sync daily. If an isolated workspace or candidate import is unavailable, record the candidate check as `NOT RUN` and leave the host obligation open. Do not import candidate content into a shared production workspace.
4. **Grok Build:** Use an isolated evaluator account. Place the candidate package in a documented local plugin directory: `~/.cursor/plugins/local/development-process-candidate` for Desktop or the legacy CLI, or `.grok/plugins/` or `~/.grok/plugins/` for the Terminal UI. Restart Grok Build or reload the window, then confirm that the candidate appears in Customize. Respect the administrator's `Allow local plugin imports` control. Do not use a symlink to a checkout outside the documented directory.

For each available path, record the host version, source selector, candidate commit, discovery of all three stable Skill IDs, and committed presentation metadata and release/policy references. Perform only the approved bounded, read-only candidate observation. A candidate-local policy read can inform that observation; it does not prove that the future tag resolves. Development loading does not establish ordinary released task admission or final-tag compatibility. Reuse observations when candidate bytes, host version, and configuration are unchanged; repeat only checks needed to cover a material difference.

If the host version, access policy, or isolated profile does not support its documented candidate loader, record that path as `NOT RUN` and leave its obligation open. Do not substitute an ordinary profile or treat a final-tag check as evidence for candidate-only observations.

## 3a. Pre-promotion final-tag qualification

Run this procedure only in separately authorized release work, after `v1.0.0` is published. Keep `main`'s production catalogs empty until all applicable final-tag L3 obligations pass.

Create a temporary qualification branch in the existing repository. Add the plugin entry to both catalogs on that branch, retaining marketplace identity `danielbyon-development-process`. Include the OpenAI installation/authentication policy and category fields required by its schema. The plugin source must be:

```json
{
  "source": "git-subdir",
  "url": "https://github.com/danielbyon/development-process.git",
  "path": "./plugins/development-process",
  "ref": "v1.0.0"
}
```

The host selects the temporary **catalog ref**; the catalog selects the immutable **package ref** `v1.0.0`. Selecting the `v1.0.0` marketplace ref would read that tag's empty production catalog and would not exercise the package. The temporary branch changes catalog metadata only; it must not supply development package bytes or change package or policy identity. Record the qualification catalog commit and the commit resolved from `v1.0.0`. Git-backed subdirectory entries are documented in [OpenAI's plugin guide](https://developers.openai.com/plugins/build/plugins) and [Claude's marketplace guide](https://code.claude.com/docs/en/plugins/create-marketplace).

Use the documented native selector for each isolated host path:

1. **Codex CLI/Desktop:** In an isolated qualification profile, register the temporary catalog with `codex plugin marketplace add danielbyon/development-process@<qualification-ref> --sparse .agents/plugins`. Use evaluator credentials with read access to the catalog and plugin repository. Select `development-process` from `danielbyon-development-process` in Desktop Plugins Directory and install it only in that isolated profile. OpenAI documents the `owner/repo@ref` selector, sparse catalog checkout, and Desktop installation in [Package your plugin](https://developers.openai.com/plugins/build/plugins).
2. **Claude Code:** In an isolated qualification environment, run `/plugin marketplace add danielbyon/development-process#<qualification-ref>`. Install `development-process@danielbyon-development-process` at local scope, for example with `claude plugin install development-process@danielbyon-development-process --scope local`. Use evaluator credentials with read access to both repositories. The `#ref` selector and local scope follow [Install and manage plugins](https://code.claude.com/docs/en/plugins/install). The catalog's plugin source remains pinned to `v1.0.0`.
3. **ChatGPT Workspace:** In an intended isolated workspace, open **Admin Console > Plugins > Add > Import marketplace**. Set **Source** to `https://github.com/danielbyon/development-process`, **Path** to `.agents/plugins`, and **Branch** to `<qualification-ref>`. Authorize the required GitHub read access and organization approval. Restrict plugin availability to evaluators in that workspace. Marketplace imports process valid entries and may make them available to the workspace with daily sync. If the workspace cannot be isolated or the candidate catalog cannot be imported, record Workspace L3 as `NOT RUN`, leave its promotion obligation open, and do not claim Workspace support or substitute another host's evidence. See [Importing and syncing plugin marketplaces from GitHub](https://help.openai.com/en/articles/20001504-importing-and-syncing-plugin-marketplaces-from-github).
4. **Grok Build:** Use an isolated evaluator account. Clone only the published tag and record the resolved commit:

   ```sh
   git clone --depth 1 --single-branch --branch v1.0.0 https://github.com/danielbyon/development-process.git "$QUALIFICATION_CHECKOUT"
   git -C "$QUALIFICATION_CHECKOUT" rev-parse HEAD
   grok plugin install "$QUALIFICATION_CHECKOUT/plugins/development-process" --trust
   grok inspect --json
   ```

   The local package path is the source selector. Use the administrator-controlled local-import setting and authorize only the evaluator to install it. Inspect all three loaded Skill IDs, `Release SemVer: 1.0.0`, the exact pinned policy URL, and authority behavior. Perform only the approved read-only invocation. Record the host version, isolation scope, tag-resolved commit, and result. Remove the plugin and temporary checkout after recording evidence. A local import can qualify installation and invocation from the tag; it does not qualify Grok marketplace distribution or automatic updates. If the isolated local import is unavailable, record Grok L3 as `NOT RUN` and leave its qualification obligation open. Grok documents local-path installation and trust in its [plugin guide](https://docs.grok.com/build/agents-window/plugins).

For every supported production path, record the host version and isolation/access scope, catalog ref and commit where applicable, package tag and resolved commit, loaded Skill IDs, and observed behavior. Confirm that the installed package reports `Release SemVer: 1.0.0`, that its policy URL points to `https://github.com/danielbyon/development-process/blob/v1.0.0/docs/PROCESS.md`, and that the host resolves the governing policy at that immutable tag. Record authority observations required by the approved qualification strategy.

Reuse pre-publication or existing compatibility evidence when it answers the same obligation. Each path must still establish installation from the immutable tag and resolution of its governing policy. Repeat only the observations needed to bind the actual tag, loaded package, and policy identity. A shared tag-resolution observation can establish common source identity, but each host or manual fallback still needs its own loading evidence.

After all applicable final-tag L3 checks pass, remove qualification installations and temporary marketplace registrations/imports, disable sync, and delete the temporary branch. Preserve the branch/ref, commit, and results in the existing release evidence. Promote the qualified `v1.0.0` entry through a separate reviewed production catalog PR; production marketplace sources continue to track `main`. Do not keep a qualification catalog as a production route. If any obligation fails or remains `NOT RUN`, leave promotion blocked and record the outstanding obligation and temporary-resource disposition.

## 4. Native update qualification

For `v1.0.0`, native automatic-update qualification is **`NOT RUN — DEFERRED`** under the Owner-approved assurance amendment. Existing [Issue #59](https://github.com/danielbyon/development-process/issues/59) tracks this obligation; do not create a duplicate. Do not manufacture a release to exercise updates. Installation and invocation may be advertised only after their qualifications pass. Do not claim verified automatic updates.

Before enabling ordinary automatic distribution for the next genuine release, require bounded L3 tag-to-tag update qualification from the previously qualified release on every applicable supported path. Agree on the observation boundary before running it. Run each check only after separate Owner authorization and in an isolated evaluator profile or workspace. Keep production catalogs pinned to the previous qualified release during qualification. For marketplace paths, use a temporary qualification catalog revision in an isolated profile or workspace. Keep that revision unavailable to ordinary consumers and point its package source to the next immutable tag. Do not advance the production catalog to test an update.

Record the authorization, isolation scope, both package states and immutable tags/commits, source selectors, client version, discovered Skills, governing policy identity, result, and limitations. Observe the host's native update path; cache reloads, development reloads, and manual replacement do not count as automatic-update evidence. Reuse evidence only when it answers the same obligation. A first installation or another host's update result does not establish this path's update behavior.

If separate authorization or an isolated route is unavailable, record the path as `NOT RUN`, retain the prior production ref, and withhold automatic-update promotion. If an update check fails, retain the prior production ref and withhold promotion for that path. Use only a separately qualified and supported manual fallback, and limit claims to what was observed. A manual fallback does not qualify automatic updates. Grok Build's `v1.0.0` local-path import is manual; reinstalling it does not count as automatic-update evidence. Track any future Grok marketplace path under Issue #59 before including it in ordinary automatic distribution. Record the outstanding obligation and limitations in #59; do not mark it complete with simulated or substitute evidence.

The `v1.0.0` deferral applies only to automatic-update qualification. Final-tag installation and host compatibility remain required before initial catalog promotion. Keep #59 open until its acceptance criteria pass or the Owner separately dispositions the obligation.

## 5. Operator installation and migration

For ordinary released task admission, use a host's documented qualified native source or an Owner-authorized, host-qualified manual tagged fallback that selects the exact immutable tag. Establish the source through the host's documented plugin-management surface and selected source. Trust the host's native installation guarantee. A Skill's embedded version and policy URL do not establish the installation source. If neither qualified source can be established, stop ordinary released task admission.

The following procedures cover installation, native refresh and update, version selection, removal, and rollback limits for each supported surface. They do not claim automatic-update qualification. Keep the Owner-controlled migration sequence at the end of this section.

### ChatGPT Workspace

After catalog promotion, a Workspace administrator imports the GitHub marketplace with **Source** `https://github.com/danielbyon/development-process`, **Path** `.agents/plugins`, and **Branch** `main`. The administrator configures repository access and the workspace's plugin availability policy. Members install the qualified plugin from the workspace's Plugins directory.

To refresh the catalog, open **Admin Console > Workspace > Plugins > Marketplaces**, select the marketplace, and choose **Sync now**. If the imported plugin exposes **Refresh**, use it to refresh that plugin. Select a version only through a reviewed catalog change that points to a qualified tag. To roll back, review a catalog change that restores the previous qualified tag, then sync again. An administrator can disable the plugin or remove its catalog entry or marketplace. Do not assume an open conversation loads the changed version; use a new chat to observe the selected version.

Workspace does not document a local-directory fallback. If an isolated qualification workspace or production Workspace cannot establish a qualified marketplace source, keep the plugin unavailable and stop ordinary released task admission on that surface.

### Codex CLI and Desktop

Add the production marketplace with `codex plugin marketplace add danielbyon/development-process --ref main --sparse .agents/plugins`. Install `development-process` from `danielbyon-development-process` in Plugins Directory at the Owner-selected scope. Refresh the catalog with `codex plugin marketplace upgrade danielbyon-development-process`, then install or refresh the promoted entry through Plugins Directory. The catalog entry's `source.ref` selects the plugin version and must name a qualified immutable tag.

Remove or disable the installed plugin through Plugins Directory or its documented project setting. Remove the marketplace registration separately with `codex plugin marketplace remove danielbyon-development-process` when it is no longer needed. To roll back, restore the previous qualified tag in a reviewed catalog change, upgrade the marketplace, and refresh the plugin. Existing sessions may keep the version they already loaded.

A qualified manual fallback can use a temporary local marketplace in an isolated Codex profile. Its `source: local` entry must point to a checkout of the exact qualified tag. Register it with `codex plugin marketplace add <local-marketplace-root>` and install through Plugins Directory. A development checkout is not a released fallback. To update or roll back, select another qualified tag manually and refresh the local source. Do not create or edit the user's marketplace configuration automatically.

### Claude Code

Register the production marketplace with `/plugin marketplace add danielbyon/development-process#main` or `claude plugin marketplace add danielbyon/development-process#main`. Install with `claude plugin install development-process@danielbyon-development-process --scope user`, or select another Owner-approved scope. Refresh the listing with `claude plugin marketplace update danielbyon-development-process`, then update the plugin with `claude plugin update development-process@danielbyon-development-process`. Third-party marketplace automatic updates are off by default; leave them off while update qualification is outstanding. The catalog's plugin `ref` selects the qualified version.

Disable the plugin with `claude plugin disable development-process@danielbyon-development-process`. Remove it with `claude plugin uninstall development-process@danielbyon-development-process --scope user`; use the corresponding scope for project or local installations. To roll back, review a catalog change to the previous qualified tag, refresh the marketplace, and install the selected version. Reload plugins or start a new session to load it.

Claude Code's qualified manual fallback is a one-session `--plugin-dir` load from a checkout of the exact qualified tag: `claude --plugin-dir <tag-checkout>/plugins/development-process`. Use it only after that exact tag path passes final-tag checks. A candidate loaded through `--plugin-dir` remains development loading. This fallback has no marketplace refresh or automatic update; select another qualified tag manually to update or roll back.

### Grok Build

The supported #56 path is a local import from a checkout of the exact qualified tag: `grok plugin install <tag-checkout>/plugins/development-process --trust`. This uses Grok's documented local plugin import. Select a version by checking out its exact tag. To update, uninstall the current plugin and install the next qualified tag. Remove it with `grok plugin uninstall development-process`. To roll back, reinstall the previously qualified tag. Start a new session to load the selected version.

Grok's local tag import is a manual path. It does not qualify Grok marketplace distribution or automatic updates. Do not claim automatic refresh for this route. If the administrator-controlled local-import setting is unavailable or disabled, stop; do not bypass the control or substitute a development checkout.

### Owner-controlled migration from standalone Skills

The Owner controls migration to the qualified unified plugin:

1. Install the qualified unified plugin through the selected host's documented source.
2. Verify discovery of `development-orchestrator`, `development-review`, and `delegation-executor`.
3. Remove or disable the corresponding standalone Skills.

No Skill or release process changes global instructions, plugin configuration, or standalone installations automatically.

For a new task, use the identity embedded in the active Skill and read the canonical policy at its immutable tag. Also establish the qualified installation source through the host procedure. A missing, malformed, or unresolved policy reference, or an unestablished qualified source, blocks ordinary released task admission. Admission does not retrieve release assets or workflow receipts.

For a continuing task, the approved handoff governs. Preserve its SHA, CalVer, or SemVer and any recorded source, policy, and builder identities. A different installed Skill version alone does not block continuation or repin the task. Stop material instruction conflicts for Owner adjudication. Do not force an installation or migrate active tasks.

## 6. Historical records and retired tooling

Issue #56 supersedes the generated CalVer/ZIP release mechanism, including the distribution manifest, packaging/staging commands, release controller, GitHub release adapter, their implementation-only evidence-verification modules, and the release workflow. The old commands are not available in the native pipeline. Historical operations can be inspected at their original repository revisions; do not run them as the current release procedure.

Historical SHA and CalVer task pins retain their meaning. Preserve release evidence fixtures, workflow fixtures, the Issue #42 review record, scenario evaluations, and ADR/decision history. Supersession changes the active distribution mechanism; it does not rewrite historical evidence or retrospectively qualify a release.

CI retains `Validate committed PR integration diff`, checks the synthetic merge parents and committed diff, and runs native package/catalog, workflow-contract, and primary-main fast-forward checks. These checks do not install a plugin, publish a tag, or qualify a host. Catalog checks read referenced Git objects; their older-tag/newer-checkout fixture stays test-only.
