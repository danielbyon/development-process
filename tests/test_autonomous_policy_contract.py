"""Policy-contract and fixture integrity checks for autonomous orchestration."""
from __future__ import annotations

import ast
from collections import Counter
import importlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
release = importlib.import_module("native_skill_release")


def fixture(name: str):
    return json.loads((ROOT / "tests" / "fixtures" / name).read_text())


def markdown_section(markdown: str, heading: str, end_heading: str | None = None) -> str:
    lines = markdown.splitlines()
    start = lines.index(f"## {heading}")
    if end_heading is None:
        end = len(lines)
    else:
        end = lines.index(f"## {end_heading}", start + 1)
    return "\n".join(lines[start + 1:end]).casefold()


def referenced_test_exists(reference: str) -> bool:
    """Return whether a test reference resolves to an existing function or method."""
    if not reference or "placeholder" in reference.casefold():
        return False
    path_text, *parts = reference.split("::")
    if not path_text.startswith("tests/") or not path_text.endswith(".py"):
        return False
    if len(parts) not in (1, 2) or not parts[-1].startswith("test_"):
        return False
    path = ROOT / path_text
    if not path.is_file():
        return False
    tree = ast.parse(path.read_text(), filename=str(path))
    if len(parts) == 1:
        return any(
            isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == parts[0]
            for node in tree.body
        )
    class_name, method_name = parts
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            return any(
                isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
                and item.name == method_name
                for item in node.body
            )
    return False


bt = chr(96)
SECTION_BOUNDARIES = {
    "2. Scope, planning, risk": "3. Engineering choices",
    "Policy and assurance before implementation": "Verify the task before editing",
    bt + "next task" + bt: "Post-closeout issue discovery",
    "1. Roles and authority": "2. Scope, planning, risk",
    "8. Merge readiness": "9. Exceptions and qualification",
    "11. Merge/closeout/cleanup": "12. Distribution/pinning",
    "12. Distribution/pinning": "13. Adoption and vocabulary",
    "13. Adoption and vocabulary": "14. Governance and initial bootstrap",
    "Reassessing an external guarantee": "Project overrides",
    "4. Worktrees and Delegation v3": "5. Validation and coverage",
    "3. Production discovery after catalog selection": "3a. Historical focused host compatibility checks",
    "2. Catalog sources and promotion": "3. Production discovery after catalog selection",
}


def contract_violations(section: str, contract: dict) -> list[str]:
    """Return missing required phrases and present forbidden phrases."""
    folded = section.casefold()
    violations = [
        f"missing {required!r}"
        for required in contract["required"]
        if required.casefold() not in folded
    ]
    violations.extend(
        f"forbidden {forbidden!r}"
        for forbidden in contract["forbidden"]
        if forbidden.casefold() in folded
    )
    return violations


def scenario_section(markdown: str, scenario_id: str) -> str:
    """Return one scenario body, case-folded, without its trailing siblings."""
    lines = markdown.splitlines()
    for index, line in enumerate(lines):
        if line.startswith(f"## {scenario_id}: "):
            end = next(
                (position for position in range(index + 1, len(lines))
                 if lines[position].startswith("## ")),
                len(lines),
            )
            return "\n".join(lines[index + 1:end]).casefold()
    raise AssertionError(f"Scenario {scenario_id} is missing")


class HourlyReportingTests(unittest.TestCase):
    """Check published instructions and replay data without simulating an Orchestrator."""

    def setUp(self):
        self.contract = fixture("hourly_reporting_contract.json")

    def check_safeguards(self, section, required, forbidden):
        contract = {"required": required, "forbidden": forbidden}
        self.assertEqual(contract_violations(section, contract), [])
        for phrase in required:
            weakened = section.replace(phrase.casefold(), "")
            self.assertTrue(contract_violations(weakened, contract), phrase)
        for contradiction in forbidden:
            self.assertTrue(contract_violations(section + "\n" + contradiction, contract))

    def test_reporting_rules_are_scoped_and_detect_weakened_instructions(self):
        policy = (ROOT / "docs/PROCESS.md").read_text()
        contradictions = {
            "1. Roles and authority": ["reports progress periodically", "interrupt on every report"],
            "2. Scope, planning, risk": [
                "CI alone is Running", "count aliases separately", "polling resets progress",
                "Unverified is an eighth state", "count decision references as decisions",
            ],
            "4. Worktrees and Delegation v3": [
                "wait until the hourly report to schedule", "silence proves the writer stopped",
                "advance the baseline on generation", "retire on attempted delivery",
                "automatically enable continuous monitoring",
            ],
        }
        self.assertEqual(set(self.contract["policy"]), set(contradictions))
        for heading, required in self.contract["policy"].items():
            with self.subTest(heading=heading):
                section = markdown_section(policy, heading, SECTION_BOUNDARIES[heading])
                self.check_safeguards(section, required, contradictions[heading])

    def test_reporting_scenarios_have_distinct_coverage_and_reject_omissions(self):
        cases = self.contract["cases"]
        self.assertEqual(set(cases), {f"F{i:02}" for i in range(1, 8)})
        self.assertEqual({d for c in cases.values() for d in c["decisions"]},
                         {f"D{i}" for i in range(1, 11)})
        self.assertEqual(len({c["scenario"] for c in cases.values()}), len(cases))
        for key, case in cases.items():
            with self.subTest(case=key):
                role = "development-review" if key == "F05" else "development-orchestrator"
                scenarios = (ROOT / "skills" / role / "tests/scenarios.md").read_text()
                self.assertEqual(scenarios.count("## " + case["scenario"] + ": "), 1)
                section = scenario_section(scenarios, case["scenario"])
                self.assertTrue(case["required"])
                self.assertTrue(case["decisions"])
                self.check_safeguards(section, case["required"], [])

    def test_hourly_contract_rejects_reversed_and_narrowed_instructions(self):
        policy = (ROOT / "docs/PROCESS.md").read_text()
        scenarios = (ROOT / "skills/development-orchestrator/tests/scenarios.md").read_text()
        delivery = self.contract["cases"]["F07"]
        mutations = {
            "2. Scope, planning, risk": [
                ("prefer **running**", "never prefer **running**"),
                ("use **queued**", "never use **queued**"),
                ("intermittent access, fresh polls and delivery failures cannot reset",
                 "fresh polls or delivery failures reset the gap. intermittent access cannot reset"),
            ],
            "4. Worktrees and Delegation v3": [
                ("correct unattended work immediately", "do not correct unattended work immediately"),
                ("state when no material change was verified", "do not state when no material change was verified"),
                ("preserve potentially unseen diagnoses, reassignments, splits, removals, "
                 "completions and other material changes", "preserve only completions"),
                ("continuous pr monitoring requires configuration under §10 even if the host supports it.", ""),
                ("establish that the former execution", "do not establish that the former execution"),
                ("or isolate every successor resource", "or never isolate every successor resource"),
            ],
            delivery["scenario"]: [
                ("carry both changes", "do not carry both changes"),
            ],
        }
        for target, edits in mutations.items():
            if target == delivery["scenario"]:
                section = scenario_section(scenarios, target)
                required = delivery["required"]
            else:
                section = markdown_section(policy, target, SECTION_BOUNDARIES[target])
                required = self.contract["policy"][target]
            contract = {"required": required, "forbidden": []}
            self.assertEqual(contract_violations(section, contract), [])
            for original, weakened in edits:
                with self.subTest(target=target, edit=weakened or original):
                    self.assertEqual(section.count(original), 1)
                    mutated = section.replace(original, weakened)
                    self.assertTrue(contract_violations(mutated, contract))

    def test_historical_replay_preserves_conditions_and_timing(self):
        path = ROOT / "skills/development-orchestrator/tests/scenarios.md"
        section = scenario_section(path.read_text(), "PORTFOLIO-HISTORY")
        self.check_safeguards(section, [
            "full verified transfer to both admitted Safari successors",
            "promotion controlling GPT Repo MCP 102", "both have one OD1",
            "missing or mismatched receipts fail closed", "zero verified Running cannot establish inactivity",
            "9:20, 10:20 and 11:20 p.m. span two hours", "12:20 a.m. December 20",
            "8:20 or earlier", "10:55 means 25 minutes",
        ], ["three observations establish three hours"])

    def test_historical_inventory_rejects_equal_counts_with_wrong_identities(self):
        replay = self.contract["historical"]
        self.assertEqual(replay["cutoff"], "2026-12-19T23:20:00-08:00")
        rows = replay["rows"]
        shared = {("GPT Repo MCP", 102), ("Media Generation", 28), ("Media Vault", 155),
                  ("PikaDex", 80), ("Argus", 57), ("Screen Latency", 4),
                  ("Screen Latency", 55), ("EmuChef", 119)}
        alternate = [row for row in rows if row[0] not in {"Safari", "GPT Repo MCP"}]
        alternate.extend(replay["alternate_replacements"])
        for inventory, safari, promotion in [(rows, {39}, False), (alternate, {41, 42}, True)]:
            with self.subTest(promotion=promotion):
                expected = shared | {("Safari", task) for task in safari}
                identities = [(project, task) for project, task, *_ in inventory]
                def check_inventory(actual):
                    self.assertCountEqual(actual, expected)

                check_inventory(identities)
                self.assertEqual(len({project for project, _ in identities}), 8)
                counts = Counter(state for _, _, state, _ in inventory)
                self.assertEqual(counts, Counter({"Waiting": 1, "Unverified": 8,
                                                  "Owner Decision Required": int(promotion)}))
                for project, _, state, decisions in inventory:
                    self.assertEqual(state == "Waiting", project == "PikaDex")
                    self.assertEqual(state == "Owner Decision Required",
                                     promotion and project == "GPT Repo MCP")
                    self.assertEqual(decisions, ["OD1"] if project == "GPT Repo MCP" else [])
                substituted = [(p, 52 if p == "EmuChef" else n) for p, n in identities]
                self.assertEqual(len(substituted), len(inventory))
                with self.assertRaises(AssertionError):
                    check_inventory(substituted)


class AutonomousContractFixtureTests(unittest.TestCase):
    def setUp(self):
        self.contract = fixture("autonomous_orchestration_contract.json")

    def test_production_discovery_example_matches_selected_inventory(self):
        guide = (ROOT / "docs/skill-releases.md").read_text()
        example, = re.findall(r"^Production discovery: (.+)$", guide, re.MULTILINE)
        pairs = json.loads(example, object_pairs_hook=list)
        record = dict(pairs)
        self.assertEqual(len(record), len(pairs))
        self.assertEqual(set(record), {
            "release_id", "tag", "target", "catalog_merge", "inventory",
            "skills", "host", "method", "result", "limits",
        })
        self.assertIs(type(record["release_id"]), int)
        self.assertRegex(record["tag"], r"^v[0-9]+\.[0-9]+\.[0-9]+$")
        for field in ("target", "catalog_merge"):
            self.assertRegex(record[field], r"^[a-f0-9]{40}$")
        self.assertNotEqual(record["target"], record["catalog_merge"])
        self.assertEqual(record["inventory"], "five-v2")
        self.assertEqual(record["skills"], list(release.SKILLS))
        self.assertIn(record["host"], {"Codex", "ChatGPT Workspace"})
        self.assertIn(record["method"], {"manual-refresh", "automatic-update"})
        self.assertIn(record["result"], {"PASS", "FAIL"})
        self.assertTrue(record["limits"].strip())

    def test_acceptance_corrections_and_verification_are_traceable(self):
        criteria = self.contract["acceptance_criteria"]
        self.assertEqual(set(criteria), set("ABCDEFGH"))
        for group, entries in criteria.items():
            self.assertTrue(entries, group)
            for criterion, description in entries.items():
                self.assertTrue(criterion.startswith(group), criterion)
                self.assertGreater(len(description), 40, criterion)

        corrections = self.contract["independent_review_corrections"]
        self.assertEqual(set(corrections), {f"F{number:02d}" for number in range(1, 8)})
        for correction, references in corrections.items():
            self.assertTrue(references, correction)
            first = references[0] if isinstance(references, list) else references
            if isinstance(first, str) and re.fullmatch(r"[A-H][0-9]+", first):
                self.assertIn(first[0], criteria)
                self.assertIn(first, criteria[first[0]])

        coverage = self.contract["verification_coverage"]
        self.assertEqual(set(coverage), {f"V{number}" for number in range(1, 6)})
        scenario_files = self.contract["scenario_files"]
        for obligation, details in coverage.items():
            self.assertTrue(details["scenarios"], obligation)
            for scenario in details["scenarios"]:
                matches = [
                    path for path, identifiers in scenario_files.items()
                    if scenario in identifiers
                ]
                self.assertEqual(len(matches), 1, (obligation, scenario, matches))
                section = (ROOT / matches[0]).read_text()
                self.assertTrue(scenario_section(section, scenario).strip(), scenario)
        self.assertIn(
            "Empirical agent-compliance testing",
            self.contract["qualification"]["excluded"],
        )

    def test_policy_contract_surfaces_preserve_required_safeguards(self):
        for contract in self.contract["policy_contracts"]:
            with self.subTest(contract=contract.get("id"), path=contract["path"],
                              heading=contract["heading"]):
                content = (ROOT / contract["path"]).read_text()
                section = markdown_section(
                    content, contract["heading"],
                    SECTION_BOUNDARIES.get(contract["heading"]),
                )
                self.assertEqual(
                    contract_violations(section, contract), [], contract.get("id"),
                )

    def test_scenario_id_must_end_at_the_title_separator(self):
        sibling = "## V1-PLAN-LONG: sibling\nwrong"
        with self.assertRaisesRegex(AssertionError, "missing"):
            scenario_section(sibling, "V1-PLAN")
        self.assertEqual(scenario_section(sibling + "\n## V1-PLAN: exact\nright", "V1-PLAN"), "right")

    def test_scenario_outcome_contracts_preserve_required_semantics(self):
        for contract in self.contract["scenario_contracts"]:
            with self.subTest(contract=contract["id"], path=contract["path"]):
                content = (ROOT / contract["path"]).read_text()
                section = scenario_section(content, contract["scenario"])
                self.assertEqual(
                    contract_violations(section, contract), [], contract["id"],
                )

    def test_policy_and_scenario_contracts_detect_weakening_mutations(self):
        policy = {c["id"]: c for c in self.contract["policy_contracts"]}
        scenarios = {c["id"]: c for c in self.contract["scenario_contracts"]}
        for contract in policy.values():
            section = markdown_section(
                (ROOT / contract["path"]).read_text(), contract["heading"],
                SECTION_BOUNDARIES.get(contract["heading"]),
            )
            self.assertEqual(contract_violations(section, contract), [], contract["id"])
            for required in contract["required"]:
                mutated = section.replace(required.casefold(), "")
                self.assertTrue(
                    contract_violations(mutated, contract),
                    (contract["id"], "required phrase removal", required),
                )
            for forbidden in contract["forbidden"]:
                mutated = section + "\n" + forbidden.casefold()
                self.assertTrue(
                    contract_violations(mutated, contract),
                    (contract["id"], "forbidden phrase insertion", forbidden),
                )
        for contract in scenarios.values():
            section = scenario_section(
                (ROOT / contract["path"]).read_text(), contract["scenario"],
            )
            self.assertEqual(contract_violations(section, contract), [], contract["id"])
            for required in contract["required"]:
                mutated = section.replace(required.casefold(), "")
                self.assertTrue(
                    contract_violations(mutated, contract),
                    (contract["id"], "required phrase removal", required),
                )
            for forbidden in contract["forbidden"]:
                mutated = section + "\n" + forbidden.casefold()
                self.assertTrue(
                    contract_violations(mutated, contract),
                    (contract["id"], "forbidden phrase insertion", forbidden),
                )
        for mutation in self.contract["contract_mutations"]:
            with self.subTest(mutation=mutation["id"]):
                contract = policy.get(mutation["contract"]) or scenarios.get(mutation["contract"])
                self.assertIsNotNone(contract, mutation["id"])
                if "heading" in contract:
                    section = markdown_section(
                        (ROOT / contract["path"]).read_text(), contract["heading"],
                        SECTION_BOUNDARIES.get(contract["heading"]),
                    )
                else:
                    section = scenario_section(
                        (ROOT / contract["path"]).read_text(), contract["scenario"],
                    )
                target = mutation["target"].casefold()
                self.assertIn(target, section, mutation["id"])
                mutated = section.replace(
                    target, mutation["replacement"].casefold(),
                )
                violations = contract_violations(mutated, contract)
                self.assertTrue(violations, mutation["id"])

    def test_mutation_cases_cover_authority_safeguards_and_semantics(self):
        cases = {case["id"]: case for case in self.contract["mutation_cases"]}
        self.assertGreaterEqual(len(cases), 10)
        self.assertEqual(cases["self-granted-mandate"]["expected"], "reject")
        self.assertEqual(
            cases["superseded-writer-resumes"]["contract"], "policy:process-worktrees",
        )
        self.assertEqual(
            cases["changed-preparation-head"]["mechanism"], "executable-production-test",
        )
        self.assertEqual(
            cases["changed-preparation-head"]["test"],
            "tests/test_native_skill_release.py::LifecycleTests::"
            "test_superseded_writer_mutation_blocks_preparation_resume",
        )
        mechanisms = {case["mechanism"] for case in cases.values()}
        self.assertEqual(
            mechanisms,
            {"executable-production-test", "policy-contract", "semantic-inspection"},
        )
        policy = {c["id"] for c in self.contract["policy_contracts"]}
        scenarios = {c["id"] for c in self.contract["scenario_contracts"]}
        contract_ids = policy | scenarios
        executable_modules = {
            "tests/test_autonomous_orchestration.py",
            "tests/test_native_skill_release.py",
            "tests/test_native_plugin.py",
        }
        for case in cases.values():
            with self.subTest(case=case["id"]):
                self.assertTrue(case["mutation"])
                self.assertIn(case["expected"], {"reject", "block", "preserve"})
                self.assertIn(
                    case["mechanism"],
                    {"executable-production-test", "policy-contract", "semantic-inspection"},
                )
                if case["mechanism"] == "policy-contract":
                    self.assertIn(case.get("contract"), contract_ids, case["id"])
                    continue
                if case["mechanism"] == "semantic-inspection":
                    self.assertIsInstance(case.get("inspection"), str, case["id"])
                    self.assertGreater(len(case["inspection"]), 20, case["id"])
                    continue
                reference = case.get("test")
                self.assertIsInstance(reference, str, case["id"])
                self.assertTrue(reference.strip(), case["id"])
                self.assertNotIn("placeholder", reference.casefold(), case["id"])
                self.assertTrue(
                    referenced_test_exists(reference),
                    (case["id"], reference),
                )
                module = reference.split("::", 1)[0]
                self.assertIn(module, executable_modules, case["id"])
        mutation_ids = {m["id"] for m in self.contract["contract_mutations"]}
        for mutation_id in mutation_ids:
            self.assertIn(mutation_id, cases)
            self.assertEqual(cases[mutation_id]["mechanism"], "policy-contract")
        for name in ("universal-per-merge-owner-gate", "superseded-writer-resumes"):
            self.assertIn(name, mutation_ids)
            mutation = next(m for m in self.contract["contract_mutations"] if m["id"] == name)
            self.assertEqual(mutation["contract"], cases[name]["contract"])
        self.assertIn("v5-branch-drift-inverted", mutation_ids)
        self.assertIn("section-15-invariants-optional", mutation_ids)


class NativeReleaseTransitionFixtureTests(unittest.TestCase):
    def setUp(self):
        self.transition = fixture("native_release_transition.json")

    def test_markers_and_records_match_production(self):
        self.assertEqual(self.transition["markers"], {
            version: {"start": start, "end": end}
            for version, (start, end) in release.RECORD_MARKERS.items()
        })
        with patch.dict(os.environ, {"RELEASE_APP_ID": "123456"}):
            for case in self.transition["valid_records"]:
                with self.subTest(case=case["id"]):
                    version, record = release.parse_versioned_release_record(case["body"])
                    self.assertEqual(version, case["expected_version"])
                    if version == "v2":
                        self.assertEqual(record["source_inventory"], case["expected_inventory"])
                        self.assertEqual(record["base_inventory"], case["expected_base_inventory"])
            for case in self.transition["invalid_records"]:
                with self.subTest(case=case["id"]):
                    with self.assertRaisesRegex(release.ReleaseError, re.escape(case["error"])):
                        release.parse_versioned_release_record(case["body"])

    def test_release_note_protection_uses_any_marker_version(self):
        notes = self.transition["release_notes"]
        release.require_record_free_notes(notes["clean"])
        with self.assertRaisesRegex(release.ReleaseError, re.escape(notes["with_record_error"])):
            release.require_record_free_notes(notes["with_record"])

    def test_inventory_fixture_matches_release_contracts(self):
        contracts = self.transition["inventory_contracts"]
        for inventory, details in contracts.items():
            self.assertEqual(tuple(details["skills"]), release.inventory_skills(inventory))
        self.assertEqual(
            set(contracts),
            {release.LEGACY_INVENTORY, release.CURRENT_INVENTORY},
        )
        case_ids = [case["id"] for case in self.transition["lineage_cases"]]
        self.assertEqual(len(case_ids), len(set(case_ids)))
        self.assertEqual(
            set(case_ids),
            {
                "legacy-source-current-base",
                "current-source-current-base",
                "legacy-source-legacy-base",
                "source-candidate-mismatch",
                "base-bridge-mismatch",
                "missing-independent-reviewer",
                "unexpected-package-file",
                "mutable-policy-link",
                "missing-threat-model",
                "catalog-backward",
                "older-source-newer-bridge-history",
            },
        )
        inventory_fields = (
            "source_inventory", "candidate_inventory",
            "base_inventory", "bridge_inventory",
        )
        for case in self.transition["lineage_cases"]:
            with self.subTest(case=case["id"]):
                self.assertIn(case["expected"], {"accept", "reject"})
                self.assertTrue(case.get("validator"))
                if case["expected"] == "reject":
                    self.assertTrue(case.get("error"))
                if all(field in case for field in inventory_fields):
                    for field in inventory_fields:
                        self.assertIn(case[field], contracts)
                if (case["expected"] == "accept"
                        and "source_inventory" in case
                        and "candidate_inventory" in case):
                    self.assertEqual(case["source_inventory"], case["candidate_inventory"])
                    self.assertEqual(case["base_inventory"], case["bridge_inventory"])

    def test_historical_transport_identity_is_exact(self):
        transport = self.transition["historical_transport"]
        self.assertEqual(
            transport["acceptance_identity"],
            release.HISTORICAL_ACCEPTANCE_IDENTITY[transport["merge_sha"]],
        )
        _issue, comment, digest, _job = release.HISTORICAL_ACCEPTANCE[
            transport["merge_sha"]
        ][1:]
        self.assertEqual(transport["acceptance_comment"], comment)
        self.assertEqual(transport["acceptance_digest"], digest)
        self.assertEqual(transport["release_tag"], "v1.1.2")
        self.assertEqual(transport["preparation_pr"], 83)
        self.assertEqual(transport["catalog_promotion_pr"], 84)

    def test_classification_cases_match_production_classifiers(self):
        self.assertEqual(
            {case["id"] for case in self.transition["classification_cases"]},
            {
                "v1-preparation",
                "v2-preparation",
                "v2-preparation-as-catalog-promotion",
                "mixed-marker-classification",
                "catalog-promotion-without-record",
            },
        )
        for case in self.transition["classification_cases"]:
            with self.subTest(case=case["id"]):
                body = case["body"]
                if case["id"] == "mixed-marker-classification":
                    with self.assertRaisesRegex(
                        release.ReleaseError, re.escape(case["error"]),
                    ):
                        release.release_record_version(body)
                    continue
                classified = (
                    "preparation" if release.contains_record_marker(body)
                    else "catalog_promotion"
                )
                if case["id"] in (
                    "v1-preparation", "v2-preparation",
                    "v2-preparation-as-catalog-promotion",
                ):
                    self.assertEqual(classified, "preparation")
                    self.assertEqual(
                        release.release_record_version(body),
                        case["id"].split("-", 1)[0],
                    )
                    self.assertIn("version=v1.2.0", body)
                    with patch.dict(os.environ, {"RELEASE_APP_ID": "123456"}):
                        release.parse_versioned_release_record(body)
                self.assertEqual(classified, case["expected"])
                if "forced_classification" in case:
                    self.assertNotEqual(
                        classified, case["forced_classification"],
                    )
                if case["id"] in {"v1-preparation", "v2-preparation"}:
                    self.assertIs(case.get("candidate_validation_required"), True)
                if case["id"] == "catalog-promotion-without-record":
                    self.assertIs(case.get("requires_catalog_diff_validation"), True)
                    self.assertEqual(classified, "catalog_promotion")
                    self.assert_catalog_dispatch()

    def assert_catalog_dispatch(self):
        """Run the workflow shell with a local stand-in for the controller."""
        import yaml

        workflow = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())
        steps = workflow["jobs"]["committed-pr-diff"]["steps"]
        guard, = [s for s in steps if s.get("name") == "Enforce forward-only release catalog promotions"]
        self.assertNotIn("if", guard)
        self.assertEqual(guard["env"]["EXPECTED_BASE_SHA"], "${{ github.event.pull_request.base.sha }}")
        self.assertEqual(guard["env"]["EXPECTED_TEST_SHA"], "${{ github.sha }}")
        base, integration = "a" * 40, "b" * 40
        stub = """set -eu
python3() { printf '%s\\n' "$@"; return "$VERIFIER_STATUS"; }
"""
        for status in (0, 7):
            with self.subTest(verifier_status=status):
                result = subprocess.run(
                    ["bash", "-c", stub + guard["run"]], capture_output=True, text=True,
                    env={"EXPECTED_BASE_SHA": base, "EXPECTED_TEST_SHA": integration,
                         "VERIFIER_STATUS": str(status)},
                )
                self.assertEqual(result.returncode, status, result.stderr)
                self.assertEqual(result.stdout.splitlines(), [
                    "scripts/native_skill_release.py", "validate-catalog-promotion",
                    "--base-sha", base, "--integration-sha", integration,
                ])


class LifecycleAndThreatFixtureTests(unittest.TestCase):
    def test_lifecycle_fixture_cases_reference_existing_records(self):
        lifecycle = fixture("readiness_lifecycle.json")
        records = {record["identity"]: record for record in lifecycle["records"]}
        aliases = {record["alias"]: record for record in lifecycle["records"]}
        self.assertEqual(len(records), len(lifecycle["records"]))
        self.assertEqual(len(aliases), len(lifecycle["records"]))
        self.assertTrue(lifecycle["integration"]["tree"])
        for case in [*lifecycle["cases"], *lifecycle["recovery_cases"]]:
            with self.subTest(case=case.get("id", "recovery")):
                self.assertTrue(case.get("expected") or case.get("expected_error"))
                references = case.get(
                    "references", case.get("record_aliases", case.get("starting_records", [])),
                )
                for reference in references:
                    self.assertTrue(reference in aliases or reference in records, reference)
        for record in lifecycle["records"]:
            body = record["body"]
            payload = body.split(": ", 1)[1]
            evidence = json.loads(payload)
            required = ("base", "head", "tree")
            if record["kind"] == "acceptance":
                required += ("inventory",)
            for field in required:
                self.assertIn(field, evidence)

    def test_synthetic_threat_overrides_require_approval_and_explicit_exclusion(self):
        text = (ROOT / "tests/fixtures/threat_model_overrides.md").read_text()
        self.assertIn("not an approved security boundary", text)
        entries = re.split(r"(?m)^## ", text)[1:]
        active = [entry for entry in entries if "Supersession or withdrawal state: Active" in entry]
        self.assertGreaterEqual(len(active), 3)
        for entry in active:
            with self.subTest(entry=entry.splitlines()[0]):
                self.assertIn("Owner approval reference: synthetic:", entry)
                self.assertIn("Amendment revision:", entry)
                operation = re.search(r"(?m)^- Operation: (.+)$", entry)
                self.assertIsNotNone(operation)
                disposition = re.search(r"(?m)^- Disposition: (.+)$", entry)
                self.assertIsNotNone(disposition)
                if "Exclude" in disposition.group(1):
                    self.assertEqual(operation.group(1), "Replace")
                    self.assertIn("Replace Exclude", disposition.group(1))
        agents = (ROOT / "AGENTS.md").read_text()
        self.assertIn("docs/THREAT_MODEL.md", agents)
        self.assertIn(
            "currently inherits the universal model without a project override file",
            agents,
        )
        self.assertFalse((ROOT / "docs/THREAT_MODEL_OVERRIDES.md").exists())


if __name__ == "__main__":
    unittest.main()
