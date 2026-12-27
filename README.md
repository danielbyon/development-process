# Development Process

This public repository holds the owner-approved development policy and its focused Skills. [docs/PROCESS.md](docs/PROCESS.md) is the canonical policy. This README explains the repository records, Skill distribution, and adoption boundaries.

## Source of truth

- [Unified Development Process](docs/PROCESS.md) is the normative policy.
- [Universal Development Threat Model](docs/THREAT_MODEL.md) defines the default threat boundaries. Its release tag, resolved policy revision, and Git blob SHA establish its effective identity.
- [Issue #85](https://github.com/danielbyon/development-process/issues/85) and its [approved assurance contract](https://github.com/danielbyon/development-process/issues/85#issuecomment-7861352466) define the autonomous-orchestration amendment.
- [docs/DECISIONS.md](docs/DECISIONS.md) records approved rationale, alternatives, superseded decisions, and known limits.
- [Issue #1](https://github.com/danielbyon/development-process/issues/1) records the approved foundation scope. [Issue #51](https://github.com/danielbyon/development-process/issues/51) records the earlier per-ticket assurance-contract amendment.
- [PR #6](https://github.com/danielbyon/development-process/pull/6) records the initial bootstrap and review evidence.
- [AGENTS.md](AGENTS.md) points repository work to the canonical policy without replacing it.
- [The CI workflow](.github/workflows/ci.yml) verifies the synthetic pull-request integration revision and runs the Skill checks.
- [plugins/development-process/plugin.json](plugins/development-process/plugin.json) identifies the portable native package.

Issues define accepted scope. Task or delegation records identify execution and results, review records capture findings, and pull requests record integration and readiness. Link these records instead of creating competing task state.

## Work ownership

**Applicability:** New tasks resolve the immutable policy identity declared by the active Skill. Continuing tasks retain their approved handoff pin through resume, correction, transfer, and Skill refresh. Explicit adoption applies only to the named active tasks and scope recorded by the Owner.

The policy defines five task-scoped roles:

1. **Owner** sets direction, priorities, governance, and standing threat boundaries. Owner decides material changes and permitted exceptions, authorizes unmandated or exceptional integration, and may narrow or revoke a standing mandate.
2. **Orchestrator** owns assurance, scheduling, delegated-plan approval, review adjudication, direct source and test inspection, readiness, authorized integration, recovery, and closeout. Orchestrator may implement directly when the task record authorizes it.
3. **Planner** performs read-only investigation and prepares or revises technical plans. Planner cannot expand scope or approve its own delegated plan.
4. **Implementor** executes authorized work in isolation, validates it, coordinates independent review, corrects findings, prepares draft pull requests, and performs assigned cleanup. Implementor cannot determine Orchestrator readiness or merge under Implementor authority.
5. **Independent Reviewer** uses a separate non-authoring execution to inspect the full diff and every correction, then reports findings and correction coverage. Reviewer cannot review its own corrections or assume readiness or merge authority.

Roles come from the task handoff or record. A harness, model, provider, session, terminal, tool, or activated Skill grants no authority. The same harness or model may author and review only in separate executions, and no execution may independently review its own correction.

A standing mandate must identify its projects, accepted work, permitted operations, conditions, exclusions, policy and threat-model identities, source approval, and revocation state in existing task-bound evidence. Orchestrator may act only within that record. Under a standing mandate, the Orchestrator reports progress hourly and escalates only reserved decisions, identifying the evidence, the authority limit or missing Owner decision, options and trade-offs, a recommendation, affected work, and the safe work that can continue. Owner can narrow or revoke the mandate prospectively. Revocation does not reopen completed work, but resumption requires reconciliation of current authority and restrictions.

Under a standing mandate, act before each hourly snapshot and whenever a constraint changes. Start or resume eligible assigned work promptly and verify whether it began. A verified **Task closed** frees capacity immediately, even when delivery is uncertain. Cover every managed project each hour, including unchanged and empty projects. Follow [PROCESS §§1, 2 and 4](docs/PROCESS.md#hourly-portfolio-report) for the seven states, Unverified exception and elapsed checks. Reconcile task identities and open decisions before counting. Report changes since the last successfully reported observation and disclose missed intervals or uncertain delivery. Check the final rendered message against task and action evidence before delivery. Hourly reporting grants no continuous monitoring or integration authority.

## Assurance, scheduling, and adoption

Honor the Owner's selections when prerequisites clear. Require explicit selection delegation for independent choices, including routine follow-ups. Recording or recommending an issue does not start it. A one-ticket choice is spent at selection, before admission. Resume that choice after interruption and verify the remaining gates. Standalone discovery ends with its report.

Every new implementation ticket governed by the active Skill's policy needs an authoritative issue-bound Threat Model & Qualification Strategy. A new task uses that immutable policy identity without a separate adoption step. Under a valid standing mandate, Orchestrator may establish a conforming contract without individual Owner approval. Work outside a mandate, and material expansion or relaxation of the approved boundary, still requires Owner approval. Continuing work keeps its approved handoff pin and inherited restrictions unless the Owner explicitly adopts a change for that task.

The universal threat model supplies default boundaries. A project may maintain `docs/THREAT_MODEL_OVERRIDES.md` and link it from `AGENTS.md`. Approved override identities and the universal revision together form the effective model. Missing previously established overrides and unresolved contradictions block only the affected decisions.

For tasks governed by this policy and a valid standing mandate, concurrent implementation is the default. Before scheduling a group, Orchestrator must reconcile assignments and supersession, then inspect file overlap, interfaces, migrations, mutable resources, shared tests, integration order, and conflicts across the whole group. Serialize only the affected work when conflicts or unverified compatibility require it. A continuing task under another pin follows that policy unless the Owner explicitly adopts this amendment.

Publication, installation, activation, and adoption are separate operations. The autonomy proposed by Issue #85 cannot authorize its own implementation, merge, publication, activation, or adoption. Existing tasks retain approved handoff identities and restrictions. After immutable publication, one explicit Owner action may adopt the qualified immutable autonomous amendment for named active tasks within the recorded effective scope, and it names each generic gate or repeated generic requirement that adoption supersedes. Publication, catalog promotion, installation, or availability of a newer version does not itself migrate a task; the recorded policy-pin update carries adoption into the task. Adoption preserves existing restrictions, obligations, prior results including failures and unverified evidence, exceptions, prior amendments, original pins, provenance, and unfinished work, and does not implicitly migrate other tasks or reopen completed work.

## Skill distribution

The canonical package is [plugins/development-process/](plugins/development-process/). The `five-v2` inventory contains one copy of each stable Skill ID and its `agents/openai.yaml` presentation metadata:

1. `development-orchestrator`
2. `development-review`
3. `delegation-executor`
4. `development-planner`
5. `independent-reviewer`

The historical `three-v1` inventory contains the first three Skills. Inventory authority comes from source acceptance, the canonical declaration, and exact package contents, not from a directory listing. Source, candidate, protected base, bridge, and catalog-referenced release inventories must be verified independently. A candidate must match the source inventory; a bridge must match the protected base inventory.

Each Skill records the manifest SemVer and same-tag links to the canonical policy, release guide, and universal threat model. Native releases do not generate source, policy, or builder identity fields. Tests and scenario evaluations stay outside the package.

Production marketplace sources track `main`. The stable catalog identity is `danielbyon-development-process` in `.agents/plugins/marketplace.json` and `.claude-plugin/marketplace.json`. Plugin entries select an immutable qualified tag. The current catalog can remain on an earlier release while `main` contains a newer development version.

Initial ChatGPT Workspace and Codex qualification passed for the historical three-Skill `v1.0.0` package under [Issue #56](https://github.com/danielbyon/development-process/issues/56). For new releases, `production-pending` records an unverified host obligation. Live discovery follows catalog selection and does not gate merge, publication or promotion. Preserve historical checks, known failures, holds and revocations. The Owner records actual discovery of all five Skills separately for ChatGPT Workspace and Codex on [Issue #59](https://github.com/danielbyon/development-process/issues/59). A failure stops distribution and requires an authorized newer release. See the [revised plan and assurance delta](docs/production-discovery.md).

Focused requalification covers only affected hosts. Unaffected hosts may inherit prior evidence when their qualified baseline and host-specific contract are unchanged. `RELEASE_COMPATIBILITY_HOLD` remains an independent promotion block and is not cleared automatically by requalification. Claude Code and Grok Build remain `NOT RUN — DEFERRED` under [Issue #61](https://github.com/danielbyon/development-process/issues/61). See [native release operations](docs/skill-releases.md) for selectors, evidence formats, access controls, qualification, and recovery.

Task admission trusts the Skill that the active harness makes available as installed and active. Use its declared release SemVer and canonical policy URL to resolve the governing policy. Do not inspect installation provenance, marketplace identity, host qualification, plugin metadata, caches, package contents, or catalog selection for task admission. Stop policy-dependent work when the governing reference is missing, malformed, unresolved, or materially conflicts with the approved handoff. Existing tasks keep their approved handoff identity, including historical SHA and CalVer pins.

Publishing a newer release does not migrate active tasks. The first genuine native update remains `NOT RUN — NONBLOCKING OBSERVATION` under [Issue #59](https://github.com/danielbyon/development-process/issues/59). Do not report installation, explicit refresh, or manual replacement as observed automatic updating.

## Checks

Install the test dependencies and run the suites from the repository root:

```bash
python3 -m pip install -r requirements-ci.txt
PYTHONSAFEPATH=1 python3 -m unittest discover -s tests -p 'test_native_skill_release.py' -v
PYTHONSAFEPATH=1 python3 -m unittest discover -s tests -p 'test_native_plugin.py' -v
PYTHONSAFEPATH=1 python3 -m unittest discover -s tests -p 'test_workflow_contract.py' -v
PYTHONSAFEPATH=1 python3 -m unittest discover -s tests -p 'test_primary_main_fast_forward.py' -v
PYTHONSAFEPATH=1 python3 -m unittest discover -s tests -p 'test_autonomous_orchestration.py' -v
PYTHONSAFEPATH=1 python3 -m unittest discover -s tests -p 'test_autonomous_policy_contract.py' -v
```

The suites validate portable manifests and catalogs, native release lineage and historical compatibility, workflow contracts, primary-main fast-forward safety, autonomous lifecycle behavior, and policy-contract traceability. CI preserves `Validate committed PR integration diff` and verifies the GitHub synthetic merge commit's exact parents and nonempty committed diff. These checks establish first-party contracts. They do not fabricate host observations, release publication, activation, or adoption.

## Adoption

Apply the policy prospectively. Existing repositories adopt it on their next task and add CI for relevant local suites when needed. New tasks use the identity in the active Skill. Existing tasks retain their recorded pins, source, policy, builder identities, independently imposed restrictions, accepted obligations, and prior amendments. Do not rewrite historical task records.

After qualified immutable release, the Owner may explicitly adopt the autonomous amendment for named active tasks in one recorded action. Record the covered active tasks, approval, immutable amendment revision, effective scope, and each generic gate or repeated generic requirement that adoption supersedes in existing task-bound evidence. Preserve historical provenance, source and policy identities, prior approvals, independently imposed restrictions, accepted obligations, failed or unverified results, substantive exceptions, previous amendments, original pins, review and qualification evidence, and unfinished work. Preserve prior MCP and cleanup amendments unless expressly superseded. Only named superseded generic rules change. No repeat approval is required for covered tasks, and unresolved material authority conflicts pause only affected work.

Owner also controls migration from standalone Skills to a qualified unified plugin:

1. Install the qualified unified plugin through the selected host's documented source.
2. Verify discovery of all five Skill IDs for a `five-v2` release, or the three historical IDs when operating a `three-v1` release.
3. Remove or disable the corresponding standalone Skills.

The plugin does not edit global instructions, host settings, or Skill installations automatically.

## Follow-up slices

The original foundation work was tracked in:

- [#2 — Development Orchestrator Skill](https://github.com/danielbyon/development-process/issues/2)
- [#3 — Development Review Skill](https://github.com/danielbyon/development-process/issues/3)
- [#4 — Delegation Executor Skill](https://github.com/danielbyon/development-process/issues/4)
- [#5 — Skill packaging and distribution](https://github.com/danielbyon/development-process/issues/5)

Issue #1 established the repository policy foundation. It did not implement or install Skills or distribution tooling. Those historical slices remain part of the repository provenance.
