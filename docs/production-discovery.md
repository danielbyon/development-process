# Issue #85 revised technical plan and assurance delta

[PR #86](https://github.com/danielbyon/development-process/pull/86) remains one draft against `07e4446c4fbc171f9385b2697d8f4b657437bc05`. Policy v1.1.2 at `fb16e80f8ae6df43ec42aada3bc0b98ac8d6b56f` governs the work. The proposal cannot authorize itself. Keep the registered worktree and existing Implementor ownership.

## What changes in H3 and V4

The [assurance contract](https://github.com/danielbyon/development-process/issues/85#issuecomment-7861352466) keeps its other obligations. Move live discovery from pre-acceptance and pre-promotion checks to observation after production selection for new releases. An isolated profile cannot show what an installed host receives. A mutable host PASS can change between the final eligibility read and the catalog write. The Owner accepts the risk that the selected release may fail discovery. An actual failure still stops distribution.

| Evidence | When it applies | What it establishes |
| --- | --- | --- |
| L1 inspection | Before acceptance | Independent review of the cumulative candidate and all corrections, plus direct Orchestrator inspection of source, tests and instructions on the exact head |
| L2 controlled verification | Before acceptance and at each required mechanical check | Exact source, deterministic packaging, lifecycle authority, release lineage, protected selection and recovery behavior |
| L3 host observation | During separately authorized production use after publication and selection | Discovery on the observed host and path only. Until verified, report unverified. Track automatic updates separately from manual refresh. |

No empirical agent-compliance testing, production exercise, settings change or new workflow belongs to this correction. Verify strict protection at release preflight. Release authorization, installation, activation and explicit adoption by named tasks remain separate.

## Implementation order and evidence

1. Amend the policy, decisions, role instructions and fixtures together. Keep the old procedures available for historical replay. Follow [release operations](skill-releases.md) for exact acceptance fields and Issue #59 records.
2. In `scripts/native_skill_release.py`, validate protocol 2 before source eligibility. Bind `production-pending` to the reviewed head, base, inventory, affected hosts and exact acceptance digest. Check it through v2 serialization, parsing, resumption, draft validation, publication, catalog CI and promotion. Reject mixed evidence, forged PASS and dropped obligations. Keep #82’s digest and unchanged #83, v1.1.2 and #84 verification. Resolve source, candidate, base, bridge and selected release independently. Stop unattended recovery if a trusted reader lacks support, even for a three-ID source.
3. Simulate the first three-to-five transition through selection with no five-ID observation. Check both hosts remain unverified, then exercise one pass, one failure, stale and same-release results, authorized forward correction and valid later inheritance. Prove ordinary releases need no live discovery gate. Test fatal automated failures, malformed and edited decisions with comment IDs, historical CLI annotations, exact Check Run association and the single replacement limit. Run both historical workflow tests without ancestors using fixture blob `6f3e836acd293982806bc4c0e0b4fae2cb46e4df`.
4. Inject holds and revocations before and during publication and catalog writes, including lost replies. Read eligibility immediately before each write. A comment cannot cancel a submitted write. Preserve immutable publication and recheck before promotion. Reconcile selection after the write and before replay. Report the observed tag or unknown state. On a veto or uncertainty, withhold success, stop distribution and require Owner-authorized forward repair. Never roll the catalog back automatically.
5. Run the [six local suites](../README.md) and check the same six in hosted CI. Verify the tested integration parents and tree. Retain independent correction review and direct inspection on the final candidate. Separate fixture evidence from live GitHub annotation conversion, failed-open App PR association and host results. Keep the PR in draft for review.
