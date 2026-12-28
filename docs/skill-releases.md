# Native Skill release operations

## 1. Package and authority

The portable package lives at `plugins/development-process/`. Its root `plugin.json` declares the development version. The catalog can still select an earlier qualified release. During separately authorized release preparation, check that the intended next version is available before preparing it. Implementation does not select or publish a release.

The `five-v2` inventory contains one canonical copy of each stable Skill ID:

1. `development-orchestrator`
2. `development-review`
3. `delegation-executor`
4. `development-planner`
5. `independent-reviewer`

Each Skill keeps its `agents/openai.yaml` presentation metadata. Tests and scenario evaluations stay outside the package. The historical `three-v1` inventory contains the first three Skills. Source acceptance, the canonical declaration, and exact package contents establish inventory authority; a directory listing does not.

Each Skill records the manifest SemVer and same-tag links to `docs/PROCESS.md`, `docs/skill-releases.md`, and `docs/THREAT_MODEL.md` at the version's immutable tag. Native releases do not generate source, policy, or builder identity fields. The tag must exist and resolve before policy-dependent use. Merging the implementation does not publish a tag.

Issue #55's task-scoped authority model remains in force with the five roles defined by Issue #85. Owner authorizes material decisions and unmandated or exceptional merges. Orchestrator approves delegated plans, inspects source and tests, adjudicates reviews, determines readiness, and integrates final `READY` changes within a valid standing mandate. Implementor executes and validates authorized work but cannot determine readiness or merge under Implementor authority. Planner remains read-only. Independent Reviewer uses a separate non-authoring execution. Installation does not assign roles, approve plans, waive assurance obligations, or authorize merges.

## 2. Catalog sources and promotion

Production catalogs use the stable marketplace identity `danielbyon-development-process`:

1. OpenAI/Codex: `.agents/plugins/marketplace.json`.
2. Claude: `.claude-plugin/marketplace.json`.

Both production marketplace sources track the repository's `main` branch. Final-tag qualification passed for the initial `v1.0.0` support scope, ChatGPT Workspace and Codex, as recorded in [Issue #56](https://github.com/danielbyon/development-process/issues/56). The initial OpenAI/Codex catalog promotion added one `development-process` entry pinned to immutable tag `v1.0.0`. Claude Code and Grok Build remain `NOT RUN — DEFERRED` under [Issue #61](https://github.com/danielbyon/development-process/issues/61). Issue #70 does not expand release or support claims. Deferred host status does not add a source check for a Skill already active in a harness. Immutable Skills can describe procedures for additional hosts, but these references do not qualify those hosts.

Catalog source and plugin source serve different purposes. `main` carries reviewed catalog changes, while the plugin entry selects an immutable qualified release tag. Do not submit the package to a public marketplace. Grok Build's documented local import does not qualify Grok marketplace distribution or automatic updates.

The initial qualified entry used `git-subdir`, repository URL `https://github.com/danielbyon/development-process.git`, path `./plugins/development-process`, and ref `v1.0.0`. Keep the entry name `development-process`. Catalog metadata must agree with the package at the selected ref even when `main` contains a newer development version. OpenAI entries also require the host's installation and authentication policy and category fields. Later release promotions require reviewed source, applicable automated checks, verification of the published revision, and a reviewed catalog change. Reuse established host evidence under `3 and repeat live checks only for affected integrations.

The inventory contracts determine which package and host evidence applies:

| Contract | Required Skills | Universal threat model | Verification |
| --- | --- | --- | --- |
| `three-v1` | `development-orchestrator`, `development-review`, `delegation-executor` | Not applicable | Historical v1 release records, source acceptance, and unchanged legacy verification. |
| `five-v2` | All three historical Skills plus `development-planner` and `independent-reviewer` | Required from the same release | Protocol-2 acceptance, exact package inventory, threat-model blob, and digest-bound compatibility disposition. |

Determine inventory independently for the integrated source, candidate, protected base, bridge, and catalog-referenced release. Candidate inventory must match source. Bridge inventory must match the protected base. This permits an older eligible `three-v1` source to use a newer `five-v2` bridge when the protected base has advanced, without deriving either inventory from the other. Release verification checks both lineages, the deterministic inventory-specific metadata transformations, and the catalog-referenced release inventory.

The three-Skill observations cover only their original contract. For a release that changes the five-Skill contract or adds a supported host, determine affected host evidence under §3 after selection. Release preparation and publication require separate authorization.

Formats follow [OpenAI's portable package and catalog documentation](https://developers.openai.com/plugins/build/plugins) and [Claude's marketplace reference](https://code.claude.com/docs/en/plugins/marketplace-reference). Format checks establish repository consistency; they do not establish that a host can load the package.

### 2a. Native release controller

Routine preparation, publication, and OpenAI/Codex catalog promotion use the controller in `.github/workflows/native-skill-release-controller.yml`. The Owner starts an operation by dispatching that workflow from protected `main` and selecting the operation, exact final SemVer, and either `main` or an explicitly selected integrated branch/full commit SHA. A blank source selects the protected `main` revision checked by that run. Only the Owner's original dispatch is accepted; the controller rejects reruns and execution from another ref.

Before writing, the controller verifies current `main`, the active strict ruleset and required checks, absence of bypass actors, read-only Actions token defaults, immutable-release availability, and the installed App's exact approved permissions. Its privileged job runs only from the trusted workflow revision behind the main-restricted `release-administration` environment. The App can read administration settings, write checks, and write pull requests; it cannot write repository contents. A job-scoped `GITHUB_TOKEN` with `contents:write` creates release branches, performs protected PR merges, and manages native releases. Repository defaults remain read-only. No token bypasses required protection.

The controller reads selected Git objects as data. The release commit has the selected source as its only parent. The bridge has parents `[candidate, current-main]` and updates only the inventory-specific package metadata on current main. The App opens a preparation PR. Read-only PR CI checks the exact candidate's current manifest schema, package inventory, Skill validator, and policy-link rules. It also runs existing suites on the proposed integration. The App records the result on the candidate only after bridge CI succeeds. If the base moves, the controller replaces the PR once while keeping the selected candidate.

#### Source acceptance and compatibility

1. Select an integration on the first-parent history of `main`. Use GitHub's **Create a merge commit** option for a PR that will serve as a release source. The controller requires a two-parent commit whose second parent is the exact reviewed PR head. That head must contain the first parent and have the same Git tree as the merge commit. Squash and rebase merges fail this check even when the file contents match. If a PR was squash-merged, preserve `main` and use a later substantive integration with fresh review and required CI as the release source. For substantive work, verify the applicable Owner merge authorization, or the Orchestrator's standing merge authority with the merge executed through the authenticated Owner account, and the exact final acceptance. For pinned historical integrations, including #82, the controller retains the existing acceptance text, location, author, merge SHA, and final CI job. For example, [Issue #67's closeout](https://github.com/danielbyon/development-process/issues/67#issuecomment-7653180830) identifies the reviewed head and final passing run for PR #68. No retrospective review is required. A contradictory surviving record blocks release.

2. Historical acceptance identity is preserved exactly. PR #82 remains `issuecomment-7849028684:000874e7e4099d03fdb2b13b32737c699ee700a15626d64285270b4e7afa544d`. Do not convert it to an undigested identifier. The transport tests must demonstrate unchanged end-to-end verification of #82, the #83 preparation record, the v1.1.2 release, and the #84 promotion.

3. For a substantive integration governed by protocol 2, Orchestrator includes one machine-readable `Accepted integration: <JSON>` line in its normal `READY` PR comment using the authorized Owner repository account. The JSON contains:
   - `acceptance_protocol` set to `2`, `verdict`, exact `base`, `head`, and `tree`, `independent_review` and `orchestrator_inspection` set to `accepted`, `required_ci` set to `passed`, and the `checks` collected with `gh pr checks <number> --required --json name,state,bucket,link,workflow`.
   - Set `mandatory_feedback` to `resolved`. Include `inventory`, the exact `threat_model_blob` for `five-v2`, and the compatibility fields in step 8.
   - `supersedes` and `resolves` arrays containing earlier same-integration record identities. Same-head/base reissuance explicitly supersedes the prior acceptance and resolves every applicable hold or revocation.
   - For `READY WITH EXPLICIT EXCEPTION`, exact Owner `exception_authorization` and `integration_authorization` comment identities. Exceptional integration remains outside standing merge authority.
- Both exceptional-authorization comments must be unedited Owner comments on the same PR and precede the acceptance that relies on them. Each contains one exact structured line, either Exception authorization: <JSON> or Integration authorization: <JSON>, with exactly base, head, tree, and decision. The identities must match the acceptance and decision must be AUTHORIZED; denials, malformed JSON, duplicate fields, and extra decisions are rejected.

4. Acceptance, hold, revocation, and hold-release records are append-only comments from the authenticated authorized role. Acceptance authority comes from the authenticated account and existing task assignment. Each record includes exact `base`, `head`, and `tree`. Record identity is `issuecomment-<id>:<sha256-of-exact-body>`. Comment IDs order comments relative to other comments but cannot order a comment against the merge.

   The lifecycle prefixes are:

   ```text
   Accepted integration: <JSON>
   Integration hold: <JSON>
   Acceptance revocation: <JSON>
   Integration hold release: <JSON>
   ```

   A hold may precede acceptance and may be target-scoped or acceptance-scoped. A revocation references an existing acceptance. A hold release is a post-merge operation that references the existing hold. Exactly one final, unrevoked, unsuperseded acceptance may apply. Unlinked duplicates, branched chains, self-references, future references, cross-PR references, edited records, and post-merge acceptances fail closed.

5. Protocol-2 acceptance requires `created_at == updated_at <= merged_at`. For equal-timestamp acceptance or lifecycle evidence, the merge commit message must contain the exact applicable line:

   ```text
   Acceptance evidence: issuecomment-<id>:<digest>
   Lifecycle evidence: issuecomment-<id>:<digest>
   ```

   Merge-bound evidence identifies an existing record and cannot make a later acceptance retrospective. There is no waiting period or timestamp tolerance. Legacy protocol-1 verification retains `created_at <= updated_at <= merged_at`.

   An unresolved pre-merge hold remains a blocker. A post-merge hold requires an authorized hold release, and the original pre-merge acceptance must remain valid. Post-merge revocation blocks autonomous release. Recovery requires a new Owner-authorized revert and re-land through normal review, CI, and fresh pre-merge acceptance. Historical merge and revocation evidence remains unchanged.

6. Immediately before integration, Orchestrator re-fetches comments, reviews, mandate state, Owner restrictions, competing integrations, exact base/head/tree, and required checks. A final fetch alone does not protect the accepted base through the merge operation; protect it with strict up-to-date checks or a merge queue, or serialize conflicting integrations where those mechanisms are insufficient, and block integration while an external race remains unresolved. It confirms that no mandatory feedback, target hold, revocation, or superseded acceptance remains. Any change requires refreshed adjudication. The release controller performs retrospective verification only and cannot independently prevent an unauthorized substantive merge.

7. Mechanical merges inherit the last substantive acceptance. The controller follows first parents, verifies the App PR and Actions merge identity, compares the protected merge message's evidence digest to the PR body, and reconstructs the permitted tree. The promotion record includes publication authority and checked PR head, base, tree, and CI results.

8. For new production discovery use `compatibility` = `production-pending`. Set `compatibility_reference` to the reviewed head SHA and `compatibility_baseline` to its protected base SHA. Set both `compatibility_reference_evidence` and `compatibility_baseline_evidence` to `production-pending`. Omit `published_host_checks` or supply an empty object. Include both hosts in `affected_hosts` on transition. The head identifies the source awaiting observation. It cannot qualify itself. Carry pending and the exact acceptance identity with its body digest through v2 preparation and recovery. Verify the source, tree, inventory, threat model and host scope against that acceptance at publication, catalog CI and promotion. Reject claims of PASS, mixed or unknown formats and attempts to downgrade an existing obligation.

   For historical records, retain the original verification rules. Compatibility uses authenticated prior evidence. For protocol-2 `reuse`, `compatibility_reference` and `compatibility_baseline` must be the same exact prior integrated commit, with the same qualified evidence identity, full supported-host coverage, unchanged host-specific contracts, and an empty affected set. A reference cannot be the current integration or source head and must be an ancestor. For `focused-pass:issuecomment-<id>`, the reference must be the final reviewed PR head, the disposition must name the same authenticated observation, and the observation must cover exactly the affected hosts. Both dispositions validate the baseline chain and reject self-references, unqualified references, substituted references, incomplete observations, and cycles.

   The affected-host set is the union of explicitly declared `affected_hosts` and hosts detected from host-contract changes. Identical metadata does not override a reported host failure. Set repository variable `RELEASE_COMPATIBILITY_HOLD` to the unresolved failure reference when contradictory evidence arises. A nonempty hold independently blocks publication checks and catalog promotion, is not cleared automatically by requalification, and remains separate from protocol-2 lifecycle holds and revocations. The workflow environment reads `RELEASE_COMPATIBILITY_HOLD` when the job starts, so stop any in-flight operation before changing the variable. A change affects only a later run.

9. Release records use explicit versions. `native-skill-release-record-v1` remains the historical format. `native-skill-release-record-v2` records source, candidate, base, and bridge inventories, threat-model blob, and compatibility-reference evidence. Strict shared recognition applies to mechanical integration classification, candidate CI evidence, recovery, draft validation, and release-note protection. Reject ambiguous, mixed, duplicated, malformed, unknown, and unsupported record versions. A marker-like body must never fall through to catalog or direct-UI recovery.

10. Configure nonsecret repository variables `RELEASE_APP_ID` and `RELEASE_APP_SLUG` for CI and the controller. Keep `RELEASE_APP_PRIVATE_KEY` only in the main-restricted environment. The sandbox also needs `QUALIFIED_FIXTURE_SHA` for its synthetic comparison. Production uses the fixed baseline. In an authorized qualification repository, preserve `qualification-required-ci` in `Qualification CI` at `.github/workflows/qualification-ci.yml`. Its synthetic fixture must run the same integration, candidate-validation, and catalog-verification steps. A Stage 1 placeholder cannot qualify a release. Production uses `Validate committed PR integration diff` in `CI` at `.github/workflows/ci.yml`. The controller verifies the App installation manifest separately from the repository list visible to the restricted token. PR CI never receives the App key or installation token.

#### Publication and promotion

Before opening a catalog PR, the App records the exact release ID, tag, target, preparation PR and check, catalog head, and publication route in a Check Run on the head. Required CI independently reads the record and checks the original Owner dispatch and App publication authorization, the Owner release relay and trusted controller, or the exact D17 dispatch. Recovery must also prove the original route. Missing, ambiguous, or contradictory publication authority blocks CI even for an immutable, correctly prepared release. The controller repeats the check before integration and seals the verified identities in the merge record.

The requested version must be an unused final SemVer above the selected source, current `main`, existing final tags and releases, and current catalog tag. Release notes come from GitHub's native generator using the highest applicable final SemVer tag on the selected source history, and `.github/release.yml` excludes mechanical administration labels. The controller records the preparation PR, passing source and preparation checks, App-authored Check Run, Owner dispatch identity, candidate and bridge trees and inventories, threat-model identity, compatibility reference, and previous tag in the preparation PR and workflow-generated draft. It preserves each required check's result and link, the App Check Run's ID and successful conclusion on the candidate SHA and tree, and the dispatch event, branch, workflow path, and workflow SHA. The promotion PR records the actual publication route and its Owner dispatch or release-event run, including the triggering actor.

After publication, verification compares the immutable release record with the merged preparation PR and the surviving source, commit, tag, inventory, threat-model, and attestation identities. It can verify a release after GitHub removes its old Actions run or check records. The surviving record must still establish the checked trees and passing qualification results, and missing or conflicting evidence blocks promotion. Open preparations require live evidence. Once integrated, the matching protected merge digest and accepted PR evidence can survive native retention. Only HTTP 404 or 410 permits a missing run, job, or check. Permission errors, conflicting surviving results, and incomplete acceptance stop the operation.

For `draft`, the workflow creates the native draft against the exact candidate and stops. For `publish`, the workflow publishes the draft, then uses the shared verifier to require the exact release ID, tag, and target, final (non-prerelease) SemVer, GitHub's immutable flag, no custom assets, a complete preparation record, and successful native release attestation. GitHub suppresses the new release-event workflow when the controller uses `GITHUB_TOKEN`, so the same trusted job calls the verifier and promotion path directly after publication.

Promotion changes only `.agents/plugins/marketplace.json`; `.claude-plugin/marketplace.json` remains byte-for-byte unchanged. The controller opens a catalog PR, waits for the same required checks, and immediately rechecks the release, attestation, source ancestry, current catalog tag, exact PR head, base revision, and strict protection before merging. Required catalog CI rejects SemVer downgrades, disconnected targets, and tags without a matching immutable release, durable preparation record, and verified attestation. It uses a job-scoped `GITHUB_TOKEN` with read access to Actions, checks, contents, pull requests, and attestations. Stale open PRs cannot bypass qualification or anti-rollback checks. A repository-wide `queue: max` concurrency group serializes dispatches and publication relays without cancelling an active run. The controller resumes one exact prepared release or open promotion PR after interruption and fails closed on conflicting state. A source behind or divergent from the current catalog release may be published as a higher unused version, but its catalog promotion is blocked.

#### Publication timing and recovery

After publication and before any catalog promotion, the controller verifies the actual release stages against the immutable tag and published release. These stages cover the exact release ID, tag, target, and candidate tree; the published package inventory and metadata; same-release resolution of `docs/PROCESS.md`, `docs/skill-releases.md`, and the applicable `docs/THREAT_MODEL.md` link; complete preparation and required CI evidence; and GitHub's native release attestation. Required catalog CI then verifies the proposed catalog change against that immutable release, durable preparation record, and verified attestation. A pre-publication observation or candidate-local policy read cannot satisfy or claim any of these published release stages.

The controller rechecks live eligibility immediately before publication, but GitHub has no atomic read-and-publish operation. The final read and the publication `PATCH` remain separate, which leaves a residual publication race. A hold or revocation observed before the `PATCH` stops publication. A hold or revocation that becomes visible only after the final read or after publication cannot undo the immutable release. The controller never deletes, moves, retags, overwrites, or rewrites history for a published release. Instead, promotion re-verifies source acceptance and blocks catalog promotion when a valid post-publication revocation or hold is present, while the immutable release and its historical evidence remain intact. Recovery from a post-publication revocation requires a new Owner-authorized revert and re-land through normal review, CI, and fresh pre-merge acceptance, then a new release version.

Publication interruption can leave an untagged draft with one App-authored authorization Check Run recorded before the `PATCH`. A later separately authorized `publish` dispatch for the same source and version may recover that exact draft only when exactly one authenticated matching App authorization check exists for the exact release ID, tag, target, prior Owner dispatch, App identity, conclusion, and controller revision. Recovery requires the authorization's controller revision to remain on protected `main` first-parent history, re-reads the check, and rechecks hold, revocation, draft identity and body, target, protection, capabilities, version floor, and complete preparation evidence. It reuses that exact recorded authorization without posting another check or issuing a second publication. Any missing, ambiguous, malformed, mismatched, non-Owner, or unprotected-history authorization, any changed draft or eligibility condition, or any duplicate release, tag, or draft claiming the version must fail closed for operator reconciliation.

`RELEASE_COMPATIBILITY_HOLD` is checked separately from protocol-2 lifecycle holds and revocations. Actions resolves repository variables when the workflow job starts, so changing or clearing the variable affects only a later run. Stop any in-flight publication or promotion before changing `RELEASE_COMPATIBILITY_HOLD`. Clearing the variable does not resolve a protocol-2 hold or revocation.

**Release-reader rollback limitation.** Recovery depends on a v2-capable release-record reader once a preparation record is written, even when source and base still use the `three-v1` inventory. If the controller is reverted to an older reader after that point, unattended recovery can treat an open v2 preparation as unrecorded and close the matching App PR, or skip a merged preparation. After publication, an older verifier falls back to the preparation PR but cannot parse its v2 record, so it cannot reconcile the existing immutable release into the catalog. Code rollback does not remove a published release or change an installed Skill. Operators must retain or restore a trusted v2-capable controller to continue these operations; reverting code alone is not a safe rollback of in-flight release work.

Verify strict required checks on the live production ruleset during release preflight. A disabled or unverifiable setting blocks production writes. Changing it requires separate Owner authorization.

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

## 3. Production discovery after catalog selection

Complete independent review, direct Orchestrator inspection, mandatory feedback resolution, all required automated checks and exact integration acceptance. Verify publication and catalog eligibility under §2. Missing live discovery alone does not block merge, publication or promotion under `production-pending`. A failed required check, known failure, hold or revocation still stops the affected operation. Publishing a tag does not select it. Selecting it does not prove host support.

After selection the controller reports each host separately during an existing authorized operation. Leave each unobserved host unverified unless eligible prior evidence applies. Record actual results directly on [Issue #59](https://github.com/danielbyon/development-process/issues/59). Recording them requires no workflow or new dispatch. The controller can check them on the next authorized operation. No automatic monitoring is implied.

### Recording production discovery

Only the authenticated Owner records results. After **both** immutable publication and protected catalog selection, observe the actual selected package during authorized use. Confirm discovery of all five IDs. Submit one unedited comment per host strictly after both events. Use the exact prefix `Production discovery: ` followed by one line of JSON. Replace all illustrative values with observed facts.

```text
Production discovery: {"release_id":123,"tag":"v1.2.0","target":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","catalog_merge":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","inventory":"five-v2","skills":["development-orchestrator","development-review","delegation-executor","development-planner","independent-reviewer"],"host":"Codex","method":"manual-refresh","result":"PASS","limits":"Observed discovery after an explicit refresh on this installation only."}
```

Use exactly these keys once each. The integer `release_id`, tag and full candidate SHA `target` identify the immutable release. The protected merge SHA `catalog_merge` identifies the selection. Use `five-v2` and the ordered `SKILLS` array shown above. Choose `Codex` or `ChatGPT Workspace`, `manual-refresh` or `automatic-update`, and `PASS` or `FAIL`. State the limits in a nonempty string. Never infer automatic updating from a manual refresh. Stale, ambiguous or unrelated records cannot establish success.

A concrete failure on this release stops distribution. Preserve the failed result even if a later comment reports PASS for the same release. Identify affected installations, retain the hold and obtain Owner authorization for a corrected newer release. Recheck the affected host on that release. Reuse only a verified result from the immediately preceding selected release with unchanged inventory, an unaffected matching host contract and no intervening failure. A Codex failure does not erase valid ChatGPT evidence or permit continued distribution.

For a correction, issue fresh readiness after the failure and include the affected host. Keep that scope on same-target reissuance. A failure remains outstanding across later pins until a verified newer selection carries fresh corrective readiness for that host. Follow changes to the plugin source on first-parent history. A formatting edit that retains the same source cannot establish a new selection. The controller checks failures on the outgoing selection before publication, before catalog merge and again during reconciliation. A late report can leave the new tag selected while distribution is stopped. A visible edit during either release’s observation period requires reconciliation even when the marker has disappeared. For reuse, the prior result must predate the new acceptance and follow the prior selection. A release that only inherited a result cannot supply a new direct observation.

### Reconciling an edited production comment

An edit on [Issue #59](https://github.com/danielbyon/development-process/issues/59) can hide a failure even if the current text looks like an ordinary note. Stop distribution, retain the original comment and inspect the selected release and any available history. A retry, a later PASS or clearing a hold cannot settle the edit.

1. Prepare a forward correction for a newer version on a base that includes the outgoing catalog selection. Treat both supported hosts as affected because the original scope may be unknowable.
2. After the selection and the latest edit, the authenticated Owner posts a **new, unedited** comment on #59 for each disputed edit. Use the single line below, replacing every illustrative identity. The `edit` value combines the comment ID with the lowercase SHA-256 of the exact current API body encoded as UTF-8, including whitespace. Copy `updated_at` exactly. The release ID, tag, target SHA and sealed catalog merge identify the outgoing selection. The new version, protected base, reviewed head and tree identify the correction.
3. Issue fresh protocol-2 readiness strictly after every reconciliation, with `production-pending` and both hosts in `affected_hosts`. Equal timestamps cannot establish order. Preserve independent review, direct inspection, holds, failures, revocations and separate publication authority. A changed edit, decision, selection or corrective identity requires reconciliation again. If a decision itself was edited, cover that edit too.
4. During recovery verify the same evidence against the outgoing selection, even after the corrective pin lands. A reconciliation grants no PASS, never rehabilitates the failed release and supplies no authority to retry a write. Check actual selection first. Both hosts remain unverified on the correction until observed.

```text
Production edit reconciliation: {"decision":"RECONCILE_FORWARD","edit":"issuecomment-8888:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","updated_at":"2026-01-07T00:10:00Z","release_id":123,"tag":"v1.1.0","target":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","catalog_merge":"cccccccccccccccccccccccccccccccccccccccc","version":"v1.2.0","base":"dddddddddddddddddddddddddddddddddddddddd","head":"eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee","tree":"ffffffffffffffffffffffffffffffffffffffff","affected_hosts":["ChatGPT Workspace","Codex"]}
```

### Evidence reuse

Existing host compatibility evidence remains applicable across releases only through an authenticated qualified reference and unchanged host-specific contracts. The reference binds the exact prior integrated revision, inventory, affected hosts, and observations. The affected-host set is the union of detected contract changes and explicitly declared `affected_hosts`. Concrete contradictory evidence invalidates reuse even when every compared file is identical. Routine releases rely on reviewed source, applicable automated checks, and verification that the published tag and catalog reference the intended tested revision. Repeat live checks only for the affected integration. [Issue #59](https://github.com/danielbyon/development-process/issues/59) records the original Owner-approved reuse amendment; Issue #85 adds the reference-authentication and contradictory-evidence requirements.

Issue #56 established the historical three-Skill paths only. A version bump or catalog advance using the same source format, repository, package path, and host mechanism does not invalidate that evidence by itself. Review changes to instructions for their actual effect. Treat concrete evidence of failure as a stop.

| Trigger | Action |
| --- | --- |
| Package location, manifest format, discovery metadata or source selection changes | Identify affected paths and observe them in production before claiming support. |
| New supported host or installation path | Require direct evidence for the new path. |
| Observed installation/update failure or documented breaking host change | Preserve the failure and investigate. Do not inherit an earlier PASS. |

### Pre-publication candidate loading

Isolated tests cannot supply a production discovery result.

Use candidate loading only when the affected integration needs it. Use it on each host in the approved scope that has a documented isolated loading path. It is not a routine release prerequisite. Limit the observation to the changed contract. Only historical procedures may reuse isolated results for a release obligation. Do not repeat a full host matrix or repeat pre-publication and final-tag observations without a concrete evidence gap.

Select the exact candidate commit and use an authorized isolated profile, account, or workspace. The temporary candidate catalog must select that commit and remain unavailable to ordinary consumers. The production catalog stays unchanged. Documented paths include:

1. **Codex CLI/Desktop:** Register the candidate catalog with `codex plugin marketplace add danielbyon/development-process@<candidate-catalog-ref> --sparse .agents/plugins` in an isolated profile, then install through Plugins Directory. The entry selects the exact candidate package commit. A local marketplace `source: local` entry is available for isolated Desktop checks.
2. **ChatGPT Workspace:** Import the temporary candidate catalog repository root, leave **Path** empty, and select the candidate catalog ref. ChatGPT resolves the repository-root marketplace manifest at `.agents/plugins/marketplace.json`. Restrict availability to evaluators and do not expose candidate content to a shared production workspace.

Claude Code and Grok Build are `NOT RUN — DEFERRED` under Issue #61. The loaders in §5 document possible future host work and do not establish release support. A candidate-local policy read does not prove that a future immutable tag resolves. Candidate loading does not qualify a release or host path or a catalog entry. Verify the immutable published reference before promotion.

A pre-publication observation can establish only what was directly observed in the authorized isolated path, such as native candidate loading, discovery of the five Skill IDs, candidate-local identity, and a representative read-only invocation. It cannot claim that an unpublished tag or package exists, that same-release `docs/PROCESS.md`, `docs/skill-releases.md`, or `docs/THREAT_MODEL.md` links resolve, that a native attestation exists, or that a catalog selects the release. Do not report installation, activation, refresh, rollback, or other host results that were not directly observed. The `v1.1.2` release tag lacks `docs/THREAT_MODEL.md`. Candidate files and candidate-local policy reads cannot prove that the intended immutable release tag will contain or resolve the universal threat model. Those checks occur only after publication against the actual immutable tag and before promotion.

## 3a. Historical focused host compatibility checks

Apply the following sequence only to records that require it. Preserve every declared check for in-progress and published releases under the original v1 or v2 rules. Never convert an outstanding check to production-pending.

### Initial five-Skill qualification sequence

Before final acceptance relies on initial five-Skill qualification, follow this order:

1. Complete the implementation, independent review, direct Orchestrator inspection, and required CI. Freeze the fully reviewed, CI-passing head and record its exact commit, tree, inventory, and universal threat-model blob.
2. Obtain separate bounded authorization for the focused host observation.
3. Isolate the ChatGPT Workspace and Codex paths using the approved candidate loading procedures in this guide.
4. Observe native loading and discovery of all five Skill IDs on both isolated paths. Record the host and version when exposed, access scope, actual result, and limitations. Do not claim an unpublished tag or package, same-release link resolution, native attestation, catalog selection, or an installation or activation outside the observed paths.
5. Record the authenticated observation and its limitations in Issue #59 before final acceptance relies on it. If the reviewed head, tree, inventory, threat-model blob, or compatibility reference changes, reassess the affected evidence and do not carry the stale observation forward.
6. Finalize final acceptance only after the applicable Issue #59 observation exists and the required evidence passes. Integrate under the applicable merge authority.
7. After integration, obtain separate controller publication authorization before any release publication or catalog promotion. The controller verifies the actual immutable tag, published package, same-release policy and threat-model link resolution, preparation and CI evidence, native attestation, and catalog checks before promotion.

The bounded observation authorization, final acceptance, merge authorization, controller publication authorization, activation, and task adoption are separate decisions. None authorizes another.

Before an affected-path observation, identify the host or path, changed contract or failure, exact source, required observation, and stopping boundary in the existing task or release record, and obtain the separate bounded observation authorization. Use the least costly bounded observation that answers the obligation. When publication is needed to exercise the path, select the approved immutable tag and verify its commit. Use pre-publication evidence when it covers the same obligation, refreshing only the gap tied to the actual published source.

If the check needs a temporary catalog, create it on a qualification branch in the existing repository and use it only in an authorized isolated host profile or workspace. Never merge that branch into production. Keep the prior production reference until affected checks and authorized catalog promotion pass. Add only metadata for approved affected hosts. For example, substitute the selected immutable release tag in the source:

```json
{
  "source": "git-subdir",
  "url": "https://github.com/danielbyon/development-process.git",
  "path": "./plugins/development-process",
  "ref": "<approved-release-tag>"
}
```

The host selects the temporary **catalog ref** and the entry selects the immutable **package ref**. Record both identities. The temporary catalog must not supply development package bytes or silently change policy identity. Use the selectors for the affected supported path:

1. **Codex CLI/Desktop:** In an isolated profile, register `danielbyon/development-process@<qualification-ref>` with `codex plugin marketplace add ... --sparse .agents/plugins`, and install the entry through Plugins Directory. Use evaluator access to the catalog and package repository.
2. **ChatGPT Workspace:** In an isolated qualification workspace/account, import **Source** `https://github.com/danielbyon/development-process`, leave **Path** empty, and select `<qualification-ref>` as **Branch**. Restrict availability to evaluators and authorize the required GitHub read access. Do not import an unqualified path to ordinary or shared consumers.

For an initial `five-v2` host/path check, observe native loading and discovery of all five Skills in the authorized isolated path and, where supported, candidate-local governing-policy and threat-model reads and one representative read-only invocation. For an initial `three-v1` host/path check, observe the three historical Skills instead. For a later integration change, repeat only the observations affected by that change. Record the selected source, tag or commit where applicable, host/version when exposed, access scope, actual result, and limitations. Do not require unavailable host build metadata or invent it. Pre-publication observations can cover candidate bytes and discovery, but they cannot claim that the immutable tag, published package, same-release links, native attestation, or catalog entry exists. The `v1.1.2` tag lacks `docs/THREAT_MODEL.md`, so neither candidate bytes nor a candidate-local read proves that a future same-release tag link resolves. Verify actual published-tag resolution before promotion.

### Authenticated compatibility-reference observations

Record the authenticated observation in an Owner-authored, unedited comment on [Issue #59](https://github.com/danielbyon/development-process/issues/59). The first line is:

```text
Compatibility PASS <reference-tree> <scope>

Inventory: five-v2
Reference: <exact-40-hex-reference-commit>
Baseline: <exact-40-hex-baseline-commit>
Baseline evidence: issuecomment-<id> or historical:BASELINE
Skills: development-orchestrator, development-review, delegation-executor, development-planner, independent-reviewer
Threat model: <exact-git-blob-sha>
ChatGPT Workspace: PASS
Codex: PASS
```

`<scope>` is exactly one of `ChatGPT Workspace and Codex`, `ChatGPT Workspace`, or `Codex`, and it must equal the set of hosts whose lines report `PASS`. When a host inherits evidence instead of receiving a new observation, use `ChatGPT Workspace: INHERITED <baseline>` or `Codex: INHERITED <baseline>`. The inherited baseline must equal the observation's `Baseline`, the baseline must cover the host, and the host-specific contract must equal the reference contract. Both host lines are required even when one host is inherited. Duplicate fields, duplicate host dispositions, unknown lines, and any `FAIL` or contradictory host evidence are invalid and fail closed.

The reference tree in the header must equal the exact reference commit's tree. The observation must bind the approved inventory, exact Skill set, threat-model blob, baseline, and baseline evidence. It must be created and last updated at the same timestamp and must precede the acceptance that uses it. For protocol-2 `focused-pass`, the reference is the final reviewed PR head. For later `reuse`, the reference and baseline name the same prior integrated qualified commit. Do not treat a final PR head as qualified until its authenticated observation exists.

The `Threat model` value binds the exact blob from the candidate tree. It does not prove that a future immutable tag exists or that same-release links resolve. Those checks occur after publication against the actual immutable tag. A baseline may be a historical `three-v1` reference only for historical evidence. When the baseline inventory differs from the candidate, both supported hosts are affected. Initial five-Skill qualification therefore needs `PASS` on ChatGPT Workspace and Codex, with discovery of all five Skill IDs on each host.

A reported host failure with identical metadata must be declared in the acceptance's `affected_hosts`. Requalification can establish a new `PASS` for that host while an unaffected host inherits valid evidence, but it does not clear `RELEASE_COMPATIBILITY_HOLD` automatically. Resolve the underlying contradictory evidence and clear the hold independently before promotion.

If a required affected check fails or cannot run, leave that path's promotion blocked and preserve the actual result. Continue unaffected work. Once the temporary experiment ends, remove only the authorized installation, marketplace registration or import and sync, and dispose of its exact temporary branch under the governing cleanup rules. Preserve the identities and results in existing release evidence. Promote through a separately reviewed production catalog change. Routine release validation creates no temporary resources.

### Promotion checks that require a published tag

Before final acceptance, reconcile the approved host obligations with the observations. In protocol 2, record any check that needs the published tag in `published_host_checks`, for example `{"Codex":"tag-install"}`. Use one identifier per affected host for its complete outstanding check (one to 64 lowercase letters, digits or hyphens, starting with a letter). Omit the field only when no such check remains. The acceptance digest binds this decision through preparation and recovery. It cannot defer required pre-merge discovery.

After authorized verification, the Owner records each result in a separate unedited [Issue #59](https://github.com/danielbyon/development-process/issues/59) comment. Replace the example values with the release ID, immutable tag, full resolved commit, host, check and observed result.

```text
Published host check: {"release_id":123,"tag":"v1.2.0","target":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","host":"Codex","check":"tag-install","result":"PASS"}
```

Only a matching result strictly after publication counts. The latest matching result must be `PASS`. A note or list marker before the record can hide a failure. A displaced marker blocks use of earlier results and cannot establish a pass. An edited result can hide its original host or release. If the Owner edits a comment created on Issue #59 after publication, even to remove the entire check, the controller cannot identify the original scope from the current body. Obtain fresh, unedited results for the release’s outstanding obligations strictly after that edit. Unedited checks for unrelated releases do not affect promotion. A failure, missing result or ambiguity blocks promotion. Preserve the publication and existing catalog while evidence is pending. Resume through the authorized recovery route for that exact release. Never publish it twice. The controller and catalog CI recheck these results independently of the compatibility hold.

## 3b. Shared lifecycle and recovery safeguards

Check protocol-2 lifecycle records for edits, duplicate JSON fields and complete base, head and tree identifiers before filtering by target. Count recognizable markers across the whole authenticated comment, including markers split across lines. Only an exact structured line can grant authority. A displaced or additional marker blocks acceptance. Check both kinds of Owner authorization across the whole comment. A quoted, wrapped or list-form denial conflicts with an otherwise valid authorization.

For protocol 2, an edited Owner comment on the PR may have lost its marker and its entire decision. The current comment body cannot establish the original scope. The controller reports the comment ID and blocks reliance on the integration. Preserve the comment, recover its original content from authenticated history if available and reconcile all restrictions with the Owner. Do not edit it back or infer consent from its disappearance. If the original evidence cannot be verified, keep the integration blocked and use a separately authorized forward correction with independent review and fresh readiness. Unedited prose, other accounts and other PRs do not supply decisions.

Protocol 2 checks edits before comparing targets, even when the entire comment now looks like an obsolete protocol-1 acceptance. Unedited obsolete records and historical protocol-1 replay keep their original rules. Use distinct Owner comments for exceptional integration and its exception. For unchanged targets, supersession requires the same compatibility reference, baseline, evidence IDs and published checks. If that identity changes, explicitly revoke the former acceptance and issue fresh readiness without a supersession link. Resolve the revocation and all applicable holds and retain outstanding checks. An observation cannot name its own revision as its baseline, even when both hosts pass directly under a new comment ID. Every inherited host result must come from a distinct substantive head already integrated into the consuming PR's protected base. Apply this rule recursively.

The App labels a preparation PR after opening it. Opening CI checks the App author, repository, branch and exact parents before admitting an empty diff to validation. Only a verified mixed-inventory transformation may pass. The controller checks for the release-administration label on the final PR read before both fresh and resumed merges. The current production job must show a successful catalog guard and all six suites. The controller recognizes the exact earlier workflow blobs for historical production evidence. A v1 preparation on the original workflow still needs the catalog guard, exact candidate validation and the four suites that ran then. An open PR always needs live evidence, even when its base has moved. The qualification sandbox uses its own catalog guard and synthetic distribution validation. Missing, repeated, skipped or failed required steps block recovery.

For historical published checks, retain the following recovery limits. When catalog CI fails on a published-host check, preserve the immutable release and the failed job. Record fresh results for the named checks after the job finishes. On authorized recovery, the controller reuses an exact passing PR. It can replace an exact failed PR once when the original GitHub Actions run, job, failed catalog step and complete failure annotations establish the host failure for this release. The new head must pass fresh first-attempt CI. A rerun, missing evidence, unrelated failure or failed replacement requires reconciliation. If the failed PR closed but no successor is visible on the same base, stop for reconciliation. Check the App’s PR history and the immutable release before proceeding. An existing replacement must name its predecessor in the commit subject and match the release, target, source and catalog tree. Never republish to clear a CI failure. Missing or mismatched Check Run association with the exact PR, head or base requires reconciliation.

Submitting a comment cannot cancel a write already in flight. Read eligibility immediately before the catalog merge and reconcile the actual selection afterward, including on a lost reply. A historical host failure can race this write just as a veto can. A lifecycle change can race the catalog merge even after the final check. The controller reads eligibility again after observing the merge or losing its response. If the selection changed, record the actual tag and PR, preserve the veto and immutable history, stop distribution and reconcile any affected installations. If a fetch, API read or content check fails, the report identifies the release, catalog PR, unknown selection and verification errors. Check the PR, protected history and selected tag before any replay. A lost response does not establish that the write failed. Withhold success until verified. Recovery requires Owner authorization for a forward change. Never move the tag or automatically roll back the catalog.

## 4. Native update observation

The Owner-approved amendment in [Issue #59](https://github.com/danielbyon/development-process/issues/59) replaces the earlier pre-promotion tag-to-tag update gate. Observe the first genuine native update during normal authorized use and investigate a failure. Until observed, record **`NOT RUN — NONBLOCKING OBSERVATION`**. It does not block ordinary releases using the documented supported installation or refresh operation and does not require a dedicated qualification environment, temporary marketplace, or manufactured release.

Use the native update or refresh operation documented for the host. Record the previous and new release identities, operation used, actual result, and relevant limitation in the existing issue or release record. Distinguish automatic updating, explicit refresh, and manual replacement. First installation, unchanged cached content, development reload, and manual replacement do not establish an observed automatic update. Trust documented native guarantees while keeping a documented expectation separate from a personally observed result.

An unobserved automatic-update path is not a failed check or a release blocker. A concrete failure is evidence: diagnose the affected first-party contract or host limitation, preserve the actual result, and do not present old evidence as passing the failed obligation. Use a documented supported refresh/installation path whose compatibility evidence remains applicable; a genuinely new path needs the focused initial check under §3 for a new production release. Do not widen support to Claude Code or Grok Build, bypass host controls, or change the user's installation without authorization.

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
2. For `five-v2`, verify discovery of `development-orchestrator`, `development-review`, `delegation-executor`, `development-planner`, and `independent-reviewer`. For a historical `three-v1` release, verify the first three IDs.
3. Remove or disable the corresponding standalone Skills.

No Skill or release process changes global instructions, plugin configuration, or standalone installations automatically. Installing a qualified five-Skill release does not adopt the autonomous amendment for an existing task.

For a new task, use the identity embedded in the active Skill and read the canonical policy and universal threat model at its immutable tag. Do not investigate its installation source or require a marketplace, host-qualification, plugin-management, or catalog check. A missing, malformed, or unresolved policy reference or an actual material instruction conflict blocks the affected policy-dependent decision. Do not retrieve per-task release assets or workflow receipts.

For a continuing task, the approved handoff governs. Preserve its SHA, CalVer, or SemVer and any recorded source, policy, and builder identities, restrictions, obligations, and prior amendments. A different installed Skill version alone does not block continuation or repin the task. Stop material instruction conflicts for Owner adjudication. Do not force an installation or migrate active tasks.

After a qualified autonomous release, one explicit Owner action may adopt the amendment for identified active tasks. Record the covered tasks, approval, immutable amendment revision, and effective scope in existing task-bound evidence. Preserve prior MCP and cleanup amendments unless expressly superseded. No repeat approval is required for covered tasks, unresolved material authority conflicts pause only affected work, and completed work is not reopened.

## 6. Historical records and retired tooling

Issue #56 supersedes the generated CalVer/ZIP release mechanism, including the distribution manifest, packaging/staging commands, release controller, GitHub release adapter, their implementation-only evidence-verification modules, and the release workflow. The old commands are not available in the native pipeline. Inspect historical operations at their original repository revisions; do not run them as the current release procedure.

Historical SHA and CalVer task pins retain their meaning. Preserve release evidence fixtures, workflow fixtures, the Issue #42 review record, scenario evaluations, and ADR/decision history. Supersession changes the active distribution mechanism; it does not rewrite historical evidence or retrospectively qualify a release. The same rule applies to the three-Skill inventory, protocol-1 acceptance, and historical v1 release records.

Historical acceptance identity includes the exact body digest. PR #82 remains `issuecomment-7849028684:000874e7e4099d03fdb2b13b32737c699ee700a15626d64285270b4e7afa544d`. Do not replace it with an undigested identifier. Regression evidence must show successful verification of the unchanged #83 preparation record, v1.1.2 release, and #84 promotion, including mixed older-source/newer-bridge lineage where applicable.

CI retains `Validate committed PR integration diff`, checks the synthetic merge parents and committed diff, and runs native package/catalog, workflow-contract, and primary-main fast-forward checks. These checks validate first-party contracts and run for routine releases. They do not fabricate a new host observation or publish a tag. Catalog checks read referenced Git objects; the older-tag/newer-checkout fixture stays test-only. Reuse applicable host evidence and verify publication identity as separate claims.

The release test suites also exercise strict v1/v2 marker recognition across all marker consumers, mixed `three-v1`/`five-v2` lineage, authenticated compatibility references, contradictory host evidence, focused host requalification, compatibility holds, protocol-2 acceptance and lifecycle ordering, equal-timestamp merge-bound evidence, and post-merge revocation recovery. Policy fixtures and direct semantic inspection cover instruction contracts. Empirical agent-compliance testing remains excluded.
