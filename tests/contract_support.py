"""Shared paths and historical task pins for retained workflow contracts."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS_ROOT = ROOT / "plugins" / "development-process" / "skills"
HISTORICAL_POLICY_REVISION = "93a86127a3721d6044f4a8e993a764731fbda4e5"
HISTORICAL_POLICY_REVISIONS = (
    "aa8dc7784641dd5416befdebc246ed081bfd7ade",
    HISTORICAL_POLICY_REVISION,
    "142422527de28b8e20dea1158d2f54d020dcdcd5",
    "9da7c0b9113da4c0aab172860bdc5d5c77cccf0d",
    "6fea1f50e0745c189685849f560f10a946e04091",
)


def current_path(path: str) -> Path:
    """Map historical Skill fixture paths to the canonical package; leave evidence in place."""
    if path.startswith("skills/") and path.endswith("/SKILL.md"):
        return SKILLS_ROOT / path.removeprefix("skills/")
    return ROOT / path
