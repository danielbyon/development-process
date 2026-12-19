"""Policy-contract and fixture integrity checks for autonomous orchestration."""
from __future__ import annotations

import ast
import importlib
import json
import os
from pathlib import Path
import re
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
    "12. Distribution/pinning": "13. Adoption and vocabulary",
    "Reassessing an external guarantee": "Project overrides",
    "4. Worktrees and Delegation v3": "5. Validation and coverage",
    "2. Catalog sources and promotion": "3. Routine release validation and evidence reuse",
}


class AutonomousContractFixtureTests(unittest.TestCase):
    def setUp(self):
        self.contract = fixture("autonomous_orchestration_contract.json")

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
                self.assertIn(f"## {scenario}", section)
        self.assertIn(
            "Empirical agent-compliance testing",
            self.contract["qualification"]["excluded"],
        )

    def test_policy_contract_surfaces_preserve_required_safeguards(self):
        for contract in self.contract["policy_contracts"]:
            with self.subTest(path=contract["path"], heading=contract["heading"]):
                content = (ROOT / contract["path"]).read_text()
                section = markdown_section(
                    content, contract["heading"],
                    SECTION_BOUNDARIES.get(contract["heading"]),
                )
                for required in contract["required"]:
                    self.assertIn(required.casefold(), section)
                for forbidden in contract["forbidden"]:
                    self.assertNotIn(forbidden.casefold(), section)

    def test_mutation_cases_cover_authority_safeguards_and_semantics(self):
        cases = {case["id"]: case for case in self.contract["mutation_cases"]}
        self.assertGreaterEqual(len(cases), 10)
        self.assertEqual(cases["self-granted-mandate"]["expected"], "reject")
        self.assertEqual(cases["superseded-writer-resumes"]["mechanism"], "policy-contract")
        mechanisms = {case["mechanism"] for case in cases.values()}
        self.assertEqual(
            mechanisms,
            {"executable-production-test", "policy-contract", "semantic-inspection"},
        )
        for case in cases.values():
            with self.subTest(case=case["id"]):
                self.assertTrue(case["mutation"])
                self.assertIn(case["expected"], {"reject", "block", "preserve"})
                self.assertIn(
                    case["mechanism"],
                    {"executable-production-test", "policy-contract", "semantic-inspection"},
                )
                if case["mechanism"] != "executable-production-test":
                    continue
                reference = case.get("test")
                self.assertIsInstance(reference, str, case["id"])
                self.assertTrue(reference.strip(), case["id"])
                self.assertNotIn("placeholder", reference.casefold(), case["id"])
                self.assertTrue(
                    referenced_test_exists(reference),
                    (case["id"], reference),
                )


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
        for case in self.transition["lineage_cases"]:
            with self.subTest(case=case["id"]):
                if case["expected"] == "accept" and "source_inventory" in case:
                    self.assertEqual(case["source_inventory"], case["candidate_inventory"])
                    self.assertEqual(case["base_inventory"], case["bridge_inventory"])
                elif case["id"] == "source-candidate-mismatch":
                    self.assertNotEqual(case["source_inventory"], case["candidate_inventory"])
                elif case["id"] == "base-bridge-mismatch":
                    self.assertNotEqual(case["base_inventory"], case["bridge_inventory"])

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
