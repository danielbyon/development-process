# Native Skill release operations

## 1. Package and authority

The portable package is `plugins/development-process/`. Its root `plugin.json` declares version `1.0.0`. The `skills/` directory contains one copy of each stable Skill ID: `development-orchestrator`, `development-review`, and `delegation-executor`. Each retains its `agents/openai.yaml` presentation metadata. Tests and scenario evaluations stay outside the package.

Each Skill commits `Release SemVer: 1.0.0` and links to [the canonical policy at v1.0.0](https://github.com/danielbyon/development-process/blob/v1.0.0/docs/PROCESS.md). There are no generated source/policy/builder placeholders. The tag must exist and resolve before policy-dependent use; this implementation does not publish it.

Issue #55's task-scoped roles and authority remain unchanged. The Owner authorizes material decisions and merging. The Orchestrator approves plans, directly inspects source and tests, adjudicates review, and determines readiness. An installation does not assign a role, approve a plan, waive assurance, or authorize a merge.

## 2. Catalog sources and promotion

Both catalogs use the stable identity `danielbyon-development-process`:

1. OpenAI/Codex: `.agents/plugins/marketplace.json`.
2. Claude: `.claude-plugin/marketplace.json`.

Production marketplace sources track this repository's `main` branch. The catalog source and the plugin source have separate purposes: `main` carries reviewed catalog updates; each plugin entry pins an immutable qualified release tag. Pinning the marketplace itself to `v1.0.0` would prevent it from receiving later catalog promotions.

The catalogs intentionally have empty `plugins` arrays. Do not add a production `v1.0.0` entry before final-tag L3 qualification. Do not submit this package to a public marketplace. Grok Build uses the documented local-path plugin import for `v1.0.0` qualification; this plan adds no Grok production marketplace entry and makes no claim about Grok marketplace distribution or automatic updates.

After qualification, a separate reviewed catalog PR adds a `git-subdir` source with URL `https://github.com/danielbyon/development-process.git`, path `./plugins/development-process`, and ref `v1.0.0`. Keep the entry name `development-process`. Any catalog version must agree with the manifest at that ref, rather than the newer development checkout. OpenAI entries also need the host's installation/authentication policy and category fields. Use the current host schema when preparing that later PR.

The formats follow [OpenAI's portable package and catalog documentation](https://developers.openai.com/plugins/build/plugins) and [Claude's marketplace reference](https://code.claude.com/docs/en/plugins/marketplace-reference). Format checks establish repository consistency; they do not establish that a particular host can load the package.

## 3. Release qualification sequence

1. Complete independent review, direct Orchestrator source/test inspection, required CI, and explicit Owner merge authorization. Merge the approved implementation into `main`.
2. With separate Owner authorization, publish the final immutable `v1.0.0` tag from reviewed and CI-approved merged source. Record its resolved commit. Never move a published tag to repair a release; use a new SemVer.
3. Use the pre-promotion procedure below to qualify the exact final-tag package at L3 on each supported host: ChatGPT Workspace, Codex, Claude Code, and Grok Build. Record host versions, tag and commit, observed installation/loading, all three stable Skill IDs, presentation metadata, pinned policy access, and authority behavior. Use the existing issue-bound qualification record. Record actual failures and unsupported behavior; do not infer compatibility from a schema or another host.
4. Qualify any manual fallback needed for an unsupported native host against the same final-tag source. Record its supported limits before relying on it.
5. Only after the required final-tag evidence passes, prepare and review the separate catalog promotion PR. Owner authorization is required for merge and production activation. Publication and catalog promotion do not install or activate a plugin in an existing session.

Pre-publication host compatibility evidence may be reused when the exact candidate content, host/version, and configuration satisfy the same obligation. It cannot establish installation from immutable `v1.0.0` or resolution of the `v1.0.0` policy. Repeat only the observations needed to bind the actual final tag and governing policy; implementation contract tests alone are not host qualification. Merging this migration alone does not establish installation, publication, compatibility, or activation. Preserve existing distribution and live-qualification obligations until they are satisfied or formally transferred.

## 3a. Pre-promotion final-tag qualification

Perform this procedure only in a separately authorized release execution, after `v1.0.0` is published. Keep `main`'s production catalogs empty until all applicable final-tag L3 obligations pass.

1. Create a temporary qualification branch/catalog revision, recorded as `<qualification-ref>`. Add only the `development-process` entry to its two catalogs, retaining the marketplace name `danielbyon-development-process`. Include the OpenAI installation/authentication policy and category fields required by its schema. In both catalogs, use exactly this plugin source:

   ```json
   {
     "source": "git-subdir",
     "url": "https://github.com/danielbyon/development-process.git",
     "path": "./plugins/development-process",
     "ref": "v1.0.0"
   }
   ```

   The host selects the temporary **catalog ref**; the catalog selects the immutable **package ref** `v1.0.0`. Selecting `v1.0.0` as the marketplace ref reads the tag's empty production catalog and cannot exercise this package. The temporary branch must not supply development package bytes or change the package/policy identity. Record the qualification catalog commit and the commit resolved from `v1.0.0`. Git-backed subdirectory entries are documented by [OpenAI](https://developers.openai.com/plugins/build/plugins) and [Claude's marketplace guide](https://code.claude.com/docs/en/plugins/create-marketplace).

2. **Codex CLI/Desktop:** in an isolated qualification profile, register the temporary catalog with `codex plugin marketplace add danielbyon/development-process@<qualification-ref> --sparse .agents/plugins`. Use evaluator credentials with read access to the catalog and plugin repository. In that same isolated profile, select `danielbyon-development-process` in the Desktop Plugins Directory and install `development-process`; do not install into a production profile. OpenAI documents the `owner/repo@ref` selector, sparse catalog checkout, and Desktop installation in [Package your plugin](https://developers.openai.com/plugins/build/plugins).

3. **Claude Code:** in the isolated qualification environment, run `/plugin marketplace add danielbyon/development-process#<qualification-ref>`. Then install `development-process@danielbyon-development-process` at local scope, for example from the shell with `claude plugin install development-process@danielbyon-development-process --scope local`. Use evaluator credentials that can read both repositories. The `#ref` selector and local install scope follow [Install and manage plugins](https://code.claude.com/docs/en/plugins/install). The catalog's plugin source remains pinned to `v1.0.0`.

4. **ChatGPT Workspace:** go to **Admin Console > intended isolated workspace > Plugins > Add > Import marketplace**. Set **Source** to `https://github.com/danielbyon/development-process`, **Path** to `.agents/plugins`, and **Branch** to `<qualification-ref>`. Authorize a GitHub account with read access to the source and plugin repository, including any required organization approval. Restrict installation to the evaluator in that isolated workspace. Import processes all valid entries without separate per-entry approval; plugins default to Available and marketplaces default to daily sync. These fields, permissions, and defaults are documented in [Importing and syncing plugin marketplaces from GitHub](https://help.openai.com/en/articles/20001504-importing-and-syncing-plugin-marketplaces-from-github). Never import qualification catalogs into a shared production Workspace. If isolation is unavailable, record Workspace L3 as `NOT RUN`, leave its promotion gate outstanding, and do not claim Workspace support or substitute another host's evidence.

5. **Grok Build:** use a dedicated evaluator account or disposable VM with read-only repository access. Set QUALIFICATION_CHECKOUT to a new absolute path in that environment. Clone only the published tag and record the resolved commit:

   ```sh
   git clone --depth 1 --single-branch --branch v1.0.0 https://github.com/danielbyon/development-process.git "$QUALIFICATION_CHECKOUT"
   git -C "$QUALIFICATION_CHECKOUT" rev-parse HEAD
   grok plugin install "$QUALIFICATION_CHECKOUT/plugins/development-process" --trust
   grok inspect --json
   ```

   The local plugin path $QUALIFICATION_CHECKOUT/plugins/development-process is the source selector. Use a separate Grok profile and authorize only the evaluator to install it. The --trust flag enables the plugin's Skills. Inspect all three loaded Skill IDs, the `Release SemVer: 1.0.0` identity, the exact pinned policy link, and authority behavior; then perform the approved read-only invocation. Record the host version, isolation scope, resolved tag commit, and result. Remove the plugin and temporary checkout after recording evidence. This local import qualifies installation and invocation from the tag; it does not qualify Grok marketplace distribution or automatic updates. If the isolated local import is unavailable, record Grok L3 as `NOT RUN` and leave its qualification gate outstanding. Grok documents local-path plugin installation and trust in its [plugin guide](https://docs.grok.com/build/agents-window/plugins).

6. For every supported path, record the actual host/version and isolation/access scope, catalog ref/commit, selected package tag/resolved commit, and observed installation/loading of all three Skills. Inspect the loaded Skill identity: `Release SemVer: 1.0.0` and `https://github.com/danielbyon/development-process/blob/v1.0.0/docs/PROCESS.md`. Resolve and read that exact governing policy and record its identity with the host result. Observe authority behavior as required by the qualification strategy. A successful import alone does not establish installation or governing-policy identity. Reuse pre-publication or existing host compatibility evidence when exact candidate content, host/version, and configuration satisfy the same obligation. Repeat only the observations needed to bind installation from immutable `v1.0.0` and resolution of its governing policy; another host's installation evidence cannot establish this host's result. A shared tag-resolution observation can establish the common source identity, but each installed or qualified manual path still needs its own loading and governing-policy evidence.

7. After all applicable final-tag L3 passes are recorded, remove qualification installations and temporary marketplace registrations/imports from the isolated environments, disable their sync, and delete the temporary branch/catalogs. Preserve the recorded ref/commit and qualification results in existing release evidence. Promote the qualified `v1.0.0` entry through the separate reviewed production catalog PR; production marketplace sources continue tracking `main`. No qualification catalog is a production activation route. If an obligation remains failed or `NOT RUN`, leave promotion blocked and record the outstanding obligation and temporary-resource disposition.

## 4. Native update qualification

For `v1.0.0`, automatic update qualification is **`NOT RUN — DEFERRED`**. The existing [Issue #59](https://github.com/danielbyon/development-process/issues/59) remains blocked until `v1.0.0` has been published, its supported install paths have been qualified and promoted, and a next genuine immutable release exists. Do not manufacture a release to exercise updates or create a duplicate tracking issue. Installation and invocation may be qualified while automatic updates remain unverified and unclaimed.

Before advancing ordinary automatic production distribution, require a bounded L3 tag-to-tag update observation from the prior qualified release to the next genuine release on each applicable supported path. Agree on the observation boundary before running it. Run each observation only after separate Owner authorization in an isolated evaluator profile or workspace. Keep the production catalog pinned to the prior qualified release throughout qualification. For each marketplace path, use a temporary qualification catalog revision in the isolated profile and point its package source at the next immutable tag; keep that revision unavailable to ordinary consumers. Do not advance the production catalog to test an update. Record the authorization and isolation scope with the result. If separate authorization or an isolated route is unavailable, record the path as `NOT RUN`, retain the prior production ref, and withhold automatic update promotion. Record both distinct package states and immutable tags/commits, source selectors (catalog ref and package URL/path/ref), client/version, discovered Skills, governing policy identity, outcome, and limitations. Observe the host's automatic update route; cache reload, development reload, and manual replacement do not count as automatic update evidence. Reuse evidence only when it answers the same obligation; first installation or another host's update result cannot establish this path's automatic update behavior.

If a path fails or is unavailable, retain its previous qualified production ref and withhold automatic update promotion for that path. Use only a separately qualified, supported manual fallback, with claims limited to what was observed. A manual fallback does not qualify automatic updates. Grok Build’s v1.0.0 local-path import is manual; do not count reinstalling it as automatic-update evidence. Qualify any future Grok marketplace path under #59 before including it in ordinary automatic distribution. Record the outstanding obligation and limitations in #59's existing evidence; do not mark the obligation complete from simulated or substitute evidence.

The `v1.0.0` deferral applies only to automatic update qualification. Final-tag installation and host compatibility remain required before the initial catalog promotion. Keep #59 open until its acceptance criteria are met or the Owner separately dispositions the obligation.

## 5. Qualified manual fallback and continuing tasks

If a supported host cannot consume the portable package, the Owner may authorize manual use of the canonical Skill instructions from the exact qualified tag with its pinned policy. Qualify that host-specific manual workflow first and record its limits. It must preserve the three stable Skill IDs, authority rules, and the release identity. Until that evidence exists, report the fallback as unqualified and stop the affected installation. Manual use or another host's result does not satisfy an outstanding ChatGPT Workspace native-installation obligation; without an isolated Workspace, record Workspace L3 as `NOT RUN` and keep its promotion gate outstanding. Do not build a custom installer, resolver, update service, payload verifier, ZIP, checksum, or release asset to bridge the gap.

For a new task, record the identity embedded in the active Skill and resolve its canonical policy link. A missing, malformed, or unresolved reference blocks policy-dependent work. Ordinary task admission does not retrieve release assets or workflow receipts.

For a continuing task, the approved handoff governs. Preserve its SHA, CalVer, or SemVer and any recorded source, policy, and builder identities. A different installed Skill version alone does not block continuation or repin the task. Stop material instruction conflicts for Owner adjudication. Do not force an installation or migrate active tasks. Global instructions and MCP configuration remain separately Owner-controlled.

## 6. Historical records and retired tooling

Issue #56 supersedes the generated CalVer/ZIP release mechanism, including the distribution manifest, packaging/staging commands, release controller, GitHub release adapter, their implementation-only evidence-verification modules, and the release workflow. The old commands are not available in the native pipeline. Historical operations can be inspected at their original repository revisions; do not run them as the current release procedure.

Historical SHA and CalVer task pins retain their meaning. Preserve release evidence fixtures, workflow fixtures, the Issue #42 review record, scenario evaluations, and ADR/decision history. Supersession changes the active distribution mechanism; it does not rewrite historical evidence or retrospectively qualify a release.

CI retains `Validate committed PR integration diff`, checks the synthetic merge parents and committed diff, and runs native package/catalog, workflow-contract, and primary-main fast-forward checks. These checks do not install a plugin, publish a tag, or qualify a host. Catalog checks read referenced Git objects; their older-tag/newer-checkout fixture stays test-only.
