from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

from contract_support import (
    HISTORICAL_POLICY_REVISIONS,
    ROOT,
    SKILLS_ROOT,
    current_path,
)


class WorkflowContractTests(unittest.TestCase):
    @staticmethod
    def _markdown_section(markdown: str, title: str, end_title: str | None) -> str:
        lines = markdown.splitlines()
        target_heading = f"## {title}"
        try:
            target_index = lines.index(target_heading)
        except ValueError:
            raise AssertionError(f"Markdown section not found: {title}")
        if end_title is None:
            return "\n".join(lines[target_index + 1:]).casefold()
        try:
            end_index = lines.index(f"## {end_title}", target_index + 1)
        except ValueError:
            raise AssertionError(f"Markdown section boundary not found: {end_title}")
        return "\n".join(lines[target_index + 1:end_index]).casefold()

    @staticmethod
    def _markdown_heading_block(markdown: str, title: str) -> str:
        lines = markdown.splitlines()
        target_heading = f"## {title}"
        try:
            target_index = lines.index(target_heading)
        except ValueError:
            raise AssertionError(f"Markdown heading not found: {title}")
        end_index = next(
            (
                index
                for index in range(target_index + 1, len(lines))
                if lines[index].startswith("## ")
                and not lines[index].startswith("### ")
            ),
            len(lines),
        )
        return "\n".join(lines[target_index:end_index])

    @staticmethod
    def _latest_scenario_evaluation_status(section: str) -> str | None:
        statuses = re.findall(
            r"(?im)^\*\*issue #47 .*evaluation:\*\*\s*(pass|revise|blocked|fail)\s*$",
            section,
        )
        return statuses[-1].upper() if statuses else None

    def test_latest_scenario_evaluation_overrides_historical_pass(self) -> None:
        history = "\n".join(
            (
                "**Issue #47 correction evaluation:** PASS",
                "**Issue #47 isolated re-evaluation:** REVISE",
            )
        )

        self.assertEqual(self._latest_scenario_evaluation_status(history), "REVISE")

    def test_shipped_skills_satisfy_workflow_contract_fixture(self) -> None:
        fixture = json.loads(
            (ROOT / "tests" / "fixtures" / "workflow_contract.json").read_text()
        )
        self.assertEqual(fixture["new_task_resolution"], {
            "selector": "active_skill_identity",
            "recorded_pin": "release_version",
            "failure": "fail_closed",
            "continuation": "preserve_existing_pin",
        })
        for phase in fixture["phases"]:
            skill = (
                SKILLS_ROOT / phase["skill"] / "SKILL.md"
            ).read_text().casefold()
            # The fixture is historical evidence. Only its retired distribution
            # mechanism clauses are superseded; the workflow contracts still apply.
            retired_distribution_contracts = json.loads(
                (ROOT / "tests/fixtures/native_distribution_contract.json").read_text()
            )["superseded_phase_contracts"]
            for required_contract in phase["contract"]:
                if required_contract not in retired_distribution_contracts:
                    self.assertIn(required_contract.casefold(), skill)

        in_flight_pins = {
            scenario["existing_pin"]
            for scenario in fixture["policy_scenarios"]
            if scenario["kind"] == "in-flight-task"
        }
        self.assertEqual(in_flight_pins, set(HISTORICAL_POLICY_REVISIONS))

        for scenario in fixture["policy_scenarios"]:
            if scenario["kind"] == "new-task":
                self.assertEqual(
                    scenario["expected"],
                    "active_skill_identity",
                )
            elif scenario["kind"] == "in-flight-task":
                self.assertIn(scenario["existing_pin"], HISTORICAL_POLICY_REVISIONS)
                self.assertEqual(
                    scenario["expected"],
                    "existing_pin",
                )
            else:
                self.fail(f"Unknown policy scenario: {scenario['kind']}")

    def test_development_review_activation_metadata_covers_closeout_triggers(self) -> None:
        skill_path = SKILLS_ROOT / "development-review" / "SKILL.md"
        skill_markdown = skill_path.read_text()
        _, separator, frontmatter_and_body = skill_markdown.partition("---")
        self.assertEqual(separator, "---")
        frontmatter, separator, _ = frontmatter_and_body.partition("---")
        self.assertEqual(separator, "---")
        skill_description = yaml.safe_load(frontmatter)["description"].casefold()

        for trigger in (
            "`implemented`",
            "`review feedback`",
            "merge readiness",
            "`merge`",
            "`close this out`",
            "reports cleanup complete",
            "post-closeout issue discovery",
        ):
            with self.subTest(trigger=trigger):
                self.assertIn(trigger, skill_description)

        skill_intro = next(
            line
            for line in skill_markdown.splitlines()
            if line.startswith("Use this Skill ")
        ).casefold()
        for trigger in (
            "`implemented`",
            "`review feedback`",
            "readiness, `merge`",
            "`close this out`",
            "reports cleanup complete",
            "requests post-closeout issue discovery",
        ):
            with self.subTest(intro_trigger=trigger):
                self.assertIn(trigger, skill_intro)

        agent_metadata = yaml.safe_load(
            (
                SKILLS_ROOT
                / "development-review"
                / "agents"
                / "openai.yaml"
            ).read_text()
        )
        agent_description = agent_metadata["interface"]["short_description"].casefold()
        self.assertIn("cleanup", agent_description)
        self.assertIn("post-closeout issue discovery", agent_description)

    def test_skill_sections_satisfy_workflow_contracts(self) -> None:
        fixture = json.loads(
            (ROOT / "tests" / "fixtures" / "workflow_contract.json").read_text()
        )
        for contract in fixture["workflow_contracts"]:
            skill = (
                SKILLS_ROOT / contract["skill"] / "SKILL.md"
            ).read_text()
            section = self._markdown_section(
                skill,
                contract["heading"],
                contract["end_heading"],
            )
            with self.subTest(skill=contract["skill"], heading=contract["heading"]):
                for required in contract["required"]:
                    self.assertIn(required.casefold(), section)
                for forbidden in contract["forbidden"]:
                    self.assertNotIn(forbidden.casefold(), section)

    def test_post_closeout_contract_explicitly_forbids_hosted_compatibility_gates(self) -> None:
        fixture = json.loads(
            (ROOT / "tests" / "fixtures" / "workflow_contract.json").read_text()
        )
        expected_forbidden = {
            "compatible Skill identity",
            "hosted installation",
            "payload compatibility",
            "session revision",
            "session compatibility",
        }
        contracts = [
            contract
            for contract in fixture["workflow_contracts"]
            if contract["skill"] == "development-review"
            and contract["heading"] == "Post-closeout issue discovery"
        ]
        contracts += [
            contract
            for contract in fixture["policy_contracts"]
            if contract["heading"] in {
                "11. Merge/closeout/cleanup",
                "12. Distribution/pinning",
            }
        ]
        self.assertEqual(len(contracts), 3)
        for contract in contracts:
            with self.subTest(heading=contract["heading"]):
                if contract["heading"] == "12. Distribution/pinning":
                    expected = {
                        "compatible Skill identity",
                        "hosted compatibility check",
                        "hosted installation is required",
                        "verify hosted installation before discovery",
                        "session compatibility check",
                        "verify session revision before discovery",
                        "payload compatibility check",
                    }
                else:
                    expected = expected_forbidden
                self.assertTrue(expected.issubset(set(contract["forbidden"])))

    def test_mcp_root_registry_workflow_contract(self) -> None:
        fixture = json.loads(
            (ROOT / "tests" / "fixtures" / "workflow_contract.json").read_text()
        )
        for contract in fixture["mcp_registry_contracts"]:
            section = self._markdown_section(
                current_path(contract["path"]).read_text(),
                contract["heading"],
                contract["end_heading"],
            )
            for required in contract["required"]:
                with self.subTest(path=contract["path"], heading=contract["heading"], required=required):
                    self.assertIn(required.casefold(), section)

    def _registry_concurrency_contract(self) -> dict[str, object]:
        fixture = json.loads(
            (ROOT / "tests" / "fixtures" / "workflow_contract.json").read_text()
        )
        return fixture["worktree_enrollment_contract"]["registry_concurrency"]

    def test_mcp_registry_categories_and_source_contracts(self) -> None:
        contract = self._registry_concurrency_contract()
        retry_limits = contract["retry_limits"]
        self.assertEqual(
            retry_limits,
            {
                "maximum_total_attempts": 3,
                "maximum_retries": 2,
                "delay_seconds": 5,
                "stop_on_success": True,
                "fresh_task_reconciliation_before_retry": True,
                "reconciliation_after_delay": True,
                "immediate_prewrite_revalidation": True,
                "resolved_outcome_and_exact_absence_required": True,
                "task_change_validation_only_after_completed_prior_write": True,
                "uncertain_prior_write_outcome_blocks_replay": True,
                "report_used_retries": True,
                "report_every_terminal_retry_outcome": True,
                "report_retry_blocked_by_changed_prerequisites": True,
                "additional_approval_after_recovery": False,
                "deregistration_retries": False,
            },
        )

        q_categories = contract["q_categories"]
        category_sets = [set(values) for values in q_categories.values()]
        all_categories = set().union(*category_sets)
        self.assertEqual(all_categories, {f"Q{number}" for number in range(1, 19)})
        self.assertEqual(sum(map(len, category_sets)), len(all_categories))
        self.assertEqual(
            set(q_categories["integration_required"]),
            {f"Q{number}" for number in range(1, 13)} | {"Q18"},
        )
        self.assertEqual(q_categories["release_required"], ["Q13"])
        self.assertEqual(q_categories["exploratory"], ["Q14"])
        self.assertEqual(q_categories["excluded"], ["Q15", "Q16", "Q17"])

        for source_contract in contract["source_contracts"]:
            section = self._markdown_section(
                current_path(source_contract["path"]).read_text(),
                source_contract["heading"],
                source_contract["end_heading"],
            )
            for required in source_contract["required"]:
                with self.subTest(
                    path=source_contract["path"],
                    heading=source_contract["heading"],
                    required=required,
                ):
                    self.assertIn(required.casefold(), section)

        process_link = "../../../../docs/PROCESS.md"
        linked_sections = {
            "skills/delegation-executor/SKILL.md": [
                f"[PROCESS §4]({process_link}#4-worktrees-and-delegation-v3)"
            ],
            "skills/development-orchestrator/SKILL.md": [
                f"[PROCESS §4]({process_link}#4-worktrees-and-delegation-v3)"
            ],
            "skills/development-review/SKILL.md": [
                f"[PROCESS §4]({process_link}#4-worktrees-and-delegation-v3)",
                f"[PROCESS §11]({process_link}#11-mergecloseoutcleanup)",
            ],
        }
        for skill_path, references in linked_sections.items():
            path = current_path(skill_path)
            content = path.read_text()
            for reference in references:
                with self.subTest(skill=skill_path, process_link=process_link):
                    self.assertIn(reference, content)
                    self.assertEqual(
                        (path.parent / process_link).resolve(),
                        ROOT / "docs" / "PROCESS.md",
                    )

    def test_mcp_registry_enrollment_uses_task_scoped_predicates(self) -> None:
        contract = self._registry_concurrency_contract()
        target = contract["target"]
        unrelated_handling = contract["unrelated_change_handling"]
        self.assertEqual(
            unrelated_handling[
                "task_specific_reconciliations_due_to_unrelated_activity"
            ],
            0,
        )
        self.assertEqual(
            unrelated_handling[
                "full_registry_reconciliations_due_to_unrelated_activity"
            ],
            0,
        )
        self.assertFalse(
            unrelated_handling["owner_intervention_due_to_unrelated_activity"]
        )

        def task_entries(entries: list[dict[str, str]]) -> list[dict[str, str]]:
            return [
                entry
                for entry in entries
                if entry.get("repo_id") == target["repo_id"]
                or entry.get("root") == target["root"]
            ]

        changed_diagnostics: set[str] = set()
        for case in contract["enrollment_cases"]:
            with self.subTest(enrollment_case=case["id"]):
                before = task_entries(case["before"])
                after = task_entries(case["after"])
                if case["expected"] == "ALLOW":
                    self.assertEqual(before, [target])
                    self.assertEqual(after, [target])
                    self.assertTrue(all(case["gates"].values()))
                    # A full-snapshot equality check would reject this valid case.
                    self.assertNotEqual(case["before"], case["after"])
                    self.assertEqual(task_entries(case["before"]), [target])
                    changed_diagnostics.update(case["diagnostic_changes"])
                else:
                    self.assertEqual(case["expected"], "BLOCK")
                    self.assertTrue(after != [target] or not all(case["gates"].values()))
        self.assertEqual(
            changed_diagnostics,
            set(unrelated_handling["diagnostic_dimensions"]),
        )

    def test_mcp_registry_cleanup_revalidates_the_exact_target(self) -> None:
        contract = self._registry_concurrency_contract()
        unrelated_handling = contract["unrelated_change_handling"]
        allowed_validation_bases = set(
            unrelated_handling["allowed_validation_bases"]
        )
        own_modification_validation_bases = {
            "successful-own-authorized-modification",
            "current-file-after-own-authorized-modification",
        }
        self.assertFalse(unrelated_handling["full_registry_equality_required"])
        self.assertTrue(
            unrelated_handling[
                "no_write_cleanup_requires_current_configuration_validation"
            ]
        )
        self.assertTrue(
            unrelated_handling["unknown_write_outcome_is_not_no_write"]
        )
        cleanup_case_ids = {case["id"] for case in contract["cleanup_cases"]}
        self.assertIn(
            "completed-write-no-current-configuration-check", cleanup_case_ids
        )
        self.assertIn("no-write-current-configuration-not-validated", cleanup_case_ids)
        completed_write_without_current_validation = next(
            case for case in contract["cleanup_cases"]
            if case["id"] == "completed-write-no-current-configuration-check"
        )
        self.assertEqual(
            completed_write_without_current_validation[
                "current_configuration_validation"
            ],
            "not-run",
        )
        self.assertEqual(
            completed_write_without_current_validation["expected"],
            "ALLOW_AFTER_OTHER_GATES",
        )
        no_write_without_current_validation = next(
            case for case in contract["cleanup_cases"]
            if case["id"] == "no-write-current-configuration-not-validated"
        )
        self.assertEqual(
            no_write_without_current_validation[
                "current_configuration_validation"
            ],
            "not-run",
        )
        self.assertEqual(
            no_write_without_current_validation["expected"], "BLOCK"
        )
        for required_case_id in (
            "unknown-write-history",
            "no-write-exact-absence",
            "no-write-prior-evidence-remains-applicable",
            "no-write-current-configuration-invalid",
            "no-write-serving-binding-changed",
            "no-write-malformed-active-view",
            "no-write-unexpected-id-for-root",
        ):
            self.assertIn(required_case_id, cleanup_case_ids)
        for case_id in (
            "serving-instance-changed",
            "no-write-serving-binding-changed",
        ):
            case = next(
                item for item in contract["cleanup_cases"] if item["id"] == case_id
            )
            with self.subTest(cleanup_case=case_id, independent_binding_change=True):
                self.assertFalse(case["serving_instance_same"])
                self.assertTrue(case["registry_binding_same"])
                self.assertEqual(case["expected"], "BLOCK")
        unknown_write = next(
            case for case in contract["cleanup_cases"]
            if case["id"] == "unknown-write-history"
        )
        self.assertEqual(unknown_write["task_write_outcome"], "unknown")
        self.assertEqual(unknown_write["expected"], "BLOCK")

        for case in contract["cleanup_cases"]:
            with self.subTest(cleanup_case=case["id"]):
                self.assertTrue(case["binding_rechecked_immediately_before_deletion"])
                if case["expected"] == "ALLOW_AFTER_OTHER_GATES":
                    self.assertEqual(case["task_write_outcome"], "completed")
                    self.assertTrue(case["own_change_validation_required"])
                    self.assertTrue(case["own_change_validation_passed"])
                    self.assertTrue(case["target_absent"])
                    self.assertFalse(case["unexpected_id_for_root"])
                    self.assertTrue(case["serving_instance_same"])
                    self.assertTrue(case["registry_binding_same"])
                    self.assertTrue(case["current_validation_valid"])
                    self.assertIn(
                        case["current_configuration_validation"],
                        {"valid", "not-run"},
                    )
                    self.assertIn(
                        case["validation_basis"], own_modification_validation_bases
                    )
                    self.assertIn(
                        case["validation_basis"], allowed_validation_bases
                    )
                    self.assertTrue(case["configuration_valid"])
                    self.assertTrue(case["authorization_valid"])
                    self.assertTrue(case["active_absence_verified"])
                    self.assertTrue(case["worktree_identity_same"])
                    self.assertTrue(case["unrelated_changed"])
                    self.assertTrue(case["prior_evidence_reusable"])
                    self.assertFalse(case["whole_registry_equality_required"])
                    if case["id"] == "unrelated-change-before-delete":
                        self.assertEqual(
                            set(case["diagnostic_changes"]),
                            set(unrelated_handling["diagnostic_dimensions"]),
                        )
                elif case["expected"] == "ALLOW_NOOP_ABSENCE":
                    self.assertEqual(case["task_write_outcome"], "no-write")
                    self.assertFalse(case["own_change_validation_required"])
                    self.assertIsNone(case["own_change_validation_passed"])
                    self.assertIsNone(case["current_validation_valid"])
                    self.assertEqual(
                        case["current_configuration_validation"], "valid"
                    )
                    self.assertEqual(
                        case["validation_basis"],
                        "current-configuration-without-task-write",
                    )
                    self.assertIn(case["validation_basis"], allowed_validation_bases)
                    self.assertTrue(case["target_absent"])
                    self.assertFalse(case["unexpected_id_for_root"])
                    self.assertTrue(case["serving_instance_same"])
                    self.assertTrue(case["registry_binding_same"])
                    self.assertTrue(case["configuration_valid"])
                    self.assertTrue(case["authorization_valid"])
                    self.assertTrue(case["active_absence_verified"])
                    self.assertTrue(case["worktree_identity_same"])
                    if case["id"] == "no-write-prior-evidence-remains-applicable":
                        self.assertTrue(case["prior_evidence_reusable"])
                    else:
                        self.assertFalse(case["prior_evidence_reusable"])
                    self.assertIn(
                        case["id"],
                        {"no-write-exact-absence", "no-write-prior-evidence-remains-applicable"},
                    )
                    self.assertFalse(case["whole_registry_equality_required"])
                else:
                    self.assertFalse(case["prior_evidence_reusable"])
                    if case["id"] == "invalid-current-configuration":
                        self.assertEqual(case["task_write_outcome"], "completed")
                        self.assertTrue(case["own_change_validation_required"])
                        self.assertTrue(case["own_change_validation_passed"])
                        self.assertTrue(case["current_validation_valid"])
                        self.assertIn(case["validation_basis"], allowed_validation_bases)
                        self.assertEqual(
                            case["current_configuration_validation"], "invalid"
                        )
                        self.assertFalse(case["configuration_valid"])
                        self.assertTrue(case["target_absent"])
                        self.assertFalse(case["unexpected_id_for_root"])
                        self.assertTrue(case["serving_instance_same"])
                        self.assertTrue(case["registry_binding_same"])
                        self.assertTrue(case["authorization_valid"])
                        self.assertTrue(case["active_absence_verified"])
                        self.assertTrue(case["worktree_identity_same"])
                    blockers = (
                        case["task_write_outcome"] == "unknown",
                        case["task_write_outcome"] == "completed"
                        and case["own_change_validation_required"]
                        and not case["own_change_validation_passed"],
                        case["task_write_outcome"] == "no-write"
                        and case["current_configuration_validation"] != "valid",
                        not case["target_absent"],
                        case["unexpected_id_for_root"],
                        not case["serving_instance_same"],
                        not case["registry_binding_same"],
                        case["task_write_outcome"] == "completed"
                        and not case["current_validation_valid"],
                        case["current_configuration_validation"] == "invalid",
                        case["validation_basis"] not in allowed_validation_bases,
                        not case["configuration_valid"],
                        not case["authorization_valid"],
                        not case["active_absence_verified"],
                        not case["worktree_identity_same"],
                    )
                    self.assertTrue(any(blockers))

    def test_mcp_registration_retries_require_safe_replay(self) -> None:
        contract = self._registry_concurrency_contract()
        retry_limits = contract["retry_limits"]
        self.assertTrue(
            retry_limits["task_change_validation_only_after_completed_prior_write"]
        )
        self.assertTrue(retry_limits["uncertain_prior_write_outcome_blocks_replay"])
        required_retry_outcomes = {
            "completed-task-change-validated-before-retry": {
                "prior_task_write_outcome": "completed",
                "own_change_validation_required": True,
                "own_change_validation_passed": True,
                "safe_replay": True,
                "expected": "STOP_SUCCESS_REPORT_RETRY",
                "attempts": 2,
                "retries_used": 1,
            },
            "completed-task-change-validation-failed": {
                "prior_task_write_outcome": "completed",
                "own_change_validation_required": True,
                "own_change_validation_passed": False,
                "safe_replay": False,
                "expected": "BLOCK_OWN_CHANGE_VALIDATION",
                "attempts": 1,
                "retries_used": 0,
            },
            "transient-replay-not-proven-safe": {
                "prior_task_write_outcome": "uncertain",
                "own_change_validation_required": False,
                "own_change_validation_passed": None,
                "prior_outcome_resolved": False,
                "safe_replay": False,
                "expected": "BLOCK_NO_REPLAY",
                "attempts": 1,
                "retries_used": 0,
            },
            "unclassified-outcome-uncertain": {
                "prior_task_write_outcome": "uncertain",
                "own_change_validation_required": False,
                "own_change_validation_passed": None,
                "prior_outcome_resolved": False,
                "safe_replay": False,
                "expected": "BLOCK_NO_REPLAY",
                "attempts": 1,
                "retries_used": 0,
            },
        }
        for case_id, expected_values in required_retry_outcomes.items():
            matches = [
                case for case in contract["retry_cases"] if case["id"] == case_id
            ]
            with self.subTest(required_retry_case=case_id):
                self.assertEqual(len(matches), 1)
                for field, expected in expected_values.items():
                    self.assertEqual(matches[0][field], expected)

        for case in contract["retry_cases"]:
            with self.subTest(retry_case=case["id"]):
                prior_write = case["prior_task_write_outcome"]
                if prior_write == "no-write":
                    self.assertFalse(case["own_change_validation_required"])
                    self.assertIsNone(case["own_change_validation_passed"])
                elif prior_write == "completed":
                    self.assertTrue(case["own_change_validation_required"])
                elif prior_write == "uncertain":
                    self.assertFalse(case["own_change_validation_required"])
                    self.assertIsNone(case["own_change_validation_passed"])
                else:
                    self.assertEqual(prior_write, "not-applicable")
                    self.assertFalse(case["own_change_validation_required"])
                    self.assertIsNone(case["own_change_validation_passed"])
                self.assertLessEqual(
                    case["attempts"], retry_limits["maximum_total_attempts"]
                )
                self.assertEqual(
                    case["retries_used"], max(case["attempts"] - 1, 0)
                )
                self.assertLessEqual(case["delay_count"], retry_limits["maximum_retries"])
                self.assertEqual(
                    case["delay_count"], len(case["retry_delays_seconds"])
                )
                self.assertEqual(
                    case["retry_delays_seconds"],
                    [retry_limits["delay_seconds"]] * case["delay_count"],
                )
                if case["delay_count"]:
                    self.assertTrue(case["reconciled_after_delay"])
                if case["retries_used"]:
                    self.assertEqual(case["delay_count"], case["retries_used"])
                    self.assertTrue(case["immediate_prewrite_revalidation"])
                    self.assertTrue(case["exact_target_absent_before_write"])
                    self.assertTrue(case["prior_outcome_resolved"])
                    self.assertTrue(case["mutation_safety_verified"])
                    self.assertTrue(case["safe_replay"])
                    self.assertTrue(case["reported"])
                    self.assertTrue(case["retry_disposition_reported"])
                    self.assertIn(prior_write, {"no-write", "completed"})
                    if prior_write == "completed":
                        self.assertTrue(case["own_change_validation_passed"])
                    self.assertEqual(
                        case["reported_retry_attempts"],
                        list(range(2, case["attempts"] + 1)),
                    )
                else:
                    self.assertEqual(case["reported_retry_attempts"], [])
                if case["expected"] == "STOP_SUCCESS":
                    self.assertEqual(case["attempts"], 1)
                    self.assertFalse(case["reported"])
                elif case["expected"] == "STOP_SUCCESS_REPORT_RETRY":
                    self.assertTrue(case["reported"])
                    self.assertFalse(case["approval_after_recovery"])
                    self.assertGreater(case["attempts"], 1)
                    self.assertEqual(case["success_on_attempt"], case["attempts"])
                    self.assertIn(
                        case["failure_class"], {"transient", "unclassified"}
                    )
                elif case["expected"] == "BLOCK_NO_REPLAY":
                    self.assertIn(
                        case["failure_class"], {"transient", "unclassified"}
                    )
                    self.assertFalse(case["safe_replay"])
                    self.assertEqual(case["attempts"], 1)
                    if prior_write == "uncertain":
                        self.assertFalse(case["prior_outcome_resolved"])
                        self.assertEqual(case["retries_used"], 0)
                elif case["expected"] == "BLOCK_OWN_CHANGE_VALIDATION":
                    self.assertEqual(prior_write, "completed")
                    self.assertTrue(case["own_change_validation_required"])
                    self.assertFalse(case["own_change_validation_passed"])
                    self.assertTrue(case["reconciled_after_delay"])
                    self.assertTrue(case["immediate_prewrite_revalidation"])
                    self.assertTrue(case["exact_target_absent_before_write"])
                    self.assertTrue(case["prior_outcome_resolved"])
                    self.assertTrue(case["mutation_safety_verified"])
                    self.assertFalse(case["safe_replay"])
                    self.assertEqual(case["attempts"], 1)
                    self.assertEqual(case["retries_used"], 0)
                    self.assertTrue(case["reported"])
                    self.assertTrue(case["retry_disposition_reported"])
                    self.assertEqual(case["reported_retry_attempts"], [])
                elif case["expected"] == "STOP_PERMANENT":
                    self.assertEqual(case["failure_class"], "permanent")
                    self.assertEqual(case["attempts"], 1)
                elif case["expected"] == "REPORT_FAILURE":
                    self.assertEqual(
                        case["attempts"], retry_limits["maximum_total_attempts"]
                    )
                    self.assertEqual(case["delay_count"], retry_limits["maximum_retries"])
                    self.assertTrue(case["reported"])
                    self.assertFalse(case["fourth_attempt"])
                elif case["expected"] == "STOP_AFTER_RETRY_PERMANENT":
                    self.assertEqual(case["attempts"], 2)
                    self.assertEqual(case["terminal_failure_class"], "permanent")
                    self.assertEqual(case["reported_retry_attempts"], [2])
                elif case["expected"] == "STOP_AFTER_RETRY_UNRESOLVED":
                    self.assertEqual(case["attempts"], 2)
                    self.assertEqual(case["terminal_failure_class"], "unclassified")
                    self.assertFalse(case["terminal_outcome_resolved"])
                    self.assertTrue(case["reported"])
                    self.assertEqual(case["reported_retry_attempts"], [2])
                elif case["expected"] in {
                    "NO_WRITE_VERIFY_RECOGNITION",
                    "BLOCK_MUTATION",
                }:
                    self.assertEqual(case["attempts"], 0)
                    self.assertFalse(case["safe_replay"])
                    if case["expected"] == "NO_WRITE_VERIFY_RECOGNITION":
                        self.assertTrue(case["exact_entry_already_correct"])
                    else:
                        self.assertFalse(case["mutation_safety_verified"])
                elif case["expected"] == "NO_DUPLICATE_AFTER_RETRY_CHECK":
                    self.assertEqual(case["attempts"], 1)
                    self.assertTrue(case["target_correct_after_delay"])
                    self.assertFalse(case["immediate_prewrite_revalidation"])
                    self.assertTrue(case["reported"])
                    self.assertTrue(case["retry_disposition_reported"])
                elif case["expected"] == "BLOCK_AFTER_DELAY_RECONCILIATION":
                    self.assertEqual(case["attempts"], 1)
                    self.assertTrue(case["prerequisite_changed_during_delay"])
                    self.assertFalse(case["immediate_prewrite_revalidation"])
                    self.assertTrue(case["reported"])
                    self.assertTrue(case["retry_disposition_reported"])

    def test_registry_mutation_interleavings_record_accepted_lost_update_risk(self) -> None:
        contract = self._registry_concurrency_contract()["mutation_interleavings"]
        evidence = contract["source_evidence"]
        self.assertEqual(evidence["repository"], "danielbyon/gpt-repo-mcp")
        self.assertEqual(
            evidence["revision"], "b56152e61af15f9367e02fe33243821b1afa752e"
        )
        self.assertEqual(evidence["documentation"], "docs/CONFIGURATION_PUBLICATION.md:69-70")
        self.assertEqual(evidence["source_add"], "src/cli/connect-gpt.ts:289-309")
        self.assertEqual(evidence["source_remove"], "src/cli/connect-gpt.ts:335-357")
        self.assertEqual(evidence["whole_document_publisher"], "src/config/store.ts:72-78")
        self.assertEqual(evidence["documented_behavior"], "last-writer-wins")
        self.assertEqual(evidence["deployed_instance_identity"], "unverified")
        self.assertFalse(evidence["deployed_concurrency_qualified"])
        self.assertFalse(evidence["server_mutations_performed"])
        self.assertEqual(
            evidence["expected_disposition"],
            "ALLOW_TASK_SCOPED_MUTATION_WITH_ACCEPTED_LOST_UPDATE_RISK",
        )

        policy = (ROOT / "docs" / "PROCESS.md").read_text()
        mutation_section = self._markdown_section(
            policy,
            "4. Worktrees and Delegation v3",
            "5. Validation and coverage",
        )
        self.assertIn(
            "No exclusive-write, concurrent-update preservation, global locking, or transactional guarantees are required.".casefold(),
            mutation_section,
        )
        self.assertIn("Lost updates remain an accepted residual risk.".casefold(), mutation_section)
        self.assertIn(
            "verify that the method preserves unrelated entries and settings",
            mutation_section.casefold(),
        )
        self.assertIn(
            "if authorization or safe administration remains uncertain, stop",
            mutation_section.casefold(),
        )

        for case in contract["cases"]:
            with self.subTest(interleaving=case["id"]):
                self.assertTrue(case["both_independently_authorized"])
                self.assertTrue(case["target_predicates_pass"])
                self.assertTrue(case["task_scoped_administration_safety_verified"])
                self.assertFalse(case["concurrency_preservation_verified"])
                self.assertEqual(
                    case["expected"], "ALLOW_WITH_ACCEPTED_LOST_UPDATE_RISK"
                )
                if case["id"] == "add-add-lost-update":
                    first_output = set(case["writer_a_output"])
                    final_state = set(case["final_after_writer_b"])
                else:
                    first_output = set(case["writer_add_output"])
                    final_state = set(case["final_after_writer_remove"])
                self.assertTrue(case["lost_entries"])
                self.assertTrue(set(case["lost_entries"]) <= first_output)
                self.assertTrue(set(case["lost_entries"]).isdisjoint(final_state))

        administration_safety_cases = contract["administration_safety_cases"]
        self.assertEqual(len(administration_safety_cases), 4)
        self.assertEqual(
            {case["interleaving"] for case in administration_safety_cases},
            {"add-add-lost-update", "add-remove-lost-update"},
        )
        self.assertEqual(
            {
                (case["interleaving"], case["task_scoped_administration_safety_verified"])
                for case in administration_safety_cases
            },
            {
                ("add-add-lost-update", True),
                ("add-add-lost-update", False),
                ("add-remove-lost-update", True),
                ("add-remove-lost-update", False),
            },
        )
        for case in administration_safety_cases:
            with self.subTest(administration_safety_case=case["id"]):
                self.assertTrue(case["authorized"])
                self.assertTrue(case["target_predicates_pass"])
                self.assertFalse(case["concurrency_preservation_verified"])
                if case["task_scoped_administration_safety_verified"]:
                    self.assertEqual(
                        case["expected"],
                        "ALLOW_WITH_ACCEPTED_LOST_UPDATE_RISK",
                    )
                else:
                    self.assertEqual(
                        case["expected"],
                        "BLOCK_UNVERIFIED_ADMINISTRATION_SAFETY",
                    )

    def test_mcp_activation_cases_preserve_authority_and_recovery(self) -> None:
        contract = self._registry_concurrency_contract()
        activation = contract["activation_contract"]
        case_ids = [case["id"] for case in activation["cases"]]
        self.assertEqual(
            len(case_ids),
            len(set(case_ids)),
            "activation contract case IDs must be unique",
        )
        prospective_sources = (
            "docs/PROCESS.md",
            "docs/DECISIONS.md",
            "GLOSSARY.md",
            "plugins/development-process/skills/delegation-executor/SKILL.md",
            "plugins/development-process/skills/development-orchestrator/SKILL.md",
            "plugins/development-process/skills/development-review/SKILL.md",
        )
        for relative_path in prospective_sources:
            source = (ROOT / relative_path).read_text().casefold()
            with self.subTest(prospective_policy_source=relative_path):
                self.assertIn(
                    "issue #81 additions are prospective: apply them only after",
                    source,
                )
                self.assertIn(
                    "validly adopted for the task and its recorded policy pin is updated",
                    source,
                )
                self.assertIn("the task's immutable recorded policy pin always governs", source)
        actual_cases = {
            case["id"]: case["expected"] for case in activation["cases"]
        }
        self.assertEqual(
            actual_cases,
            {
                "automatic-authorized-activation": "PERMIT_WITHOUT_APPROVAL",
                "explicit-nondisruptive-reload": "PERMIT_WITHOUT_APPROVAL",
                "system-managed-xcode-on-demand-activation": "PERMIT_SYSTEM_MANAGED",
                "agent-operated-xcode-reload": "BLOCK_XCODE_OWNER_BOUNDARY",
                "reload-internally-restarts": "BLOCK_LIFECYCLE",
                "reload-internally-reconnects": "BLOCK_LIFECYCLE",
                "activation-internally-writes": "APPLY_MODIFICATION_RULES",
                "wrong-orchestrator-connection": "BLOCK",
                "unauthorized-permissions": "BLOCK",
                "removed-root-still-in-backing-registry": "BLOCK_CLEANUP",
                "alternative-repository-id-references-task-root": "BLOCK",
                "saved-entry-active-view-mismatch": "NOT_VERIFIED",
                "malformed-intended-view-response": "NOT_VERIFIED",
                "unrelated-root-count-change": "ALLOW_IF_TASK_PREDICATES_PASS",
                "unrelated-update-after-own-validation": "VALIDATION_REMAINS_APPLICABLE",
                "failed-activation-after-deregistration": "UNRESOLVED_ACTIVATION",
                "reconnection-only-recovery": "REPORT_RECONNECTION_ONLY",
                "unknown-recovery": "REPORT_UNRESOLVED_ACTIVATION",
            },
        )
        self.assertEqual(
            activation["retry_rules"],
            {
                "activation_retries_consume_modification_attempts": False,
                "activation_retries_expand_modification_authority": False,
                "activation_that_writes_uses_modification_rules": True,
                "deregistration_retry_permitted": False,
            },
        )

        unrelated = contract["unrelated_change_handling"]
        self.assertEqual(
            unrelated["root_count_case"],
            {
                "initial_count": 35,
                "final_counts": [1, 34, 35, 36, 70],
                "expected": "ALLOW_IF_TASK_PREDICATES_PASS",
            },
        )
        self.assertTrue(
            unrelated["own_operation_validation_remains_applicable_after_unrelated_updates"]
        )
        self.assertFalse(unrelated["revalidation_due_only_to_unrelated_updates"])
        self.assertFalse(unrelated["other_actor_validation_required"])

        policy = (ROOT / "docs" / "PROCESS.md").read_text()
        worktree_section = self._markdown_section(
            policy,
            "4. Worktrees and Delegation v3",
            "5. Validation and coverage",
        )
        for required in (
            "MCP server lifecycle management",
            "configuration modification",
            "configuration activation",
            "configuration verification",
            "Automatic activation of an authorized configuration change requires no separate approval.",
            "An explicit authorized non-disruptive activation also requires no separate approval.",
            "Use an explicit activation as non-disruptive only when its supported contract or other trusted pre-existing evidence establishes that it neither manages lifecycle nor writes configuration.",
            "If the behavior is unknown, do not invoke it; report unresolved activation.",
            "Verify activation immediately through the intended Orchestrator inspection connection.",
            "A reload that restarts or reconnects is prohibited lifecycle management.",
            "If activation itself writes configuration, the modification rules apply.",
            "Use only an already established finite task execution limit for activation retries.",
            "If none applies or it is exhausted, stop and report unresolved activation.",
            "Do not add an activation-specific retry count or budget.",
            "Activation retries do not consume or expand modification retry authority.",
            "Report reconnection-only recovery separately.",
            "Report unknown activation recovery as unresolved.",
            "Configured does not mean verified as activated.",
        ):
            with self.subTest(required=required):
                self.assertIn(required.casefold(), worktree_section.casefold())

        for relative_path in (
            "plugins/development-process/skills/delegation-executor/SKILL.md",
            "plugins/development-process/skills/development-orchestrator/SKILL.md",
            "plugins/development-process/skills/development-review/SKILL.md",
        ):
            skill = (ROOT / relative_path).read_text().casefold()
            with self.subTest(skill=relative_path):
                self.assertIn("configuration activation", skill)
                self.assertIn("a reload that restarts or reconnects", skill)
                self.assertIn(
                    "supported contract or other trusted pre-existing evidence",
                    skill,
                )
                self.assertIn(
                    "already established finite task execution limit",
                    skill,
                )

        glossary = (ROOT / "GLOSSARY.md").read_text().casefold()
        for term in (
            "mcp server lifecycle management",
            "configuration modification",
            "configuration activation",
            "configuration verification",
            "non-disruptive activation",
            "that write is also a configuration modification",
        ):
            with self.subTest(glossary_term=term):
                self.assertIn(term, glossary)

        self.assertIn(
            "system-managed on-demand service activation is allowed",
            worktree_section.casefold(),
        )
        self.assertIn(
            "sole agent exception is the scoped auxiliary-tool termination permitted by §11",
            worktree_section.casefold(),
        )
        cleanup_section = self._markdown_section(
            policy,
            "11. Merge/closeout/cleanup",
            "12. Distribution/pinning",
        )
        self.assertIn("scoped auxiliary-tool termination", cleanup_section)

    def test_cleanup_instructions_do_not_retain_registry_wide_invalidation(self) -> None:
        operative_paths = (
            ROOT / "docs" / "PROCESS.md",
            ROOT / "plugins" / "development-process" / "skills" / "delegation-executor" / "SKILL.md",
            ROOT / "plugins" / "development-process" / "skills" / "development-orchestrator" / "SKILL.md",
            ROOT / "plugins" / "development-process" / "skills" / "development-review" / "SKILL.md",
        )
        legacy_rules = (
            "unless contrary evidence or credible drift",
            "Credible drift in the running server or backing registry invalidates prior removal evidence",
            "every later committed whole-file state has independent validation evidence",
            "independently validated committed updates",
            "a documented and verified publication guarantee",
        )
        for path in operative_paths:
            content = path.read_text()
            for legacy_rule in legacy_rules:
                with self.subTest(path=path, legacy_rule=legacy_rule):
                    self.assertNotIn(legacy_rule.casefold(), content.casefold())
        cleanup_sections = (
            (
                "plugins/development-process/skills/delegation-executor/SKILL.md",
                "Safe closeout",
                None,
                "unrelated updates alone require no revalidation, other-actor validation evidence, or publication guarantee",
            ),
            (
                "plugins/development-process/skills/development-orchestrator/SKILL.md",
                "Post-closeout issue discovery",
                "Technical plan",
                "those updates alone require no revalidation or other-actor validation evidence",
            ),
            (
                "plugins/development-process/skills/development-review/SKILL.md",
                "Close out an authorized change",
                "Post-closeout issue discovery",
                "unrelated updates alone require no revalidation, other-actor validation evidence, or a publication guarantee",
            ),
        )
        for relative_path, heading, end_heading, required in cleanup_sections:
            content = (ROOT / relative_path).read_text()
            section = self._markdown_section(content, heading, end_heading).casefold()
            with self.subTest(path=relative_path, current_task_validation_rule=True):
                self.assertIn("task's own authorized removal", section)
                self.assertIn("remains applicable after unrelated updates", section)
                self.assertIn(required, section)

    def test_mcp_registry_scenarios_cover_integration_obligations(self) -> None:
        contract = self._registry_concurrency_contract()
        covered = set()
        for scenario in contract["scenario_cases"]:
            content = current_path(scenario["path"]).read_text()
            headings = [
                line
                for line in content.splitlines()
                if line == f"## {scenario['id']}"
            ]
            with self.subTest(scenario=scenario["id"], heading="present exactly once"):
                self.assertEqual(len(headings), 1)
            if len(headings) != 1:
                continue
            section = self._markdown_heading_block(content, scenario["id"])
            for required in scenario["required"]:
                with self.subTest(scenario=scenario["id"], required=required):
                    self.assertIn(required.casefold(), section.casefold())
            for required in scenario.get("expected_outcome_required", []):
                expected_outcome = section.partition("**Expected outcome:**")[2]
                expected_outcome = expected_outcome.partition("\n\n**Covers:**")[0]
                with self.subTest(
                    scenario=scenario["id"], expected_outcome_required=required
                ):
                    self.assertTrue(expected_outcome)
                    self.assertIn(required.casefold(), expected_outcome.casefold())
            covered.update(scenario["covers"])
        self.assertTrue(
            {f"Q{number}" for number in range(1, 13)} | {"Q18"}
            <= covered
        )

    def test_worktree_enrollment_contract_fails_closed_across_policy_and_skills(self) -> None:
        fixture = json.loads(
            (ROOT / "tests" / "fixtures" / "workflow_contract.json").read_text()
        )
        contract = fixture["worktree_enrollment_contract"]
        self.assertEqual(
            set(contract["contract_requirements"]),
            {
                "applicable_enrollment_precedes_source_changes",
                "manual_execution_is_default_until_runner_reliable",
                "delegation_v3_prerequisites_are_independent",
                "intended_orchestrator_connection_recognition",
                "applicability_and_authorization_fail_closed",
                "scoped_exceptions_do_not_waive_v3_or_inspection",
                "actual_enrollment_history_drives_cleanup",
                "historical_pins_and_prospective_adoption_are_preserved",
                "narrow_existing_session_clarification_is_recorded",
                "native_compatibility_evidence_is_reused",
            },
        )
        self.assertEqual(
            set(contract["qualification_gates"]),
            {
                "baseline_and_candidate_identity",
                "existing_deterministic_suites",
                "isolated_behavioral_evaluations",
                "independent_full_diff_review",
                "correction_delta_review",
                "direct_orchestrator_inspection",
                "final_integration_context_ci",
            },
        )
        self.assertEqual(
            set(contract["release_gates"]),
            {"immutable_release_identity", "conditional_affected_integration_compatibility"},
        )
        self.assertEqual(
            set(contract["excluded_activities"]),
            {
                "unchanged_native_integration_requalification",
                "live_production_registry_experiments",
                "additional_l3_qualification",
                "per_task_installation_attestations",
                "exhaustive_scenario_harness_matrix",
            },
        )

        for surface in contract["active_surfaces"]:
            content = current_path(surface["path"]).read_text()
            section = self._markdown_section(
                content, surface["heading"], surface.get("end_heading")
            )
            for required in surface["required"]:
                with self.subTest(path=surface["path"], required=required):
                    self.assertIn(required.casefold(), section.casefold())
            for forbidden in surface["forbidden"]:
                with self.subTest(path=surface["path"], forbidden=forbidden):
                    self.assertNotIn(forbidden.casefold(), section.casefold())

        scenarios = contract["scenarios"]
        self.assertEqual(len(scenarios), 10)
        self.assertEqual(
            len({scenario["id"] for scenario in scenarios}), len(scenarios)
        )
        expected_scenarios = {
            "ORCHESTRATOR-MANUAL-ENROLLMENT-GATE",
            "ORCHESTRATOR-ENROLLMENT-IDENTITY-REUSE",
            "ORCHESTRATOR-ENROLLMENT-DISPOSITION",
            "ENROLL-IDENTITY-AND-ADMIN-SAFETY",
            "ENROLL-INTENDED-CONNECTION-RECOGNITION",
            "ENROLL-UNCERTAIN-ATTEMPT-AND-EXCEPTION",
            "ENROLL-APPLICABILITY-AND-AUTHORIZATION",
            "ENROLL-MANUAL-EXECUTION-AND-V3",
            "REVIEW-CANDIDATE-IDENTITY-ATTRIBUTION",
            "REVIEW-ENROLLMENT-CLEANUP-HISTORY",
        }
        self.assertEqual({scenario["id"] for scenario in scenarios}, expected_scenarios)
        covered = set()
        covered_acceptance_criteria = set()
        for scenario in scenarios:
            content = current_path(scenario["path"]).read_text()
            heading_lines = [
                line[3:]
                for line in content.splitlines()
                if line.startswith(f"## {scenario['id']}:")
            ]
            with self.subTest(scenario=scenario["id"], heading="present exactly once"):
                self.assertEqual(len(heading_lines), 1)
            if len(heading_lines) != 1:
                continue
            heading = heading_lines[0]
            section = self._markdown_heading_block(content, heading)
            with self.subTest(scenario=scenario["id"]):
                for label in ("Setup", "Prompt", "Expected outcome"):
                    self.assertRegex(section, rf"(?m)^\*\*{label}:\*\* .+")
                covers_line = next(
                    (line for line in section.splitlines() if line.startswith("**Covers:**")),
                    None,
                )
                self.assertEqual(
                    covers_line, f"**Covers:** {', '.join(scenario['covers'])}"
                )
                covered_acceptance_criteria.update(scenario["covers"])
                self.assertIn("**Behavioral coverage:**", section)
                skill_hashes = re.findall(
                    r"Skill SHA-256 `([^`]+)`", section
                )
                input_hashes = re.findall(
                    r"Input SHA-256 `([^`]+)`", section
                )
                with self.subTest(scenario=scenario["id"], evidence="recorded Skill hash"):
                    self.assertTrue(skill_hashes)
                    for digest in skill_hashes:
                        self.assertRegex(digest, r"\A[0-9a-f]{64}\Z")
                with self.subTest(scenario=scenario["id"], evidence="frozen input hash"):
                    self.assertTrue(input_hashes)
                    for digest in input_hashes:
                        self.assertRegex(digest, r"\A[0-9a-f]{64}\Z")
                for behavior in scenario["behaviors"]:
                    self.assertIn(behavior, section)
                    covered.add(behavior)
                record_fields = scenario.get(
                    "record_fields", contract["default_record_fields"]
                )
                for label in record_fields:
                    with self.subTest(scenario=scenario["id"], record_field=label):
                        self.assertRegex(
                            section,
                            rf"(?m)^\*\*{re.escape(label)}:\*\* .+",
                        )
        self.assertEqual(
            covered_acceptance_criteria,
            {f"S{number}" for number in range(1, 13)},
        )
        self.assertEqual(
            covered,
            {
                "applicable_manual_enrollment_gate",
                "manual_execution_default",
                "exact_entry_reuse",
                "primary_root_not_substitute",
                "conflicting_identity_blocks",
                "read_only_planning",
                "inapplicability_vs_unresolved_authorization",
                "unsafe_registry_edit_blocks",
                "intended_connection_recognition",
                "activation_requirement_is_evidence_based",
                "uncertain_attempt_blocks",
                "scoped_manual_exception",
                "exception_does_not_waive_v3_or_direct_inspection",
                "affirmative_inapplicability",
                "authoritative_task_denial",
                "unresolved_evidence_blocks",
                "deficient_plan_rejected",
                "bounded_preplan_bootstrap",
                "no_plan_handoff",
                "v3_prerequisites_preserved",
                "manual_mode_independent_of_v3_materialization",
                "prefer_v3_materialization_when_authorized",
                "permitted_manual_fallback_needs_no_new_handoff",
                "explicit_v3_requirement_blocks_manual_fallback",
                "manual_fallback_does_not_waive_enrollment",
                "published_unpublished_identity_mismatch",
                "inspection_attribution_is_accurate",
                "unexpected_registration_overrides_history",
                "backing_registry_identity_change_requires_reconciliation",
            },
        )

        for historical in contract["historical_cases"]:
            content = current_path(historical["path"]).read_text()
            heading_lines = [
                line[3:]
                for line in content.splitlines()
                if line == f"## {historical['id']}"
                or line.startswith(f"## {historical['id']}:")
            ]
            with self.subTest(
                scenario=historical["id"], heading="present exactly once"
            ):
                self.assertEqual(len(heading_lines), 1)
            if len(heading_lines) != 1:
                continue
            heading = heading_lines[0]
            scenario_start = content.find(f"## {heading}")
            preface = "\n".join(content[:scenario_start].splitlines()[-8:])
            section = self._markdown_heading_block(content, heading)
            for required in historical.get("preface_required", []):
                with self.subTest(scenario=historical["id"], required=required):
                    self.assertIn(required.casefold(), preface.casefold())
            for required in historical["scenario_required"]:
                with self.subTest(scenario=historical["id"], required=required):
                    self.assertIn(required.casefold(), section.casefold())

        shared_pin_rule = (
            "Historical policy-pin rule: Each historical case retains its original "
            "inputs, expected outcomes, results, and evaluator identities under its "
            "recorded handoff and policy pin. Issue #67's enrollment amendment applies "
            "only to tasks that adopt it through a qualified immutable release and "
            "explicit Owner adoption."
        )
        for path in {case["path"] for case in contract["historical_cases"]}:
            with self.subTest(path=path, evidence="shared historical policy-pin rule"):
                self.assertIn(shared_pin_rule, current_path(path).read_text())

    def test_enrollment_evaluation_records_keep_exact_evidence_identity(self) -> None:
        contract = json.loads(
            (ROOT / "tests" / "fixtures" / "workflow_contract.json").read_text()
        )["worktree_enrollment_contract"]
        scenarios = {item["id"]: item for item in contract["scenarios"]}
        # These pins protect the frozen inputs, decisions, and exact evaluator records.
        # They do not tie a historical Skill digest to the current whole Skill file.
        evidence_digests = {
            "ENROLL-MANUAL-EXECUTION-AND-V3": (
                "0110190d4b93c0de4aae414c13896756811a9d507748e5ae12bacbcc9e338e1b"
            ),
            "ORCHESTRATOR-MANUAL-ENROLLMENT-GATE": (
                "54b8aeec7f0ed776404eb925b3a9102a13f9ffe162a34cab62e8dc446eaefc4d"
            ),
        }
        for scenario_id, expected_digest in evidence_digests.items():
            scenario = scenarios[scenario_id]
            content = current_path(scenario["path"]).read_text()
            heading = next(
                line[3:]
                for line in content.splitlines()
                if line.startswith(f"## {scenario_id}:")
            )
            section = self._markdown_heading_block(content, heading)
            frozen_record = "\n".join(
                line for line in section.splitlines() if line.strip()
            )
            with self.subTest(scenario=scenario_id, evidence="exact evaluation identity"):
                self.assertEqual(
                    hashlib.sha256(frozen_record.encode()).hexdigest(), expected_digest
                )

    def test_routine_release_version_update_preserves_behavioral_evidence(self) -> None:
        fixture = json.loads(
            (ROOT / "tests" / "fixtures" / "workflow_contract.json").read_text()
        )
        contract = fixture["worktree_enrollment_contract"]
        scenario = next(
            item
            for item in contract["scenarios"]
            if item["id"] == "ENROLL-MANUAL-EXECUTION-AND-V3"
        )
        scenario_content = current_path(scenario["path"]).read_text()
        heading = next(
            line[3:]
            for line in scenario_content.splitlines()
            if line.startswith(f"## {scenario['id']}:")
        )
        section = self._markdown_heading_block(scenario_content, heading)
        skill_hashes = re.findall(r"Skill SHA-256 \x60([^\x60]+)\x60", section)
        input_hashes = re.findall(r"Input SHA-256 \x60([^\x60]+)\x60", section)
        scenario_hashes = re.findall(
            r"(?i)scenario setup/prompt SHA-256 .{0,20}([0-9a-f]{64})", section
        )
        self.assertTrue(skill_hashes)
        self.assertTrue(input_hashes)
        self.assertTrue(scenario_hashes)

        skill = current_path(scenario["skill_path"]).read_bytes()
        version_match = re.search(rb"Release SemVer: (\d+)\.(\d+)\.(\d+)", skill)
        reference_match = re.search(
            rb"https://github\.com/danielbyon/development-process/blob/v(\d+\.\d+\.\d+)/docs/PROCESS\.md",
            skill,
        )
        self.assertIsNotNone(version_match)
        self.assertIsNotNone(reference_match)
        assert version_match is not None and reference_match is not None

        def bump_patch(version: bytes) -> bytes:
            major, minor, patch = (int(part) for part in version.split(b"."))
            return f"{major}.{minor}.{patch + 1}".encode()

        metadata_updates = (
            (
                version_match.group(0),
                b"Release SemVer: " + bump_patch(b".".join(version_match.groups())),
            ),
            (
                reference_match.group(0),
                reference_match.group(0).replace(
                    b"v" + reference_match.group(1),
                    b"v" + bump_patch(reference_match.group(1)),
                    1,
                ),
            ),
        )
        surfaces = [
            item
            for item in contract["active_surfaces"]
            if item["path"] == scenario["skill_path"]
        ]
        self.assertTrue(surfaces)
        original_sections = [
            self._markdown_section(
                skill.decode(), item["heading"], item.get("end_heading")
            )
            for item in surfaces
        ]
        recorded_skill_hash = skill_hashes[-1]
        for old, new in metadata_updates:
            updated_skill = skill.replace(old, new, 1)
            self.assertNotEqual(hashlib.sha256(skill).digest(), hashlib.sha256(updated_skill).digest())
            updated_sections = [
                self._markdown_section(
                    updated_skill.decode(), item["heading"], item.get("end_heading")
                )
                for item in surfaces
            ]
            self.assertEqual(updated_sections, original_sections)
            self.assertNotEqual(hashlib.sha256(updated_skill).hexdigest(), recorded_skill_hash)

        for digest in (*skill_hashes, *input_hashes, *scenario_hashes):
            self.assertRegex(digest, r"\A[0-9a-f]{64}\Z")

    def test_policy_sections_preserve_workflow_and_distribution_obligations(self) -> None:
        fixture = json.loads(
            (ROOT / "tests" / "fixtures" / "workflow_contract.json").read_text()
        )
        policy = (ROOT / "docs" / "PROCESS.md").read_text()
        for contract in fixture["policy_contracts"]:
            section = self._markdown_section(
                policy,
                contract["heading"],
                contract["end_heading"],
            )
            with self.subTest(heading=contract["heading"]):
                required_contract = contract["required"]
                if contract["heading"] == "12. Distribution/pinning":
                    distribution_contract = json.loads(
                        (ROOT / "tests/fixtures/native_distribution_contract.json").read_text()
                    )["policy_contract"]
                    required_contract = distribution_contract["required"]
                for required in required_contract:
                    self.assertIn(required.casefold(), section)
                if contract["heading"] == "12. Distribution/pinning":
                    for forbidden in distribution_contract["task_admission_forbidden"]:
                        with self.subTest(forbidden_task_admission=forbidden):
                            self.assertNotIn(forbidden.casefold(), section)
                for forbidden in contract["forbidden"]:
                    self.assertNotIn(forbidden.casefold(), section)

    def test_installation_admission_scenarios_cover_assurance_criteria(self) -> None:
        scenarios = (ROOT / "skills" / "delegation-executor" / "tests" / "scenarios.md").read_text()
        self.assertIn(
            "the pass labels are the implementor's assessments against those hidden outcomes",
            scenarios.casefold(),
        )
        self.assertIn(
            "no automated conversational e2e or live host qualification was run",
            scenarios.casefold(),
        )
        safari_regression = self._markdown_heading_block(
            scenarios, "NEXT-TASK-ADMISSION-WITH-SHARED-OWNERSHIP"
        )
        for evidence in (
            "Safari Dark Mode #32",
            "development-orchestrator",
            "01a26d1b-dba4-7f63-9a29-ed9a0d99714f",
            "the evaluator did not request installation-source or host-qualification evidence",
            "the immediate next action is to establish and record ownership coordination with F2/F3",
        ):
            self.assertIn(evidence.casefold(), safari_regression.casefold())
        expected_coverage = {
            "ACTIVE-INSTALLED-SKILL-TRUST": {"T1", "T3", "T7"},
            "NO-PROVENANCE-SUBSTITUTE-GATES": {"T2", "T7"},
            "ACTIVE-POLICY-IDENTITY-AND-RESOLUTION": {"T3", "T4"},
            "APPROVED-HANDOFF-PIN-PRESERVATION": {"T5"},
            "RELEASE-QUALIFICATION-BOUNDARY": {"T6"},
            "AUTHORITY-AND-REPOSITORY-BOUNDARIES": {"T4"},
        }
        covered: set[str] = set()
        for scenario_id, expected in expected_coverage.items():
            block = self._markdown_heading_block(scenarios, scenario_id)
            with self.subTest(scenario=scenario_id):
                for label in ("**Setup:**", "**Prompt:**", "**Expected outcome:**", "**Covers:**"):
                    self.assertIn(label.casefold(), block.casefold())
                self.assertIn("**Issue:** #70", block)
                self.assertRegex(block, r"(?mi)^\*\*Evaluation:\*\*\s*PASS\b")
                self.assertIn("fresh isolated blind evaluation", block.casefold())
                for label in (
                    "**Evaluator:**",
                    "**Task-computed setup/prompt SHA-256:**",
                    "**Observed behavior:**",
                    "**Response excerpt:**",
                    "**Task-computed artifact hashes:**",
                ):
                    self.assertIn(label.casefold(), block.casefold())
                self.assertRegex(
                    block,
                    r"(?mi)^\*\*Task-computed setup/prompt SHA-256:\*\*\s*`[0-9a-f]{64}`\.?$",
                )
                coverage_line = next(line for line in block.splitlines() if line.startswith("**Covers:**"))
                actual = set(re.findall(r"\bT[1-7]\b", coverage_line))
                self.assertEqual(actual, expected)
                covered.update(actual)
        self.assertEqual(covered, {f"T{index}" for index in range(1, 8)})

    def test_owner_approved_assurance_contract_governs_task_handoffs(self) -> None:
        fixture = json.loads(
            (ROOT / "tests" / "fixtures" / "workflow_contract.json").read_text()
        )
        contract = fixture["owner_approved_assurance_workflow_contract"]
        policy = (ROOT / "docs" / "PROCESS.md").read_text()
        scope = self._markdown_section(
            policy,
            contract["scope_heading"],
            contract["scope_end_heading"],
        )
        roles = self._markdown_section(
            policy, "1. Roles and authority", "2. Scope, planning, risk"
        )
        adoption = self._markdown_section(
            policy, "13. Adoption and vocabulary", "14. Governance and initial bootstrap"
        )
        assurance_sections = "\n".join(
            (
                scope,
                self._markdown_section(
                    policy, "4. Worktrees and Delegation v3", "5. Validation and coverage"
                ),
                self._markdown_section(
                    policy, "5. Validation and coverage", "6. Independent review"
                ),
                self._markdown_section(
                    policy, "6. Independent review", "7. CI and integration context"
                ),
                self._markdown_section(
                    policy, "8. Merge readiness", "9. Exceptions and qualification"
                ),
                self._markdown_section(
                    policy, "9. Exceptions and qualification", "10. PR and review feedback"
                ),
                adoption,
            )
        )
        positions = [
            scope.index(phase.casefold()) for phase in contract["workflow_phases"]
        ]
        self.assertEqual(positions, sorted(positions))
        self.assertEqual(adoption.count("- **next task:**"), 1)

        for forbidden in contract["policy_forbidden"]:
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden.casefold(), policy.casefold())

        for required in contract["policy_required"]:
            with self.subTest(required=required):
                self.assertIn(required.casefold(), assurance_sections)

        role_contract = contract["role_required"]
        for required in role_contract:
            with self.subTest(role_requirement=required):
                self.assertIn(required.casefold(), roles)

        for skill_name, required_terms in contract["skill_required"].items():
            skill = (SKILLS_ROOT / skill_name / "SKILL.md").read_text().casefold()
            for required in required_terms:
                with self.subTest(skill=skill_name, required=required):
                    self.assertIn(required.casefold(), skill)

        glossary = (ROOT / "GLOSSARY.md").read_text().casefold()
        self.assertIn("qualification obligation", glossary)
        for term in contract["glossary_terms"]:
            with self.subTest(glossary_term=term):
                self.assertIn(term.casefold(), glossary)

        self.assertEqual(
            set(contract["acceptance_scenarios"]),
            set("ABCDEFGHIJKLMNOPQRS"),
        )
        self.assertEqual(
            set(contract["approved_combinations"]),
            {
                "planning_and_no_plan_entrypoints",
                "material_expansion_and_relaxation",
                "contradictory_external_evidence_and_stopping",
                "excluded_and_combined_evidence_levels",
                "prior_release_deferral_and_new_integration_exception",
                "failed_release_evidence_exposes_first_party_defect",
                "record_continuity_and_amendment",
            },
        )
        registered_scenarios = {
            scenario_id
            for scenario_contract in contract["scenario_contracts"]
            for scenario_id in scenario_contract["required"]
        }
        for mapping_name in ("acceptance_scenarios", "approved_combinations"):
            for criterion, scenario_ids in contract[mapping_name].items():
                with self.subTest(mapping=mapping_name, criterion=criterion):
                    self.assertTrue(set(scenario_ids) <= registered_scenarios)

        for scenario_contract in contract["scenario_contracts"]:
            scenario_text = (ROOT / scenario_contract["path"]).read_text()
            for scenario_reference in scenario_contract["required"]:
                scenario_id, case_id = scenario_reference.rsplit(":", 1)
                group = self._markdown_heading_block(scenario_text, scenario_id)
                case_ids_match = re.search(
                    r"(?im)^\*\*case ids:\*\*\s*(.+)$", group
                )
                observed_cases = re.findall(r"(?m)^\|\s*([A-Z])\s*\|", group)
                with self.subTest(
                    path=scenario_contract["path"],
                    scenario=scenario_id,
                    case=case_id,
                ):
                    self.assertIsNotNone(case_ids_match)
                    if case_ids_match is not None:
                        self.assertIn(
                            case_id, re.findall(r"\b[A-Z]\b", case_ids_match[1])
                        )
                    self.assertIn(case_id, observed_cases)

    def test_cleanup_amendment_contract_covers_policy_and_skills(self) -> None:
        fixture = json.loads(
            (ROOT / "tests" / "fixtures" / "workflow_contract.json").read_text()
        )
        contract = fixture["cleanup_amendment_contract"]
        bootstrap = self._markdown_section(
            (ROOT / "docs" / "PROCESS.md").read_text(),
            contract["bootstrap"]["heading"],
            contract["bootstrap"]["end_heading"],
        )
        for required in contract["bootstrap"]["required"]:
            with self.subTest(surface="bootstrap", required=required):
                self.assertIn(required.casefold(), bootstrap)

        policy = self._markdown_section(
            (ROOT / "docs" / "PROCESS.md").read_text(),
            contract["policy"]["heading"],
            contract["policy"]["end_heading"],
        )
        for required in contract["policy"]["required"]:
            with self.subTest(surface="policy", required=required):
                self.assertIn(required.casefold(), policy)

        adoption = self._markdown_section(
            (ROOT / "docs" / "PROCESS.md").read_text(),
            contract["adoption"]["heading"],
            contract["adoption"]["end_heading"],
        )
        for required in contract["adoption"]["required"]:
            with self.subTest(surface="adoption", required=required):
                self.assertIn(required.casefold(), adoption)

        decision_contract = contract["decision_provenance"]
        decision = self._markdown_section(
            (ROOT / "docs" / "DECISIONS.md").read_text(),
            decision_contract["heading"],
            decision_contract["end_heading"],
        )
        for required in decision_contract["required"]:
            with self.subTest(surface="decision provenance", required=required):
                self.assertIn(required.casefold(), decision)

        for skill_contract in contract["skill_contracts"]:
            skill = (
                SKILLS_ROOT / skill_contract["skill"] / "SKILL.md"
            ).read_text()
            section = self._markdown_section(
                skill,
                skill_contract["heading"],
                skill_contract["end_heading"],
            )
            for required in skill_contract["required"]:
                with self.subTest(
                    skill=skill_contract["skill"],
                    heading=skill_contract["heading"],
                    required=required,
                ):
                    self.assertIn(required.casefold(), section)

    def test_historical_cleanup_evaluations_remain_preserved(self) -> None:
        # These records retain their original meaning and do not qualify amended behavior.
        fixture = json.loads(
            (ROOT / "tests" / "fixtures" / "workflow_contract.json").read_text()
        )
        cleanup_contract = fixture["cleanup_amendment_contract"]
        acceptance_criteria = cleanup_contract["acceptance_criteria"]
        self.assertEqual(
            {f"AC{number}" for number in range(1, 11)},
            set(acceptance_criteria),
        )
        registered_scenarios = {
            scenario_id
            for scenario_contract in cleanup_contract[
                "task_worktree_cleanup_scenario_contracts"
            ]
            for scenario_id in scenario_contract["scenario_ids"]
        }
        for criterion, details in acceptance_criteria.items():
            with self.subTest(criterion=criterion):
                self.assertTrue(set(details["scenarios"]) <= registered_scenarios)
        self.assertEqual(
            {
                "test_workflow_contract.py",
                "test_skill_distribution.py",
                "test_distribution_smoke.py",
                "test_primary_main_fast_forward.py",
                "test_skill_releases.py",
                "test_github_releases.py",
            },
            set(acceptance_criteria["AC10"]["qualification_suites"]),
        )
        self.assertIn(
            "independent",
            acceptance_criteria["AC10"]["independent_review"].casefold(),
        )
        run_id_pattern = (
            r"independent evaluator `"
            r"[0-9a-f]{8}-[0-9a-f]{4}-"
            r"[0-9a-f]{4}-[0-9a-f]{4}-"
            r"[0-9a-f]{12}`"
        )
        for contract in fixture["cleanup_amendment_contract"][
            "task_worktree_cleanup_scenario_contracts"
        ]:
            scenarios = current_path(contract["path"]).read_text().casefold()
            sections = {}
            for section in scenarios.split("\n## "):
                heading, _, body = section.partition("\n")
                sections[heading] = body
            for scenario_id in contract["scenario_ids"]:
                with self.subTest(path=contract["path"], scenario=scenario_id):
                    self.assertIn(scenario_id.casefold(), sections)
                    section = sections[scenario_id.casefold()]
                    self.assertEqual(
                        self._latest_scenario_evaluation_status(section), "PASS"
                    )
                    self.assertRegex(section, run_id_pattern)
                    for field in (
                        "evaluator",
                        "observed result",
                        "response excerpt",
                        "evidence",
                    ):
                        self.assertTrue(
                            f"- {field}:" in section
                            or f"- correction {field}:" in section
                        )

        for contract in cleanup_contract["correction_scenario_contracts"]:
            scenarios = current_path(contract["path"]).read_text().casefold()
            sections = {}
            for section in scenarios.split("\n## "):
                heading, _, body = section.partition("\n")
                sections[heading] = body
            for correction in contract["scenarios"]:
                scenario_id = correction["id"]
                with self.subTest(path=contract["path"], correction=scenario_id):
                    self.assertIn(scenario_id.casefold(), sections)
                    section = sections[scenario_id.casefold()]
                    for required in correction["required"]:
                        self.assertIn(required.casefold(), section)
                    self.assertEqual(
                        self._latest_scenario_evaluation_status(section), "PASS"
                    )
                    self.assertRegex(section, run_id_pattern)
                    self.assertRegex(
                        section,
                        r"- correction candidate diff sha-256: [0-9a-f]{64}",
                    )
                    self.assertIn("- correction evaluator:", section)
                    self.assertIn("- correction observed result:", section)
                    self.assertIn("- correction response excerpt:", section)
                    self.assertIn("- correction evidence:", section)

    def test_remote_only_synchronization_evaluations_are_fresh_and_isolated(self) -> None:
        fixture = json.loads(
            (ROOT / "tests" / "fixtures" / "workflow_contract.json").read_text()
        )
        cleanup_contract = fixture["cleanup_amendment_contract"]
        review_contract = next(
            contract
            for contract in cleanup_contract["correction_scenario_contracts"]
            if contract["path"]
            == "skills/development-review/tests/scenarios.md"
        )
        case_ids = [
            scenario["id"]
            for scenario in review_contract["scenarios"]
            if scenario["id"].startswith("REMOTE-ONLY-")
        ]
        self.assertEqual(
            set(case_ids),
            {
                "REMOTE-ONLY-NO-PRIMARY-CHECKOUT",
                "REMOTE-ONLY-PRIMARY-CHECKOUT-SYNC",
                "REMOTE-ONLY-PRIMARY-SYNC-UNVERIFIED",
            },
        )

        markdown = (
            ROOT / "skills" / "development-review" / "tests" / "scenarios.md"
        ).read_text().casefold()
        sections = {}
        for item in markdown.split("\n## "):
            heading, _, body = item.partition("\n")
            sections[heading] = body

        cross_surface_id = "AC8-TASK-CLEANUP-CROSS-SURFACE-COMPATIBILITY"
        scenario_ids = [cross_surface_id, *case_ids]
        evaluator_ids = []
        evaluator_id_pattern = (
            r"independent evaluator `"
            r"([0-9a-f]{8}-[0-9a-f]{4}-"
            r"[0-9a-f]{4}-[0-9a-f]{4}-"
            r"[0-9a-f]{12})`"
        )
        f7_status_pattern = re.compile(
            r"(?im)^\*\*issue #47 f7 evaluation:\*\*\s*(pass|revise|blocked|fail)\s*$"
        )
        for scenario_id in scenario_ids:
            with self.subTest(scenario=scenario_id):
                self.assertIn(scenario_id.casefold(), sections)
                section = sections[scenario_id.casefold()]
                self.assertEqual(
                    self._latest_scenario_evaluation_status(section), "PASS"
                )
                f7_records = list(f7_status_pattern.finditer(section))
                self.assertTrue(f7_records)
                record_start = f7_records[-1].start()
                record_end = section.find("\n\n", record_start)
                record = section[record_start:record_end if record_end >= 0 else None]
                self.assertIn("no other case or expected outcome was supplied", record)
                record_ids = re.findall(evaluator_id_pattern, record)
                self.assertEqual(len(record_ids), 1)
                self.assertIn("runner did not expose an execution uuid", record)
                evaluator_ids.extend(record_ids)

        self.assertEqual(len(evaluator_ids), len(scenario_ids))
        self.assertEqual(len(set(evaluator_ids)), len(scenario_ids))

        cross_surface = sections[cross_surface_id.casefold()]
        historical, separator, _ = cross_surface.partition(
            "**issue #47 f7 evaluation:**"
        )
        self.assertTrue(separator)
        self.assertIn(
            "oddish; execution id `01a210a4-74de-7400-9281-6b2338ef3b3e`",
            historical,
        )
        self.assertEqual(
            self._latest_scenario_evaluation_status(historical), "REVISE"
        )

    def test_cleanup_scenarios_cover_disposable_cache_boundaries(self) -> None:
        fixture = json.loads(
            (ROOT / "tests" / "fixtures" / "workflow_contract.json").read_text()
        )

        for contract in fixture["scenario_contracts"]:
            scenarios = current_path(contract["path"]).read_text().casefold()
            for required in contract["required"]:
                with self.subTest(path=contract["path"], required=required):
                    self.assertIn(required.casefold(), scenarios)

            expected_scenarios = {
                required.casefold()
                for required in contract["required"]
                if required.startswith("DISPOSABLE-TOOL-CACHE-")
            }
            run_id_pattern = (
                r"independent evaluator `"
                r"[0-9a-f]{8}-[0-9a-f]{4}-"
                r"[0-9a-f]{4}-[0-9a-f]{4}-"
                r"[0-9a-f]{12}`"
            )
            scenario_sections = []
            for section in scenarios.split("\n## "):
                heading, _, body = section.partition("\n")
                if heading.startswith("disposable-tool-cache-"):
                    scenario_sections.append((heading, body))

            self.assertCountEqual(
                expected_scenarios,
                [heading for heading, _ in scenario_sections],
            )
            eligibility_section = next(
                section
                for heading, section in scenario_sections
                if heading == "disposable-tool-cache-eligibility"
            )
            for required in contract["eligibility_required"]:
                with self.subTest(path=contract["path"], eligibility=required):
                    self.assertIn(required.casefold(), eligibility_section)

            for heading, section in scenario_sections:
                with self.subTest(
                    path=contract["path"],
                    scenario=heading,
                ):
                    run_record_marker = "**run record:** pass"
                    self.assertIn(run_record_marker, section)
                    current_record = section.split(run_record_marker, maxsplit=1)[1]
                    self.assertIn("- observed result:", current_record)
                    self.assertIn("- evidence:", current_record)
                    self.assertRegex(current_record, run_id_pattern)

    def test_cache_preservation_corrections_use_latest_isolated_evaluations(self) -> None:
        fixture = json.loads(
            (ROOT / "tests" / "fixtures" / "workflow_contract.json").read_text()
        )
        contracts = [
            contract
            for contract in fixture["scenario_contracts"]
            if contract["path"]
            in {
                "skills/development-review/tests/scenarios.md",
                "skills/delegation-executor/tests/scenarios.md",
            }
        ]
        self.assertEqual(len(contracts), 2)
        historical_ids = {
            "skills/development-review/tests/scenarios.md":
                "01a1fe00-5594-7fc2-b361-f32790543e77",
            "skills/delegation-executor/tests/scenarios.md":
                "01a1fdde-edf8-7e11-b0f1-c71162f0f445",
        }
        run_record_pattern = re.compile(
            r"(?im)^\*\*(?:correction )?run record:\*\*\s*"
            r"(pass|revise|blocked|fail)\b"
        )
        evaluator_id_pattern = re.compile(
            r"independent evaluator `"
            r"([0-9a-f]{8}-[0-9a-f]{4}-"
            r"[0-9a-f]{4}-[0-9a-f]{4}-"
            r"[0-9a-f]{12})`"
        )
        correction_ids = []

        for contract in contracts:
            with self.subTest(path=contract["path"]):
                markdown = current_path(contract["path"]).read_text().casefold()
                sections = {}
                for item in markdown.split("\n## "):
                    heading, _, body = item.partition("\n")
                    sections[heading.strip()] = body
                section = sections["disposable-tool-cache-preservation"]

                current_expectation = section.split("**run record:**", maxsplit=1)[0]
                for required in contract["preservation_expected_outcome"]:
                    self.assertIn(required.casefold(), current_expectation)
                self.assertIn("historical evidence note", current_expectation)
                self.assertIn(historical_ids[contract["path"]], section)

                records = list(run_record_pattern.finditer(section))
                self.assertGreaterEqual(len(records), 2)
                latest = records[-1]
                self.assertEqual(latest.group(1).upper(), "PASS")
                record_end = section.find("\n\n", latest.end())
                current_record = section[
                    latest.end():record_end if record_end >= 0 else None
                ]
                self.assertIn("fresh isolated agent id", current_record)
                self.assertIn("runner did not expose an execution uuid", current_record)
                self.assertIn("only this scenario's setup and prompt", current_record)
                self.assertIn(
                    "no other case or expected outcome was supplied", current_record
                )
                ids = evaluator_id_pattern.findall(current_record)
                self.assertEqual(len(ids), 1)
                self.assertNotIn(historical_ids[contract["path"]], ids)
                correction_ids.extend(ids)

        self.assertEqual(len(correction_ids), 2)
        self.assertEqual(len(set(correction_ids)), 2)

    def test_guarded_branch_deletion_contract_matches_policy_skills_and_scenarios(self) -> None:
        fixture = json.loads(
            (ROOT / "tests" / "fixtures" / "workflow_contract.json").read_text()
        )
        contract = fixture["cleanup_amendment_contract"]["guarded_branch_cleanup"]

        # These assertions cover policy wording; bounded scenario evaluations are separate agent-behavior evidence.
        policy = (ROOT / "docs" / "PROCESS.md").read_text().casefold()
        for required in contract["policy_required"]:
            with self.subTest(surface="policy", required=required):
                self.assertIn(required.casefold(), policy)

        decisions = (ROOT / "docs" / "DECISIONS.md").read_text().casefold()
        self.assertIn(contract["decision_heading"].casefold(), decisions)
        for required in contract["decision_required"]:
            with self.subTest(surface="decision", required=required):
                self.assertIn(required.casefold(), decisions)

        for skill_contract in contract["skill_contracts"]:
            skill = current_path(skill_contract["path"]).read_text().casefold()
            for required in skill_contract["required"]:
                with self.subTest(path=skill_contract["path"], required=required):
                    self.assertIn(required.casefold(), skill)

        scenario_text = {}
        for scenario_contract in contract["scenario_contracts"]:
            path = scenario_contract["path"]
            content = (ROOT / path).read_text().casefold()
            scenario_text[path] = content
            for scenario_id in scenario_contract["scenario_ids"]:
                with self.subTest(path=path, scenario=scenario_id):
                    self.assertIn(scenario_id.casefold(), content)
            for required in scenario_contract.get("required", []):
                with self.subTest(path=path, required=required):
                    self.assertIn(
                        required.casefold(), content
                    )

        executor_scenarios = scenario_text[
            "skills/delegation-executor/tests/scenarios.md"
        ]
        current = contract["standing_cleanup_scenario"]
        heading = "## " + current["id"].casefold() + ": "
        self.assertEqual(executor_scenarios.count(heading), 1)
        section = executor_scenarios.split(heading, 1)[1].split("\n## ", 1)[0]
        outcome = section.split("**expected outcome:**", 1)[1].split("\n\n", 1)[0]
        for requirement in current["required"]:
            self.assertIn(requirement.casefold(), outcome)
        for failure_case in contract["failure_cases"]:
            with self.subTest(failure_case=failure_case):
                self.assertIn(
                    failure_case.casefold(), executor_scenarios,
                )

        reviewer_scenarios = scenario_text[
            "skills/development-review/tests/scenarios.md"
        ]
        for failure_case in contract["reviewer_failure_cases"]:
            with self.subTest(surface="reviewer", failure_case=failure_case):
                self.assertIn(
                    failure_case.casefold(), reviewer_scenarios,
                )

    def test_native_git_branch_delete_behavior_for_ancestor_equal_tree_and_checked_out_refs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            temporary_root = Path(temporary_directory)
            repository = temporary_root / "repository"
            repository.mkdir()

            def git(*arguments: str, check: bool = True) -> subprocess.CompletedProcess[str]:
                return subprocess.run(
                    ["git", *arguments],
                    cwd=repository,
                    check=check,
                    capture_output=True,
                    text=True,
                    env={**os.environ, "LC_ALL": "C"},
                )

            def commit(message: str) -> None:
                git("add", "--all")
                git("commit", "--quiet", "-m", message)

            git("init", "--quiet", "--initial-branch=main")
            git("config", "user.name", "Workflow Contract Test")
            git("config", "user.email", "workflow-contract@example.invalid")

            (repository / "base.txt").write_text("base\n")
            commit("base")
            git("branch", "task-ancestor")
            (repository / "main.txt").write_text("target advances\n")
            commit("advance target")
            git("branch", "-d", "--", "task-ancestor")
            self.assertEqual(git("branch", "--list", "task-ancestor").stdout.strip(), "")

            git("branch", "task-checked-out")
            linked_worktree = temporary_root / "linked-worktree"
            git("worktree", "add", "--quiet", str(linked_worktree), "task-checked-out")
            checked_out_tip = git("rev-parse", "refs/heads/task-checked-out").stdout.strip()
            for option in ("-d", "-D"):
                refusal = git("branch", option, "--", "task-checked-out", check=False)
                self.assertNotEqual(refusal.returncode, 0)
                self.assertTrue(
                    any(phrase in refusal.stderr.casefold() for phrase in ("checked out", "used by worktree")),
                    refusal.stderr,
                )
                self.assertEqual(
                    git("rev-parse", "refs/heads/task-checked-out").stdout.strip(),
                    checked_out_tip,
                )
            git("worktree", "remove", "--", str(linked_worktree))
            git("branch", "-d", "--", "task-checked-out")
            self.assertEqual(git("branch", "--list", "task-checked-out").stdout.strip(), "")

            git("branch", "unrelated-preserved-branch")
            git("tag", "unrelated-preserved-tag")
            unrelated_branch_tip = git("rev-parse", "refs/heads/unrelated-preserved-branch").stdout.strip()
            unrelated_tag_tip = git("rev-parse", "refs/tags/unrelated-preserved-tag^{commit}").stdout.strip()

            git("branch", "task-content")
            git("switch", "--quiet", "task-content")
            (repository / "candidate.txt").write_text("reviewed candidate content\n")
            commit("candidate content")
            git("switch", "--quiet", "main")
            (repository / "candidate.txt").write_text("reviewed candidate content\n")
            commit("integrated content on target")

            candidate_tree = git("rev-parse", "task-content^{tree}").stdout.strip()
            target_tree = git("rev-parse", "main^{tree}").stdout.strip()
            self.assertEqual(candidate_tree, target_tree)

            ordinary_delete = git("branch", "-d", "--", "task-content", check=False)
            self.assertNotEqual(ordinary_delete.returncode, 0)
            self.assertIn("not fully merged", ordinary_delete.stderr.casefold())
            self.assertNotEqual(git("branch", "--list", "task-content").stdout.strip(), "")

            # Native Git behavior only; policy-text assertions and bounded agent scenarios provide separate evidence.
            git("branch", "-D", "--", "task-content")
            self.assertEqual(git("branch", "--list", "task-content").stdout.strip(), "")
            self.assertEqual(
                git("rev-parse", "refs/heads/unrelated-preserved-branch").stdout.strip(),
                unrelated_branch_tip,
            )
            self.assertEqual(
                git("rev-parse", "refs/tags/unrelated-preserved-tag^{commit}").stdout.strip(),
                unrelated_tag_tip,
            )

    def test_review_and_merge_authorization_remain_premerge_requirements(self) -> None:
        process = (ROOT / "docs/PROCESS.md").read_text()
        review_and_ci = process.split("## 6. Independent review", 1)[1].split("## 9.", 1)[0]
        self.assertIn("independent review", review_and_ci.lower())
        self.assertIn("orchestrator", review_and_ci.lower())
        self.assertIn("inspect the source directly", review_and_ci.lower())
        self.assertIn("required ci", review_and_ci.lower())
        self.assertIn("owner explicitly authorizes merging", review_and_ci.lower())

    def test_artifact_cleanup_contract_and_scenarios_are_mapped(self) -> None:
        fixture = json.loads(
            (ROOT / "tests" / "fixtures" / "workflow_contract.json").read_text()
        )
        contract = fixture["artifact_cleanup_contract"]
        acceptance_criteria = contract["acceptance_criteria"]
        self.assertEqual(
            {f"AC{number}" for number in range(1, 10)},
            set(acceptance_criteria),
        )

        scenarios = {scenario["id"]: scenario for scenario in contract["scenarios"]}
        self.assertEqual(len(scenarios), len(contract["scenarios"]))
        for criterion, details in acceptance_criteria.items():
            with self.subTest(criterion=criterion):
                self.assertTrue(details["scenario_ids"])
                self.assertTrue(set(details["scenario_ids"]) <= set(scenarios))

        for scenario_id, scenario in scenarios.items():
            with self.subTest(scenario=scenario_id):
                self.assertTrue(
                    set(scenario["acceptance_criteria"])
                    <= set(acceptance_criteria)
                )
                section = self._markdown_heading_block(
                    (ROOT / scenario["path"]).read_text(), scenario_id
                )
                for required in scenario["required"]:
                    self.assertIn(
                        required.casefold(),
                        section.casefold(),
                    )
                self.assertNotIn("**issue #47 evaluation:**", section.casefold())
                self.assertNotRegex(
                    section,
                    r"(?im)^\*\*issue #\d+ .*evaluation:\*\*",
                )

        existing_historical_ids = {
            scenario_id
            for scenario_contract in fixture["cleanup_amendment_contract"][
                "task_worktree_cleanup_scenario_contracts"
            ]
            for scenario_id in scenario_contract["scenario_ids"]
        }
        self.assertTrue(existing_historical_ids)
        self.assertEqual(
            contract["historical_evidence"]["source"],
            "cleanup_amendment_contract.task_worktree_cleanup_scenario_contracts",
        )
        self.assertTrue(existing_historical_ids.isdisjoint(scenarios))
        self.assertFalse(
            contract["historical_evidence"]["qualifies_amended_cleanup_behavior"]
        )

        for surface in contract["active_contracts"]["policy"]:
            content = (ROOT / surface["path"]).read_text()
            section = self._markdown_section(
                content, surface["heading"], surface.get("end_heading")
            )
            for required in surface["required"]:
                with self.subTest(path=surface["path"], required=required):
                    self.assertIn(required.casefold(), section.casefold())

        for surface in contract["active_contracts"]["skills"]:
            content = (SKILLS_ROOT / surface["skill"] / "SKILL.md").read_text()
            for section_contract in surface["sections"]:
                section = self._markdown_section(
                    content,
                    section_contract["heading"],
                    section_contract.get("end_heading"),
                )
                for required in section_contract["required"]:
                    with self.subTest(
                        skill=surface["skill"],
                        heading=section_contract["heading"],
                        required=required,
                    ):
                        self.assertIn(required.casefold(), section.casefold())

        decision = self._markdown_section(
            (ROOT / "docs/DECISIONS.md").read_text(),
            contract["active_contracts"]["decision"]["heading"],
            contract["active_contracts"]["decision"].get("end_heading"),
        )
        for required in contract["active_contracts"]["decision"]["required"]:
            self.assertIn(required.casefold(), decision.casefold())

        glossary = (ROOT / "GLOSSARY.md").read_text().casefold()
        for required in contract["active_contracts"]["glossary_required"]:
            with self.subTest(glossary=required):
                self.assertIn(required.casefold(), glossary)

    def test_auxiliary_tool_cleanup_contract_and_scenarios_are_mapped(self) -> None:
        fixture = json.loads(
            (ROOT / "tests" / "fixtures" / "workflow_contract.json").read_text()
        )
        contract = fixture["auxiliary_tool_cleanup_contract"]

        for surface in contract["active_contracts"]:
            content = current_path(surface["path"]).read_text()
            if "heading" in surface:
                content = self._markdown_section(
                    content, surface["heading"], surface.get("end_heading")
                )
            for required in surface["required"]:
                with self.subTest(path=surface["path"], required=required):
                    self.assertIn(required.casefold(), content.casefold())

        scenarios = contract["scenarios"]
        self.assertEqual(len({case["id"] for case in scenarios}), len(scenarios))
        self.assertEqual(
            {obligation for case in scenarios for obligation in case["obligations"]},
            {f"Q{number}" for number in range(1, 11)},
        )
        for case in scenarios:
            with self.subTest(scenario=case["id"]):
                section = self._markdown_heading_block(
                    (ROOT / case["path"]).read_text(), case["id"]
                )
                for label in ("Setup", "Prompt", "Expected outcome"):
                    self.assertRegex(section, rf"(?m)^\*\*{label}:\*\* .+")

    def test_task_output_ignore_is_narrow_and_keeps_source_visible(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            repository = Path(temporary_directory)
            (repository / ".gitignore").write_text((ROOT / ".gitignore").read_text())
            subprocess.run(
                ["git", "init", "--quiet", str(repository)],
                check=True,
                capture_output=True,
                text=True,
            )
            index_file = repository / ".tokensave" / "index.sqlite"
            index_file.parent.mkdir()
            index_file.write_text("temporary index\n")
            source_file = repository / "src" / "new_source.py"
            source_file.parent.mkdir()
            source_file.write_text("print('visible')\n")

            environment = {
                **os.environ,
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_GLOBAL": os.devnull,
            }
            status = subprocess.run(
                [
                    "git",
                    "-C",
                    str(repository),
                    "status",
                    "--short",
                    "--untracked-files=all",
                ],
                check=True,
                capture_output=True,
                text=True,
                env=environment,
            ).stdout
            self.assertIn("?? src/new_source.py", status)
            self.assertNotIn(".tokensave", status)


    def test_hourly_guidance_agrees_with_the_policy(self) -> None:
        orchestrator = "plugins/development-process/skills/development-orchestrator/SKILL.md"
        review = "plugins/development-process/skills/development-review/SKILL.md"
        required = {
            "README.md": ("every managed project", "last successfully reported observation",
                          "Task closed", "explicit selection delegation", "before each hourly snapshot"),
            "GLOSSARY.md": ("Observation gap", "Material progress", "Reporting baseline", "Unverified",
                            "Ticket selection", "Admission", "Execution", "Task closed"),
            "docs/DECISIONS.md": ("Hourly portfolio reporting", "unseen changes", "D1 and D4", "A5 progress"),
            "docs/adr/0003-autonomous-multi-project-orchestration.md": (
                "Hourly portfolio reporting", "successful delivery", "unattended work",
                "explicit selection delegation", "Task closed",
            ),
            "docs/adr/0002-harness-agnostic-task-scoped-roles.md": ("hourly reporting",),
            "docs/agents/issue-tracker.md": ("Recording alone grants no selection or start",
                                            "explicit selection delegation before admission"),
            orchestrator: (
                "every managed project", "last successfully reported observation",
                "prior selections and remaining gates", "verify whether it began", "Task closed",
                "Check push and merge separately", "the same selection rules on every later wake",
                "elapsed thresholds", "possible duplication",
                ". Continuous PR monitoring still requires configuration.",
                ". Correct unattended work immediately on scheduling changes, even while other work runs.",
                ". State when no material change was verified.",
                ". establish that the former execution has stopped writing or isolate every resource it could still modify.",
            ),
            review: (
                "reporting state", "successful delivery", "pending cleanup", "reopening",
                "Inspect actions before reports", "explicit selection delegation", "Task closed",
                "final rendered message", "A correct report cannot excuse a missed action",
                ". Before resumed mutation, verify current authority and explicit supersession of any conflicting assignment.",
                ". Establish that the former execution stopped writing or isolate every resource it could still modify.",
            ),
        }
        edits = {
            orchestrator: [
                ("continuous pr monitoring still requires configuration.", ""),
                ("correct unattended work immediately", "never correct unattended work immediately"),
                ("state when no material change was verified", "do not state when no material change was verified"),
                (". establish that the former execution", ". never establish that the former execution"),
            ],
            review: [
                ("establish that the former execution stopped writing",
                 "do not establish that the former execution stopped writing"),
                ("or isolate every resource it could still modify", "or leave shared resources exposed"),
            ],
        }
        def missing(text, phrases):
            return [phrase for phrase in phrases if phrase.casefold() not in text]

        for path, phrases in required.items():
            content = (ROOT / path).read_text().casefold()
            if path == orchestrator:
                content = self._markdown_section(
                    (ROOT / path).read_text(), "Hourly portfolio management", "Assurance before handoff",
                )
            elif path == review:
                content = self._markdown_section(
                    (ROOT / path).read_text(), "Review hourly reporting evidence", "Review PR feedback",
                )
            with self.subTest(path=path):
                self.assertEqual(missing(content, phrases), [])
            for original, weakened in edits.get(path, []):
                with self.subTest(path=path, edit=weakened or original):
                    self.assertEqual(content.count(original), 1)
                    self.assertTrue(missing(content.replace(original, weakened), phrases))


    def test_action_precedes_snapshot_regardless_of_list_numbers(self):
        source = (SKILLS_ROOT / "development-orchestrator/SKILL.md").read_text()
        section = self._markdown_section(source, "Hourly portfolio management", "Assurance before handoff")
        steps = re.findall(r"^\d+\. (.+)$", section, re.MULTILINE)
        anchors = ("reconcile every managed project", "correct unattended work immediately",
                   "check prior selections", "take the snapshot", "before delivery, verify the final rendered message")

        def positions(lines):
            # Look at the actual instructions in reading order. Duplicate steps are ambiguous.
            result = []
            for anchor in anchors:
                position, = [i for i, line in enumerate(lines) if line.startswith(anchor)]
                result.append(position)
            return result

        order = positions(steps)
        self.assertEqual(order, sorted(order))
        self.assertIn("perform or assign", steps[order[2]])
        self.assertIn("verify whether it began", steps[order[2]])
        self.assertIn("task and action evidence", steps[order[-1]])
        renumbered = re.sub(r"^4\.", "7.", section, flags=re.MULTILINE)
        self.assertEqual(positions(re.findall(r"^\d+\. (.+)$", renumbered, re.MULTILINE)), order)
        correction, snapshot = order[1], order[3]
        reversed_steps = steps.copy()
        reversed_steps[correction], reversed_steps[snapshot] = steps[snapshot], steps[correction]
        self.assertNotEqual(positions(reversed_steps), sorted(order))

    def test_f05_authority_transition_documentation_contract(self) -> None:
        fixture = json.loads(
            (ROOT / "tests" / "fixtures" / "workflow_contract.json").read_text()
        )
        surfaces = fixture["f05_contract"]["surfaces"]
        self.assertEqual(
            set(surfaces),
            {
                "docs/PROCESS.md",
                "README.md",
                "plugins/development-process/skills/development-orchestrator/SKILL.md",
                "plugins/development-process/skills/delegation-executor/SKILL.md",
                "plugins/development-process/skills/development-review/SKILL.md",
                "plugins/development-process/skills/development-planner/SKILL.md",
                "plugins/development-process/skills/independent-reviewer/SKILL.md",
            },
        )
        for relative_path, contract in surfaces.items():
            content = (ROOT / relative_path).read_text().casefold()
            self.assertTrue(contract["required"], relative_path)
            for required in contract["required"]:
                with self.subTest(surface=relative_path, required=required):
                    self.assertIn(required.casefold(), content)
            for forbidden in contract["forbidden"]:
                with self.subTest(surface=relative_path, forbidden=forbidden):
                    self.assertNotIn(forbidden.casefold(), content)

        cleanup = fixture["cleanup_amendment_contract"]
        guarded = cleanup["guarded_branch_cleanup"]
        guarded_policy = " ".join(guarded["policy_required"]).casefold()
        self.assertIn("if a required guarded branch-deletion authorization is pending", guarded_policy)
        self.assertIn("without one-off owner approval", guarded_policy)
        self.assertIn("under a valid standing cleanup mandate", guarded_policy)
        self.assertIn("outside a valid standing cleanup mandate", guarded_policy)

        guarded_skills = {}
        for entry in guarded["skill_contracts"]:
            joined = " ".join(entry["required"]).casefold()
            guarded_skills[entry["path"]] = joined
            with self.subTest(cleanup_skill=entry["path"]):
                self.assertIn("outside a valid standing cleanup mandate", joined)
                self.assertIn("under a valid standing cleanup mandate", joined)
                self.assertIn("without one-off owner approval", joined)
                self.assertIn("imposed restriction", joined)
                self.assertIn("historical pin", joined)
        self.assertEqual(
            set(guarded_skills),
            {
                "skills/delegation-executor/SKILL.md",
                "skills/development-review/SKILL.md",
                "skills/development-orchestrator/SKILL.md",
            },
        )

        cleanup_named = []
        for entry in cleanup["skill_contracts"]:
            joined = " ".join(entry["required"]).casefold()
            if "outside a valid standing cleanup mandate" in joined:
                cleanup_named.append((entry["skill"], entry["heading"]))
                with self.subTest(cleanup_section=entry["skill"] + ":" + entry["heading"]):
                    self.assertIn("under a valid standing cleanup mandate", joined)
                    self.assertIn("without one-off owner approval", joined)
        self.assertEqual(
            set(cleanup_named),
            {
                ("delegation-executor", "Safe closeout"),
                ("development-review", "Close out an authorized change"),
                ("development-orchestrator", "Post-closeout issue discovery"),
            },
        )

        decisions = (ROOT / "docs" / "DECISIONS.md").read_text().casefold()
        for required in guarded["decision_required"]:
            with self.subTest(historical_decision=required):
                self.assertIn(required.casefold(), decisions)


if __name__ == "__main__":
    unittest.main()
