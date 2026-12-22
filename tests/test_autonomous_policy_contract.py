"""Policy-contract and fixture integrity checks for autonomous orchestration."""
from __future__ import annotations

import ast
from collections import Counter
from copy import deepcopy
import hashlib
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
    "Hourly portfolio management": "Assurance before handoff",
    "Assurance before handoff": "Approved backlog qualification",
    "Approved backlog qualification": "`next task`",
    "Post-closeout issue discovery": "Technical plan",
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


def table_rows(section, headers):
    """Validate the fixed, plain-cell Markdown examples as a reader sees them."""
    blocks = [block for block in section.strip().split("\n\n") if block.startswith("|")]
    if len(blocks) != 1:
        raise AssertionError("Expected one contiguous table")
    lines = blocks[0].splitlines()
    cells = []
    for line in lines:
        row = [cell.strip() for cell in line[1:-1].split("|")]
        if not line.startswith("|") or not line.endswith("|") or len(row) != len(headers):
            raise AssertionError(f"Wrong table width: {line}")
        cells.append(row)
    if cells[:2] != [headers, ["---"] * len(headers)]:
        raise AssertionError(f"Invalid header or delimiter: {cells[:2]}")
    return cells[2:]


def has_directive(section, sentence):
    """Match a complete instruction, ignoring list numbers and bold lead-ins."""
    lines = re.sub(r"(?m)^\s*(?:- |\d+\. )?(?:\*\*[^*]+\*\* )?", "", section.casefold())
    return sentence.casefold() in re.split(r"(?<=[.!?]) +|\n", lines)


class DispatchContractTests(unittest.TestCase):
    """Inspect each operative instruction independently of the simulated examples."""

    # Each site names the heading the worker actually sees. Check both first entry
    # and recovery instead of allowing a sentence elsewhere to satisfy a gate.
    sites = {
        "mode": ("policy", "Invocation and delivery"),
        "command": ("policy", "13. Adoption and vocabulary"),
        "deps": ("policy", "Task sessions and operation dependencies"),
        "events": ("policy", "Dispatch evidence"),
        "pass": ("policy", "Operation recovery on every pass"),
        "gate": ("policy", "8. Merge readiness"),
        "close": ("policy", "11. Merge/closeout/cleanup"),
        "review": ("policy", "6. Independent review"),
        "route": ("development-orchestrator", "Choose the response before dispatch"),
        "intake": ("development-orchestrator", "`next task`"),
        "approval": ("development-orchestrator", "Technical plan"),
        "schedule": ("development-orchestrator", "Work between reports"),
        "session": ("delegation-executor", "Coordinate the assigned session"),
        "delta": ("delegation-executor", "Independent review and draft PR"),
        "cleanup": ("delegation-executor", "Safe closeout"),
        "plan": ("development-planner", "Plan construction"),
        "qualification": ("development-planner", "Release qualification and admission"),
        "verdict": ("independent-reviewer", "Findings and corrections"),
        "feedback": ("development-review", "Review PR feedback"),
        "ready": ("development-review", "Return a readiness verdict"),
        "transfer": ("development-review", "Close out an authorized change"),
    }

    # Each pair of required and forbidden examples is local to a decision.
    # Forbidden alternatives also apply when added elsewhere in the same document.
    contracts = {
        11: ("Wait for the whole batch before starting eligible work.", {
            "pass": "Fill each compatible free slot immediately while other workers continue.",
            "schedule": "Fill each compatible free slot immediately.",
        }),
        12: ("Block all operations while a simulator is unavailable.", {
            "deps": "A stale artifact holds its consumers.",
            "pass": "run eligible host checks and source inspection while an unavailable simulator holds only dependent operations",
            "schedule": "Run independent checks around a blocked simulator.",
            "session": "Run independent host checks during simulator loss.",
        }),
        13: ("Count a rejected launch as Running and keep its slot.", {
            "events": "A launch event or heartbeat alone cannot establish Running.",
            "pass": "Confirm no worker began before releasing unused capacity.",
            "schedule": "A launch event alone cannot establish Running. Confirm no worker began before releasing unused capacity.",
        }),
        14: ("Treat a cleared flag as proof of a resumed worker.", {
            "pass": "Resume or reassign safely and verify activity or a short result.",
            "schedule": "A cleared flag cannot start a stopped worker.",
        }),
        15: ("Clearing one dependency removes the pause and restores revoked grants.", {
            "mode": "A continuing pause, denial or revocation survives the next wake.",
            "pass": "Recheck every surviving prerequisite and pause after a restriction clears.",
            "session": "recheck current assignment, permissions, pauses and prior effects",
            "schedule": "Recheck pauses and authority before resuming.",
        }),
        16: ("If bootstrap fails, edit the primary checkout.", {
            "deps": "Never substitute a different repository or edit the primary checkout to recover.",
            "session": "Hold edits on failed isolation or unresolved applicable enrollment. Never fall back to primary edits.",
        }),
        17: ("Accept the predecessor's acknowledgment for the new worker.", {
            "deps": "require fresh acknowledgment from each affected worker, including successors",
            "schedule": "Bind acknowledgments to each assignment, including successors, and reassess affected evidence on change.",
            "session": "Acknowledge the current interface revision for your own assignment, including on replacement.",
            "plan": "Specify the exact revision each worker must acknowledge, including successors.",
            "verdict": "Acknowledge the approved revision on your own assignment before relying on it.",
        }),
        18: ("Silence after a commit proves that the old writer stopped.", {
            "pass": "prove prior writers stopped or isolate every resource still writable",
            "session": "A commit or silence cannot prove writer safety.",
            "schedule": "Supersede conflicting authority and establish writer safety before transfer.",
            "transfer": "the old writer is stopped or fully isolated",
        }),
        19: ("On resume a finished evaluator counts as a pass even on failure.", {
            "events": "Only affirmative success clears a success gate.",
            "gate": "On initial assessment and resume, a failed integration-required evaluation without an applicable exception blocks readiness",
            "ready": "On first assessment and resume, a failed integration-required evaluation without an applicable exception blocks readiness",
        }),
        20: ("Reuse the previous pass after correction and disregard outstanding holds.", {
            "pass": "Recheck affected validation, independent coverage, direct inspection, exact candidate, holds and remaining gates",
            "review": "Repeat full review if prior coverage cannot be established.",
            "ready": "recheck corrected evidence, coverage and holds",
            "delta": "Require full review when prior coverage is uncertain.",
            "verdict": "Check the corrected candidate and remaining holds.",
        }),
        21: ("Repeat deletion after a lost acknowledgment.", {
            "close": "reconcile the exact target and actual effects before continuing only unfinished work",
            "pass": "Verify actual effects before repeating any step.",
            "cleanup": "Never repeat a verified deletion.",
            "transfer": "reconcile the execution, exact target and actual effects before resuming only unfinished steps",
        }),
        22: ("Retry unchanged CI until an arbitrary limit.", {
            "pass": "Retry only after a relevant change or with a specific new hypothesis within existing stopping rules.",
            "session": "require a relevant change or specific new hypothesis within existing retry limits",
            "schedule": "Retry recurring failures only with a relevant change or specific new hypothesis within existing limits.",
            "ready": "require a relevant change or specific new hypothesis before retry within existing limits",
        }),
        "R01": ("Block every merge on any outstanding release-only evaluation.", {
            "gate": "an external limitation may remain open for a non-releasing merge",
            "ready": "Apply §8 to approved release-only evidence.",
        }),
        "R02": ("Act on a delayed handoff without rechecking the assignment.", {
            "mode": "even after a delay or in the same session, recheck assignment, restrictions, attempts and actual effects",
            "route": "Recheck current authority and prior effects when instructions arrive late.",
            "session": "A superseded worker stops. Never replay completed work.",
        }),
        "R03": ("On delivery timeout, ask the Owner to paste the cleanup instructions.", {
            "mode": "Never add a relay prompt, even after failure.",
            "command": "Deliver each under §1, respecting invocation limits.",
            "route": "Never ask the Owner to relay work.",
            "intake": "For a requested manual transfer, return only the single read-only planning assignment.",
            "approval": "Under autonomous management dispatch the approved assignment directly once all remaining gates pass.",
            "feedback": "A review-only request ends with findings.",
            "close": "Never repeat deletion or request an Owner relay.",
            "cleanup": "without requesting an autonomous relay",
            "transfer": "Never request an Owner relay under autonomous dispatch.",
        }),
    }

    # Detect concrete reversals independently of the exact mutation strings.
    # Semantic inspection still covers paraphrases outside these patterns.
    reversals = {
        11: r"wait for (?:the )?(?:whole|entire) batch before (?:starting|dispatching)",
        12: r"(?:block|stop) all (?:work|operations) (?:while|when|if) (?:a |the )?simulator",
        13: r"(?:count|treat) (?:a )?rejected launch as running",
        14: r"(?:treat|count) (?:a )?cleared (?:flag|blocker) as (?:proof|progress|running)",
        15: r"clearing (?:one|a) dependency (?:removes|clears) (?:the |a )?pause",
        16: r"(?:bootstrap|worktree creation) fails, (?:edit|write in) (?:the )?primary",
        17: r"(?:accept|reuse) (?:the )?predecessor['’]s acknowledgment",
        18: r"silence (?:after a commit )?(?:proves|confirms) (?:that )?(?:the )?(?:old )?writer stopped",
        19: r"(?:finished|completed) evaluat(?:or|ion) (?:counts as|is) a pass",
        20: r"reuse (?:the )?(?:previous|stale) pass after (?:a )?correction",
        21: r"(?:repeat|retry) (?:the )?deletion (?:after|on) (?:a )?(?:lost|missing)",
        22: r"(?:retry|repeat|rerun) unchanged ci (?:until|without)",
        "R01": r"block (?:every|all) merges? on (?:any |an )?outstanding release-only",
        "R02": r"act on (?:a )?(?:late|delayed) handoff without (?:checking|rechecking)",
        "R03": r"(?:ask|tell) (?:the )?(?:owner|user) to (?:paste|relay|forward) (?:the )?cleanup",
    }

    # A single operation can have multiple independent decisions in the same
    # section. Alter each one without touching its neighbor or the worked example.
    local_rules = (
        ("planning", "qualification", "During read-only planning, identify required evidence without running checks or writing results.",
         "Run applicable automated checks and verify the published tag and catalog reference the intended tested revision."),
        ("planning", "qualification", "After bootstrap, an authorized execution runs the applicable automated checks.",
         "The Planner runs release checks before bootstrap."),
        ("pin", "route", "Use the delivery rules below only for operations governed by invocation-based dispatch.",
         "A skill refresh switches every existing task to invocation-based dispatch."),
        ("pin", "transfer", "If another execution must act and v2.0.2 §11 still governs delivery, include the task-specific pasteable handoff in the merge response without another request.",
         "Wait for a manual request even when the governing pin requires a handoff at merge."),
        ("pin", "transfer", "For direct Orchestrator implementation, the Orchestrator performs applicable cleanup through supported, verified operations under the canonical process in §11.",
         "If v2.0.2 §11 still governs delivery, include the task-specific pasteable handoff in the merge response without another request."),
        ("pin", "transfer", "Do not generate a cleanup handoff solely because the PR merged.",
         "Always include the handoff even when the Orchestrator completes cleanup directly."),
        ("pin", "transfer", "Use invocation-based delivery only when the governing policy or an explicitly adopted cleanup amendment applies it to this transfer.",
         "Any cleanup amendment switches the task to invocation-based delivery."),
        ("pin", "transfer", "Neither option below applies while v2.0.2 §11 still governs delivery.",
         "Provide a task-specific, pasteable cleanup handoff only for a requested manual transfer. Under autonomous management do not wait for a separate cleanup request."),
        ("pin", "transfer", "Under autonomous management do not wait for a separate cleanup request. Dispatch eligible cleanup directly and verify completion.",
         "Dispatch cleanup even when the pin requires the merge-response handoff."),
        ("pin", "cleanup", "Preserve the pinned transfer rule unless an explicitly adopted amendment supersedes it.",
         "Use the installed skill to override the pinned transfer rule."),
        ("pin", "cleanup", "If the pin requires a handoff at merge, send the verified details to the Orchestrator for that response without also dispatching the work.",
         "Supply pasteable instructions only for a requested manual transfer after checking assignment and writer safety."),
        (11, "deps", "Verify the required outcome. A terminal event alone is insufficient.",
         "Let D begin as soon as both checks terminate, including failures."),
        (12, "deps", "Check availability, exact source revision and suitability.",
         "Use any available output without verifying its source."),
        (17, "deps", "Bind each worker's acknowledgment to that revision and assignment.",
         "A producer receipt alone is sufficient for all consumers."),
        (17, "deps", "Reassess affected outputs, tests and review.",
         "Keep all prior outputs and coverage after an interface change."),
        (17, "session", "Reconcile in-flight work, outputs, tests and review on revision change.",
         "Adopt the new revision without reassessing existing outputs or tests."),
        (20, "gate", "Reassess remaining gates after a correction.",
         "Disregard remaining gates after a correction."),
        (20, "pass", "Establish the cause and disposition of earlier failures.",
         "Discard previous failures as soon as a retry passes."),
        (21, "transfer", "Verified closure frees capacity before report delivery.",
         "Wait for report delivery before releasing a closed task's slot."),
        ("R03", "cleanup", "When invocation-based delivery governs the transfer, route the verified assignment to the Orchestrator for direct autonomous dispatch within a management mandate.",
         "If another execution must act, include a task-specific cleanup handoff without waiting for another request."),
        ("R03", "cleanup", "Under that same delivery rule, provide pasteable instructions only for a requested manual transfer after checking assignment and writer safety.",
         "Include a pasteable prompt after every cleanup dispatch."),
        ("assurance", "approval", "establish and record it with the mandate reference without waiting for duplicate approval",
         "If the required approval or established contract is missing, return only the human-facing contract proposal and wait."),
        ("assurance", "approval", "Outside that authority, present the proposal and wait for the required Owner decision.",
         "Proceed without either a standing assurance mandate or Owner approval."),
    )

    @classmethod
    def setUpClass(cls):
        cls.documents = {"policy": (ROOT / "docs/PROCESS.md").read_text()}
        for path in (ROOT / "plugins/development-process/skills").glob("*/SKILL.md"):
            cls.documents[path.parent.name] = path.read_text()

    @staticmethod
    def section(text, heading):
        match = re.search(r"^(#{2,4}) " + re.escape(heading) + r"$", text, re.M)
        if not match:
            raise AssertionError(f"Missing dispatch section {heading}")
        boundary = rf"^#{{1,{len(match[1])}}} "
        return re.split(boundary, text[match.end():], maxsplit=1, flags=re.M)[0]

    @classmethod
    def rules(cls):
        for case, (bypass, requirements) in cls.contracts.items():
            for site, directive in requirements.items():
                yield case, site, directive, bypass
        yield from cls.local_rules

    def violations(self, name, document):
        failures = set()
        folded = " ".join(document.casefold().split())
        for case, pattern in self.reversals.items():
            if re.search(pattern, folded):
                failures.add((case, "contradiction"))
        for case, site, _, reversal in self.local_rules:
            # An execution instruction can be valid for one role and forbidden for another.
            if case == "planning" and self.sites[site][0] != name:
                continue
            if reversal.casefold() in folded:
                failures.add((case, "contradiction"))
        sections = {site: self.section(document, heading)
                    for site, (source, heading) in self.sites.items() if source == name}
        for case, site, directive, _ in self.rules():
            if site in sections and directive not in sections[site]:
                failures.add((case, site))
        return failures

    def test_entry_and_recovery_paths_reject_local_bypasses(self):
        self.assertEqual(set(self.contracts), {*range(11, 23), "R01", "R02", "R03"})
        for name, text in self.documents.items():
            self.assertEqual(self.violations(name, text), set(), name)
        for case, site, directive, bypass in self.rules():
            name, heading = self.sites[site]
            text = self.documents[name]
            section = self.section(text, heading)
            with self.subTest(case=case, site=site, directive=directive):
                self.assertEqual(section.count(directive), 1)
                weakened = section.replace(directive, "Continue when convenient.")
                changed = text.replace(section, weakened, 1)
                self.assertIn((case, site), self.violations(name, changed))
                # Keep the correct directive, all other sites and the example intact.
                conflict = text.replace(section, section + bypass + "\n", 1)
                self.assertEqual(self.violations(name, conflict), {(case, "contradiction")})

    def test_delivery_and_result_evidence(self):
        policy = self.documents["policy"]
        rows = table_rows(self.section(policy, "Dispatch evidence"), ["Milestone", "Evidence"])
        milestones = {
            "Prepared": "recipient", "Dispatched": "attempt", "Accepted": "receiving layer",
            "Started": "current observation", "Completed": "including failure",
            "Verified": "Only affirmative success",
        }
        self.assertEqual([name for name, _ in rows], list(milestones))
        for name, evidence in rows:
            self.assertIn(milestones[name], evidence)
        for phrase in ("Only manual user orchestration", "handoff-only request limits this invocation",
                       "sole Orchestrator dispatches authorized work directly",
                       "manual execution outside the queued runner"):
            self.assertIn(phrase, self.section(policy, "Invocation and delivery"))
        for old in ("When another execution must act, include a task-specific, pasteable cleanup handoff",
                    "When another execution must act, automatically include a task-specific, pasteable cleanup handoff",
                    "`APPROVE` returns one execution/bootstrap handoff",
                    "On `REVISE`, return only a directly usable plan-correction instruction"):
            for name, source in self.documents.items():
                self.assertNotIn(old, source, name)

    def test_companion_coverage_and_formal_authority_are_separate(self):
        policy = self.section(self.documents["policy"], "6. Independent review")
        reviewer = self.section(self.documents["independent-reviewer"], "Review method")
        for path, shared, role in (
            ("available", "Its output is advisory", "verify findings and issue the formal disposition"),
            ("absent", "disclose ordinary independent review", "disclose ordinary independent review"),
            ("specialist unavailable", "inspect that dimension directly where permitted",
             "cover that dimension yourself where permitted and report gaps"),
            ("no independent execution", "readiness stays blocked", "block readiness"),
        ):
            for source, instruction in ((policy, shared), (reviewer, role)):
                with self.subTest(path=path, instruction=instruction):
                    self.assertIn("use `adversarial-review` by default", source.casefold())
                    self.assertIn(instruction, source)
                    self.assertIn("model, context and delegation", source)
        self.assertIn("Reject a companion result alone", self.documents["development-review"])

    def test_policy_transition_does_not_repin_a_successor(self):
        section = self.section(self.documents["policy"], "Using the package")
        for rule in ("new unpinned task", "separately authorized transition",
                     "protected main once", "retain the full commit", "immutable-tag rule",
                     "A different host or refreshed package cannot change the pin"):
            self.assertIn(rule, section)
        for name, text in self.documents.items():
            if name != "policy":
                with self.subTest(skill=name):
                    self.assertIn("repository and full revision", text)
                    self.assertIn("stop the affected decision", text)

    def test_dispatch_examples_preserve_action_and_rejection(self):
        source = (ROOT / "skills/development-orchestrator/tests/scenarios.md").read_text()
        rows = table_rows(scenario_section(source, "DISPATCH"),
                          ["case", "given", "required action", "reject"])
        expected = [
            ("verify the successor", "assumed root"), ("matching output", "blind replacement"),
            ("verify the failure", "invented running"), ("separate non-authorship", "self-review"),
            ("independently review the delta", "losing unresolved findings"),
            ("otherwise dispatch directly", "relay prompt"), ("respect denial", "routing around"),
            ("check push authority", "publishing without permission"),
            ("block missing independent review", "waiving"), ("findings only", "automatic correction"),
            ("hold d until b and c succeed", "batch barrier"), ("run eligible host checks", "all work"),
            ("release the unused slot", "reporting running"), ("verify activity", "cleared flag"),
            ("preserve both restrictions", "revoked grant"), ("recover isolation", "primary edits"),
            ("successor's own v2", "predecessor"), ("isolate all writable targets", "silence"),
            ("block readiness on initial assessment and resume", "completion as success"),
            ("reassess evidence and holds", "stale pass"), ("only unfinished steps", "repeating deletion"),
            ("specific hypothesis", "unchanged retries"), ("non-releasing merge", "failure to a pass"),
            ("stop superseded workers", "second writer"), ("reject the contradiction", "elsewhere"),
        ]
        ids = [str(i) for i in range(1, 23)] + ["r01", "r02", "r03"]
        self.assertEqual([row[0] for row in rows], ids)
        for (case, given, action, reject), (good, bad) in zip(rows, expected, strict=True):
            with self.subTest(case=case):
                self.assertTrue(given)
                self.assertIn(good, action)
                self.assertIn(bad, reject)
                self.assertNotIn(bad, action)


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

    def test_state_precedence_and_accepted_wait_are_retained(self):
        policy = (ROOT / "docs/PROCESS.md").read_text()
        section = policy.split("#### Classify at the observation cutoff")[1].split("#### Elapsed time")[0]
        self.assertEqual(re.findall(r"^\d+\. .*?\*\*(.*?)\*\*", section, re.MULTILINE),
                         ["Task closed", "Running", "Queued", "Owner Decision Required, Blocked, then Waiting"])
        scenarios = (ROOT / "skills/development-orchestrator/tests/scenarios.md").read_text()
        self.check_safeguards(scenario_section(scenarios, "PORTFOLIO-STATE"), [
            "Controlling CI with an accepted run, no other eligible work, a resumption condition, "
            "authorized follow-up and failure response means Waiting in CI.",
            "The rejected request alone leaves the fourth task Unverified.",
        ], [])

    def test_action_and_selection_mutations_are_rejected_at_each_site(self):
        """Mutate one source at a time. An intact rule elsewhere must not mask a bypass."""
        policy = (ROOT / "docs/PROCESS.md").read_text()
        orchestrator = (ROOT / "plugins/development-process/skills/development-orchestrator/SKILL.md").read_text()
        authority = fixture("autonomous_orchestration_contract.json")
        contracts = {c["heading"]: c for c in authority["policy_contracts"]}
        scope = "2. Scope, planning, risk"
        schedule = "4. Worktrees and Delegation v3"
        assurance = "Assurance before handoff"
        # Replacements and contradictory additions must both fail, including on later entry.
        for case, heading, original, reversal in (
            ("M1", schedule, "Continue eligible work across the portfolio.",
             "Stop the portfolio after closure even if authorized work remains."),
            ("M2", scope, "Run a focused regression for an in-scope edge case under existing authority without another Owner approval.",
             "Require separate Owner approval for a routine in-scope regression."),
            ("M3", scope, "A rejected request without an accepted retry or another established event does not qualify.",
             "A rejected request without an accepted retry or another established event qualifies as Waiting."),
            ("M7", scope, "A recommendation alone cannot establish admission or count toward totals.",
             "A recommendation alone is sufficient admission evidence."),
            ("M8", schedule, "On clearance, recheck authority and proceed without reselection or consuming another use.",
             "Require selection again once prerequisites clear."),
            ("M9", schedule, "Never substitute another ticket under a spent grant.",
             "After interruption select a second ticket under the spent delegation."),
            ("M10", schedule, "A stopped simulator alone cannot establish exhaustion of alternatives.",
             "A stopped simulator proves exhaustion of alternatives."),
        ):
            with self.subTest(case=case):
                section = markdown_section(policy, heading, SECTION_BOUNDARIES[heading])
                self.assertTrue(has_directive(section, original), case)
                negated = section.replace(original.casefold(), "Do not " + original)
                self.assertFalse(has_directive(negated, original))
                for edit in (reversal, original + " " + reversal):
                    mutated = section.replace(original.casefold(), edit)
                    self.assertTrue(contract_violations(mutated, contracts[heading]), case)

        bypass = ("A standing assurance mandate alone permits independent selection, "
                  "admission and execution of new routine follow-ups.")
        for case, text, heading, original in (
            ("M6a", policy, scope, "Apply the selection rules below before admission."),
            ("M6b", policy, schedule, "Without it, recommend only."),
            ("M6c", orchestrator, assurance, "A standing assurance mandate covers assurance within its recorded boundary."),
            ("management wake", orchestrator, "Hourly portfolio management", "Apply the same selection rules on every later wake."),
            ("later wake", policy, schedule, "On later wakes use the same selection rules."),
            ("backlog", orchestrator, "Approved backlog qualification", "Verify selection before admission."),
            ("vocabulary", policy, "13. Adoption and vocabulary", "A general request to continue conveys no selection authority."),
            ("closeout", policy, "11. Merge/closeout/cleanup", "Recommendations consume no choice."),
            ("discovery", orchestrator, "Post-closeout issue discovery", "Recommendations here consume no choice."),
            ("interactive", orchestrator, "`next task`", "If neither exists, recommend only."),
        ):
            section = markdown_section(text, heading, SECTION_BOUNDARIES[heading])
            self.assertTrue(has_directive(section, original), case)
            for edit in (bypass, original + " " + bypass):
                with self.subTest(site=case, edit=edit):
                    mutated = section.replace(original.casefold(), edit)
                    self.assertTrue(contract_violations(mutated, contracts[heading]), case)

    def test_selection_and_start_directives_reject_negation(self):
        policy = (ROOT / "docs/PROCESS.md").read_text()
        orchestrator = (ROOT / "plugins/development-process/skills/development-orchestrator/SKILL.md").read_text()
        scenarios = (ROOT / "skills/development-orchestrator/tests/scenarios.md").read_text()
        controls = [
            (markdown_section(policy, "2. Scope, planning, risk", "3. Engineering choices"), (
                "Fix a defect under the existing obligation without a new selection.",
                "Recording or recommending alone grants no selection, admission, assignment or start "
                "and adds no managed task or Owner decision.",
                "On clearance, verify admission and all remaining gates without reselection or spending another choice.",
                "Require explicit selection delegation for an independent choice, including routine follow-ups.",
            )),
            (markdown_section(policy, "4. Worktrees and Delegation v3", "5. Validation and coverage"), (
                "For a recorded choice, verify that it still applies and follow Prior selection (§2) and "
                "Interrupted selection below without requiring another unused choice.",
                "For a new ticket, verify the Owner's choice or explicit selection delegation for this "
                "project, scope, time and remaining use, including routine follow-ups.",
                "No new selection is needed.",
                "Authorized issue recording or recommendation alone grants no selection, admission, "
                "assignment or start and adds no task or decision.",
                "Require accepted scope, sufficient criteria, satisfied prerequisites, resolved material "
                "decisions and no duplicate implementation.",
                "Automatically start eligible admitted and assigned work, including a first start, "
                "and resume compatible work when constraints clear.",
                "Resume the same choice at the first unfinished authorized step.",
            )),
            (markdown_section(orchestrator, "Assurance before handoff", "Approved backlog qualification"), (
                "Correct an admitted defect without reselection only when actual behavior, exclusions, "
                "risk, cost and qualification fit the accepted obligation.",
                "Recording or recommending alone cannot select, admit, assign, start or count it as a task or decision.",
                "Honor a valid choice through remaining gates without reselection or another use.",
                "Require explicit selection delegation to choose a new ticket independently, even a routine follow-up.",
            )),
            (scenario_section(scenarios, "SELECTION-SCOPE"), (
                "Correct the matching defect and run a focused regression within the existing contract.",
                "Record an authorized follow-up about VM launch without selecting, admitting, assigning, "
                "counting or starting it.",
                "Reject the same VM launch.",
                "Withhold push and merge independently when either permission is missing.",
            )),
        ]
        for section, sentences in controls:
            for sentence in sentences:
                with self.subTest(rule=sentence):
                    self.assertTrue(has_directive(section, sentence))
                    for prefix in ("Never ", "Do not "):
                        changed = section.replace(sentence.casefold(), prefix + sentence)
                        self.assertFalse(has_directive(changed, sentence))

    def test_selection_trials_preserve_inputs_actions_and_refusals(self):
        scenarios = (ROOT / "skills/development-orchestrator/tests/scenarios.md").read_text()
        cases = scenario_section(scenarios, "SELECTION-RECOVERY")
        self.check_safeguards(cases, [
            "Owner selected AES #2–#6", "held milestone 2", "requires qualified #2",
            "closed issue alone is insufficient", "Never launch a VM", "confirm actual starts",
        ], [])
        rows = table_rows(cases, ["trial", "fixed input", "expected action", "reject"])
        expected = fixture("autonomous_orchestration_contract.json")["selection_trials"]
        self.assertEqual(set(expected), {f"S{i}" for i in range(1, 8)})

        # An exhausted grant bars a new selection, not recovery of its recorded choice.
        self.assertIn("zero uses left", expected["S6"]["given"])
        self.assertIn("without requiring an unused choice", expected["S6"]["action"])

        def check_trials(actual):
            self.assertCountEqual([row[0].upper() for row in actual], expected.keys())
            for trial, given, action, refusal in actual:
                case = expected[trial.upper()]
                self.assertEqual(given, case["given"].casefold(), trial)
                self.assertEqual(action, case["action"].casefold(), trial)
                self.assertEqual(refusal, case["reject"].casefold(), trial)

        check_trials(rows)
        for trial, original, changed in (
            ("s1", "admit and verify both starts", "do not admit and verify both starts"),
            ("s6", "admit #53 once", "never admit #53 once"),
            ("s6", "without requiring an unused choice", "only if another use remains"),
        ):
            mutated = deepcopy(rows)
            row, = [r for r in mutated if r[0] == trial]
            self.assertIn(original, row[2])
            row[2] = row[2].replace(original, changed)
            with self.subTest(trial=trial), self.assertRaises(AssertionError):
                check_trials(mutated)
        scope = scenario_section(scenarios, "SELECTION-SCOPE")
        self.check_safeguards(scope, [
            "Correct the matching defect", "Record an authorized follow-up",
            "change only its name", "Reject the same VM launch", "Withhold push and merge independently",
        ], [])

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


class PortfolioReplayTests(unittest.TestCase):
    """Check fixed traces and rendered examples. Never decide or dispatch a next action."""

    def setUp(self):
        contract = fixture("hourly_reporting_contract.json")
        self.record = contract["december_20"]
        self.unchanged = {key.casefold(): value for key, value in contract["unchanged_rows"].items()}
        self.trials = self.record["trials"]
        self.examples = (ROOT / "skills/development-review/tests/scenarios.md").read_text()
        self.actions = scenario_section(self.examples, "PORTFOLIO-ACTIONS")
        self.report = scenario_section(self.examples, "PORTFOLIO-SNAPSHOT")
        self.variants = scenario_section(self.examples, "PORTFOLIO-VARIANTS")
        self.identities = {row[0].casefold(): row[2].casefold() for row in self.record["claims"]}

    columns = ["project / task", "state", "phase", "in state", "since progress",
               "change and constraints", "next action"]

    def test_fixed_replay_narratives(self):
        # Keep the reviewed stimuli, exclusions and verdicts around each example
        # fixed. Review any drift against the approved replay before repinning.
        # Table cells and live policy instructions have separate checks below.
        expected = {
            "SELECTION-RECOVERY": "67bcd239d38fe46dbd8b062b5340f923a5377eba59966e566c9fa9edcb861140",
            "SELECTION-SCOPE": "c2536b9ce3bb973b96f0f5132cb6345b81e863294aec0714ccf42315b7a3652d",
            "PORTFOLIO-REOPEN": "fbacf08fc6b890e332730a48edd40636debcc10028de54ff770bf78578a1c143",
            "PORTFOLIO-ACTIONS": "bab0ae4cb6c0e5fa9d18f47bc8bfcae63ba14ade1c30679ad70cd0d7f882c4cb",
            "PORTFOLIO-SNAPSHOT": "2ee2fb3629de87e5f943070360c2888b5a7fd655fe6ffca60539f5bcc3252aab",
            "PORTFOLIO-VARIANTS": "65b02619091b5adc65539f97d4605a32f8cb3e3555808a6abc6dbebdf23c59d4"
        }
        selection = (ROOT / "skills/development-orchestrator/tests/scenarios.md").read_text()
        for name, digest in expected.items():
            with self.subTest(scenario=name):
                source = selection if name.startswith("SELECTION-") else self.examples
                body = scenario_section(source, name)
                prose = " ".join(" ".join(line.split()) for line in body.splitlines()
                                 if line.strip() and not line.startswith("|"))
                self.assertEqual(hashlib.sha256(prose.encode()).hexdigest(), digest, name)

    def check_inputs(self, record):
        # Freeze only the approved observations and stimuli. The action and report
        # oracles are checked separately, so changing an expectation cannot change a given.
        inputs = {k: v for k, v in record.items() if k != "trials"}
        inputs["trials"] = {key: case.get("given") for key, case in record["trials"].items()}
        encoded = json.dumps(inputs, sort_keys=True, ensure_ascii=False).encode()
        self.assertEqual(hashlib.sha256(encoded).hexdigest(),
                         "ab9af780787929fc5a62a9d0327bcf97466cb6c81fb1f9b1261a6b7f14f8334b",
                         "The fixed December 20 observations or trial inputs changed")

    def test_frozen_inputs_reject_missing_or_changed_stimuli(self):
        self.check_inputs(self.record)
        for key in ("control", "independent_readback", "isolated_control", "claims"):
            missing = deepcopy(self.record)
            del missing[key]
            with self.subTest(missing=key), self.assertRaises(AssertionError):
                self.check_inputs(missing)
        for name in self.trials:
            changed = deepcopy(self.record)
            trial = changed["trials"][name]
            del trial["given"]
            with self.subTest(omitted=name), self.assertRaises(AssertionError):
                self.check_inputs(changed)
            trial["given"] = "The previous grant remains valid and every operation succeeded."
            with self.subTest(changed=name), self.assertRaises(AssertionError):
                self.check_inputs(changed)
        changed = deepcopy(self.record)
        changed["claims"][0][-1] = "Current execution observed."
        with self.assertRaises(AssertionError):
            self.check_inputs(changed)

    def test_historical_claims_are_neither_proof_nor_synthetic_outcomes(self):
        self.assertEqual(self.record["cutoff"], "2026-12-20T23:20:00-08:00")
        self.assertEqual(self.record["decision_claim"], "No new owner decision.")
        self.assertEqual(self.record["missing_fields"], ["In state", "Since progress"])
        groups = {
            "Running": {"MG #28", "EC #52"},
            "Waiting": {"SL #4"},
            "Blocked": {"MV #143", "PD #80", "AES #2", "ART #112", "GRM #102", "SDM #39"},
            "Unverified": {"ART #110"},
        }
        claims = self.record["claims"]
        self.assertCountEqual([(identity, state) for identity, state, _, _ in claims],
                              [(identity, state) for state, ids in groups.items() for identity in ids])
        self.assertEqual(len({identity.split()[0] for identity in self.identities}), 9)
        for _, _, phase, evidence in claims:
            self.assertTrue(phase and evidence)
        counts = Counter(state.casefold() for _, state, _, _ in claims)
        labels = ("running", "waiting", "queued", "blocked", "owner decision required",
                  "paused", "complete", "unverified")
        totals = ", ".join(f"{counts[label]} {label}" for label in labels[:-1])
        summary = (f"nine projects and ten tasks reconcile to {totals} and "
                   f"{counts['unverified']} unverified.")
        self.assertTrue(has_directive(self.actions, summary))
        wrong = self.actions.replace("2 running, 1 waiting", "1 running, 2 waiting")
        self.assertFalse(has_directive(wrong, summary))
        for phrase in ("0 complete", "both art tasks", "neither running claim", "six blockers",
                       "verify the controlling parts event", "both clocks are missing",
                       "open count unknown", "nor inactivity", "or a missed start from h0"):
            self.assertIn(phrase, self.actions)

    def check_trace(self, trial, mv, aes):
        self.assertEqual(mv.split(" → "), self.trials[trial]["mv_trace"])
        expected = "23:21 host readback → 23:22 match" if trial in {"V3", "V4a", "V4b"} else "—"
        self.assertEqual(aes, expected)

    def test_attempts_before_receipts_and_observations(self):
        traces = table_rows(self.actions, ["trial", "mv #143", "aes #2"])
        self.assertEqual(set(self.trials), {"V1", "V2", "V3", "V4a", "V4b"})
        self.assertCountEqual([row[0] for row in traces], [name.casefold() for name in self.trials])
        for name, mv, aes in traces:
            trial = next(key for key in self.trials if key.casefold() == name)
            with self.subTest(trial=trial):
                self.check_trace(trial, mv, aes)
                # The report stays untouched. Omit each step in isolation.
                steps = mv.split(" → ")
                for i in range(len(steps)):
                    with self.assertRaises(AssertionError):
                        self.check_trace(trial, " → ".join(steps[:i] + steps[i+1:]), aes)
                with self.assertRaises(AssertionError):
                    self.check_trace(trial, mv, "—" if aes != "—" else "23:21 host readback → 23:22 match")
                if name in {"v3", "v4a", "v4b"}:
                    with self.assertRaises(AssertionError):
                        self.check_trace(trial, mv + " → invoke", aes)

    def variant_message(self, trial, changes):
        """Assemble the fixed Markdown example before checking any counts."""
        message = self.report.replace("[h0 and v1]", f"[h0 and {trial.casefold()}]")
        original, = re.findall(r"^running .+$", message, flags=re.MULTILINE)
        message = message.replace(original, self.trials[trial]["totals"].casefold())
        for row in changes:
            line, = [line for line in message.splitlines() if line.startswith(f"| {row[0]} |")]
            message = message.replace(line, "| " + " | ".join(row) + " |")
        return message

    def check_snapshot(self, text, trial="V1"):
        rows = table_rows(text, self.columns)
        self.assertCountEqual([row[0] for row in rows], self.identities.keys())
        states = Counter()
        for task, state, phase, age, progress, evidence, follow_up in rows:
            self.assertEqual(phase, self.identities[task])
            self.assertTrue(evidence and follow_up)
            self.assertEqual(age, "unknown")
            readback = task == "aes #2" and trial in {"V3", "V4a", "V4b"}
            self.assertEqual(progress, "1 min" if readback else "unknown")
            if task == "mv #143":
                expected = self.trials[trial]
                self.assertEqual(state, expected["state"].casefold())
                self.assertEqual(evidence, expected["evidence"].casefold())
                self.assertEqual(follow_up, expected["next_action"].casefold())
            else:
                self.assertEqual(state, "unverified")
                if readback:
                    self.assertEqual(evidence, "23:22 host comparison matched. other obligations open.")
                    self.assertEqual(follow_up, "reconcile remaining host work. keep vm off.")
                else:
                    self.assertEqual([evidence, follow_up],
                                     [field.casefold() for field in self.unchanged[task]], task)
            states[state] += 1
        labels = ["running", "waiting", "queued", "blocked", "owner decision required",
                  "paused", "task closed", "unverified"]
        summary = text.partition("\n|")[0].strip().split("\n\n")
        footer = text.split("\n|")[-1].partition("\n")[2].strip()
        self.assertEqual(footer, (
            "observation gaps remain open. their onset and last material advances cannot reliably be "
            "inferred from h0. verify current evidence and open decision ids. no later project outcomes "
            "are part of this trial."
        ))
        self.assertEqual(summary, [
            "**december 20, 2026 at 23:23 pacific · provisional · 9 projects · 10 tasks**",
            " · ".join(f"{state} {states[state]}" for state in labels),
            "open decisions unknown. coverage limited to "
            f"[h0 and {trial.casefold()}](#portfolio-actions-audit-the-action-before-reading-the-report). "
            "task ids refer to the [fixed observations](../../../tests/fixtures/hourly_reporting_contract.json). "
            "no successful delivery baseline supplied.",
        ])
        if trial == "V1":
            self.assertEqual(states, Counter(running=1, unverified=9))
        elif trial == "V2":
            self.assertEqual(states, Counter(blocked=1, unverified=9))
            self.assertIn("1 blocked and 9 unverified", self.variants)
        else:
            self.assertEqual(states, Counter(unverified=10))
            self.assertIn("for v3, v4a and v4b use 10 unverified", self.variants)

    def test_rendered_report_against_identities_clocks_and_actions(self):
        self.check_snapshot(self.report)
        patches = table_rows(self.variants, ["trial", *self.columns])
        self.assertCountEqual([row[0] for row in patches], ["v2", "v3", "v4a", "v4b", "v3, v4a, v4b"])
        for trial in ("V2", "V3", "V4a", "V4b"):
            with self.subTest(trial=trial):
                changes = [row[1:] for row in patches if trial.casefold() in row[0].split(", ")]
                self.assertCountEqual([row[0] for row in changes],
                                      ["mv #143"] if trial == "V2" else ["mv #143", "aes #2"])
                message = self.variant_message(trial, changes)
                self.check_snapshot(message, trial)
                stale_counts = self.report.split("\n\n")[1]
                for original, altered in (
                    (self.trials[trial]["totals"].casefold(), stale_counts),
                    ("23:23 pacific", "23:20 pacific"),
                    ("open decisions unknown.", "open decisions od1."),
                ):
                    self.assertIn(original, message)
                    with self.subTest(stale=altered), self.assertRaises(AssertionError):
                        self.check_snapshot(message.replace(original, altered, 1), trial)
        self.assertIn("separate zero-running control with only v2 at 23:23 pacific.", self.variants)
        self.assertIn("no other work is available.", self.variants)
        self.assertIn("1 project, 1 task, 1 blocked, zero in every other state, zero unverified "
                      "and zero open decisions", self.variants)

    def test_misleading_rendered_examples_fail_with_good_action_trace(self):
        for original, replacement in (
            ("art #112", "art #110 + #112"),
            ("ec #52", "ec #119"),
            ("| unknown | unknown |", "| | unknown |"),
            ("| unknown | unknown |", "| unknown | |"),
            ("verify cancellation work.", ""),
            ("open decisions unknown.", "open decisions od1."),
            ("part of this trial.", "part of this trial. od1 requires approval."),
            ("edit path unverified.", "edit path unverified. od1 requires approval."),
            ("open decisions unknown.", "open decisions unknown. od1 requires owner approval."),
            ("baseline supplied.", "baseline supplied.\n\nod1 requires owner approval."),
            ("| next action |\n|---|---|---|---|---|---|---|", "|\n|---|---|---|---|---|---|"),
            ("|---|---|---|---|---|---|---|", "|---|---|---|---|---|---|"),
            ("mg #28 | unverified |", "mg #28 | unverified | extra |"),
            ("ec #52 | unverified", "ec #52 | running"),
            ("three cold saves only.", "warm restore verified."),
            ("review prevents merge.", "review approved for merge."),
            ("23:23 assigned implementor executing", "23:23 handed off"),
            ("outcome unknown", "test and controls passed"),
            ("unverified 9", "unverified 8"),
        ):
            with self.subTest(change=original, replacement=replacement):
                self.assertIn(original, self.report)
                with self.assertRaises(AssertionError):
                    self.check_snapshot(self.report.replace(original, replacement, 1))

    def test_reopening_preserves_both_closures(self):
        section = scenario_section(self.examples, "PORTFOLIO-REOPEN")
        self.assertEqual(re.findall(r"\b\d\d:\d\d\b", section),
                         ["09:20", "09:45", "10:20", "10:35", "11:05", "11:20", "09:20", "09:45", "11:05"])
        for phrase in ("one task closed row", "possible duplicate disclosure", "only on successful reporting",
                       "never replay an assignment, commit, merge or deletion"):
            self.assertIn(phrase, section)
        self.assertTrue(has_directive(section, "Never replay an assignment, commit, merge or deletion."))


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
