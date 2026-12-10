# Development Process

This public repository holds the owner-approved development policy and its focused Skills. [docs/PROCESS.md](docs/PROCESS.md) is the canonical policy. This README explains the repository records, Skill distribution, and adoption.

## Source of truth

- [Unified Development Process v1.0](docs/PROCESS.md) is the normative policy.
- [Issue #1](https://github.com/danielbyon/development-process/issues/1) records the approved foundation scope.
- [Issue #51](https://github.com/danielbyon/development-process/issues/51) records the owner-approved assurance-contract amendment.
- [docs/DECISIONS.md](docs/DECISIONS.md) records approved rationale, alternatives, and known limits.
- [PR #6](https://github.com/danielbyon/development-process/pull/6) records the initial bootstrap and review evidence.
- [AGENTS.md](AGENTS.md) points repository work to the canonical policy.
- [The CI workflow](.github/workflows/ci.yml) verifies the synthetic pull-request commit and runs the Skill checks on that integration revision.
- [plugins/development-process/plugin.json](plugins/development-process/plugin.json) identifies the portable native package at SemVer `1.0.0`.

Issues define accepted scope. Task or delegation records identify execution and results, review records capture findings, and pull requests record integration and readiness. Link these records instead of creating competing task state.

## Work ownership

- The Owner keeps material decisions, assurance approval, substantive exceptions, and merge authorization.
- The Orchestrator investigates requirements, coordinates technical planning, approves plans, inspects final source, adjudicates review, and decides technical readiness. It may implement directly when the task record authorizes it.
- The Implementor plans and carries out authorized work in an isolated worktree, validates the change, coordinates independent review, and prepares draft pull requests.
- The Independent Reviewer inspects the candidate and each correction in a separate, non-authoring execution. The same harness or model may be used in separate executions.

Task records assign roles and authorized operations; terminal access, Skill activation, or tool availability does not confer authority. Every change receives independent review and direct Orchestrator inspection of the final source and tests. Confirmed in-scope or candidate-introduced P0/P1 defects cannot be waived.

For each new implementation ticket, the Orchestrator prepares a human-facing Threat Model & Qualification Strategy and waits for Owner approval before assigning technical planning or issuing a no-plan handoff. The approved text defines the assurance boundary; work already underway keeps its recorded policy pin.

## Skill distribution

The canonical package is [plugins/development-process/](plugins/development-process/), with one copy of each Skill and its existing presentation metadata. Each Skill commits `Release SemVer: 1.0.0` and a canonical policy link pinned to `v1.0.0`. Resolve that exact policy before applying it. Package content excludes tests and scenario evaluations.

Production marketplace sources track `main`. The OpenAI/Codex catalog at `.agents/plugins/marketplace.json` and Claude catalog at `.claude-plugin/marketplace.json` share the stable identity `danielbyon-development-process`. Both remain empty until final-tag L3 host compatibility qualification. The v1.0.0 Grok Build qualification route uses an isolated local plugin import from the immutable tag; it does not qualify Grok marketplace distribution or automatic updates. After `v1.0.0` is published, isolated evaluators use temporary catalog revisions whose plugin sources pin that exact tag; the [pre-promotion procedure](docs/skill-releases.md#3a-pre-promotion-final-tag-qualification) specifies each host selector and access scope. Without an isolated ChatGPT Workspace, Workspace L3 remains `NOT RUN` and its promotion gate stays outstanding. Remove the temporary catalogs after all applicable final-tag L3 passes, then promote the tag in a separate reviewed catalog PR. Implementation merge does not publish, install, or activate anything.

A Skill's embedded release SemVer and policy URL identify the declared release and policy; they do not establish the installation source. Ordinary released task admission requires either the host's documented, qualified native source pinned to an immutable tag or an Owner-authorized, host-qualified manual tagged fallback that selects that tag. Use the host's management surface to establish the selected source and trust its native installation guarantee. Isolated development loading supports candidate checks only; it does not qualify ordinary admission or final-tag compatibility. See [operator procedures](docs/skill-releases.md#5-operator-installation-and-migration).

Native update qualification for `v1.0.0` remains `NOT RUN — DEFERRED` under the existing [Issue #59](https://github.com/danielbyon/development-process/issues/59). Keep #59 open. The deferral covers only native update qualification; do not claim automatic updates. Before enabling automatic distribution for the next genuine immutable release, run the required L3 tag-to-tag checks on each supported path. If a path fails, retain the prior qualified release or use a documented, qualified manual fallback. Limit fallback claims to what its qualification established.

New tasks use the active Skill identity. Existing tasks retain their approved handoff and recorded SHA, CalVer, or SemVer, including any source, policy, and builder identities. Historical pins include `aa8dc7784641dd5416befdebc246ed081bfd7ade`, `93a86127a3721d6044f4a8e993a764731fbda4e5`, `142422527de28b8e20dea1158d2f54d020dcdcd5`, `9da7c0b9113da4c0aab172860bdc5d5c77cccf0d`, `6fea1f50e0745c189685849f560f10a946e04091`, and `e2afa055d1126763c69f0e0392d25b86bab98014`. None is an implicit new-task default. Publishing or installing another version does not migrate active tasks.

Issue #56 retires the generated release/ZIP pipeline. Historical evidence, fixtures, scenario evaluations, review records, and decision history remain preserved. Issue #55's roles and authority continue to govern all three Skills.

### Checks

Run from the repository root:

```bash
python3 -m pip install -r requirements-ci.txt
python3 -m unittest discover -s tests -v
```

The retained suites validate the portable manifest against the versioned Agent Plugins schema, check native catalog metadata and referenced package identities, enforce Skill workflow contracts, and verify primary-main fast-forward safety. CI preserves `Validate committed PR integration diff` and verifies the GitHub synthetic merge commit's exact parents and nonempty committed diff. These implementation checks do not establish live installation, host compatibility, or native update behavior.

## Adoption

Apply policy prospectively. Existing repositories adopt it on their next task and add CI for relevant local suites when needed. New tasks use the identity in the active Skill; existing tasks retain their recorded pins. Do not rewrite historical task records.

The Owner controls migration from standalone Skills to the qualified unified plugin:

1. Install the qualified unified plugin through the selected host's documented source.
2. Verify that `development-orchestrator`, `development-review`, and `delegation-executor` are discoverable.
3. Remove or disable the corresponding standalone Skills.

The plugin does not edit global instructions, host settings, or Skill installations automatically.

## Follow-up slices

Approved work is tracked in:

- [#2 — Development Orchestrator Skill](https://github.com/danielbyon/development-process/issues/2)
- [#3 — Development Review Skill](https://github.com/danielbyon/development-process/issues/3)
- [#4 — Delegation Executor Skill](https://github.com/danielbyon/development-process/issues/4)
- [#5 — Skill packaging and distribution](https://github.com/danielbyon/development-process/issues/5)

Issue #1 established the repository policy foundation. It did not implement or install the Skills or their distribution tooling.
