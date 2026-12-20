#!/usr/bin/env python3
"""Prepare and qualify immutable native Skill releases with GitHub's own APIs."""
from __future__ import annotations

import argparse
import base64
import binascii
from dataclasses import dataclass
from datetime import datetime, timezone
import fnmatch
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from typing import Any, Callable, Iterable
from urllib.parse import quote


OWNER_ID = 327737
PACKAGE = "plugins/development-process"
CATALOG = ".agents/plugins/marketplace.json"
CLAUDE_CATALOG = ".claude-plugin/marketplace.json"
LEGACY_SKILLS = (
    "development-orchestrator",
    "development-review",
    "delegation-executor",
)
SKILLS = LEGACY_SKILLS + (
    "development-planner",
    "independent-reviewer",
)
LEGACY_INVENTORY = "three-v1"
CURRENT_INVENTORY = "five-v2"
INVENTORY_CONTRACTS = {
    LEGACY_INVENTORY: LEGACY_SKILLS,
    CURRENT_INVENTORY: SKILLS,
}
INVENTORY_DECLARATION = "Skill inventory contract: "


def inventory_skills(inventory: str) -> tuple[str, ...]:
    try:
        return INVENTORY_CONTRACTS[inventory]
    except KeyError as error:
        raise ReleaseError(f"Unsupported Skill inventory contract: {inventory!r}") from error


def metadata_paths(inventory: str) -> tuple[str, ...]:
    return (f"{PACKAGE}/plugin.json",) + tuple(
        f"{PACKAGE}/skills/{name}/SKILL.md" for name in inventory_skills(inventory)
    )


def package_paths(inventory: str) -> set[str]:
    paths = {f"{PACKAGE}/plugin.json"}
    for name in inventory_skills(inventory):
        paths.add(f"{PACKAGE}/skills/{name}/SKILL.md")
        paths.add(f"{PACKAGE}/skills/{name}/agents/openai.yaml")
    return paths


METADATA_PATHS = metadata_paths(CURRENT_INVENTORY)
FINAL_VERSION = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
SHA = re.compile(r"^[0-9a-f]{40}$")
ATTESTATION_AVAILABILITY_BUDGET = 5 * 60
ATTESTATION_RETRY_INTERVAL = 10
NATIVE_VERIFY_COMMAND_TIMEOUT = 90
RECORD_MARKERS = {
    "v1": ("<!-- native-skill-release-record-v1", "native-skill-release-record-v1 -->"),
    "v2": ("<!-- native-skill-release-record-v2", "native-skill-release-record-v2 -->"),
}
RECORD_START, RECORD_END = RECORD_MARKERS["v1"]
RECORD_MARKER_PREFIX = "native-skill-release-record-"
PRODUCTION_PENDING = "production-pending"
PRODUCTION_HOSTS = ("ChatGPT Workspace", "Codex")
COMPATIBILITY_DISPOSITION = "reused Issue #56 and #59; no affected host contract changed"


class ReleaseError(RuntimeError):
    """A release operation cannot safely continue from the observed state."""


class GitHubAPIError(ReleaseError):
    """Report the failed operation without echoing CLI output or request data."""

    def __init__(self, method: str, path: str, token: str, status: int | None):
        self.status = status
        role = "App installation" if token == "app" else "GITHUB_TOKEN"
        endpoint = path.partition("?")[0].partition("#")[0]
        if not re.fullmatch(r"/[A-Za-z0-9_./-]+", endpoint) or any(
            os.environ.get(key) and os.environ[key] in endpoint
            for key in ("APP_TOKEN", "GITHUB_TOKEN", "GH_TOKEN")
        ):
            endpoint = "[redacted]"
        verb = method if method in {"GET", "POST", "PATCH", "PUT", "DELETE"} else "unknown"
        super().__init__(f"GitHub API {verb} {endpoint} (HTTP {status or 'unknown'}, role={role})")


@dataclass(frozen=True, order=True)
class Version:
    """A final semantic version used by the portable plugin package."""

    major: int
    minor: int
    patch: int

    @classmethod
    def parse(cls, value: str) -> "Version":
        match = FINAL_VERSION.fullmatch(value)
        if not match:
            raise ReleaseError(f"Expected a final SemVer value, received {value!r}")
        return cls(*(int(part) for part in match.groups()))

    @classmethod
    def from_tag(cls, tag: str) -> "Version | None":
        if not tag.startswith("v"):
            return None
        try:
            return cls.parse(tag[1:])
        except ReleaseError:
            return None

    def __str__(self) -> str:
        return f"{self.major}.{self.minor}.{self.patch}"


@dataclass(frozen=True)
class PreparedRevision:
    """The source, release candidate, protected base, bridge, and inventories."""

    source_sha: str
    source_tree: str
    candidate_sha: str
    candidate_tree: str
    bridge_sha: str
    bridge_tree: str
    base_sha: str
    base_tree: str
    previous_tag: str | None
    source_inventory: str | None = None
    base_inventory: str | None = None


class CommandRunner:
    """Run GitHub CLI and Git commands without exposing credentials in arguments."""

    def run(
        self,
        command: list[str],
        *,
        cwd: Path | None = None,
        env: dict[str, str] | None = None,
        input_data: str | bytes | None = None,
        check: bool = True,
        timeout: float | None = None,
    ) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            command,
            cwd=cwd,
            env=env,
            input=input_data,
            text=isinstance(input_data, str) or input_data is None,
            capture_output=True,
            check=False,
            timeout=timeout,
        )
        if check and result.returncode:
            detail = result.stderr.strip() or result.stdout.strip()
            raise ReleaseError(f"Command failed ({result.returncode}): {command[0]}: {detail}")
        return result


class GitRepository:
    """Read trusted Git history and construct metadata-only commits."""

    def __init__(self, root: Path, runner: CommandRunner | None = None):
        self.root = root
        self.runner = runner or CommandRunner()

    def run(self, *args: str, input_data: str | bytes | None = None,
            env: dict[str, str] | None = None, check: bool = True) -> str:
        command_env = os.environ.copy()
        if env:
            command_env.update(env)
        result = self.runner.run(
            ["git", *args], cwd=self.root, env=command_env,
            input_data=input_data, check=check,
        )
        return result.stdout.strip()

    def resolve(self, reference: str) -> str:
        if not reference or reference.startswith("-") or "\x00" in reference:
            raise ReleaseError("Source reference is empty or malformed")
        result = self.run("rev-parse", "--verify", "--end-of-options",
                          f"{reference}^{{commit}}", check=False)
        if not SHA.fullmatch(result):
            raise ReleaseError(f"Source reference does not resolve to a full commit: {reference!r}")
        return result

    def tree(self, commit: str) -> str:
        return self.run("rev-parse", "--verify", f"{commit}^{{tree}}")

    def first_parent_contains(self, commit: str, head: str) -> bool:
        chain = self.run("rev-list", "--first-parent", head).splitlines()
        return commit in chain

    def is_ancestor(self, ancestor: str, descendant: str) -> bool:
        return self.runner.run(
            ["git", "merge-base", "--is-ancestor", ancestor, descendant],
            cwd=self.root, check=False,
        ).returncode == 0

    def parents(self, commit: str) -> list[str]:
        line = self.run("rev-list", "--parents", "-n", "1", commit)
        return line.split()[1:]

    def show(self, commit: str, path: str) -> bytes:
        result = self.runner.run(
            ["git", "show", f"{commit}:{path}"], cwd=self.root,
        )
        return result.stdout.encode("utf-8")

    def blob_sha(self, commit: str, path: str) -> str:
        return self.run("rev-parse", "--verify", f"{commit}:{path}")

    def tags(self) -> list[tuple[str, str]]:
        lines = self.run("for-each-ref", "--format=%(refname:strip=2)", "refs/tags").splitlines()
        return [(tag, self.resolve(f"refs/tags/{tag}")) for tag in lines if tag]

    def write_tree(self, base: str, files: dict[str, bytes]) -> str:
        with tempfile.TemporaryDirectory(prefix="native-skill-release-index-") as directory:
            index = Path(directory) / "index"
            env = {"GIT_INDEX_FILE": str(index)}
            self.run("read-tree", base, env=env)
            for path, content in sorted(files.items()):
                blob = self.runner.run(
                    ["git", "hash-object", "-w", "--stdin"], cwd=self.root,
                    input_data=content.decode("utf-8"),
                ).stdout.strip()
                self.run("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
            return self.run("write-tree", env=env)

    def commit_tree(self, tree: str, parents: Iterable[str], message: str) -> str:
        command = ["git", "commit-tree", tree]
        for parent in parents:
            command.extend(["-p", parent])
        command.extend(["-m", message])
        env = os.environ.copy()
        env.update({
            "GIT_AUTHOR_NAME": "github-actions[bot]",
            "GIT_AUTHOR_EMAIL": "41898282+github-actions[bot]@users.noreply.github.com",
            "GIT_COMMITTER_NAME": "github-actions[bot]",
            "GIT_COMMITTER_EMAIL": "41898282+github-actions[bot]@users.noreply.github.com",
        })
        return self.runner.run(command, cwd=self.root, env=env).stdout.strip()


def _decode_json(data: bytes, description: str, *, unique_keys: bool = False) -> dict[str, Any]:
    def unique_object(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ReleaseError(f"{description} contains duplicate JSON fields")
            value[key] = item
        return value

    try:
        parsed = json.loads(
            data, object_pairs_hook=unique_object if unique_keys else None,
        )
    except ReleaseError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ReleaseError(f"{description} is not valid JSON") from error
    if not isinstance(parsed, dict):
        raise ReleaseError(f"{description} must be a JSON object")
    return parsed


def declared_inventory(git: GitRepository, revision: str) -> str:
    """Read the declared inventory contract without treating files as authority."""
    text = git.show(revision, "docs/PROCESS.md").decode("utf-8")
    matches = re.findall(r"(?m)^" + re.escape(INVENTORY_DECLARATION) + r"(\S+)\s*$", text)
    if not matches:
        return LEGACY_INVENTORY
    if len(matches) != 1 or matches[0] not in INVENTORY_CONTRACTS:
        raise ReleaseError("Missing or ambiguous Skill inventory declaration")
    return matches[0]


def validate_inventory(git: GitRepository, revision: str, inventory: str) -> dict[str, str | None]:
    """Validate the exact package contract declared for a revision."""
    inventory_skills(inventory)
    if declared_inventory(git, revision) != inventory:
        raise ReleaseError("Revision does not declare the required Skill inventory")
    entries = git.run("ls-tree", "-r", revision, "--", PACKAGE).splitlines()
    observed: set[str] = set()
    for line in entries:
        metadata, _, path = line.partition("\t")
        if not metadata.startswith("100644 blob ") or not path:
            raise ReleaseError("Unexpected candidate package entry or file mode")
        observed.add(path)
    if observed != package_paths(inventory):
        raise ReleaseError("Candidate package contents do not match the approved inventory")
    for name in inventory_skills(inventory):
        path = f"{PACKAGE}/skills/{name}/SKILL.md"
        text = git.show(revision, path).decode("utf-8")
        frontmatter = text.split("---", 2)
        if len(frontmatter) < 3 or not re.search(r"(?m)^name: " + re.escape(name) + r"$", frontmatter[1]):
            raise ReleaseError(f"Skill identity does not match its approved inventory: {name}")
        if not git.show(revision, f"{PACKAGE}/skills/{name}/agents/openai.yaml").strip():
            raise ReleaseError(f"Missing Skill presentation metadata: {name}")
    for document in ("docs/PROCESS.md", "docs/skill-releases.md"):
        if not git.show(revision, document).strip():
            raise ReleaseError("Missing candidate policy or release guide")
    threat_model_blob = None
    if inventory == CURRENT_INVENTORY:
        entries = git.run("ls-tree", revision, "--", "docs/THREAT_MODEL.md").splitlines()
        if len(entries) != 1:
            raise ReleaseError("Missing candidate universal threat model")
        metadata, _, path = entries[0].partition("\t")
        fields = metadata.split()
        if (path != "docs/THREAT_MODEL.md" or len(fields) != 3
                or fields[0] != "100644" or fields[1] != "blob"):
            raise ReleaseError("Universal threat model must be a regular file")
        threat_model_blob = fields[2]
        if threat_model_blob != git.blob_sha(revision, "docs/THREAT_MODEL.md"):
            raise ReleaseError("Universal threat model blob changed after lookup")
        if not git.show(revision, "docs/THREAT_MODEL.md").strip():
            raise ReleaseError("Missing candidate universal threat model")
    return {"inventory": inventory, "threat_model_blob": threat_model_blob}


def _active_links(text, repository, version, replacement=None, inventory=CURRENT_INVENTORY):
    """Only rewrite active policy and operations links. Preserve historical examples."""
    prefix = f"https://github.com/{repository}/blob/v"
    lines = text.splitlines(keepends=True)
    documents = [
        ("PROCESS.md", ("Canonical policy: ", "Policy: ", prefix), 1),
        ("skill-releases.md", ("Release validation is separate", "Release qualification is separate",
                                "Successful release qualification", "Release guide: ", prefix), 2),
    ]
    if inventory == CURRENT_INVENTORY:
        documents.append(("THREAT_MODEL.md", ("Threat model: ", prefix), 1))
    for document, starts, limit in documents:
        expected = f"{prefix}{version}/docs/{document}"
        escaped = re.escape(expected)
        markdown_link = re.compile(r"\]\(" + escaped + r"\)")
        standalone_link = re.compile(
            r"(?<!\S)" + escaped + r"(?=$|[\s,;)]|\.(?=\s|$))"
        )
        active = [i for i, line in enumerate(lines) if line.startswith(starts)
                  and (document in line or (document == "skill-releases.md"
                                            and line.startswith("Successful release qualification")))]
        if not active or len(active) > limit:
            raise ReleaseError(f"Missing or ambiguous active {document} reference")
        for i in active:
            matches = [*markdown_link.finditer(lines[i]), *standalone_link.finditer(lines[i])]
            if len(matches) != 1 or lines[i].count(expected) != 1:
                raise ReleaseError(f"Wrong active {document} reference")
            if replacement:
                lines[i] = lines[i].replace(expected, f"{prefix}{replacement}/docs/{document}")
    return "".join(lines)


def update_package_metadata(
    files: dict[str, bytes], version: Version, repository: str,
    inventory: str = CURRENT_INVENTORY,
) -> dict[str, bytes]:
    """Change only the manifest version and applicable Skill release references."""
    manifest_path = f"{PACKAGE}/plugin.json"
    if manifest_path not in files:
        raise ReleaseError(f"Source is missing {manifest_path}")
    manifest = _decode_json(files[manifest_path], "Plugin manifest")
    old_version = manifest.get("version")
    if manifest.get("name") != "development-process" or not isinstance(old_version, str):
        raise ReleaseError("Plugin manifest identity or version is invalid")
    Version.parse(old_version)
    manifest_text = files[manifest_path].decode("utf-8")
    old_field = re.compile(r'(?m)^(\s*"version"\s*:\s*)"' + re.escape(old_version) + r'"(\s*,?)$')
    manifest_text, replacements = old_field.subn(r'\g<1>"' + str(version) + r'"\2', manifest_text)
    if replacements != 1 or manifest.get("version") == str(version):
        raise ReleaseError("Manifest version field is missing, duplicated, or unchanged")
    result = {manifest_path: manifest_text.encode("utf-8")}

    for skill in inventory_skills(inventory):
        path = f"{PACKAGE}/skills/{skill}/SKILL.md"
        if path not in files:
            raise ReleaseError(f"Source is missing {path}")
        content = files[path].decode("utf-8")
        if len(files[path]) > 1_000_000:
            raise ReleaseError(f"Skill source is too large to qualify safely: {path}")
        semver_line = re.compile(r"(?m)^Release SemVer: " + re.escape(old_version) + r"$")
        content, count = semver_line.subn(f"Release SemVer: {version}", content)
        if count != 1:
            raise ReleaseError(f"Expected one active SemVer declaration in {path}")
        content = _active_links(content, repository, old_version, version, inventory)
        result[path] = content.encode("utf-8")
    return result


def bridge_package_metadata(
        files: dict[str, bytes], version: Version, repository: str,
        source_inventory: str, base_inventory: str,
) -> dict[str, bytes]:
    """Update a same-inventory bridge and preserve valid pins across a mixed bridge."""
    if source_inventory == base_inventory:
        return update_package_metadata(files, version, repository, base_inventory)
    manifest_path = f"{PACKAGE}/plugin.json"
    if manifest_path not in files:
        raise ReleaseError(f"Protected base is missing {manifest_path}")
    manifest = _decode_json(files[manifest_path], "Plugin manifest")
    current = manifest.get("version")
    if manifest.get("name") != "development-process" or not isinstance(current, str):
        raise ReleaseError("Plugin manifest identity or version invalid")
    base_version = Version.parse(current)
    validate_package_metadata(files, base_version, repository, base_inventory)
    return dict(files)


def validate_bridge_metadata(
        files: dict[str, bytes], version: Version, repository: str,
        source_inventory: str, base_inventory: str,
) -> None:
    """Validate bridge metadata against the release or preserved protected-base pins."""
    if source_inventory == base_inventory:
        validate_package_metadata(files, version, repository, base_inventory)
        return
    manifest_path = f"{PACKAGE}/plugin.json"
    if manifest_path not in files:
        raise ReleaseError(f"Protected base is missing {manifest_path}")
    manifest = _decode_json(files[manifest_path], "Plugin manifest")
    current = manifest.get("version")
    if manifest.get("name") != "development-process" or not isinstance(current, str):
        raise ReleaseError("Plugin manifest identity or version invalid")
    validate_package_metadata(files, Version.parse(current), repository, base_inventory)


def validate_package_metadata(files: dict[str, bytes], version: Version,
                              repository: str, inventory: str = CURRENT_INVENTORY) -> None:
    """Check all current package identities against the requested immutable tag."""
    expected = set(metadata_paths(inventory))
    if not expected <= set(files):
        raise ReleaseError("Source is missing approved inventory metadata")
    manifest = _decode_json(files[f"{PACKAGE}/plugin.json"], "Plugin manifest")
    if manifest.get("name") != "development-process" or manifest.get("version") != str(version):
        raise ReleaseError("Package manifest does not match the requested release")
    for skill in inventory_skills(inventory):
        path = f"{PACKAGE}/skills/{skill}/SKILL.md"
        text = files[path].decode("utf-8")
        if re.findall(r"(?m)^Release SemVer: (.*)$", text) != [str(version)]:
            raise ReleaseError(f"Skill version does not match the manifest: {skill}")
        _active_links(text, repository, version, inventory=inventory)


def select_previous_tag(git: GitRepository, source_sha: str) -> str | None:
    """Choose the highest applicable final release tag on the selected source history."""
    applicable: list[tuple[Version, str]] = []
    for tag, commit in git.tags():
        version = Version.from_tag(tag)
        if version is None or not git.is_ancestor(commit, source_sha):
            continue
        try:
            manifest = _decode_json(git.show(commit, f"{PACKAGE}/plugin.json"), "Tagged plugin manifest")
        except ReleaseError:
            continue
        if manifest.get("name") == "development-process" and manifest.get("version") == str(version):
            applicable.append((version, tag))
    return max(applicable)[1] if applicable else None


def prepare_revisions(git: GitRepository, source_ref: str, base_sha: str,
                      version_text: str, repository: str,
                      source_inventory: str | None = None,
                      base_inventory: str | None = None) -> PreparedRevision:
    """Build the release commit and the mechanical bridge without changing source files."""
    version = Version.parse(version_text)
    source_sha = git.resolve(source_ref)
    base_sha = git.resolve(base_sha)
    if not git.first_parent_contains(source_sha, base_sha):
        raise ReleaseError("Selected source is not on main's first-parent history")
    source_tree = git.tree(source_sha)
    base_tree = git.tree(base_sha)
    source_inventory = source_inventory or declared_inventory(git, source_sha)
    base_inventory = base_inventory or declared_inventory(git, base_sha)
    validate_inventory(git, source_sha, source_inventory)
    validate_inventory(git, base_sha, base_inventory)
    source_files = {path: git.show(source_sha, path) for path in metadata_paths(source_inventory)}
    base_files = {path: git.show(base_sha, path) for path in metadata_paths(base_inventory)}
    candidate_files = update_package_metadata(source_files, version, repository, source_inventory)
    bridge_files = bridge_package_metadata(
        base_files, version, repository, source_inventory, base_inventory,
    )
    validate_package_metadata(candidate_files, version, repository, source_inventory)
    validate_bridge_metadata(
        bridge_files, version, repository, source_inventory, base_inventory,
    )

    candidate_tree = git.write_tree(source_sha, candidate_files)
    candidate_sha = git.commit_tree(
        candidate_tree, [source_sha], f"chore(release): prepare v{version}",
    )
    bridge_tree = git.write_tree(base_sha, bridge_files)
    bridge_sha = git.commit_tree(
        bridge_tree, [candidate_sha, base_sha],
        f"chore(release): bridge v{version} from {source_sha[:12]}",
    )
    prepared = PreparedRevision(
        source_sha, source_tree, candidate_sha, candidate_tree,
        bridge_sha, bridge_tree, base_sha, base_tree,
        select_previous_tag(git, source_sha),
        source_inventory, base_inventory,
    )
    validate_prepared_lineage(git, prepared, version, repository)
    return prepared


def rebuild_bridge(git: GitRepository, prepared: PreparedRevision, base_sha: str,
                   version: Version, repository: str) -> PreparedRevision:
    """Refresh the bridge parent and tree after protected main advances."""
    base_sha = git.resolve(base_sha)
    base_tree = git.tree(base_sha)
    base_inventory = declared_inventory(git, base_sha)
    source_inventory = prepared.source_inventory or declared_inventory(git, prepared.source_sha)
    files = bridge_package_metadata(
        {path: git.show(base_sha, path) for path in metadata_paths(base_inventory)},
        version, repository, source_inventory, base_inventory,
    )
    tree = git.write_tree(base_sha, files)
    bridge = git.commit_tree(
        tree, [prepared.candidate_sha, base_sha],
        f"chore(release): bridge v{version} from {prepared.source_sha[:12]}",
    )
    refreshed = PreparedRevision(
        prepared.source_sha, prepared.source_tree,
        prepared.candidate_sha, prepared.candidate_tree,
        bridge, tree, base_sha, base_tree,
        select_previous_tag(git, prepared.source_sha),
        prepared.source_inventory, base_inventory,
    )
    validate_prepared_lineage(git, refreshed, version, repository)
    return refreshed


def validate_prepared_lineage(git: GitRepository, prepared: PreparedRevision,
                              version: Version, repository: str) -> None:
    """Reject any candidate or bridge whose parent, tree, or file diff is unexpected."""
    if (git.tree(prepared.source_sha) != prepared.source_tree
            or git.tree(prepared.base_sha) != prepared.base_tree):
        raise ReleaseError("Recorded source or protected-base tree does not match its commit")
    if git.parents(prepared.candidate_sha) != [prepared.source_sha]:
        raise ReleaseError("Release candidate must have the exact selected source as its parent")
    if git.parents(prepared.bridge_sha) != [prepared.candidate_sha, prepared.base_sha]:
        raise ReleaseError("Bridge parents do not preserve candidate and protected-base lineage")
    if not git.first_parent_contains(prepared.source_sha, prepared.base_sha):
        raise ReleaseError("Selected source is not on the bridge base's first-parent history")
    if git.tree(prepared.candidate_sha) != prepared.candidate_tree:
        raise ReleaseError("Release candidate tree changed after preparation")
    if git.tree(prepared.bridge_sha) != prepared.bridge_tree:
        raise ReleaseError("Bridge tree changed after preparation")
    source_inventory = prepared.source_inventory or declared_inventory(git, prepared.source_sha)
    base_inventory = prepared.base_inventory or declared_inventory(git, prepared.base_sha)
    validate_inventory(git, prepared.source_sha, source_inventory)
    validate_inventory(git, prepared.base_sha, base_inventory)
    validate_inventory(git, prepared.candidate_sha, source_inventory)
    validate_inventory(git, prepared.bridge_sha, base_inventory)
    candidate_paths = git.run(
        "diff", "--name-only", prepared.source_sha, prepared.candidate_sha,
    ).splitlines()
    bridge_paths = git.run(
        "diff", "--name-only", prepared.base_sha, prepared.bridge_sha,
    ).splitlines()
    candidate_allowed = sorted(metadata_paths(source_inventory))
    expected_bridge = bridge_package_metadata(
        {path: git.show(prepared.base_sha, path) for path in metadata_paths(base_inventory)},
        version, repository, source_inventory, base_inventory,
    )
    bridge_changed = sorted(
        path for path in metadata_paths(base_inventory)
        if expected_bridge[path] != git.show(prepared.base_sha, path)
    )
    if candidate_paths != candidate_allowed or bridge_paths != bridge_changed:
        raise ReleaseError("Candidate or bridge changes paths outside the release metadata contract")
    expected_candidate = update_package_metadata(
        {path: git.show(prepared.source_sha, path) for path in metadata_paths(source_inventory)},
        version, repository, source_inventory,
    )
    actual_candidate = {
        path: git.show(prepared.candidate_sha, path)
        for path in metadata_paths(source_inventory)
    }
    actual_bridge = {
        path: git.show(prepared.bridge_sha, path)
        for path in metadata_paths(base_inventory)
    }
    if (git.write_tree(prepared.source_sha, expected_candidate) != prepared.candidate_tree
            or git.write_tree(prepared.base_sha, expected_bridge) != prepared.bridge_tree
            or actual_candidate != expected_candidate or actual_bridge != expected_bridge):
        raise ReleaseError("Prepared changes differ from deterministic metadata-only transformation")
    validate_package_metadata(actual_candidate, version, repository, source_inventory)
    validate_bridge_metadata(
        actual_bridge, version, repository, source_inventory, base_inventory,
    )


def ruleset_targets_branch(ruleset: dict[str, Any], branch: str, default_branch: str) -> bool:
    """Return whether a GitHub ruleset's ref conditions include the target branch."""
    ref_name = ruleset.get("conditions", {}).get("ref_name", {})
    includes = ref_name.get("include", ["~ALL"])
    excludes = ref_name.get("exclude", [])

    def matches(pattern: str) -> bool:
        if pattern == "~ALL":
            return True
        if pattern == "~DEFAULT_BRANCH":
            return branch == default_branch
        candidate = f"refs/heads/{branch}" if pattern.startswith("refs/") else branch
        return fnmatch.fnmatchcase(candidate, pattern)

    return any(matches(pattern) for pattern in includes) and not any(matches(p) for p in excludes)


def validate_protection(rulesets: list[dict[str, Any]], branch: str,
                        default_branch: str) -> list[str]:
    """Require active strict checks and merge commits, with no bypass actors."""
    active = [rule for rule in rulesets
              if rule.get("enforcement") == "active"
              and ruleset_targets_branch(rule, branch, default_branch)]
    if not active:
        raise ReleaseError(f"No active ruleset protects {branch}")
    if any(rule.get("bypass_actors") for rule in active):
        raise ReleaseError(f"A protecting ruleset grants bypass authority on {branch}")
    required: set[str] = set()
    check_rules: list[dict[str, Any]] = []
    merge_allowed = False
    for ruleset in active:
        for rule in ruleset.get("rules", []):
            parameters = rule.get("parameters") or {}
            if rule.get("type") == "required_status_checks":
                check_rules.append(parameters)
                required.update(
                    item.get("context", "")
                    for item in parameters.get("required_status_checks", [])
                    if item.get("context")
                )
            if rule.get("type") == "pull_request":
                merge_allowed = "merge" in parameters.get("allowed_merge_methods", [])
    if (not check_rules
            or any(item.get("strict_required_status_checks_policy") is not True
                   for item in check_rules)
            or not required):
        raise ReleaseError(f"{branch} does not require strict up-to-date status checks")
    if not merge_allowed:
        raise ReleaseError(f"{branch} does not allow protected merge commits")
    return sorted(required)


def authorize_owner_run(run: dict[str, Any], expected_run_id: str,
                        expected_attempt: str, branch_ref: str) -> None:
    """Require the original, non-rerun Owner operation on the trusted main ref."""
    if branch_ref != "refs/heads/main":
        raise ReleaseError("Privileged release work must run from main")
    if str(run.get("id")) != str(expected_run_id) or run.get("run_attempt") != int(expected_attempt):
        raise ReleaseError("Workflow run identity or attempt does not match its event")
    if run.get("run_attempt") != 1:
        raise ReleaseError("Workflow reruns cannot authorize a release mutation")
    actor = run.get("actor") or {}
    triggering = run.get("triggering_actor") or {}
    if actor.get("id") != OWNER_ID or triggering.get("id") != OWNER_ID:
        raise ReleaseError("Only the recorded Owner can authorize this operation")


def validate_recorded_owner_dispatch(run: dict[str, Any], run_id: str,
                                     attempt: str) -> None:
    """Verify persisted preparation evidence against its original trusted run."""
    authorize_owner_run(run, run_id, attempt, "refs/heads/main")
    if (run.get("event") != "workflow_dispatch"
            or run.get("head_branch") != "main"
            or run.get("path") != ".github/workflows/native-skill-release-controller.yml"):
        raise ReleaseError("Recorded preparation did not come from the trusted Owner controller dispatch")


def validate_required_checks(checks: list[dict[str, Any]], required: list[str]) -> None:
    """Require every protected status context to have a completed passing check."""
    missing = []
    for name in required:
        rows = [item for item in checks if item.get("name") == name]
        if len(rows) != 1 or rows[0].get("bucket") != "pass" or rows[0].get("state") != "SUCCESS":
            missing.append(name)
    if missing:
        raise ReleaseError("Required CI is missing, skipped, pending, or failed: " + ", ".join(missing))


def normalize_check_evidence(checks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep the result fields needed to verify a check after Actions retention expires."""
    result = [
        {
            "name": item.get("name"),
            "state": item.get("state"),
            "bucket": item.get("bucket"),
            "link": item.get("link"),
            "workflow": item.get("workflow"),
        }
        for item in checks
    ]
    return sorted(result, key=lambda item: (str(item["name"]), str(item["link"])))


def validate_release_record(release: dict[str, Any], *, release_id: int,
                            tag: str, target_sha: str, require_published: bool = True) -> None:
    """Bind a native release record to the exact immutable tag and commit."""
    if release.get("id") != release_id or release.get("tag_name") != tag:
        raise ReleaseError("Release ID or tag does not match the authorized identity")
    expected_draft = not require_published
    if release.get("draft") is not expected_draft:
        raise ReleaseError("Release is not in the required draft or published state")
    if require_published and release.get("immutable") is not True:
        raise ReleaseError("GitHub does not report this release as immutable")
    if require_published and release.get("prerelease") is not False:
        raise ReleaseError("Published native Skill releases must be final releases")
    if release.get("resolved_target_sha" if require_published else "target_commitish") != target_sha:
        raise ReleaseError("Release tag resolves to a different target commit")


def release_record_body(prepared: PreparedRevision, version: Version,
                        preparation_pr: int, check_run_id: int,
                        previous_tag: str | None, compatibility: str,
                        source_pr: int, source_check_links: list[str],
                        source_checks: list[dict[str, Any]],
                        preparation_checks: list[dict[str, Any]],
                        required_checks: list[str],
                        operation_run: dict[str, Any], source_acceptance: str,
                        threat_model_blob: str = "none",
                        compatibility_reference: str = "0" * 40,
                        compatibility_reference_evidence: str = "historical:BASELINE",
                        compatibility_baseline: str = "0" * 40,
                        compatibility_baseline_evidence: str = "historical:BASELINE") -> str:
    """Render durable provenance alongside GitHub-generated release notes."""
    if len(set(required_checks)) != len(required_checks) or not required_checks:
        raise ReleaseError("Durable release evidence requires unique protected check names")
    validate_required_checks(source_checks, required_checks)
    validate_required_checks(preparation_checks, required_checks)
    qualification_evidence = json.dumps(
        {
            "required": sorted(required_checks),
            "source": normalize_check_evidence(source_checks),
            "prepared": normalize_check_evidence(preparation_checks),
            "app_check": {
                "id": str(check_run_id),
                "sha": prepared.candidate_sha,
                "tree": prepared.candidate_tree,
                "app_id": os.environ["RELEASE_APP_ID"],
                "status": "completed",
                "conclusion": "success",
            },
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    start, end = RECORD_MARKERS["v2"]
    source_inventory = prepared.source_inventory or LEGACY_INVENTORY
    base_inventory = prepared.base_inventory or LEGACY_INVENTORY
    return "\n\n".join((
        start,
        f"version=v{version}",
        f"source_sha={prepared.source_sha}",
        f"source_tree={prepared.source_tree}",
        f"candidate_sha={prepared.candidate_sha}",
        f"candidate_tree={prepared.candidate_tree}",
        f"bridge_sha={prepared.bridge_sha}",
        f"bridge_tree={prepared.bridge_tree}",
        f"base_sha={prepared.base_sha}",
        f"base_tree={prepared.base_tree}",
        f"preparation_pr={preparation_pr}",
        f"preparation_check_run={check_run_id}",
        f"qualification_evidence={qualification_evidence}",
        f"source_pr={source_pr}",
        f"source_acceptance={source_acceptance}",
        f"source_check_links={'|'.join(sorted(source_check_links))}",
        f"operation={os.environ['OPERATION']}",
        f"operation_run_id={operation_run['id']}",
        f"operation_run_attempt={operation_run['run_attempt']}",
        f"operation_actor_id={operation_run['actor']['id']}",
        f"operation_triggering_actor_id={operation_run['triggering_actor']['id']}",
        f"operation_event={operation_run['event']}",
        f"operation_head_branch={operation_run['head_branch']}",
        f"operation_workflow_path={operation_run['path']}",
        f"operation_workflow_sha={operation_run['head_sha']}",
        f"previous_tag={previous_tag or 'none'}",
        f"compatibility={compatibility}",
        f"source_inventory={source_inventory}",
        f"candidate_inventory={source_inventory}",
        f"base_inventory={base_inventory}",
        f"bridge_inventory={base_inventory}",
        f"threat_model_blob={threat_model_blob}",
        f"compatibility_reference={compatibility_reference}",
        f"compatibility_reference_evidence={compatibility_reference_evidence}",
        f"compatibility_baseline={compatibility_baseline}",
        f"compatibility_baseline_evidence={compatibility_baseline_evidence}",
        end,
    ))


def contains_record_marker(body: str) -> bool:
    return RECORD_MARKER_PREFIX in (body or "")


def release_record_version(body: str) -> str | None:
    """Return the single supported record version, rejecting ambiguous marker text."""
    body = body or ""
    marker_lines = [
        line for line in body.splitlines() if RECORD_MARKER_PREFIX in line
    ]
    if not marker_lines:
        return None
    if len(marker_lines) != 2:
        raise ReleaseError("Release contains ambiguous preparation record markers")
    versions = [
        version for version, (start, end) in RECORD_MARKERS.items()
        if marker_lines == [start, end]
    ]
    if not versions:
        known_markers = {
            marker for markers in RECORD_MARKERS.values() for marker in markers
        }
        if all(line in known_markers for line in marker_lines):
            raise ReleaseError("Release contains ambiguous preparation record markers")
        raise ReleaseError("Release contains malformed or unsupported preparation record markers")
    if len(versions) != 1:
        raise ReleaseError("Release contains ambiguous preparation record markers")
    version = versions[0]
    start, end = RECORD_MARKERS[version]
    return version


def release_record_preamble(body: str) -> str:
    version = release_record_version(body)
    if version is None:
        return body or ""
    return (body or "").split(RECORD_MARKERS[version][0], 1)[0]


def require_record_free_notes(body: str) -> None:
    if contains_record_marker(body):
        raise ReleaseError("Generated release notes contain a preparation record marker")


def parse_release_record(body: str) -> dict[str, str]:
    version, result = parse_versioned_release_record(body)
    return result


def parse_versioned_release_record(body: str) -> tuple[str, dict[str, str]]:
    """Read one supported bounded provenance block from a release body."""
    version = release_record_version(body)
    if version is None:
        raise ReleaseError("Release is missing one complete preparation record")
    start, end = RECORD_MARKERS[version]
    block = body.split(start, 1)[1].split(end, 1)[0]
    result: dict[str, str] = {}
    for line in block.splitlines():
        line = line.strip()
        if not line:
            continue
        if "=" not in line:
            raise ReleaseError("Preparation record contains an invalid line")
        key, value = line.split("=", 1)
        if key in result or not value:
            raise ReleaseError("Preparation record contains a duplicate or empty field")
        result[key] = value
    required = {
        "version", "source_sha", "source_tree", "candidate_sha", "candidate_tree",
        "bridge_sha", "bridge_tree", "base_sha", "base_tree", "preparation_pr",
        "preparation_check_run", "source_pr", "source_acceptance", "source_check_links", "operation", "operation_run_id",
        "operation_run_attempt", "operation_actor_id", "operation_triggering_actor_id",
        "operation_event", "operation_head_branch", "operation_workflow_path",
        "operation_workflow_sha", "qualification_evidence", "previous_tag", "compatibility",
    }
    if version == "v2":
        required |= {
            "source_inventory", "candidate_inventory", "base_inventory", "bridge_inventory",
            "threat_model_blob", "compatibility_reference",
            "compatibility_reference_evidence", "compatibility_baseline",
            "compatibility_baseline_evidence",
        }
    if result.keys() != required:
        raise ReleaseError("Preparation record fields are incomplete or unexpected")
    for field in ("source_sha", "source_tree", "candidate_sha", "candidate_tree",
                  "bridge_sha", "bridge_tree", "base_sha", "base_tree",
                  "operation_workflow_sha"):
        if not SHA.fullmatch(result[field]):
            raise ReleaseError(f"Preparation record has an invalid {field}")
    if (result["operation"] not in ("publish", "draft") or not result["preparation_pr"].isdigit()
            or not result["preparation_check_run"].isdigit()
            or not result["source_pr"].isdigit()
            or not result["operation_run_id"].isdigit()
            or result["operation_run_attempt"] != "1"
            or result["operation_actor_id"] != str(OWNER_ID)
            or result["operation_triggering_actor_id"] != str(OWNER_ID)
            or result["operation_event"] != "workflow_dispatch"
            or result["operation_head_branch"] != "main"
            or result["operation_workflow_path"] != ".github/workflows/native-skill-release-controller.yml"):
        raise ReleaseError("Preparation record has incomplete authorization identities")
    pending = result["compatibility"] == PRODUCTION_PENDING
    if pending and (version != "v2" or result["source_inventory"] != CURRENT_INVENTORY
                    or not re.fullmatch(r"issuecomment-[1-9][0-9]*:[a-f0-9]{64}", result["source_acceptance"])
                    or result["threat_model_blob"] == "none"):
        raise ReleaseError("Pending production observation requires a sealed five-Skill acceptance")
    if (not pending and result["compatibility"] != COMPATIBILITY_DISPOSITION
            and not re.fullmatch(r"focused-pass:issuecomment-[1-9][0-9]*", result["compatibility"])):
        raise ReleaseError("Preparation record has an unapproved compatibility disposition")
    if Version.from_tag(result["version"]) is None:
        raise ReleaseError("Preparation record does not identify a final SemVer release")
    if (result["previous_tag"] != "none"
            and Version.from_tag(result["previous_tag"]) is None):
        raise ReleaseError("Preparation record has an invalid previous release tag")
    if version == "v2":
        for field in (
                "source_inventory", "candidate_inventory", "base_inventory", "bridge_inventory"):
            if result[field] not in INVENTORY_CONTRACTS:
                raise ReleaseError("Preparation record has an invalid inventory contract")
        if result["candidate_inventory"] != result["source_inventory"]:
            raise ReleaseError("Preparation record mixes source and candidate inventory")
        if result["bridge_inventory"] != result["base_inventory"]:
            raise ReleaseError("Preparation record mixes protected base and bridge inventory")
        if result["threat_model_blob"] != "none" and not SHA.fullmatch(result["threat_model_blob"]):
            raise ReleaseError("Preparation record has an invalid threat-model blob")
        for field in (
                "compatibility_reference", "compatibility_baseline"):
            if not SHA.fullmatch(result[field]):
                raise ReleaseError(f"Preparation record has an invalid {field}")
        for field in (
                "compatibility_reference_evidence", "compatibility_baseline_evidence"):
            if not _valid_compatibility_evidence(result[field], pending):
                raise ReleaseError(f"Preparation record has an invalid {field}")
    check_links = result["source_check_links"].split("|")
    if (not check_links or any(not value.startswith("https://github.com/")
                               for value in check_links)):
        raise ReleaseError("Preparation record has invalid source check links")
    validate_durable_qualification_evidence(result)
    return version, result


def validate_durable_qualification_evidence(record: dict[str, str]) -> None:
    """Require persisted passing check outcomes bound to the prepared revisions."""
    try:
        evidence = json.loads(record["qualification_evidence"])
    except (KeyError, json.JSONDecodeError) as error:
        raise ReleaseError("Preparation record has invalid durable qualification evidence") from error
    if not isinstance(evidence, dict) or set(evidence) != {
        "required", "source", "prepared", "app_check",
    }:
        raise ReleaseError("Preparation record has incomplete durable qualification evidence")
    required = evidence["required"]
    source = evidence["source"]
    prepared = evidence["prepared"]
    app_check = evidence["app_check"]
    if (not isinstance(required, list) or not required
            or any(not isinstance(name, str) or not name for name in required)
            or len(set(required)) != len(required)
            or not isinstance(source, list) or not isinstance(prepared, list)):
        raise ReleaseError("Preparation record has invalid durable source-check evidence")
    expected_fields = {"name", "state", "bucket", "link", "workflow"}
    def validate_check_set(items: list[Any], label: str) -> list[str]:
        names: list[str] = []
        for item in items:
            if (not isinstance(item, dict) or set(item) != expected_fields
                    or not isinstance(item["name"], str) or not item["name"]
                    or item["bucket"] != "pass"
                    or not isinstance(item["link"], str)
                    or not item["link"].startswith("https://github.com/")
                    or item["state"] != "SUCCESS"
                    or item["workflow"] not in ("CI", "Qualification CI")):
                raise ReleaseError(f"Preparation record contains missing or failed {label} check evidence")
            names.append(item["name"])
        if sorted(names) != sorted(required):
            raise ReleaseError(f"Preparation record {label} checks do not match the accepted required set")
        return names

    validate_check_set(source, "source")
    validate_check_set(prepared, "preparation PR")
    recorded_links = record["source_check_links"].split("|")
    source_links = [item["link"] for item in source]
    if sorted(source_links) != sorted(recorded_links):
        raise ReleaseError("Preparation record source checks do not match the accepted required set")
    if app_check != {
        "id": record["preparation_check_run"],
        "sha": record["candidate_sha"],
        "tree": record["candidate_tree"],
        "app_id": os.environ["RELEASE_APP_ID"],
        "status": "completed",
        "conclusion": "success",
    }:
        raise ReleaseError("Preparation record does not preserve a passing App Check Run for the candidate SHA")


def catalog_with_release(catalog: dict[str, Any], repository: str,
                         version: Version, tag: str) -> dict[str, Any]:
    """Promote only the OpenAI/Codex entry while retaining other catalog content."""
    updated = json.loads(json.dumps(catalog))
    if updated.get("name") != "danielbyon-development-process" or not isinstance(updated.get("plugins"), list):
        raise ReleaseError("OpenAI/Codex catalog identity is invalid")
    matches = [entry for entry in updated["plugins"]
               if isinstance(entry, dict) and entry.get("name") == "development-process"]
    if len(matches) > 1:
        raise ReleaseError("OpenAI/Codex catalog contains duplicate Development Process entries")
    source = {
        "source": "git-subdir",
        "url": f"https://github.com/{repository}.git",
        "path": "./plugins/development-process",
        "ref": tag,
    }
    if matches:
        entry = matches[0]
        current_source = entry.get("source")
        if not isinstance(current_source, dict) or any(
            current_source.get(key) != source[key]
            for key in ("source", "url", "path")
        ):
            raise ReleaseError("Existing catalog entry does not use the approved package source")
        entry["source"]["ref"] = tag
    else:
        updated["plugins"].append({
            "name": "development-process",
            "source": source,
            "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
            "category": "Developer Tools",
        })
    return updated


def promotion_is_forward(git: GitRepository, source_sha: str,
                         current_tag_sha: str | None) -> bool:
    """Prevent a release based before or outside the currently promoted source."""
    return current_tag_sha is None or git.is_ancestor(current_tag_sha, source_sha)


def validate_catalog_promotion(git: GitRepository, base_sha: str,
                               integration_sha: str,
                               verify_release: Callable[[str, str], None],
                               repository: str | None = None) -> None:
    """Reject catalog edits that remove, downgrade, or disconnect a release tag."""
    base_sha = git.resolve(base_sha)
    integration_sha = git.resolve(integration_sha)
    previous = _catalog_tag(_load_catalog(git, base_sha))
    selected = _catalog_tag(_load_catalog(git, integration_sha))
    if selected == previous:
        # A different URL or package path selects different content even at the same tag.
        if selected is not None:
            if _catalog_source(_load_catalog(git, base_sha)) != _catalog_source(_load_catalog(git, integration_sha)):
                raise ReleaseError("Catalog source changed without a new qualified selection")
        return
    if selected is None:
        raise ReleaseError("A catalog PR cannot remove the qualified release entry")
    selected_version = Version.from_tag(selected)
    if selected_version is None:
        raise ReleaseError("Catalog promotion must select a final SemVer release tag")
    selected_sha = git.resolve(f"refs/tags/{selected}")
    if not git.is_ancestor(selected_sha, base_sha):
        raise ReleaseError("Catalog release target is not integrated into the PR base history")
    if repository:
        expected = catalog_with_release(_load_catalog(git, base_sha),
                                        repository, selected_version, selected)
        if _load_catalog(git, integration_sha) != expected:
            raise ReleaseError("Catalog selection changed fields outside the qualified source")
    if previous is None:
        verify_release(selected, selected_sha)
        return
    previous_version = Version.from_tag(previous)
    if previous_version is None or selected_version <= previous_version:
        raise ReleaseError("Catalog promotion must increase the current final SemVer version")
    previous_sha = git.resolve(f"refs/tags/{previous}")
    if not git.is_ancestor(previous_sha, selected_sha):
        raise ReleaseError("Catalog release target does not descend from the current production tag")
    verify_release(selected, selected_sha)


class GitHub:
    """Use scoped GitHub CLI tokens for API operations and native release checks."""

    def __init__(self, repository: str, runner: CommandRunner | None = None):
        self.repository = repository
        self.runner = runner or CommandRunner()

    def api(self, path: str, *, method: str = "GET", body: dict[str, Any] | None = None,
            token: str = "app", check: bool = True) -> Any:
        token_value = os.environ.get("APP_TOKEN" if token == "app" else "GITHUB_TOKEN")
        if not token_value:
            raise ReleaseError(f"Missing {token} token for GitHub API operation")
        command = ["gh", "api", "--method", method, path]
        if body is not None:
            command.extend(["--input", "-"])
        env = os.environ.copy()
        env["GH_TOKEN"] = token_value
        result = self.runner.run(
            command, env=env,
            input_data=json.dumps(body) if body is not None else None,
            # Handle failures here so the generic runner never logs the response.
            check=False,
        )
        if result.returncode:
            match = re.search(r"\(HTTP ([1-5]\d\d)\)\s*$", result.stderr)
            status = int(match[1]) if match else None
            if method == "GET" and not check and status in (404, 410):
                return None
            raise GitHubAPIError(method, path, token, status)
        if not result.stdout.strip():
            raise GitHubAPIError(method, path, token, None)
        try:
            return json.loads(result.stdout)
        except json.JSONDecodeError:
            raise GitHubAPIError(method, path, token, None) from None

    def command(self, *args: str, token: str = "app", timeout: float | None = None,
                check: bool = True) -> str:
        result = self._command_result(*args, token=token, timeout=timeout, check=check)
        return result.stdout.strip()

    def _command_result(self, *args: str, token: str, timeout: float | None,
                        check: bool) -> subprocess.CompletedProcess[str]:
        """Run a scoped CLI command while retaining its status and captured output."""
        token_value = os.environ.get("APP_TOKEN" if token == "app" else "GITHUB_TOKEN")
        if not token_value:
            raise ReleaseError(f"Missing {token} token for GitHub CLI operation")
        env = os.environ.copy()
        env["GH_TOKEN"] = token_value
        return self.runner.run(["gh", *args], env=env, timeout=timeout, check=check)

    def current_run(self, run_id: str) -> dict[str, Any]:
        return self.api(f"/repos/{self.repository}/actions/runs/{run_id}", token="github")

    def rulesets(self) -> list[dict[str, Any]]:
        result = self.api(f"/repos/{self.repository}/rulesets?includes_parents=true&per_page=100")
        if not isinstance(result, list):
            raise ReleaseError("GitHub did not return repository rulesets")
        return [self.api(f"/repos/{self.repository}/rulesets/{item['id']}") for item in result]

    def immutable_releases_enabled(self) -> bool:
        result = self.api(f"/repos/{self.repository}/immutable-releases")
        return isinstance(result, dict) and result.get("enabled") is True

    def workflow_token_defaults_are_read_only(self) -> bool:
        result = self.api(
            f"/repos/{self.repository}/actions/permissions/workflow",
        )
        return (isinstance(result, dict)
                and result.get("default_workflow_permissions") == "read"
                and result.get("can_approve_pull_request_reviews") is False)

    def app_permissions(self) -> dict[str, str]:
        result = self.api("/installation/repositories?per_page=100")
        repositories = result.get("repositories", []) if isinstance(result, dict) else []
        if (not isinstance(result, dict) or result.get("total_count") != 1
                or len(repositories) != 1):
            raise ReleaseError("The release App installation must be restricted to exactly one repository")
        matches = [item for item in repositories if item.get("full_name", "").casefold()
                   == self.repository.casefold()]
        if len(matches) != 1:
            raise ReleaseError("The release App is not installed on exactly this repository")
        # Repository permissions on this response describe Git access roles.
        # The App-authenticated preflight obtains granular installation permissions.
        permissions = json.loads(os.environ["RELEASE_INSTALLATION_PERMISSIONS"])
        expected = {"administration": "read", "checks": "write", "pull_requests": "write"}
        for name, level in expected.items():
            if permissions.get(name) != level:
                raise ReleaseError(f"The release App permission {name}:{level} is unavailable")
        allowed = {**expected, "metadata": "read"}
        unexpected = {
            name: level for name, level in permissions.items()
            if name not in allowed or level != allowed[name]
        }
        if unexpected:
            raise ReleaseError(f"The release App has permissions outside its approved scope: {unexpected}")
        return permissions

    def ensure_label(self, name: str, description: str, color: str) -> None:
        encoded = quote(name, safe="")
        current = self.api(f"/repos/{self.repository}/labels/{encoded}", check=False)
        if current is not None:
            return
        self.api(f"/repos/{self.repository}/labels", method="POST", body={
            "name": name, "description": description, "color": color,
        })

    def add_label(self, issue_number: int, name: str) -> None:
        self.api(f"/repos/{self.repository}/issues/{issue_number}/labels",
                 method="POST", body={"labels": [name]})

    def create_check(self, sha: str, title: str, summary: str,
                     run_url: str, external_id: str) -> tuple[int, bool]:
        """Return the check ID and whether this request created it."""
        existing = self.api(
            f"/repos/{self.repository}/commits/{sha}/check-runs?per_page=100",
            token="github",
        )
        check_runs = existing.get("check_runs", []) if isinstance(existing, dict) else []
        matches = [item for item in check_runs
                   if item.get("external_id") == external_id
                   and item.get("name") == "Native Skill release qualification"]
        app_id = os.environ.get("RELEASE_APP_ID", "")
        if len(matches) > 1:
            raise ReleaseError("Multiple preparation Check Runs share the same operation identity")
        if matches:
            check_run = matches[0]
            if (check_run.get("status") != "completed"
                    or check_run.get("conclusion") != "success"
                    or (app_id and (check_run.get("app") or {}).get("id") != int(app_id))):
                raise ReleaseError("Existing preparation Check Run is not an App-authored success")
            return int(check_run["id"]), False
        result = self.api(f"/repos/{self.repository}/check-runs", method="POST", body={
            "name": "Native Skill release qualification",
            "head_sha": sha,
            "status": "completed",
            "conclusion": "success",
            "details_url": run_url,
            "external_id": external_id,
            "output": {"title": title, "summary": summary},
        })
        if not isinstance(result, dict) or not isinstance(result.get("id"), int):
            raise ReleaseError("GitHub did not create the native qualification Check Run")
        if app_id and (result.get("app") or {}).get("id") != int(app_id):
            raise ReleaseError("Preparation Check Run was not authored by the installed release App")
        return result["id"], True

    def list_releases(self) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        page = 1
        while True:
            batch = self.api(f"/repos/{self.repository}/releases?per_page=100&page={page}", token="github")
            if not isinstance(batch, list):
                raise ReleaseError("GitHub did not return the release list")
            result.extend(batch)
            if len(batch) < 100:
                return result
            page += 1

    def create_pull_request(self, title: str, body: str, branch: str) -> dict[str, Any]:
        result = self.api(f"/repos/{self.repository}/pulls", method="POST", token="app", body={
            "title": title, "body": body, "head": branch, "base": "main", "draft": False,
        })
        if not isinstance(result, dict) or not isinstance(result.get("number"), int):
            raise ReleaseError("GitHub did not create the protected mechanical pull request")
        return result

    def update_pull_request_body(self, pr: int, body: str) -> dict[str, Any]:
        result = self.api(f"/repos/{self.repository}/pulls/{pr}", method="PATCH",
                          token="app", body={"body": body})
        if not isinstance(result, dict) or result.get("number") != pr:
            raise ReleaseError("GitHub did not preserve the preparation PR identity")
        return result

    def close_pull_request(self, pr: int) -> None:
        self.api(f"/repos/{self.repository}/pulls/{pr}", method="PATCH", token="app",
                 body={"state": "closed"})

    def list_pull_requests(self) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        page = 1
        while True:
            batch = self.api(
                f"/repos/{self.repository}/pulls?state=all&base=main&per_page=100&page={page}",
                token="github",
            )
            if not isinstance(batch, list):
                raise ReleaseError("GitHub did not return the repository pull requests")
            result.extend(batch)
            if len(batch) < 100:
                return result
            page += 1

    def wait_for_required_checks(self, pr: int, required: list[str]) -> list[dict[str, Any]]:
        """Allow one minute for registration within the eight-minute CI budget."""
        start = time.monotonic()
        registration_deadline = start + 60
        deadline = start + 8 * 60
        while time.monotonic() < registration_deadline:
            try:
                self.command("pr", "checks", str(pr), "--repo", self.repository,
                             "--required", "--watch", "--fail-fast", token="github",
                             timeout=deadline - time.monotonic())
                break
            except ReleaseError as error:
                # Before Actions registers a check, gh exits instead of watching.
                # Retry only that diagnostic. A failed check or API error is final.
                if not re.fullmatch(
                    r"Command failed \(1\): gh: no (?:required )?checks reported on the '[^'\r\n]+' branch",
                    str(error),
                ):
                    raise
                time.sleep(max(0, min(5, registration_deadline - time.monotonic())))
        else:
            raise ReleaseError(f"Required checks did not register for PR #{pr} within 60 seconds")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ReleaseError(f"Required CI wait timed out for PR #{pr}")
        return self.required_pr_checks(pr, required, timeout=remaining)

    def required_pr_checks(self, pr: int, required: list[str], *,
                           timeout: float | None = None) -> list[dict[str, Any]]:
        result = self.command("pr", "checks", str(pr), "--repo", self.repository,
                              "--required", "--json", "name,state,bucket,link,workflow",
                              token="github", timeout=timeout)
        try:
            checks = json.loads(result)
        except json.JSONDecodeError as error:
            raise ReleaseError("GitHub CLI returned invalid required-check data") from error
        validate_required_checks(checks, required)
        return checks

    def merge_pull_request(self, pr: int, expected_head_sha: str, evidence: str) -> dict[str, Any]:
        result = self.api(f"/repos/{self.repository}/pulls/{pr}/merge", method="PUT",
                          token="github", body={"merge_method": "merge",
                                                 "sha": expected_head_sha,
                                                 "commit_message": _seal(evidence)})
        if not isinstance(result, dict) or result.get("merged") is not True:
            raise ReleaseError("Protected merge did not complete")
        return result

    def tag_exists(self, tag: str) -> bool:
        return self.api(f"/repos/{self.repository}/git/ref/tags/{quote(tag, safe='')}",
                        token="github", check=False) is not None

    def resolve_tag(self, tag: str) -> str:
        result = self.api(f"/repos/{self.repository}/commits/refs/tags/{quote(tag, safe='')}", token="github")
        sha = result.get("sha") if isinstance(result, dict) else None
        if not isinstance(sha, str) or not SHA.fullmatch(sha):
            raise ReleaseError("Release tag does not resolve to one commit")
        return sha

    def generate_draft(self, tag: str, target_sha: str, previous_tag: str | None,
                       record: str, before_create: Callable[[], None]) -> dict[str, Any]:
        request = {"tag_name": tag, "target_commitish": target_sha}
        notes = self.api(f"/repos/{self.repository}/releases/generate-notes",
                         method="POST", token="github", body={
                             **request, "configuration_file_path": ".github/release.yml",
                             **({"previous_tag_name": previous_tag} if previous_tag else {}),
                         })
        if (not isinstance(notes, dict) or not isinstance(notes.get("body"), str)
                or not notes["body"].strip()):
            raise ReleaseError("Native generated release notes are unavailable or ambiguous")
        require_record_free_notes(notes["body"])
        body = notes["body"] + "\n\n" + record
        before_create()
        draft = self.api(f"/repos/{self.repository}/releases", method="POST",
                         token="github", body={**request, "draft": True, "prerelease": False,
                                               "name": tag, "body": body})
        if not isinstance(draft, dict) or draft.get("body") != body:
            raise ReleaseError("Native draft did not preserve generated notes and evidence")
        return draft

    def publish(self, release_id: int) -> dict[str, Any]:
        return self.api(f"/repos/{self.repository}/releases/{release_id}", method="PATCH",
                        token="github", body={"draft": False})

    def release(self, release_id: int) -> dict[str, Any]:
        result = self.api(f"/repos/{self.repository}/releases/{release_id}", token="github")
        if not isinstance(result, dict):
            raise ReleaseError("GitHub did not return the requested release")
        return result

    def release_by_tag(self, tag: str) -> dict[str, Any]:
        result = self.api(
            f"/repos/{self.repository}/releases/tags/{quote(tag, safe='')}", token="github",
        )
        if not isinstance(result, dict):
            raise ReleaseError("GitHub did not return a published release for the catalog tag")
        return result

    @staticmethod
    def _validate_native_attestation_evidence(
        stdout: str,
        expected_repository: str,
        expected_release_id: int,
        expected_tag: str,
        expected_sha: str,
    ) -> None:
        """Bind native verification output to the exact published release identity."""
        try:
            if not isinstance(stdout, str):
                raise TypeError
            evidence = json.loads(stdout)
            attestation = evidence.get("attestation") if isinstance(evidence, dict) else None
            verification = evidence.get("verificationResult") if isinstance(evidence, dict) else None
            signature = verification.get("signature") if isinstance(verification, dict) else None
            certificate = signature.get("certificate") if isinstance(signature, dict) else None
            verified_timestamps = verification.get("verifiedTimestamps") if isinstance(verification, dict) else None
            bundle = attestation.get("bundle") if isinstance(attestation, dict) else None
            envelope = bundle.get("dsseEnvelope") if isinstance(bundle, dict) else None
            payload = envelope.get("payload") if isinstance(envelope, dict) else None
            payload_type = envelope.get("payloadType") if isinstance(envelope, dict) else None
            def valid_timestamp_record(value: Any) -> bool:
                if not isinstance(value, dict):
                    return False
                if any(not isinstance(value.get(field), str) or not value[field].strip()
                       for field in ("type", "uri", "timestamp")):
                    return False
                timestamp_text = value["timestamp"]
                try:
                    timestamp = datetime.fromisoformat(timestamp_text.replace("Z", "+00:00"))
                except (TypeError, ValueError, OverflowError, OSError):
                    return False
                return timestamp.tzinfo is not None

            if (not isinstance(verification, dict) or not verification
                    or not isinstance(certificate, dict) or not certificate
                    or not isinstance(certificate.get("certificateIssuer"), str)
                    or not certificate["certificateIssuer"].strip()
                    or not isinstance(certificate.get("subjectAlternativeName"), str)
                    or not certificate["subjectAlternativeName"].strip()
                    or not isinstance(verified_timestamps, list) or not verified_timestamps
                    or not all(valid_timestamp_record(item) for item in verified_timestamps)
                    or not isinstance(payload, str)
                    or payload_type != "application/vnd.in-toto+json"):
                raise ValueError
            statement = json.loads(base64.b64decode(payload, validate=True))
            verified_statement = verification.get("statement")
            if not isinstance(statement, dict) or not isinstance(verified_statement, dict):
                raise TypeError
        except (binascii.Error, json.JSONDecodeError, TypeError, ValueError):
            raise ReleaseError(
                "Native release verification returned malformed or incomplete evidence"
            ) from None

        expected_purl = f"pkg:github/{expected_repository}@{expected_tag}"
        def validate_statement(candidate: dict[str, Any]) -> None:
            predicate_type = candidate.get("predicateType")
            predicate = candidate.get("predicate")
            subjects = candidate.get("subject")
            supported_predicate_types = {
                "https://in-toto.io/attestation/release/v0.1",
                "https://in-toto.io/attestation/release/v0.2",
            }
            if (not isinstance(predicate_type, str)
                    or predicate_type not in supported_predicate_types
                    or candidate.get("_type") != "https://in-toto.io/Statement/v1"
                    or not isinstance(predicate, dict)
                    or not isinstance(subjects, list) or not subjects):
                raise ReleaseError("Native release verification returned contradictory evidence")

            if predicate_type == "https://in-toto.io/attestation/release/v0.2":
                release_id_field = "databaseId"
            elif "databaseId" in predicate:
                # Current GitHub v0.1 uses releaseId for the stable repository ID.
                release_id_field = "databaseId"
            else:
                # Accept the legacy v0.1 field only when the release-specific ID
                # field introduced for current statements is absent.
                release_id_field = "releaseId"

            if (predicate.get("repository") != expected_repository
                    or predicate.get(release_id_field) != str(expected_release_id)
                    or predicate.get("tag") != expected_tag
                    or predicate.get("purl") != expected_purl):
                raise ReleaseError(
                    "Native release verification evidence does not match the expected release identity"
                )

            release_subjects = []
            for subject in subjects:
                digest = subject.get("digest") if isinstance(subject, dict) else None
                if not isinstance(subject, dict) or not isinstance(digest, dict):
                    raise ReleaseError("Native release verification returned contradictory evidence")
                if subject.get('uri') == expected_purl:
                    release_subjects.append(subject)
            if len(release_subjects) != 1:
                raise ReleaseError("Native release verification evidence does not match the expected target")
            target_digest = release_subjects[0]["digest"].get("sha1")
            if (not isinstance(target_digest, str) or not SHA.fullmatch(target_digest)
                    or target_digest != expected_sha):
                raise ReleaseError("Native release verification evidence does not match the expected target")

        # gh release verify remains the cryptographic boundary. Check both its
        # parsed result and the signed bundle payload against the release identity.
        validate_statement(statement)
        validate_statement(verified_statement)

    @staticmethod
    def _is_exact_missing_attestation(result: subprocess.CompletedProcess[str],
                                      tag: str, target_sha: str) -> bool:
        diagnostic = f"no attestations for tag {tag} (sha1:{target_sha})"
        return (result.returncode == 1 and result.stdout == ""
                and result.stderr in {diagnostic, diagnostic + "\n"})

    def verify_native_attestation(
        self,
        release_id: int,
        tag: str,
        target_sha: str,
        source_sha: str,
        *,
        retry_availability: bool = False,
        timeout_recovery: str | None = None,
        preparation_pr: int | None = None,
        check_run_id: int | None = None,
    ) -> str:
        """Use gh's native verifier, retrying only its exact initial-gate diagnostic."""
        if Version.from_tag(tag) is None or not SHA.fullmatch(target_sha):
            raise ReleaseError("Native attestation verification needs an exact final tag and full target SHA")
        if not SHA.fullmatch(source_sha):
            raise ReleaseError("Native attestation verification needs the full preparation source SHA")
        if type(release_id) is not int or release_id < 1:
            raise ReleaseError("Native attestation verification needs the exact positive release ID")
        if retry_availability and timeout_recovery not in {"publish", "reconcile"}:
            raise ReleaseError("Native attestation retry needs its authorized recovery route")
        if not retry_availability and timeout_recovery is not None:
            raise ReleaseError("A native attestation recovery route requires availability retries")
        if (retry_availability and timeout_recovery == "reconcile"
                and (type(preparation_pr) is not int or preparation_pr < 1
                     or type(check_run_id) is not int or check_run_id < 1)):
            raise ReleaseError("D17 attestation retry needs the exact preparation PR and Check Run IDs")

        deadline = (time.monotonic() + ATTESTATION_AVAILABILITY_BUDGET
                    if retry_availability else None)
        attempts = 0
        retry_count = 0

        def availability_timeout() -> ReleaseError:
            if timeout_recovery == "reconcile":
                recovery = (
                    "Recover only with a fresh Owner-authorized D17 reconcile dispatch from trusted main using "
                    f"operation=reconcile, release_id={release_id}, tag={tag}, target_sha={target_sha}, "
                    f"preparation_pr={preparation_pr}, check_run_id={check_run_id}."
                )
            else:
                recovery = (
                    "Recover with a fresh Owner-authorized publish dispatch from trusted main using "
                    f"operation=publish, source_ref={source_sha}, version={tag[1:]}."
                )
            return ReleaseError(
                f"Native attestation verification exceeded its five-minute availability budget for "
                f"{self.repository} tag {tag} target {target_sha} after {attempts} attempts; "
                f"{retry_count} exact retry-eligible diagnostic(s) were observed. That diagnostic "
                "may conceal retrieval failures and does not prove attestation absence. The published "
                f"release remains intact and catalog promotion was not performed. {recovery} "
                "A workflow job rerun is not recovery."
            )

        while True:
            remaining = deadline - time.monotonic() if deadline is not None else None
            if remaining is not None and remaining <= 0:
                raise availability_timeout()
            command_timeout = (min(NATIVE_VERIFY_COMMAND_TIMEOUT, remaining)
                               if remaining is not None else NATIVE_VERIFY_COMMAND_TIMEOUT)
            attempts += 1
            try:
                result = self._command_result(
                    "release", "verify", tag, "--repo", self.repository,
                    "--format", "json", token="github", timeout=command_timeout,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                if deadline is not None and time.monotonic() >= deadline:
                    raise availability_timeout() from None
                raise ReleaseError(
                    f"Native gh release verification exceeded its {command_timeout:g}-second command timeout "
                    f"for {self.repository} tag {tag} target {target_sha}"
                ) from None
            except UnicodeError:
                raise ReleaseError(
                    f"Native gh release verification returned malformed text output for "
                    f"{self.repository} tag {tag} target {target_sha}"
                ) from None
            except OSError:
                raise ReleaseError(
                    f"Unable to start native gh release verification for {self.repository} "
                    f"tag {tag} target {target_sha}"
                ) from None
            if not isinstance(result, subprocess.CompletedProcess):
                raise ReleaseError("Native gh release verification returned an invalid process result")
            if result.returncode == 0:
                if deadline is not None and time.monotonic() >= deadline:
                    raise availability_timeout()
                self._validate_native_attestation_evidence(
                    result.stdout, self.repository, release_id, tag, target_sha,
                )
                summary = f"gh release verify passed for {self.repository} {tag} at {target_sha}"
                if retry_count:
                    summary += (
                        f" after {retry_count} retry-eligible diagnostic(s); the diagnostic does not "
                        "establish the underlying cause"
                    )
                if deadline is not None and time.monotonic() >= deadline:
                    raise availability_timeout()
                return summary

            if self._is_exact_missing_attestation(result, tag, target_sha):
                if deadline is None:
                    raise ReleaseError(
                        f"Native verification returned the exact missing-attestation diagnostic at a "
                        f"single-attempt gate for {self.repository} tag {tag} target {target_sha}; "
                        "no availability retry is permitted at this gate. The diagnostic does not "
                        "establish the underlying cause."
                    )
                retry_count += 1
                print(
                    f"Native attestation check {attempts} for {self.repository} tag {tag} target "
                    f"{target_sha} returned the exact retry-eligible CLI diagnostic. Its underlying "
                    "cause is unknown; retrying within the bounded availability window.",
                    file=sys.stderr,
                )
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise availability_timeout()
                time.sleep(min(ATTESTATION_RETRY_INTERVAL, remaining))
                if time.monotonic() >= deadline:
                    raise availability_timeout()
                continue

            raise ReleaseError(
                f"Native attestation verification failed for {self.repository} tag {tag} target "
                f"{target_sha} (exit status {result.returncode}); the result did not match the "
                "exact retry-eligible diagnostic"
            )


CI_CONTEXT = "Validate committed PR integration diff"
SANDBOX = "danielbyon/development-process-release-qualification-20261212"


def ci_identity(repository):
    if repository == SANDBOX:
        return "qualification-required-ci", "Qualification CI", ".github/workflows/qualification-ci.yml"
    return CI_CONTEXT, "CI", ".github/workflows/ci.yml"



BASELINE = "f11fd839354468b545db82606eb8a7d863916880"
CHECK_NAME = "Native Skill release qualification"
PROMOTION_MARKER = "Catalog qualification: "
# This mapping is the complete allowlist for historical host coverage. Every
# entry names the exact reference commit that relied on the initial Issue #56
# final-tag observations at 7d4c601f1bd11092c845d7f0380b9686ac6ef7f6 (Codex
# comment 7593354098 and ChatGPT Workspace comments 7595705422 and 7595730515).
# The approved_reuse values record the decisions that allowed each later
# reference to carry that evidence forward; they do not claim new observations
# on those commits.
HISTORICAL_COMPATIBILITY_EVIDENCE = {
    "historical:BASELINE": {
        "revision": BASELINE,
        "inventory": LEGACY_INVENTORY,
        "hosts": frozenset({"ChatGPT Workspace", "Codex"}),
        "observation_revision": "7d4c601f1bd11092c845d7f0380b9686ac6ef7f6",
        "observation_comments": (7593354098, 7595705422, 7595730515),
        "approved_reuse": ("Issue #59", "Issue #70"),
    },
    "historical:7d4c601f": {
        "revision": "7d4c601f1bd11092c845d7f0380b9686ac6ef7f6",
        "inventory": LEGACY_INVENTORY,
        "hosts": frozenset({"ChatGPT Workspace", "Codex"}),
        "observation_revision": "7d4c601f1bd11092c845d7f0380b9686ac6ef7f6",
        "observation_comments": (7593354098, 7595705422, 7595730515),
        "approved_reuse": ("Issue #56 initial final-tag qualification",),
    },
    "historical:ac490c9f": {
        "revision": "ac490c9f738b2d5a147066bc7667fbef48a44308",
        "inventory": LEGACY_INVENTORY,
        "hosts": frozenset({"ChatGPT Workspace", "Codex"}),
        "observation_revision": "7d4c601f1bd11092c845d7f0380b9686ac6ef7f6",
        "observation_comments": (7593354098, 7595705422, 7595730515),
        "approved_reuse": ("Issue #56 initial final-tag qualification", "PR #62 catalog promotion"),
    },
    "historical:b3384dd0": {
        "revision": "b3384dd02750caa8e24149938c46c1c1a9c8a1ca",
        "inventory": LEGACY_INVENTORY,
        "hosts": frozenset({"ChatGPT Workspace", "Codex"}),
        "observation_revision": "7d4c601f1bd11092c845d7f0380b9686ac6ef7f6",
        "observation_comments": (7593354098, 7595705422, 7595730515),
        "approved_reuse": ("Issue #59", "PR #63"),
    },
    "historical:c9d72640": {
        "revision": "c9d72640b46be1c57b1c3fea7804a78c8f5e1099",
        "inventory": LEGACY_INVENTORY,
        "hosts": frozenset({"ChatGPT Workspace", "Codex"}),
        "observation_revision": "7d4c601f1bd11092c845d7f0380b9686ac6ef7f6",
        "observation_comments": (7593354098, 7595705422, 7595730515),
        "approved_reuse": ("Issue #59", "Issue #81"),
    },
}

# Frozen historical acceptances resolve only the reference and evidence pair
# that records their actual qualification chain.
HISTORICAL_REFERENCE_EVIDENCE = {
    "7d4c601f1bd11092c845d7f0380b9686ac6ef7f6": "historical:7d4c601f",
    "ac490c9f738b2d5a147066bc7667fbef48a44308": "historical:ac490c9f",
    "b3384dd02750caa8e24149938c46c1c1a9c8a1ca": "historical:b3384dd0",
    BASELINE: "historical:BASELINE",
    "c9d72640b46be1c57b1c3fea7804a78c8f5e1099": "historical:c9d72640",
}


def compatibility_evidence_id_valid(value: str) -> bool:
    """Recognize an issue-comment identity or approved historical evidence."""
    return (value in HISTORICAL_COMPATIBILITY_EVIDENCE
            or re.fullmatch(r"issuecomment-[1-9][0-9]*", value) is not None)


def _valid_compatibility_evidence(value, pending):
    if pending:
        return value == PRODUCTION_PENDING
    return isinstance(value, str) and compatibility_evidence_id_valid(value)


def historical_compatibility_record(evidence_id: str, reference: str) -> dict[str, Any]:
    """Resolve only explicitly approved historical compatibility identities."""
    record = HISTORICAL_COMPATIBILITY_EVIDENCE.get(evidence_id)
    if record is None:
        raise ReleaseError("Unknown historical compatibility evidence")
    if record["revision"] != reference:
        raise ReleaseError("Historical compatibility evidence does not bind the reference")
    return record


def _digest(text: str) -> str:
    return hashlib.sha256(text.replace("\r\n", "\n").strip().encode()).hexdigest()


_API_TIMESTAMP = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$"
)


def _api_timestamp(value: Any, description: str) -> datetime:
    """Parse one GitHub API timestamp without accepting dates or missing zones."""
    if not isinstance(value, str) or not _API_TIMESTAMP.fullmatch(value):
        raise ReleaseError(f"{description} timestamp is invalid")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError, OverflowError, OSError) as error:
        raise ReleaseError(f"{description} timestamp is invalid") from error
    if parsed.tzinfo is None:
        raise ReleaseError(f"{description} timestamp is invalid")
    return parsed.astimezone(timezone.utc)


def _comment_order(comment: dict[str, Any], description: str) -> tuple[datetime, int]:
    comment_id = comment.get("id")
    if type(comment_id) is not int:
        raise ReleaseError(f"{description} lacks an exact comment identity")
    return _api_timestamp(comment.get("created_at"), description), comment_id


def _seal(body: str) -> str:
    return "Release evidence SHA-256: " + _digest(body)


CATALOG_GUARD = "Enforce forward-only release catalog promotions"
PRE_NATIVE_STEPS = (
    "Run shipped Skill workflow contract checks",
    "Run portable plugin and catalog contract checks",
    "Run primary-main fast-forward safety tests",
)
V1_STEPS = (CATALOG_GUARD, *PRE_NATIVE_STEPS[:2],
            "Run native Skill release controller contracts", PRE_NATIVE_STEPS[2])
RELEASE_CI_STEPS = (
    *V1_STEPS,
    "Run autonomous orchestration lifecycle contracts",
    "Run autonomous policy contract checks",
)


# Exact production workflow blobs before native releases and at v1.1.2.
# Only these immutable revisions may use a shorter production step list.
PRE_NATIVE_CI = "2ab9c87bf150834be68aef89c88503a7eeaa04d4"
V1_CI = "6f3e836acd293982806bc4c0e0b4fae2cb46e4df"


def _ci_evidence(github, checks, required, head, *, retained, candidate=False, workflow_blob=None):
    """Check each surviving run, job and GitHub Actions check independently."""
    validate_required_checks(checks, required)
    context, workflow, workflow_path = ci_identity(github.repository)
    if sorted(c["name"] for c in checks) != sorted(required) or context not in required:
        raise ReleaseError("Wrong required contexts for native qualification")
    repo = github.repository
    for check in checks:
        match = re.fullmatch(re.escape(_run_url(repo, "")) + r"([1-9]\d*)/job/([1-9]\d*)",
                             check["link"])
        if not match or check["workflow"] != workflow:
            raise ReleaseError("CI evidence must identify an exact repository run and job")
        run_id, job_id = map(int, match.groups())
        common = {"head_sha": head, "status": "completed", "conclusion": "success"}
        for path, fields in (
            (f"actions/runs/{run_id}", {"id": run_id, "event": "pull_request",
                                        "path": workflow_path}),
            (f"actions/jobs/{job_id}", {"id": job_id, "run_id": run_id, "name": check["name"]}),
            (f"check-runs/{job_id}", {"id": job_id, "name": check["name"]}),
        ):
            row = github.api(f"/repos/{repo}/{path}", token="github", check=not retained)
            if row is None and retained:
                continue
            if not isinstance(row, dict) or any(row.get(k) != v for k, v in {**common, **fields}.items()):
                raise ReleaseError(f"Contradictory native CI evidence at {path}")
            if path.startswith("actions/") and row.get("run_attempt") != 1:
                raise ReleaseError("CI attempt differs from the accepted original")
            if path.startswith("check-runs/") and row.get("app", {}).get("slug") != "github-actions":
                raise ReleaseError("Required check was not authored by GitHub Actions")
            if path.startswith("actions/jobs/") and check["name"] == context:
                names = ["Verify revision and check committed diff"]
                if candidate:
                    names.append("Validate exact release candidate")
                steps = row.get("steps", [])
                # Retention only controls whether the provider row may be absent.
                if repo == SANDBOX:
                    names.extend((CATALOG_GUARD, "Validate synthetic distribution"))
                elif workflow_blob == V1_CI:
                    names.extend(V1_STEPS)
                elif workflow_blob == PRE_NATIVE_CI and retained and not candidate:
                    names.extend(PRE_NATIVE_STEPS)
                else:
                    names.extend(RELEASE_CI_STEPS)
                if any([s.get("conclusion") for s in steps if s.get("name") == n] != ["success"] for n in names):
                    raise ReleaseError("Required integration or candidate validation step did not pass")


def _commit_checks(github, sha, *, created_id=None):
    """Wait only for a known POST result missing from a complete commit listing."""
    path = f"/repos/{github.repository}/commits/{sha}/check-runs?filter=all&per_page=100"
    for delay in (0, 1, 2):
        if delay:
            time.sleep(delay)
        result = github.api(path, token="github")
        rows = result.get("check_runs") if isinstance(result, dict) else None
        if (not isinstance(rows, list) or result.get("total_count") != len(rows)
                or any(not isinstance(row, dict) or type(row.get("id")) is not int for row in rows)):
            raise ReleaseError("Incomplete commit Check Run history")
        if created_id is None:
            return rows
        count = sum(row["id"] == created_id for row in rows)
        if count == 1:
            return rows
        if count > 1:
            raise ReleaseError("Duplicate App Check Run ID in commit history")
    raise ReleaseError(f"New App Check Run {created_id} was not visible on its commit")


def _read_app_check(github, sha, check_id, retained, created):
    """A fresh check may be visible by commit before its individual GET resolves."""
    if type(check_id) is not int or check_id <= 0:
        raise ReleaseError("Invalid App Check Run ID")
    try:
        return github.api(f"/repos/{github.repository}/check-runs/{check_id}",
                          token="github", check=not retained)
    except GitHubAPIError as error:
        if retained or not created or error.status != 404:
            raise
        print(f"{error}. Verifying the new ID through the commit listing.", file=sys.stderr)
    rows = _commit_checks(github, sha, created_id=check_id)
    return next(row for row in rows if row["id"] == check_id)


def _app_check(github, record, retained, *, created=False):
    run = record["operation_run_id"]
    check_id = int(record["preparation_check_run"])
    check = _read_app_check(github, record["candidate_sha"], check_id, retained, created)
    if check is None and retained:
        return
    if (not isinstance(check, dict) or check.get("id") != check_id
            or check.get("name") != CHECK_NAME or check.get("head_sha") != record["candidate_sha"]
            or check.get("app", {}).get("id") != int(os.environ["RELEASE_APP_ID"])
            or check.get("status") != "completed" or check.get("conclusion") != "success"
            or check.get("details_url") != _run_url(github.repository, run)
            or check.get("external_id") != f"release-preparation:{run}:{record['version']}:{record['bridge_sha']}"):
        raise ReleaseError("Contradictory App candidate Check Run")


# Frozen acceptance locations for integrations that predate the readiness field.
# A merge SHA fixes the exact parents and tree. The digest fixes the reviewed
# disposition, including the final CI run when an earlier run was superseded.
HOST_QUALIFICATION = "b3384dd02750caa8e24149938c46c1c1a9c8a1ca"
HISTORICAL_ACCEPTANCE = {
    "7d4c601f1bd11092c845d7f0380b9686ac6ef7f6": (
        60, 56, 7575003450, "4232a6bf808dab4f7e8cf9be257f211941cb7e864caed2fb8ff9800a08c276bb",
        "48465864936/job/148877604092"),
    "ac490c9f738b2d5a147066bc7667fbef48a44308": (
        62, 56, 7597801022, "34d1128bac0fd5d057bc4eebd367e81f105b7b4ece67689092561c80c3f40549",
        "48623041469/job/149426201445"),
    HOST_QUALIFICATION: (
        63, 59, None, "56bb67306704d3cd73a55ae896e28861936898f8b1ed1a7fbf249919176e0aca",
        "48665565269/job/149577635622"),
    "298bf48dae1b80680272d753c445eca5e43ec831": (
        64, 57, 7635598931, "b65d8151fb05b15a441184df5c85d7885b12d6894987d213010e2dfed1303c9a",
        "48829904216/job/150141166013"),
    "3efdb726ebafae838f4043abaf07290235bfafb5": (
        66, 65, 7639845876, "a1706112da81d244fde165aac13ed291b96084bcdccc8d6df95d7699c2b3f508",
        "48895669809/job/150373403095"),
    "86d150e3ad53506518d3030ddb8dfaacabe8b668": (
        68, 67, 7653180830, "57190cd3c9331932d531e3b2b015ce41c40268ed3fdcde73edfd95239340f2a1",
        "48982204430/job/150657437587"),
    BASELINE: (
        71, 71, 7665550511, "f6964b545dff2010bb32320a908504099d5757046f4f34097307262c0431341d",
        "49057226107/job/150900135654"),
    "c9d72640b46be1c57b1c3fea7804a78c8f5e1099": (
        82, 82, 7849028684, "000874e7e4099d03fdb2b13b32737c699ee700a15626d64285270b4e7afa544d",
        "50348611156/job/155319664749"),
}

# PR #83 recorded the digest-qualified identity. Preserve it exactly while
# older historical integrations retain their original undigested identity.
HISTORICAL_ACCEPTANCE_IDENTITY = {
    "c9d72640b46be1c57b1c3fea7804a78c8f5e1099": (
        "issuecomment-7849028684:000874e7e4099d03fdb2b13b32737c699ee700a15626d64285270b4e7afa544d"
    ),
}


def _record_identity(comment: dict[str, Any]) -> str:
    body = comment.get("body") or ""
    return f"issuecomment-{comment['id']}:{hashlib.sha256(body.encode('utf-8')).hexdigest()}"


def _merge_bound_identities(git, merged: str) -> set[str]:
    message = git.run("log", "-1", "--format=%B", merged)
    return set(message.splitlines())


def _record_ordering(record: dict[str, Any], merged_at: str,
                     bound_lines: set[str]) -> str:
    comment = record["comment"]
    created = _api_timestamp(comment.get("created_at"), "Lifecycle evidence")
    updated = _api_timestamp(comment.get("updated_at"), "Lifecycle evidence")
    merged = _api_timestamp(merged_at, "Integration merge")
    if created != updated:
        raise ReleaseError("Lifecycle evidence was edited")
    if created < merged:
        return "pre"
    if created > merged:
        return "post"
    prefix = "Acceptance evidence" if record["kind"] == "acceptance" else "Lifecycle evidence"
    if f"{prefix}: {record['identity']}" in bound_lines:
        return "pre"
    return "ambiguous"


def _exception_authorization(github, repo: str, number: int, evidence: dict[str, Any],
                             field: str, acceptance_comment: dict[str, Any]) -> dict[str, Any]:
    """Authenticate an Owner exception or integration authorization comment."""
    value = str(evidence.get(field, ""))
    match = re.fullmatch(r"issuecomment-([1-9][0-9]*)", value)
    if not match:
        raise ReleaseError("Exceptional integration lacks Owner authorization")
    comment_id = int(match.group(1))
    result = github.api(
        f"/repos/{repo}/issues/comments/{comment_id}", token="github",
    )
    if (not isinstance(result, dict)
            or result.get("user", {}).get("id") != OWNER_ID
            or result.get("id") != comment_id
            or result.get("issue_url") != f"https://api.github.com/repos/{repo}/issues/{number}"
            or result.get("created_at") != result.get("updated_at")):
        raise ReleaseError("Exceptional integration lacks authenticated Owner authorization")
    body = result.get("body") or ""
    prefix = (
        "Exception authorization: " if field == "exception_authorization"
        else "Integration authorization: "
    )
    decisions = ("Exception authorization: ", "Integration authorization: ")
    markers = sum(_record_marker_count(body, name) for name in decisions)
    lines = [line for line in body.splitlines() if line.startswith(decisions)]
    if markers != 1 or len(lines) != 1 or not lines[0].startswith(prefix):
        raise ReleaseError("Owner authorization must contain one exact structured decision")

    def unique_object(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ReleaseError("Owner authorization contains duplicate fields")
            value[key] = item
        return value

    try:
        decision = json.loads(lines[0][len(prefix):], object_pairs_hook=unique_object)
    except (TypeError, ValueError, ReleaseError) as error:
        raise ReleaseError("Owner authorization is malformed") from error
    if (not isinstance(decision, dict)
            or set(decision) != {"base", "head", "tree", "decision"}
            or decision.get("decision") != "AUTHORIZED"
            or any(decision.get(identity) != evidence[identity]
                   for identity in ("base", "head", "tree"))):
        raise ReleaseError("Owner authorization does not authorize the exact integration")
    if _comment_order(result, "Owner authorization") >= _comment_order(
            acceptance_comment, "Acceptance evidence"):
        raise ReleaseError("Owner authorization does not precede acceptance")
    return result


def _record_marker_count(text: str, prefix: str) -> int:
    """Count visible markers across the entire comment, never to grant authority."""
    # Formatting and line wraps can displace or split a veto. Compare this
    # count with the exact structured lines before discarding any comment.
    compact = re.sub(r"[\s*_~>\x60-]+", "", text.casefold())
    marker = prefix.rstrip(": ").replace(" ", "").casefold()
    return compact.count(marker + ":") + compact.count(marker + "{")


def _accepted_review_v2(git, github, pr, base, head, tree, comments):
    """Resolve one final, unrevoked, unsuperseded protocol-2 acceptance."""
    number = pr["number"]
    merged = pr["merge_commit_sha"]
    merged_at = pr["merged_at"]
    records: list[dict[str, Any]] = []
    prefixes = (
        ("Accepted integration: ", "acceptance"),
        ("Integration hold: ", "hold"),
        ("Acceptance revocation: ", "revocation"),
        ("Integration hold release: ", "hold_release"),
    )
    for comment in comments:
        # An edit can erase the marker, change the target or break the JSON.
        description = f"Lifecycle evidence for comment {comment.get('id')}"
        created = _api_timestamp(comment.get("created_at"), description)
        if created != _api_timestamp(comment.get("updated_at"), description):
            raise ReleaseError(
                f"Lifecycle evidence was edited (comment {comment.get('id')}, unknown original scope). "
                "Reconcile the original decision before relying on this integration"
            )
        body = comment.get("body") or ""
        markers = sum(_record_marker_count(body, prefix) for prefix, _ in prefixes)
        found = [
            (prefix, kind, line)
            for line in body.splitlines()
            for prefix, kind in prefixes if line.startswith(prefix)
        ]
        if markers != len(found):
            raise ReleaseError("Ambiguous lifecycle record marker")
        if not found:
            continue
        if len(found) != 1:
            raise ReleaseError("A lifecycle comment contains multiple records")
        prefix, kind, line = found[0]
        evidence = _decode_json(
            line.removeprefix(prefix).encode(), "Orchestrator lifecycle", unique_keys=True,
        )
        # Filtering on a missing or ambiguous target could discard a live veto.
        if any(not isinstance(evidence.get(key), str) or not SHA.fullmatch(evidence[key])
               for key in ("base", "head", "tree")):
            raise ReleaseError("Invalid or missing lifecycle target")
        records.append({
            "kind": kind, "evidence": evidence, "comment": comment,
            "identity": _record_identity(comment),
        })
    by_identity = {record["identity"]: record for record in records}
    if len(by_identity) != len(records):
        raise ReleaseError("Ambiguous lifecycle record identity")
    current = [
        record for record in records
        if all(isinstance(record["evidence"].get(field), str)
               and record["evidence"].get(field) == value
               for field, value in (("base", base), ("head", head), ("tree", tree)))
    ]
    current_ids = {record["identity"] for record in current}
    bound_lines = _merge_bound_identities(git, merged)
    for record in current:
        record["ordering"] = _record_ordering(record, merged_at, bound_lines)
    acceptances = [record for record in current if record["kind"] == "acceptance"]
    if not acceptances:
        raise ReleaseError("Missing protocol-2 acceptance for the exact integration")

    for record in acceptances:
        evidence = record["evidence"]
        if record["ordering"] == "ambiguous":
            raise ReleaseError("Ambiguous lifecycle ordering at integration")
        if record["ordering"] != "pre":
            raise ReleaseError("Acceptance is not established as pre-merge evidence")
        if evidence.get("acceptance_protocol") != 2:
            raise ReleaseError("Acceptance protocol is missing or unsupported")
        if evidence.get("verdict") not in ("READY", "READY WITH EXPLICIT EXCEPTION"):
            raise ReleaseError("Acceptance verdict does not authorize integration")
        if (evidence.get("independent_review") != "accepted"
                or evidence.get("orchestrator_inspection") != "accepted"
                or evidence.get("required_ci") != "passed"
                or not evidence.get("checks")
                or evidence.get("mandatory_feedback") != "resolved"):
            raise ReleaseError("Acceptance does not establish final readiness")
        if evidence["verdict"] == "READY WITH EXPLICIT EXCEPTION":
            if (evidence.get("exception_authorization")
                    and evidence["exception_authorization"] == evidence.get("integration_authorization")):
                raise ReleaseError("Exceptional integration requires distinct Owner authorizations")
            for field in ("exception_authorization", "integration_authorization"):
                _exception_authorization(
                    github, github.repository, number, evidence, field, record["comment"],
                )
        inventory = evidence.get("inventory")
        if inventory not in INVENTORY_CONTRACTS:
            raise ReleaseError("Acceptance has an invalid inventory contract")
        validate_inventory(git, head, inventory)
        threat_model_blob = evidence.get("threat_model_blob")
        if inventory == CURRENT_INVENTORY:
            if threat_model_blob != git.blob_sha(head, "docs/THREAT_MODEL.md"):
                raise ReleaseError("Acceptance does not bind the canonical threat model")
        elif threat_model_blob not in (None, "none"):
            raise ReleaseError("Legacy inventory cannot bind a threat model")
        for field in ("supersedes", "resolves"):
            if (not isinstance(evidence.get(field), list)
                    or any(not isinstance(value, str) for value in evidence[field])):
                raise ReleaseError("Acceptance supersession fields are invalid")
        compatibility = evidence.get("compatibility")
        pending = compatibility == PRODUCTION_PENDING
        if pending:
            allowed = {
                "acceptance_protocol", "verdict", "base", "head", "tree", "independent_review",
                "orchestrator_inspection", "required_ci", "checks", "mandatory_feedback",
                "compatibility", "compatibility_reference", "compatibility_reference_evidence",
                "compatibility_baseline", "compatibility_baseline_evidence", "affected_hosts",
                "inventory", "threat_model_blob", "supersedes", "resolves", "published_host_checks",
                "exception_authorization", "integration_authorization",
            }
            if (inventory != CURRENT_INVENTORY or evidence.keys() - allowed
                    or evidence.get("compatibility_reference") != head
                    or evidence.get("compatibility_baseline") != base
                    or evidence.get("published_host_checks", {}) != {}):
                raise ReleaseError("Invalid pending production scope or mixed host evidence")
        elif compatibility != "reuse" and not re.fullmatch(
                r"focused-pass:issuecomment-[1-9][0-9]*", str(compatibility)):
            raise ReleaseError("Acceptance has an invalid compatibility disposition")
        for field in ("compatibility_reference", "compatibility_baseline"):
            if not SHA.fullmatch(str(evidence.get(field, ""))):
                raise ReleaseError("Acceptance lacks exact compatibility references")
        for field in (
                "compatibility_reference_evidence", "compatibility_baseline_evidence"):
            if not _valid_compatibility_evidence(evidence.get(field), pending):
                raise ReleaseError("Acceptance lacks compatibility evidence identity")
        if not isinstance(evidence.get("affected_hosts"), list) or any(
                host not in {"ChatGPT Workspace", "Codex"}
                for host in evidence["affected_hosts"]):
            raise ReleaseError("Acceptance has an invalid affected-host scope")
        if pending:
            hosts = evidence["affected_hosts"]
            if (len(hosts) != len(set(hosts)) or
                    (declared_inventory(git, base) != CURRENT_INVENTORY and set(hosts) != set(PRODUCTION_HOSTS))):
                raise ReleaseError("Incomplete or duplicate production host scope")
        checks = evidence.get("published_host_checks", {})
        if not isinstance(checks, dict) or any(
                host not in {"ChatGPT Workspace", "Codex"} or not isinstance(check, str)
                or not re.fullmatch(r"[a-z][a-z0-9-]{0,63}", check)
                for host, check in checks.items()):
            raise ReleaseError("Invalid published host check")


    for record in current:
        if record["kind"] == "acceptance":
            continue
        evidence = record["evidence"]
        if record["ordering"] == "ambiguous":
            raise ReleaseError("Ambiguous lifecycle evidence at integration")
        if record["kind"] == "revocation":
            if not isinstance(evidence.get("acceptance"), str):
                raise ReleaseError("Revocation lacks an acceptance identity")
            target = by_identity.get(evidence["acceptance"])
            if target is None or target["kind"] != "acceptance":
                raise ReleaseError("Revocation references an unknown acceptance")
            if target["identity"] not in current_ids:
                raise ReleaseError("Revocation references another integration")
            if _comment_order(target["comment"], "Revoked acceptance") >= _comment_order(
                    record["comment"], "Acceptance revocation"):
                raise ReleaseError("Revocation references a later lifecycle record")
            if record["ordering"] == "post":
                raise ReleaseError("Post-merge revocation blocks autonomous release")
        elif record["kind"] == "hold":
            if "acceptance" in evidence and not isinstance(evidence["acceptance"], str):
                raise ReleaseError("Hold has an invalid acceptance identity")
            if "acceptance" in evidence:
                target = by_identity.get(evidence["acceptance"])
                if target is None or target["kind"] != "acceptance":
                    raise ReleaseError("Hold references an unknown acceptance")
                if target["identity"] not in current_ids:
                    raise ReleaseError("Hold references another integration")
                if _comment_order(target["comment"], "Held acceptance") >= _comment_order(
                        record["comment"], "Integration hold"):
                    raise ReleaseError("Hold references a later lifecycle record")
        elif record["kind"] == "hold_release":
            if record["ordering"] != "post":
                raise ReleaseError("Hold release is not a post-merge operation")
            if not isinstance(evidence.get("hold"), str):
                raise ReleaseError("Hold release lacks a hold identity")
            target = by_identity.get(evidence["hold"])
            if target is None or target["kind"] != "hold":
                raise ReleaseError("Hold release references an unknown hold")
            if target["identity"] not in current_ids:
                raise ReleaseError("Hold release references another integration")
            if _comment_order(target["comment"], "Released hold") >= _comment_order(
                    record["comment"], "Integration hold release"):
                raise ReleaseError("Hold release references a later lifecycle record")

    for record in records:
        if record["identity"] in current_ids:
            continue
        evidence = record["evidence"]
        targets: list[str] = []
        if record["kind"] == "acceptance":
            for field in ("supersedes", "resolves"):
                references = evidence.get(field)
                if isinstance(references, list):
                    targets.extend(
                        value for value in references if isinstance(value, str)
                    )
        elif record["kind"] in ("revocation", "hold"):
            if isinstance(evidence.get("acceptance"), str):
                targets.append(evidence["acceptance"])
        elif record["kind"] == "hold_release":
            if isinstance(evidence.get("hold"), str):
                targets.append(evidence["hold"])
        if any(target in current_ids for target in targets):
            raise ReleaseError("Lifecycle record spans another integration")

    for record in acceptances:
        evidence = record["evidence"]
        for field, expected_kind in (("supersedes", "acceptance"), ("resolves", None)):
            for reference in evidence[field]:
                target = by_identity.get(reference)
                if target is None or target is record:
                    raise ReleaseError("Acceptance references an unknown or self record")
                if target["kind"] == "hold_release":
                    raise ReleaseError("Acceptance cannot supersede a hold release")
                if expected_kind and target["kind"] != expected_kind:
                    raise ReleaseError("Acceptance supersedes a non-acceptance record")
                if field == "resolves" and target["kind"] not in ("hold", "revocation"):
                    raise ReleaseError("Acceptance resolves an invalid record")
                if target["identity"] not in current_ids:
                    raise ReleaseError("Acceptance references another integration")
                if _comment_order(target["comment"], "Referenced lifecycle record") >= _comment_order(
                        record["comment"], "Acceptance evidence"):
                    raise ReleaseError("Acceptance references a later lifecycle record")

    def readiness_identity(record):
        evidence = record["evidence"]
        return tuple(evidence[key] for key in (
            "inventory", "threat_model_blob", "compatibility_reference",
            "compatibility_reference_evidence", "compatibility_baseline",
            "compatibility_baseline_evidence",
        )) + (evidence.get("published_host_checks", {}),
              evidence["affected_hosts"] if evidence["compatibility"] == PRODUCTION_PENDING else None)

    successors: dict[str, str] = {}
    for record in acceptances:
        references = record["evidence"]["supersedes"]
        if len(set(references)) != len(references) or len(references) > 1:
            raise ReleaseError("Acceptance supersession history is branched or invalid")
        for reference in references:
            if readiness_identity(by_identity[reference]) != readiness_identity(record):
                raise ReleaseError("Supersession crosses compatibility identity")
            if reference in successors:
                raise ReleaseError("Acceptance supersession history is branched or invalid")
            successors[reference] = record["identity"]
    # A fresh identity can replace a retired chain only after explicit
    # revocation. All earlier restrictions still apply to the final decision.
    for record in acceptances:
        if record["evidence"]["supersedes"]:
            continue
        for reference in record["evidence"]["resolves"]:
            veto = by_identity[reference]
            if veto["kind"] != "revocation":
                continue
            previous = veto["evidence"]["acceptance"]
            if readiness_identity(by_identity[previous]) == readiness_identity(record):
                continue
            previous_evidence = by_identity[previous]["evidence"]
            if (record["evidence"]["compatibility"] == PRODUCTION_PENDING
                    and previous_evidence["compatibility"] != PRODUCTION_PENDING):
                raise ReleaseError("Cannot downgrade an existing compatibility obligation")
            if previous_evidence["compatibility"] == PRODUCTION_PENDING and (
                    record["evidence"]["compatibility"] != PRODUCTION_PENDING
                    or not set(previous_evidence["affected_hosts"]) <= set(record["evidence"]["affected_hosts"])):
                raise ReleaseError("Fresh readiness loses pending production obligations")
            prior_checks = previous_evidence.get("published_host_checks", {})
            if not prior_checks.items() <= record["evidence"].get("published_host_checks", {}).items():
                raise ReleaseError("Fresh readiness loses a published host check")
            if previous in successors:
                continue
            if record["identity"] in successors.values():
                raise ReleaseError("Ambiguous readiness identity transition")
            successors[previous] = record["identity"]
    roots = [
        record["identity"] for record in acceptances
        if record["identity"] not in set(successors.values())
    ]
    if len(roots) != 1:
        if len(roots) > 1:
            raise ReleaseError("Missing or ambiguous final acceptance for the exact integration")
        raise ReleaseError("Acceptance supersession history is branched or invalid")
    chain: list[str] = []
    chain_id: str | None = roots[0]
    while chain_id is not None:
        if chain_id in chain or len(chain) >= len(acceptances):
            raise ReleaseError("Acceptance supersession history is branched or invalid")
        chain.append(chain_id)
        chain_id = successors.get(chain_id)
    if len(chain) != len(acceptances):
        raise ReleaseError("Acceptance supersession history is disconnected")
    final_id = chain[-1]
    final = next(record for record in acceptances if record["identity"] == final_id)
    revoked = {
        record["evidence"]["acceptance"] for record in current
        if record["kind"] == "revocation"
    }
    if final_id in revoked:
        raise ReleaseError(
            "Missing or ambiguous final acceptance for the exact integration: revoked or superseded"
        )
    final_evidence = final["evidence"]
    resolved = set(final_evidence["resolves"])
    for record in current:
        if record["kind"] == "hold":
            if record["ordering"] == "pre" and record["identity"] not in resolved:
                raise ReleaseError("Final acceptance leaves a pre-merge hold unresolved")
            if record["ordering"] == "post":
                releases = [
                    candidate for candidate in current
                    if candidate["kind"] == "hold_release"
                    and candidate["evidence"].get("hold") == record["identity"]
                    and candidate["ordering"] == "post"
                    and _comment_order(candidate["comment"], "Integration hold release") > (
                        _comment_order(record["comment"], "Integration hold"))
                ]
                if not releases:
                    raise ReleaseError("Post-merge hold remains unresolved")
        elif record["kind"] == "revocation":
            if record["identity"] not in resolved:
                raise ReleaseError("Final acceptance leaves a revocation unresolved")
    return {
        "acceptance": final_id,
        "checks": final_evidence["checks"],
        "compatibility": final_evidence["compatibility"],
        "compatibility_reference": final_evidence["compatibility_reference"],
        "compatibility_reference_evidence": final_evidence["compatibility_reference_evidence"],
        "compatibility_baseline": final_evidence["compatibility_baseline"],
        "compatibility_baseline_evidence": final_evidence["compatibility_baseline_evidence"],
        "affected_hosts": final_evidence["affected_hosts"],
        "published_host_checks": final_evidence.get("published_host_checks", {}),
        "inventory": final_evidence["inventory"],
        "threat_model_blob": final_evidence.get("threat_model_blob"),
        "acceptance_protocol": 2,
        "acceptance_created_at": final["comment"]["created_at"],
    }

def _accepted_review(git, github, pr, base, head, tree):
    """Read the existing Orchestrator disposition for this exact integration."""
    repo = github.repository
    number = pr["number"]
    if pr.get("merged_by", {}).get("id") != OWNER_ID:
        raise ReleaseError("Missing Owner merge authorization for substantive source")
    merged = pr["merge_commit_sha"]
    if repo == "danielbyon/development-process" and merged in HISTORICAL_ACCEPTANCE:
        expected, issue, comment, digest, job = HISTORICAL_ACCEPTANCE[merged]
        path = f"comments/{comment}" if comment else str(issue)
        record = github.api(f"/repos/{repo}/issues/{path}", token="github")
        url = f"https://api.github.com/repos/{repo}/issues/{issue}"
        body = record["body"]
        if hashlib.sha256(body.encode()).hexdigest() != digest:
            body = body.partition("### Cleanup disposition")[0].rstrip()
        if (number != expected or record["user"]["id"] != OWNER_ID
                or record.get("issue_url" if comment else "url") != url
                or (comment and record["id"] != comment)
                or hashlib.sha256(body.encode()).hexdigest() != digest
                or git.parents(merged) != [base, head] or git.tree(merged) != tree):
            raise ReleaseError("Historical source acceptance is missing or changed")
        reference = HOST_QUALIFICATION if expected in (64, 66, 68) else merged
        evidence_id = HISTORICAL_REFERENCE_EVIDENCE[reference]
        acceptance = HISTORICAL_ACCEPTANCE_IDENTITY.get(
            merged, f"issuecomment-{comment}" if comment else f"issue-{issue}")
        return {
            "acceptance": acceptance,
            "compatibility": "reuse",
            "compatibility_reference": reference,
            "compatibility_reference_evidence": evidence_id,
            "compatibility_baseline": reference,
            "compatibility_baseline_evidence": evidence_id,
            "affected_hosts": [],
            "inventory": LEGACY_INVENTORY,
            "threat_model_blob": None,
            "acceptance_protocol": 1,
            "acceptance_created_at": None,
            "historical_acceptance": True,
            "checks": [{"name": CI_CONTEXT, "workflow": "CI", "state": "SUCCESS",
                        "bucket": "pass", "link": _run_url(repo, job)}],
        }

    comments = []
    page = 1
    while True:
        batch = github.api(
            f"/repos/{repo}/issues/{number}/comments?per_page=100&page={page}",
            token="github")
        if not isinstance(batch, list):
            raise ReleaseError("Missing Orchestrator readiness records")
        comments.extend(
            comment for comment in batch
            if comment.get("user", {}).get("id") == OWNER_ID
            and comment.get("issue_url") == f"https://api.github.com/repos/{repo}/issues/{number}"
        )
        if len(batch) < 100:
            break
        page += 1
    head_inventory = declared_inventory(git, head)
    if head_inventory == CURRENT_INVENTORY:
        return _accepted_review_v2(git, github, pr, base, head, tree, comments)

    matches = []
    for comment in comments:
        for line in (comment.get("body") or "").splitlines():
            if not line.startswith("Accepted integration: "):
                continue
            evidence = _decode_json(line.removeprefix("Accepted integration: ").encode(),
                                    "Orchestrator readiness")
            if evidence.get("head") == head and evidence.get("base") == base:
                matches.append((comment, evidence))
    if len(matches) != 1:
        raise ReleaseError("Missing or ambiguous Orchestrator readiness for the exact PR")
    comment, evidence = matches[0]
    if (not comment["created_at"] <= comment["updated_at"] <= pr["merged_at"]
            or evidence.get("tree") != tree or evidence.get("independent_review") != "accepted"
            or evidence.get("orchestrator_inspection") != "accepted"
            or evidence.get("required_ci") != "passed" or not evidence.get("checks")
            or evidence.get("verdict") != "READY"
            or evidence.get("acceptance_protocol", 1) != 1):
        raise ReleaseError("Readiness does not establish the checked integration tree")
    baseline = (BASELINE if repo == "danielbyon/development-process"
                else os.environ.get("QUALIFIED_FIXTURE_SHA", BASELINE))
    return {
        "acceptance": f"issuecomment-{comment['id']}:{_digest(comment['body'])}",
        "checks": evidence["checks"],
        "compatibility": evidence.get("compatibility"),
        "compatibility_reference": baseline,
        "compatibility_reference_evidence": "historical:BASELINE",
        "compatibility_baseline": baseline,
        "compatibility_baseline_evidence": "historical:BASELINE",
        "affected_hosts": evidence.get("affected_hosts", []),
        "inventory": evidence.get("inventory", LEGACY_INVENTORY),
        "threat_model_blob": evidence.get("threat_model_blob"),
        "acceptance_protocol": 1,
        "acceptance_created_at": comment["created_at"],
        "historical_acceptance": False,
    }


def _source_pr(git, github, sha):
    repo = github.repository
    associated = github.api(f"/repos/{repo}/commits/{sha}/pulls", token="github")
    matches = [pr for pr in associated if pr.get("merge_commit_sha") == sha and pr.get("merged_at")
               and pr["base"]["ref"] == "main"]
    if len(matches) != 1:
        raise ReleaseError("Missing unique main integration PR for selected first-parent commit")
    pr = github.api(f"/repos/{repo}/pulls/{matches[0]['number']}", token="github")
    parents = git.parents(sha)
    if (len(parents) != 2 or pr["base"]["ref"] != "main" or pr["merge_commit_sha"] != sha
            or not pr["merged_at"] or pr["state"] != "closed"
            or pr["head"]["sha"] != parents[1] or git.tree(sha) != git.tree(parents[1])
            or not git.is_ancestor(parents[0], parents[1])):
        raise ReleaseError("Source merge does not preserve the reviewed up-to-date head tree")
    return (pr, *parents)


def _verify_source_eligibility(git, github, source_sha, main_sha, required):
    """Walk mechanical merges back to the accepted substantive implementation."""
    if not git.first_parent_contains(source_sha, main_sha):
        raise ReleaseError("Selected source is not on authenticated main's first-parent history")
    revision_inventory = declared_inventory(git, source_sha)
    validate_inventory(git, source_sha, revision_inventory)
    sha = source_sha
    selected = None
    while True:
        pr, base, head = _source_pr(git, github, sha)
        tree = git.tree(sha)
        mechanical = pr["user"]["login"] == os.environ["RELEASE_APP_SLUG"] + "[bot]"
        is_preparation = False
        if not mechanical:
            acceptance = _accepted_review(git, github, pr, base, head, tree)
            checks = acceptance["checks"]
        else:
            body = pr["body"]
            if (pr.get("merged_by", {}).get("id") != 41898282
                    or _seal(body) not in git.run("log", "-1", "--format=%B", sha).splitlines()):
                raise ReleaseError("Missing protected mechanical merge evidence")
            if contains_record_marker(body):
                is_preparation = True
                record = parse_release_record(body)
                prepared = _prepared(record)
                if (record["bridge_sha"] != head or record["base_sha"] != base
                        or int(record["preparation_pr"]) != pr["number"]):
                    raise ReleaseError("Preparation source does not match its protected merge")
                validate_prepared_lineage(git, prepared, Version.parse(record["version"][1:]), github.repository)
                _app_check(github, record, True)
                _operation_evidence(github, record, True)
                checks = json.loads(record["qualification_evidence"])["prepared"]
            else:
                data = json.loads(body.split(PROMOTION_MARKER)[-1])
                version = Version.from_tag(data["tag"])
                expected = catalog_with_release(_load_catalog(git, base), github.repository, version, data["tag"])
                blob = (json.dumps(expected, indent=2, ensure_ascii=False) + "\n").encode()
                if (not version or data["head"] != head or data["base"] != base or data["tree"] != tree
                        or git.parents(head) != [base] or git.write_tree(base, {CATALOG: blob}) != tree
                        or data["target"] != github.resolve_tag(data["tag"])):
                    raise ReleaseError("Catalog merge exceeds its mechanical authorization")
                native = github.release(data["release_id"])
                validate_release_record({**native, "resolved_target_sha": data["target"]},
                                        release_id=data["release_id"], tag=data["tag"], target_sha=data["target"])
                _publication_evidence(github, data)
                checks = data["checks"]
        workflow_blob = None
        if declared_inventory(git, head) == LEGACY_INVENTORY and github.repository != SANDBOX:
            workflow_blob = git.run("rev-parse", "--verify", f"{head}:.github/workflows/ci.yml", check=False)
        _ci_evidence(github, checks, required, head, retained=True,
                     candidate=is_preparation, workflow_blob=workflow_blob)
        if selected is None:
            selected = {**pr, "checked_tree": tree}, checks
        if not mechanical:
            selected[0]["substantive_tree"] = tree
            selected[0]["substantive_head"] = head
            selected[0]["substantive_base"] = base
            selected[0]["substantive_pr"] = pr["number"]
            selected[0]["acceptance"] = acceptance["acceptance"]
            selected[0]["compatibility"] = acceptance["compatibility"]
            selected[0]["compatibility_reference"] = acceptance.get("compatibility_reference")
            selected[0]["compatibility_reference_evidence"] = acceptance.get(
                "compatibility_reference_evidence")
            selected[0]["compatibility_baseline"] = acceptance.get("compatibility_baseline")
            selected[0]["compatibility_baseline_evidence"] = acceptance.get(
                "compatibility_baseline_evidence")
            selected[0]["affected_hosts"] = acceptance.get("affected_hosts", [])
            selected[0]["published_host_checks"] = acceptance.get("published_host_checks", {})
            selected[0]["inventory"] = acceptance.get("inventory", LEGACY_INVENTORY)
            selected[0]["revision_inventory"] = revision_inventory
            selected[0]["threat_model_blob"] = acceptance.get("threat_model_blob")
            selected[0]["acceptance_protocol"] = acceptance.get("acceptance_protocol", 1)
            selected[0]["acceptance_created_at"] = acceptance.get("acceptance_created_at")
            selected[0]["historical_acceptance"] = acceptance.get("historical_acceptance", False)
            if selected[0]["inventory"] != revision_inventory:
                raise ReleaseError("Accepted inventory does not match the selected source")
            required_protocol = 2 if revision_inventory == CURRENT_INVENTORY else 1
            if selected[0].get("acceptance_protocol") != required_protocol:
                raise ReleaseError("Accepted integration does not use the required acceptance protocol")
            return selected
        sha = base


PUBLICATION_CHECK = "Native Skill publication authorization"


def _publication_key(data):
    return f"publish:{data['release_id']}:{data['tag']}:{data['target']}:"


def _verify_publication_check(github, data, actor, retained, *, created=False):
    check_id = actor["authorization_check"]
    check = _read_app_check(github, data["target"], check_id, retained, created)
    if check is None and retained:
        return
    run_id = actor["run_id"]
    if (check["id"] != check_id or check["head_sha"] != data["target"]
            or check["name"] != PUBLICATION_CHECK or check["app"]["id"] != int(os.environ["RELEASE_APP_ID"])
            or check["status"] != "completed" or check["conclusion"] != "success"
            or check["external_id"] != _publication_key(data) + run_id + ":" + actor["controller_sha"]
            or check["details_url"] != _run_url(github.repository, run_id)):
        raise ReleaseError("Invalid App publication authorization")


def _publication_checks(github, data):
    return [c for c in _commit_checks(github, data["target"])
            if c["name"] == PUBLICATION_CHECK and c["app"]["id"] == int(os.environ["RELEASE_APP_ID"])
            and (c.get("external_id") or "").startswith(_publication_key(data))]


def _original_publication(github, data):
    """Recover the dispatch from independent App evidence, even for a draft prepared earlier."""
    checks = _publication_checks(github, data)
    if len(checks) != 1:
        raise ReleaseError("Missing or ambiguous original publication authorization")
    check, = checks
    run_id, sha = check["external_id"].removeprefix(_publication_key(data)).split(":")
    if not run_id.isdigit() or not SHA.fullmatch(sha):
        raise ReleaseError("Invalid original publication dispatch")
    actor = {"route": "GITHUB_TOKEN controller", "run_id": run_id, "controller_sha": sha,
             "id": OWNER_ID, "triggering_actor_id": OWNER_ID, "run_attempt": 1,
             "authorization_check": check["id"]}
    _publication_evidence(github, {**data, "publication": actor}, retained=False)
    return actor


def _verify_relay(github, data, run_id, retained):
    run = github.api(f"/repos/{github.repository}/actions/runs/{run_id}",
                     token="github", check=not retained)
    if run is None and retained:
        return
    authorize_owner_run(run, run_id, "1", "refs/heads/main")
    if (run["path"] != ".github/workflows/release-event-relay.yml"
            or run["conclusion"] != "success" or run["event"] != "release"
            or run["head_repository"]["full_name"] != github.repository
            or run["head_sha"] != data["target"] or run["head_branch"] != data["tag"]
            or run["display_title"] != f"release-id={data['release_id']} tag={data['tag']}"):
        raise ReleaseError("Contradictory publication relay evidence")


def _publication_evidence(github, data, retained=True, *, created=False):
    actor = data["publication"]
    if (actor["id"] != OWNER_ID or actor["triggering_actor_id"] != OWNER_ID
            or actor["run_attempt"] != 1):
        raise ReleaseError("Missing original publication authority")
    if actor["route"] not in ("release-event", "D17 Owner dispatch", "GITHUB_TOKEN controller", "promotion recovery"):
        raise ReleaseError("Unknown publication authority")
    relay = actor["route"] == "release-event"
    if relay:
        controller_id = actor["controller_run_id"]
        controller = github.api(f"/repos/{github.repository}/actions/runs/{controller_id}",
                                token="github", check=not retained)
        if controller is not None:
            authorize_owner_run(controller, str(controller_id), "1", "refs/heads/main")
            if (controller["event"] != "workflow_run" or controller["head_branch"] != "main"
                    or controller["head_sha"] != actor["controller_sha"]
                    or controller["path"] != ".github/workflows/native-skill-release-controller.yml"):
                raise ReleaseError("Contradictory release-event controller record")
        _verify_relay(github, data, actor["relay_run_id"], retained)
        return
    if actor["route"] == "promotion recovery":
        if actor["prior_relay"] is not None:
            if actor["original_authorization"] is not None:
                raise ReleaseError("Conflicting publication recovery routes")
            _verify_relay(github, data, actor["prior_relay"], retained)
        else:
            original = actor["original_authorization"]
            if not original or original.get("route") != "GITHUB_TOKEN controller":
                raise ReleaseError("Missing original automated authorization")
            _publication_evidence(github, {**data, "publication": original}, retained)
    if actor["route"] == "GITHUB_TOKEN controller":
        _verify_publication_check(github, data, actor, retained, created=created)
    title = "Native Skill release publish"
    if actor["route"] == "D17 Owner dispatch":
        title = (f"Native Skill release reconcile {data['release_id']} {data['tag']} {data['target']} "
                 f"{actor['preparation_pr']} {actor['preparation_check']}")
        if (str(actor["preparation_pr"]) != str(data.get("preparation_pr"))
                or str(actor["preparation_check"]) != str(data.get("preparation_check"))):
            raise ReleaseError("D17 preparation identity is inconsistent")
    if "catalog_dispatch" in data:
        # An open catalog PR can outlive the D17 run that qualified its head.
        # Only the fresh dispatch ID may differ on this unchanged base.
        prior = data["catalog_dispatch"]
        if (actor["route"] != "D17 Owner dispatch" or prior["run_id"] == actor["run_id"]
                or prior != {**actor, "run_id": prior["run_id"]}):
            raise ReleaseError("D17 recovery conflicts with the catalog dispatch")
        original = dict(data, publication=prior)
        del original["catalog_dispatch"]
        _publication_evidence(github, original, retained)
    run_id = actor["run_id"]
    run = github.api(f"/repos/{github.repository}/actions/runs/{run_id}",
                     token="github", check=not retained)
    if run is None and retained:
        return
    validate_recorded_owner_dispatch(run, run_id, "1")
    if run["head_sha"] != actor["controller_sha"] or run["display_title"] != title:
        raise ReleaseError("Contradictory publication controller identity")


def _operation_evidence(github, record, retained):
    run_id = record["operation_run_id"]
    run = github.api(f"/repos/{github.repository}/actions/runs/{run_id}",
                     token="github", check=not retained)
    if run is None and retained:
        return
    validate_recorded_owner_dispatch(run, run_id, record["operation_run_attempt"])
    if run.get("head_sha") != record["operation_workflow_sha"]:
        raise ReleaseError("Preparation controller SHA conflicts with accepted evidence")


def _prepared(record):
    return PreparedRevision(*(record[k] for k in (
        "source_sha", "source_tree", "candidate_sha", "candidate_tree",
        "bridge_sha", "bridge_tree", "base_sha", "base_tree")),
        None if record["previous_tag"] == "none" else record["previous_tag"],
        record.get("source_inventory"), record.get("base_inventory"))


def _load_catalog(git: GitRepository, main_sha: str) -> dict[str, Any]:
    return _decode_json(git.show(main_sha, CATALOG), "OpenAI/Codex catalog")


def _catalog_source(catalog):
    return next((p["source"] for p in catalog["plugins"]
                 if isinstance(p, dict) and p.get("name") == "development-process"), None)


def _catalog_tag(catalog: dict[str, Any]) -> str | None:
    plugins = catalog.get("plugins")
    if not isinstance(plugins, list):
        raise ReleaseError("OpenAI/Codex catalog is malformed")
    matches = [entry for entry in plugins if isinstance(entry, dict)
               and entry.get("name") == "development-process"]
    if len(matches) > 1:
        raise ReleaseError("OpenAI/Codex catalog has duplicate plugin entries")
    if not matches:
        return None
    source = matches[0].get("source")
    if not isinstance(source, dict):
        raise ReleaseError("Current catalog entry has no immutable release source")
    tag = source.get("ref")
    if not isinstance(tag, str):
        raise ReleaseError("Current catalog entry has no immutable release tag")
    return tag


def _version_floor(git: GitRepository, github: GitHub, source_sha: str,
                   main_sha: str, catalog: dict[str, Any],
                   exclude_release_id: int | None = None) -> Version:
    versions: list[Version] = []
    for commit in (source_sha, main_sha):
        manifest = _decode_json(git.show(commit, f"{PACKAGE}/plugin.json"), "Plugin manifest")
        versions.append(Version.parse(manifest.get("version", "")))
    tag = _catalog_tag(catalog)
    if tag:
        version = Version.from_tag(tag)
        if version is None:
            raise ReleaseError("Current production catalog tag is not a final SemVer release")
        versions.append(version)
    for release in github.list_releases():
        if exclude_release_id is not None and release.get("id") == exclude_release_id:
            continue
        version = Version.from_tag(str(release.get("tag_name", "")))
        if version:
            versions.append(version)
    for existing, _ in git.tags():
        version = Version.from_tag(existing)
        if version:
            versions.append(version)
    return max(versions)


def _run_url(repository: str, run_id: str) -> str:
    return f"https://github.com/{repository}/actions/runs/{run_id}"


def _prepare_pr_body(prepared: PreparedRevision, version: Version, source_pr: int,
                     operation: str, previous_tag: str | None) -> str:
    return "\n".join((
        "Automated native Skill release preparation.",
        "",
        "This PR contains only the deterministic package version and immutable documentation-reference update.",
        "The release tag will point to the separately recorded candidate commit; this bridge keeps current main content.",
        "",
        f"- Operation: `{operation}`",
        f"- Version: `v{version}`",
        f"- Selected source: `{prepared.source_sha}` ({prepared.source_tree})",
        f"- Source integration PR: #{source_pr}",
        f"- Release candidate: `{prepared.candidate_sha}` ({prepared.candidate_tree})",
        f"- Bridge: `{prepared.bridge_sha}` ({prepared.bridge_tree})",
        f"- Protected base: `{prepared.base_sha}` ({prepared.base_tree})",
        f"- Previous applicable SemVer tag: `{previous_tag or 'none'}`",
        "- The qualification record identifies the applicable host evidence.",
    ))


def _promotion_pr_body(record: dict[str, str], release: dict[str, Any],
                       attestation: str) -> str:
    release_author = (release.get("author") or {}).get("login", "unknown")
    publication_actor = release.get("publication_actor") or {}
    if publication_actor.get("route") == "release-event":
        actor_line = (
            f"- Publication event actor: `{publication_actor.get('login', 'unknown')}` "
            f"(ID `{publication_actor.get('id', 'unobserved')}`), relay run `"
            f"{publication_actor.get('relay_run_id', 'not observed')}`."
        )
    elif publication_actor.get("route") == "promotion recovery":
        actor_line = f"- Promotion recovery by Owner dispatch {publication_actor['run_id']}. No new publication."
    elif publication_actor.get("route") == "D17 Owner dispatch":
        actor_line = (
            "- Publication route: `D17 Owner dispatch`; original UI publisher not observed; "
            f"reconciliation run `{publication_actor.get('run_id', 'not recorded')}`."
        )
    else:
        actor_line = (
            f"- Publication route: `{publication_actor.get('route', 'GITHUB_TOKEN controller')}`; "
            f"publishing Owner dispatch `{publication_actor.get('run_id', 'not recorded')}` "
            f"(actor ID `{publication_actor.get('id', 'unobserved')}`)."
        )
    return "\n".join((
        "Automated OpenAI/Codex catalog promotion for a verified immutable native release.",
        "",
        f"- Release: `{record['version']}` (ID `{release['id']}`)",
        f"- Target candidate: `{record['candidate_sha']}` / tree `{record['candidate_tree']}`",
        f"- Selected source: `{record['source_sha']}` / tree `{record['source_tree']}`",
        f"- Preparation PR: #{record['preparation_pr']}; qualification Check Run `{record['preparation_check_run']}`",
        f"- Release author: `{release_author}`",
        actor_line,
        f"- Native attestation: {attestation}",
        f"- Previous applicable tag: `{record['previous_tag']}`",
        f"- Compatibility disposition: `{record['compatibility']}`",
        "- Claude catalog: unchanged.",
        "",
        "This PR changes only `.agents/plugins/marketplace.json`. The controller rechecks source ancestry, release identity, immutable status, attestation, catalog state, and required CI before protected merge.",
    ))


class ReleaseController:
    """Coordinate preparation, native publication verification, and catalog promotion."""

    def __init__(self, root: Path, repository: str, runner: CommandRunner | None = None):
        self.runner = runner or CommandRunner()
        self.git = GitRepository(root, self.runner)
        self.github = GitHub(repository, self.runner)
        self.repository = repository
        self.owner, self.repo = repository.split("/", 1)

    def authorize_dispatch(self) -> dict[str, Any]:
        run_id = os.environ.get("GITHUB_RUN_ID", "")
        attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "")
        if not run_id.isdigit() or not attempt.isdigit():
            raise ReleaseError("Workflow run identity is unavailable")
        run = self.github.current_run(run_id)
        authorize_owner_run(run, run_id, attempt, os.environ.get("GITHUB_REF", ""))
        if run.get("event") != "workflow_dispatch" or run.get("head_branch") != "main":
            raise ReleaseError("This controller operation requires a direct Owner dispatch")
        expected_path = ".github/workflows/native-skill-release-controller.yml"
        expected_ref = f"{self.repository}/{expected_path}@refs/heads/main"
        if (run.get("path") != expected_path
                or run.get("head_sha") != os.environ.get("GITHUB_WORKFLOW_SHA")
                or os.environ.get("GITHUB_WORKFLOW_REF") != expected_ref):
            raise ReleaseError("Release dispatch did not execute the trusted controller from main")
        return run

    def preflight(self) -> tuple[str, list[str]]:
        if os.environ.get("GITHUB_REF") != "refs/heads/main":
            raise ReleaseError("Release controller must execute from main")
        current = self.github.api(f"/repos/{self.repository}/branches/main", token="github")
        main_sha = current.get("commit", {}).get("sha") if isinstance(current, dict) else None
        if not isinstance(main_sha, str) or not SHA.fullmatch(main_sha):
            raise ReleaseError("Could not resolve the protected main commit")
        workflow_sha = os.environ.get("GITHUB_WORKFLOW_SHA", "")
        if workflow_sha != main_sha:
            raise ReleaseError("Trusted controller revision is stale relative to protected main")
        self.git.run("fetch", "origin", "+refs/heads/main:refs/remotes/origin/main", "--tags")
        local_main = self.git.resolve("refs/remotes/origin/main")
        if local_main != main_sha:
            raise ReleaseError("Checked-out main is stale; no release mutation was attempted")
        required = validate_protection(self.github.rulesets(), "main", "main")
        if not self.github.immutable_releases_enabled():
            raise ReleaseError("Immutable releases are not enabled for this repository")
        if not self.github.workflow_token_defaults_are_read_only():
            raise ReleaseError("Repository Actions default token permissions are not read-only")
        app_id = os.environ.get("RELEASE_APP_ID", "")
        app_slug = os.environ.get("RELEASE_APP_SLUG", "")
        if not app_id.isdigit() or not re.fullmatch(r"[A-Za-z0-9-]+", app_slug):
            raise ReleaseError("Release App identity is unavailable or malformed")
        self.github.app_permissions()
        return main_sha, required

    def _refresh_preparation_base(self, source_sha: str, version: Version,
                                  stale_pr: dict[str, Any]) -> tuple[str, str | None]:
        """Refresh the main base and recheck the version floor before replacement."""
        current = self.github.api(f"/repos/{self.repository}/branches/main", token="github")
        main_sha = current.get("commit", {}).get("sha") if isinstance(current, dict) else None
        if not isinstance(main_sha, str) or not SHA.fullmatch(main_sha):
            raise ReleaseError("Could not resolve the updated protected main commit")
        self.git.run("fetch", "origin", "+refs/heads/main:refs/remotes/origin/main", "--tags")
        if self.git.resolve("refs/remotes/origin/main") != main_sha:
            self.github.close_pull_request(stale_pr["number"])
            raise ReleaseError("Protected main advanced while refreshing the preparation base")
        floor = _version_floor(
            self.git, self.github, source_sha, main_sha,
            _load_catalog(self.git, main_sha),
        )
        if version <= floor:
            self.github.close_pull_request(stale_pr["number"])
            raise ReleaseError(
                f"Requested version v{version} is no longer newer than current v{floor}"
            )
        return main_sha, self._previous(source_sha)

    def resolve_source(self, source_ref: str | None, main_sha: str) -> str:
        """Resolve a full SHA or branch name once, without checking out selected source."""
        if not source_ref or source_ref == "main":
            return main_sha
        if SHA.fullmatch(source_ref):
            return self.git.resolve(source_ref)
        branch = source_ref.removeprefix("refs/heads/")
        checked = self.git.run("check-ref-format", "--branch", branch, check=False)
        if not checked:
            raise ReleaseError("Selected source must be a branch name or full commit SHA")
        remote_ref = f"refs/remotes/origin/{branch}"
        self.git.run("fetch", "origin", f"+refs/heads/{branch}:{remote_ref}")
        return self.git.resolve(remote_ref)

    def prepare(self, version_text: str, source_ref: str | None,
                operation: str) -> dict[str, Any]:
        if operation not in {"draft", "publish"}:
            raise ReleaseError("Preparation operation must be draft or publish")
        run = self.authorize_dispatch()
        main_sha, required = self.preflight()
        source_sha = self.resolve_source(source_ref, main_sha)
        version = Version.parse(version_text)
        tag = f"v{version}"

        existing = self._release_by_tag(tag)
        if existing is not None:
            if existing.get("draft") is False:
                if operation != "publish" or source_ref != source_sha:
                    raise ReleaseError("Published recovery requires the original full source SHA and publish request")
                return self._resume_publication(existing, source_sha, tag, required, run)
            try:
                record = parse_release_record(existing.get("body", ""))
            except ReleaseError:
                if contains_record_marker(existing.get("body", "")):
                    raise
                recovered = self._recover_preparation(version, source_sha, required, operation)
                if recovered is None:
                    raise ReleaseError("Existing release has no recoverable exact preparation record")
                draft, record = recovered
                if operation == "draft":
                    self._summary({"release_id": draft["id"], "tag": tag,
                                   "target_sha": record["candidate_sha"], "draft": True,
                                   "recovered": True})
                    return draft
                return self._publish_and_promote(draft, tag, record, required, run)
            if record["source_sha"] != source_sha or record["version"] != tag:
                raise ReleaseError("Existing version belongs to a different source or preparation")
            if not self._verify_preparation_record(
                record, int(record["preparation_pr"]),
                int(record["preparation_check_run"]), required, allow_durable_evidence=True,
            ):
                raise ReleaseError("Existing preparation evidence is incomplete or inconsistent")
            if existing.get("draft") is True:
                existing = self._create_or_resume_draft(
                    tag, record["candidate_sha"],
                    None if record["previous_tag"] == "none" else record["previous_tag"],
                    existing.get("body", ""),
                )
                if operation == "draft":
                    self._summary({"release_id": existing["id"], "tag": tag,
                                   "target_sha": record["candidate_sha"], "draft": True,
                                   "recovered": True})
                    return existing
                return self._publish_and_promote(existing, tag, record, required, run)
            raise ReleaseError("Existing release state conflicts with the requested operation")

        recovered = self._recover_preparation(version, source_sha, required, operation)
        if recovered is not None:
            draft, record = recovered
            if operation == "draft":
                self._summary({"release_id": draft["id"], "tag": tag,
                               "target_sha": record["candidate_sha"], "draft": True,
                               "recovered": True})
                return draft
            return self._publish_and_promote(draft, tag, record, required, run)

        source_pr, source_checks = _verify_source_eligibility(
            self.git, self.github, source_sha, main_sha, required,
        )
        compatibility = self._compatibility(source_pr, source_sha)
        catalog = _load_catalog(self.git, main_sha)
        floor = _version_floor(self.git, self.github, source_sha, main_sha, catalog)
        if version <= floor:
            raise ReleaseError(f"Requested version v{version} must be newer than v{floor}")

        source_inventory = source_pr["revision_inventory"]
        base_inventory = declared_inventory(self.git, main_sha)
        prepared = prepare_revisions(
            self.git, source_sha, main_sha, str(version), self.repository,
            source_inventory, base_inventory,
        )
        threat_model_blob = (
            self.git.blob_sha(prepared.candidate_sha, "docs/THREAT_MODEL.md")
            if source_inventory == CURRENT_INVENTORY else "none"
        )
        if self._previous(source_sha) != prepared.previous_tag:
            raise ReleaseError("Release predecessor changed before preparation")
        # Recheck the API-owned source and main identities immediately before creating a branch.
        current = self.github.api(f"/repos/{self.repository}/branches/main", token="github")
        if current.get("commit", {}).get("sha") != main_sha:
            raise ReleaseError("Protected main advanced during preparation; retry from a new Owner dispatch")
        source_check_links = [item["link"] for item in source_checks
                              if isinstance(item.get("link"), str)]
        prepared, pr, check_run_id, record_text = self._integrate_preparation(
            prepared, version, source_pr["number"], required, operation,
            prepared.previous_tag, run, source_check_links, source_checks,
            source_pr["acceptance"], compatibility,
            threat_model_blob,
            source_pr["compatibility_reference"],
            source_pr["compatibility_reference_evidence"],
            source_pr["compatibility_baseline"],
            source_pr["compatibility_baseline_evidence"],
        )
        self._verify_integrated_candidate(prepared, pr)
        record = parse_release_record(record_text)
        self.git.run("fetch", "--tags", "origin")
        if any(existing_tag == tag for existing_tag, _ in self.git.tags()):
            raise ReleaseError("A Git tag already occupies the requested release version")
        draft = self._create_or_resume_draft(
            tag, prepared.candidate_sha, prepared.previous_tag, record_text,
        )
        if operation == "draft":
            self._summary({"release_id": draft["id"], "tag": tag,
                           "target_sha": prepared.candidate_sha, "draft": True,
                           "preparation_pr": pr["number"], "check_run_id": check_run_id})
            return draft
        return self._publish_and_promote(draft, tag, record, required, run)

    def _recover_preparation(self, version: Version, source_sha: str,
                             required: list[str], operation: str
                             ) -> tuple[dict[str, Any], dict[str, str]] | None:
        """Resume one exact open or merged preparation PR after an interrupted run."""
        title = f"chore(release): prepare v{version}"
        candidates = [pr for pr in self.github.list_pull_requests()
                      if pr.get("title") == title]
        matching: list[tuple[dict[str, Any], dict[str, str]]] = []
        app_slug = os.environ.get("RELEASE_APP_SLUG", "")
        expected_login = f"{app_slug}[bot]" if app_slug else ""
        for pr in candidates:
            body = pr.get("body") or ""
            if not contains_record_marker(body):
                if pr.get("state") == "open":
                    user = pr.get("user") or {}
                    if (not expected_login or user.get("login") != expected_login
                            or f"Version: `v{version}`" not in body):
                        raise ReleaseError("An open preparation PR has no trustworthy recovery identity")
                    if f"Selected source: `{source_sha}`" not in body:
                        raise ReleaseError("The requested version is already prepared for a different source")
                    self.github.close_pull_request(pr["number"])
                continue
            record = parse_release_record(body)
            if record["version"] != f"v{version}":
                continue
            user = pr.get("user") or {}
            if not expected_login or user.get("login") != expected_login:
                raise ReleaseError("Preparation PR was not authored by the narrowly scoped release App")
            if record["source_sha"] != source_sha:
                if pr.get("state") == "open" or pr.get("merged_at"):
                    raise ReleaseError("The requested version is already prepared for a different source")
                continue
            labels = {item.get("name") for item in pr.get("labels", [])
                      if isinstance(item, dict)}
            if "release-administration" not in labels:
                self.github.add_label(pr["number"], "release-administration")
            matching.append((pr, record))
        merged = [(pr, record) for pr, record in matching if pr.get("merged_at")]
        open_prs = [(pr, record) for pr, record in matching
                    if pr.get("state") == "open" and not pr.get("merged_at")]
        if len(merged) > 1 or len(open_prs) > 1 or (merged and open_prs):
            raise ReleaseError("Multiple preparation PRs claim the same source and version")
        selected = merged[0] if merged else (open_prs[0] if open_prs else None)
        if selected is None:
            return None
        pr, record = selected
        if not self._verify_preparation_record(
            record, int(record["preparation_pr"]), int(record["preparation_check_run"]),
            required, require_merged=bool(pr.get("merged_at")), allow_durable_evidence=bool(pr.get("merged_at")),
        ):
            raise ReleaseError("Interrupted preparation PR does not have complete verifiable evidence")
        if not pr.get("merged_at"):
            current = self.github.api(f"/repos/{self.repository}/branches/main", token="github")
            if current.get("commit", {}).get("sha") != record["base_sha"]:
                self.github.close_pull_request(pr["number"])
                return None
            self.github.wait_for_required_checks(pr["number"], required)
            current = self.github.api(f"/repos/{self.repository}/branches/main", token="github")
            if current.get("commit", {}).get("sha") != record["base_sha"]:
                self.github.close_pull_request(pr["number"])
                return None
            latest_pr = self.github.api(
                f"/repos/{self.repository}/pulls/{pr['number']}", token="github",
            )
            if "release-administration" not in {item["name"] for item in latest_pr.get("labels", [])}:
                raise ReleaseError("Preparation lost its release-administration label")
            if (latest_pr.get("body") != pr["body"]
                    or latest_pr.get("head", {}).get("sha") != record["bridge_sha"]
                    or latest_pr.get("base", {}).get("ref") != "main"
                    or latest_pr.get("base", {}).get("sha") != record["base_sha"]):
                raise ReleaseError("Recovered preparation PR head changed after verification")
            if validate_protection(self.github.rulesets(), "main", "main") != required:
                raise ReleaseError("Main protection changed during recovered preparation")
            if normalize_check_evidence(self.github.required_pr_checks(pr["number"], required)) != json.loads(
                    record["qualification_evidence"])["prepared"]:
                raise ReleaseError("Recovered preparation CI changed before merge")
            merged_record = self.github.merge_pull_request(
                pr["number"], record["bridge_sha"], pr["body"],
            )
            if merged_record.get("merged") is not True:
                raise ReleaseError("Recovered preparation PR did not merge under current protection")
            pr = self.github.api(
                f"/repos/{self.repository}/pulls/{pr['number']}", token="github",
            )
            if not pr.get("merged_at"):
                raise ReleaseError("Recovered preparation merge has no durable merged PR record")
            self.git.run("fetch", "origin", "+refs/heads/main:refs/remotes/origin/main", "--tags")
            if not self._verify_preparation_record(
                record, int(record["preparation_pr"]),
                int(record["preparation_check_run"]), required,
            ):
                raise ReleaseError("Recovered preparation PR failed post-merge verification")
        tag = record["version"]
        existing_release = self._release_by_tag(tag)
        if existing_release is None:
            self.git.run("fetch", "--tags", "origin")
            if any(existing_tag == tag for existing_tag, _ in self.git.tags()):
                raise ReleaseError("An unassociated Git tag occupies the recovered release version")
        draft = self._create_or_resume_draft(
            tag, record["candidate_sha"],
            None if record["previous_tag"] == "none" else record["previous_tag"],
            pr.get("body", ""),
        )
        return draft, record

    def _before_release(self, record, required, draft=None):
        """Recheck live authority after our own merge, including resumed operations."""
        self.git.run("fetch", "origin", "+refs/heads/main:refs/remotes/origin/main", "--tags")
        main = self.git.resolve("refs/remotes/origin/main")
        if (not self.git.first_parent_contains(os.environ["GITHUB_WORKFLOW_SHA"], main)
                or self.git.run("diff", "--name-only", os.environ["GITHUB_WORKFLOW_SHA"], main,
                                "--", ".github/workflows", "scripts", ".github/release.yml")):
            raise ReleaseError("Trusted controller changed before release mutation")
        if not self._verify_preparation_record(
                record, int(record["preparation_pr"]), int(record["preparation_check_run"]),
                required, allow_durable_evidence=True, before_publication=draft is not None):
            raise ReleaseError("Release lacks accepted protected preparation")
        tag = record["version"]
        version = Version.parse(tag[1:])
        prepared = _prepared(record)
        mixed = (prepared.source_inventory is not None
                 and prepared.base_inventory is not None
                 and prepared.source_inventory != prepared.base_inventory)
        existing_draft = (draft["id"]
                          if draft is not None and draft.get("draft") is True else None)
        floor = _version_floor(self.git, self.github, record["source_sha"], main,
                               _load_catalog(self.git, main),
                               exclude_release_id=existing_draft)
        if self._previous(record["source_sha"]) != prepared.previous_tag:
            raise ReleaseError("Stale version or release-note predecessor")
        if (version <= floor if mixed else version != floor):
            raise ReleaseError("Stale version or release-note predecessor")
        self.github.app_permissions()
        if (validate_protection(self.github.rulesets(), "main", "main") != required
                or not self.github.workflow_token_defaults_are_read_only()
                or not self.github.immutable_releases_enabled()
                or self.github.api(f"/repos/{self.repository}/branches/main",
                                   token="github")["commit"]["sha"] != main):
            raise ReleaseError("Release capability, protection or main changed")
        current = self._release_by_tag(tag)
        if draft is None:
            if current or self.github.tag_exists(tag):
                raise ReleaseError("Requested tag or draft is occupied")
            return
        if not current or current["id"] != draft["id"]:
            raise ReleaseError("Draft identity changed before publication")
        observed = self.github.release(draft["id"])
        if any(observed.get(key) != draft.get(key) for key in ("id", "body", "name", "updated_at")):
            raise ReleaseError("Draft metadata changed during publication")
        self._validate_draft(observed, tag, record["candidate_sha"], record)
        if not self.github.immutable_releases_enabled():
            raise ReleaseError("Immutable release capability changed before publication")

    def _publish_and_promote(self, draft: dict[str, Any], tag: str,
                             record: dict[str, str], required: list[str],
                             publication_run: dict[str, Any]) -> dict[str, Any]:
        run = self.authorize_dispatch()
        if (run["id"] != publication_run["id"] or os.environ.get("OPERATION") != "publish"
                or run.get("display_title") != "Native Skill release publish"):
            raise ReleaseError("Missing original publication authorization")
        release_id = draft["id"]
        data = {"release_id": release_id, "tag": tag, "target": record["candidate_sha"]}
        # Do not record authorization for an ineligible or already published draft.
        self._check_hold()
        self._before_release(record, required, draft)
        existing = _publication_checks(self.github, data)
        if existing:
            # A previous publication dispatch may have recorded its exact App
            # authorization before an interruption or a hold stopped the public
            # PATCH. Resume that one exact authorization without issuing another.
            if len(existing) != 1:
                raise ReleaseError("Draft has ambiguous publication authorization. Reconcile before retrying")
            actor = _original_publication(self.github, data)
            main = self.github.api(f"/repos/{self.repository}/branches/main", token="github")
            main_sha = main.get("commit", {}).get("sha") if isinstance(main, dict) else None
            if (not isinstance(main_sha, str) or not SHA.fullmatch(main_sha)
                    or not self.git.first_parent_contains(actor["controller_sha"], main_sha)):
                raise ReleaseError("Original publication controller is outside protected history")
            observed = _publication_checks(self.github, data)
            if (len(observed) != 1
                    or observed[0]["id"] != actor["authorization_check"]):
                raise ReleaseError("Draft publication authorization changed before publication")
            # Recheck live eligibility after reading and validating prior authority.
            self._check_hold()
            self._before_release(record, required, draft)
        else:
            self._check_hold()
            # Bind a later publish dispatch independently of the sealed draft preparation.
            proof = self.github.api(f"/repos/{self.repository}/check-runs", method="POST", body={
                "name": PUBLICATION_CHECK, "head_sha": data["target"], "status": "completed",
                "conclusion": "success", "details_url": _run_url(self.repository, str(run["id"])),
                "external_id": _publication_key(data) + str(run["id"]) + ":" + run["head_sha"],
            })
            actor = {"route": "GITHUB_TOKEN controller", "authorization_check": proof["id"],
                     "id": run["actor"]["id"], "triggering_actor_id": run["triggering_actor"]["id"],
                     "run_id": str(run["id"]), "controller_sha": run["head_sha"],
                     "run_attempt": run["run_attempt"]}
            _publication_evidence(self.github, {**data, "publication": actor}, retained=False, created=True)
            self._check_hold()
            self._before_release(record, required, draft)
            observed = _publication_checks(self.github, data)
            if (len(observed) != 1
                    or observed[0]["id"] != actor["authorization_check"]):
                raise ReleaseError("Draft publication authorization changed before publication")
        published = self.github.publish(release_id)
        if published.get("id") != release_id or published.get("draft") is not False:
            raise ReleaseError("Publication outcome uncertain. Reconcile the exact release ID")
        verified = self.verify_published(
            release_id, tag, record["candidate_sha"],
            expected_preparation_pr=int(record["preparation_pr"]),
            expected_check_run=int(record["preparation_check_run"]),
            retry_attestation_availability=True,
            timeout_recovery="publish",
        )
        if verified["preparation_record"] != record:
            raise ReleaseError("Publication differs from the authorized preparation")
        verified["publication_actor"] = actor
        disposition = self.promote(verified, record["source_sha"], required)
        self._summary(disposition)
        return verified

    def _release_by_tag(self, tag: str) -> dict[str, Any] | None:
        matches = [r for r in self.github.list_releases() if r.get("tag_name") == tag]
        if len(matches) > 1:
            raise ReleaseError("Multiple releases or drafts claim the requested version")
        return matches[0] if matches else None

    def _integrate_preparation(self, prepared: PreparedRevision, version: Version,
                               source_pr_number: int, required: list[str],
                               operation: str, previous_tag: str | None,
                               run: dict[str, Any], source_check_links: list[str],
                               source_checks: list[dict[str, Any]],
                               acceptance: str, compatibility: str,
                               threat_model_blob: str,
                               compatibility_reference: str,
                               compatibility_reference_evidence: str,
                               compatibility_baseline: str,
                               compatibility_baseline_evidence: str,
                               ) -> tuple[PreparedRevision, dict[str, Any], int, str]:
        run_id = str(run["id"])
        self.github.ensure_label(
            "release-administration",
            "Mechanical native Skill version preparation and release administration.",
            "1d76db",
        )
        title = f"chore(release): prepare v{version}"
        current_prepared = prepared
        prior_pr: dict[str, Any] | None = None
        for refresh in range(2):
            suffix = "" if refresh == 0 else f"-refresh-{refresh}"
            branch = f"skill-release/prepare-v{version}-{run_id}{suffix}"
            self.git.run("push", "origin",
                         f"{current_prepared.bridge_sha}:refs/heads/{branch}")
            body = _prepare_pr_body(
                current_prepared, version, source_pr_number, operation, previous_tag,
            )
            pr = self.github.create_pull_request(title, body, branch)
            self.github.add_label(pr["number"], "release-administration")
            if prior_pr:
                self.github.close_pull_request(prior_pr["number"])
            try:
                self.github.wait_for_required_checks(pr["number"], required)
            except ReleaseError:
                latest_sha, latest_previous_tag = self._refresh_preparation_base(
                    current_prepared.source_sha, version, pr,
                )
                if refresh == 0 and latest_sha != current_prepared.base_sha:
                    prior_pr = pr
                    current_prepared = rebuild_bridge(
                        self.git, current_prepared, latest_sha, version, self.repository,
                    )
                    previous_tag = latest_previous_tag
                    continue
                raise
            preparation_checks = self.github.required_pr_checks(pr["number"], required)
            source_changes = self.git.run(
                "diff", "--name-only", current_prepared.source_sha, current_prepared.candidate_sha,
            ).splitlines()
            base_changes = self.git.run(
                "diff", "--name-only", current_prepared.base_sha, current_prepared.bridge_sha,
            ).splitlines()
            summary = "\n".join((
                f"Source SHA/tree: {current_prepared.source_sha} / {current_prepared.source_tree}",
                f"Candidate SHA/tree: {current_prepared.candidate_sha} / {current_prepared.candidate_tree}",
                f"Bridge SHA/tree: {current_prepared.bridge_sha} / {current_prepared.bridge_tree}",
                f"Protected base SHA/tree: {current_prepared.base_sha} / {current_prepared.base_tree}",
                f"Source integration PR: #{source_pr_number}",
                f"Preparation PR: #{pr['number']}",
                f"Previous applicable tag: {previous_tag or 'none'}",
                f"Transformed {len(source_changes)} source metadata files and "
                f"{len(base_changes)} protected-base metadata files.",
            ))
            _ci_evidence(self.github, preparation_checks, required, current_prepared.bridge_sha,
                         retained=False, candidate=True)
            check_run_id, created = self.github.create_check(
                current_prepared.candidate_sha, f"Prepared v{version}", summary,
                _run_url(self.repository, run_id),
                f"release-preparation:{run_id}:v{version}:{current_prepared.bridge_sha}",
            )
            record_text = release_record_body(
                current_prepared, version, pr["number"], check_run_id,
                previous_tag, compatibility,
                source_pr_number, source_check_links, source_checks,
                preparation_checks, required, run, acceptance,
                threat_model_blob,
                compatibility_reference,
                compatibility_reference_evidence,
                compatibility_baseline,
                compatibility_baseline_evidence,
            )
            _app_check(self.github, parse_release_record(record_text), False, created=created)
            body = pr.get("body", "")
            if not contains_record_marker(body):
                body = f"{body.rstrip()}\n\n{record_text}\n"
            elif parse_release_record(body) != parse_release_record(record_text):
                raise ReleaseError("Existing preparation PR has a conflicting durable record")
            self.github.update_pull_request_body(pr["number"], body)
            latest_sha, latest_previous_tag = self._refresh_preparation_base(
                current_prepared.source_sha, version, pr,
            )
            if latest_previous_tag != current_prepared.previous_tag:
                self.github.close_pull_request(pr["number"])
                raise ReleaseError("Applicable previous SemVer tag changed during preparation")
            if latest_sha != current_prepared.base_sha:
                if refresh == 1:
                    raise ReleaseError("Protected base advanced twice; bounded replacement limit reached")
                prior_pr = pr
                current_prepared = rebuild_bridge(
                    self.git, current_prepared, latest_sha, version, self.repository,
                )
                previous_tag = latest_previous_tag
                continue
            latest_pr = self.github.api(
                f"/repos/{self.repository}/pulls/{pr['number']}", token="github",
            )
            if "release-administration" not in {item["name"] for item in latest_pr.get("labels", [])}:
                raise ReleaseError("Preparation lost its release-administration label")
            if (latest_pr.get("body", "").strip() != body.strip()
                    or latest_pr.get("head", {}).get("sha") != current_prepared.bridge_sha
                    or latest_pr.get("base", {}).get("ref") != "main"
                    or latest_pr.get("base", {}).get("sha") != current_prepared.base_sha):
                raise ReleaseError("Preparation PR head changed after its deterministic diff was verified")
            if validate_protection(self.github.rulesets(), "main", "main") != required:
                raise ReleaseError("Main protection changed during release preparation")
            if normalize_check_evidence(self.github.required_pr_checks(pr["number"], required)) != normalize_check_evidence(preparation_checks):
                raise ReleaseError("Preparation checks changed before merge")
            merged = self.github.merge_pull_request(
                pr["number"], current_prepared.bridge_sha, body,
            )
            if merged.get("sha") is None:
                raise ReleaseError("GitHub did not return the protected merge commit")
            return current_prepared, pr, check_run_id, record_text
        raise ReleaseError("Protected release preparation did not integrate")

    def _verify_integrated_candidate(self, prepared: PreparedRevision,
                                    pr: dict[str, Any]) -> None:
        self.git.run("fetch", "origin", "+refs/heads/main:refs/remotes/origin/main", "--tags")
        details = self.github.api(f"/repos/{self.repository}/pulls/{pr['number']}", token="github")
        merge_sha = details.get("merge_commit_sha") if isinstance(details, dict) else None
        if not merge_sha or not self.git.is_ancestor(prepared.candidate_sha, merge_sha):
            raise ReleaseError("Protected main integration does not contain the exact candidate")
        tag_sha = self.git.tree(prepared.candidate_sha)
        if tag_sha != prepared.candidate_tree:
            raise ReleaseError("Integrated candidate tree changed after protected merge")

    def _create_or_resume_draft(self, tag: str, target_sha: str,
                                previous_tag: str | None, record: str) -> dict[str, Any]:
        requested = parse_release_record(record)
        draft = self._release_by_tag(tag)
        if draft is None:
            if self.github.tag_exists(tag):
                raise ReleaseError("An existing Git tag occupies the requested release version")
            draft = self.github.generate_draft(
                tag, target_sha, previous_tag, record,
                lambda: self._before_release(requested, json.loads(requested["qualification_evidence"])["required"]),
            )
        self._validate_draft(draft, tag, target_sha, requested)
        return draft

    def _validate_draft(self, draft, tag, target_sha, record):
        if (type(draft.get("id")) is not int or draft.get("draft") is not True
                or draft.get("tag_name") != tag or draft.get("target_commitish") != target_sha
                or draft.get("prerelease") is not False or draft.get("assets") != []
                or draft.get("author", {}).get("id") != 41898282
                or self.github.tag_exists(tag)):
            raise ReleaseError("Native draft is not an owned, untagged draft for the exact candidate")
        if (record["version"] != tag or record["candidate_sha"] != target_sha
                or not release_record_preamble(draft.get("body", "")).strip()
                or parse_release_record(draft["body"]) != record):
            raise ReleaseError("Native draft has a conflicting preparation record or missing notes")

    def verify_published(self, release_id: int, tag: str, target_sha: str,
                         *, expected_preparation_pr: int | None = None,
                         expected_check_run: int | None = None,
                         retry_attestation_availability: bool = False,
                         timeout_recovery: str | None = None) -> dict[str, Any]:
        """Validate a published release; only its operation's first gate may retry availability."""
        release = self.github.release(release_id)
        release["resolved_target_sha"] = self.github.resolve_tag(tag)
        if Version.from_tag(tag) is None:
            raise ReleaseError("Published tag is not a final SemVer release")
        validate_release_record(release, release_id=release_id, tag=tag,
                                target_sha=target_sha, require_published=True)
        if release.get("assets") != []:
            raise ReleaseError("Native Skill releases must not contain custom release assets")
        body = release.get("body") or ""
        if contains_record_marker(body):
            record = parse_release_record(body)
        else:
            # Native direct UI creation does not copy the controller draft body.
            matches = []
            for pr in self.github.list_pull_requests():
                if (pr.get("merged_at") and pr.get("title") == f"chore(release): prepare {tag}"
                        and pr["user"]["login"] == os.environ["RELEASE_APP_SLUG"] + "[bot]"):
                    item = parse_release_record(pr["body"])
                    if (item["version"] == tag and item["candidate_sha"] == target_sha
                            and int(item["preparation_pr"]) == pr["number"]):
                        matches.append(item)
            if len(matches) != 1:
                raise ReleaseError("Direct UI publication has no unique qualified preparation")
            record, = matches
        if record["candidate_sha"] != target_sha or record["version"] != tag:
            raise ReleaseError("Release body does not bind the published target to its preparation")
        inventory = record.get("candidate_inventory", LEGACY_INVENTORY)
        validate_inventory(self.git, target_sha, inventory)
        if inventory == CURRENT_INVENTORY:
            if record.get("threat_model_blob") != self.git.blob_sha(
                    target_sha, "docs/THREAT_MODEL.md"):
                raise ReleaseError("Published release does not bind the universal threat model")
        elif record.get("threat_model_blob") not in (None, "none"):
            raise ReleaseError("Legacy release binds a universal threat model")
        if expected_preparation_pr is not None and int(record["preparation_pr"]) != expected_preparation_pr:
            raise ReleaseError("Published release preparation PR differs from this authorized run")
        if expected_check_run is not None and int(record["preparation_check_run"]) != expected_check_run:
            raise ReleaseError("Published release Check Run differs from this authorized run")
        attestation = self.github.verify_native_attestation(
            release_id, tag, target_sha, record["source_sha"],
            retry_availability=retry_attestation_availability,
            timeout_recovery=timeout_recovery,
            preparation_pr=int(record["preparation_pr"]),
            check_run_id=int(record["preparation_check_run"]),
        )
        if not attestation:
            raise ReleaseError("Native release attestation verification returned no evidence")
        release["preparation_record"] = record
        release["attestation_result"] = attestation
        return release

    def _check_hold(self):
        if os.environ.get("RELEASE_COMPATIBILITY_HOLD"):
            raise ReleaseError("Outstanding host compatibility evidence blocks promotion")

    def _catalog_authority(self, release, head, *, create=False):
        """Bind publication authority before PR CI. No PR text supplies authority."""
        record = release["preparation_record"]
        identity = {
            "release_id": release["id"], "tag": record["version"],
            "target": record["candidate_sha"], "preparation_pr": record["preparation_pr"],
            "preparation_check": record["preparation_check_run"], "head": head,
        }
        name = "Native Skill catalog publication evidence"
        repo = f"/repos/{self.repository}"
        app_id = int(os.environ["RELEASE_APP_ID"])
        if create:
            data = {**identity, "publication": release["publication_actor"]}
            _publication_evidence(self.github, data, retained=False)
            summary = json.dumps(data, sort_keys=True, separators=(",", ":"))
            posted = self.github.api(f"{repo}/check-runs", method="POST", body={
                "name": name, "head_sha": head, "status": "completed", "conclusion": "success",
                "external_id": "catalog:" + _digest(summary),
                "output": {"title": "Verified publication authority", "summary": summary},
            })

        created_id = posted["id"] if create else None
        if create and (type(created_id) is not int or created_id <= 0):
            raise ReleaseError("Invalid catalog Check Run ID")
        rows = _commit_checks(self.github, head, created_id=created_id)
        matches = [row for row in rows if row["name"] == name
                   and row["app"]["id"] == app_id]
        if len(matches) != 1 or (create and matches[0]["id"] != created_id):
            raise ReleaseError("Missing or ambiguous App publication evidence for catalog head")
        proof, = matches
        summary = proof["output"]["summary"]
        data = _decode_json(summary.encode(), "Catalog publication evidence")
        if (proof["head_sha"] != head or proof["status"] != "completed"
                or proof["conclusion"] != "success" or proof["external_id"] != "catalog:" + _digest(summary)
                or any(data.get(key) != value for key, value in identity.items())
                or not isinstance(data.get("publication"), dict)):
            raise ReleaseError("Catalog publication evidence conflicts with the immutable release")
        actor = data["publication"]
        _publication_evidence(self.github, data, retained=False)
        if not self.git.first_parent_contains(actor["controller_sha"], self.git.parents(head)[0]):
            raise ReleaseError("Publication controller is outside the protected history")

        # The UI can race a dispatch. A known conflicting publisher must block
        # even if an App check exists for an attempted publication.
        relay = self._relay(release["id"], record["version"], record["candidate_sha"])
        route = actor["route"]
        relay_id = actor.get("relay_run_id") or actor.get("prior_relay")
        checks = _publication_checks(self.github, data)
        if route == "D17 Owner dispatch":
            if (record["source_sha"] == record["base_sha"] or checks
                    or (record["operation"] != "draft" and release["author"]["id"] != OWNER_ID)
                    or (relay and all((relay.get(field) or {}).get("id") == OWNER_ID
                                     for field in ("actor", "triggering_actor")))):
                raise ReleaseError("D17 is not applicable to this publication")
        elif relay_id:
            if checks or not relay or str(relay["id"]) != str(relay_id):
                raise ReleaseError("Release relay conflicts with catalog authorization")
        else:
            original = actor.get("original_authorization") or actor
            if (relay or [check["id"] for check in checks] != [original["authorization_check"]]
                    or release.get("author", {}).get("id") != 41898282
                    or parse_release_record(release.get("body") or "") != record):
                raise ReleaseError("Automated publication conflicts with native provenance")
        return actor

    def verify_catalog_release(self, tag: str, target_sha: str) -> None:
        """Require a catalog target to resolve to a fully verified native release."""
        if not os.environ.get("RELEASE_APP_ID", "").isdigit() or not os.environ.get("RELEASE_APP_SLUG"):
            raise ReleaseError("Catalog CI needs the public release App ID and slug")
        self._check_hold()
        release = self.github.release_by_tag(tag)
        release_id = release.get("id")
        if not isinstance(release_id, int):
            raise ReleaseError("Catalog tag does not resolve to a native release identity")
        verified = self.verify_published(release_id, tag, target_sha)
        record = verified["preparation_record"]
        if not self._verify_preparation_record(
            record, int(record["preparation_pr"]), int(record["preparation_check_run"]),
            [], published_release=verified, allow_durable_evidence=True,
        ):
            raise ReleaseError("Catalog release lacks matching durable preparation evidence")
        self._catalog_authority(verified, self.git.resolve("HEAD^2"))

    def _relay(self, release_id, tag, target):
        result = self.github.api(
            f"/repos/{self.repository}/actions/runs?event=release&head_sha={target}&per_page=100",
            token="github")
        rows = result["workflow_runs"]
        if result["total_count"] != len(rows):
            raise ReleaseError("Incomplete native release-event history")
        matches = [r for r in rows if r.get("head_sha") == target and r.get("head_branch") == tag
                   and r.get("path") == ".github/workflows/release-event-relay.yml"]
        if not matches:
            return None
        if len(matches) != 1:
            raise ReleaseError("Conflicting release-event records")
        relay = self.github.current_run(str(matches[0]["id"]))
        if (relay["event"] != "release" or relay["run_attempt"] != 1
                or relay["head_sha"] != target or relay["head_branch"] != tag
                or relay["path"] != ".github/workflows/release-event-relay.yml"
                or relay["head_repository"]["full_name"] != self.repository
                or relay["display_title"] != f"release-id={release_id} tag={tag}"):
            raise ReleaseError("Release-event identity conflicts with the exact publication")
        for field in ("actor", "triggering_actor"):
            actor = (relay.get(field) or {}).get("id")
            if actor is not None and actor != OWNER_ID:
                raise ReleaseError("Release event has a non-Owner actor")
        return relay

    def _resume_publication(self, existing, source_sha, tag, required, run):
        """Resume promotion only. Never republish or infer the original UI actor."""
        target = self.github.resolve_tag(tag)
        native = self.verify_published(
            existing["id"], tag, target, retry_attestation_availability=True,
            timeout_recovery="publish",
        )
        record = native["preparation_record"]
        if (os.environ["OPERATION"] != "publish" or record["source_sha"] != source_sha
                or not self._verify_preparation_record(
                    record, int(record["preparation_pr"]), int(record["preparation_check_run"]),
                    required, allow_durable_evidence=True)):
            raise ReleaseError("Missing exact publication recovery authority")
        relay = self._relay(existing["id"], tag, target)
        if relay:
            authorize_owner_run(relay, str(relay["id"]), "1", "refs/heads/main")
            if relay.get("conclusion") != "success":
                raise ReleaseError("Release-event provenance is incomplete")
        elif (native["author"]["id"] != 41898282
              or not native.get("body") or parse_release_record(native["body"]) != record):
            raise ReleaseError("No prior automated publication authority or verified Owner relay")
        native["publication_actor"] = {
            "route": "promotion recovery", "run_id": str(run["id"]),
            "controller_sha": run["head_sha"], "id": run["actor"]["id"],
            "triggering_actor_id": run["triggering_actor"]["id"], "run_attempt": run["run_attempt"],
            "prior_relay": relay["id"] if relay else None,
            "original_authorization": None if relay else _original_publication(self.github, {
                "release_id": existing["id"], "tag": tag, "target": target}),

        }
        self._summary(self.promote(native, source_sha, required))
        return native

    def reconcile_published(self, release_id: int, tag: str, target_sha: str,
                            preparation_pr: int, check_run_id: int) -> dict[str, Any]:
        run = self.authorize_dispatch()
        if (os.environ.get("OPERATION") != "reconcile" or not SHA.fullmatch(target_sha)
                or Version.from_tag(tag) is None or min(release_id, preparation_pr, check_run_id) < 1):
            raise ReleaseError("D17 requires one exact existing final release and preparation")
        main_sha, required = self.preflight()
        release = self.verify_published(release_id, tag, target_sha,
                                        expected_preparation_pr=preparation_pr,
                                        expected_check_run=check_run_id,
                                        retry_attestation_availability=True,
                                        timeout_recovery="reconcile")
        record = release["preparation_record"]
        if not self._verify_preparation_record(
            record, preparation_pr, check_run_id, required, allow_durable_evidence=True,
        ):
            raise ReleaseError("D17 preparation evidence is incomplete or inconsistent")
        if record["source_sha"] == record["base_sha"]:
            raise ReleaseError("D17 is restricted to historical source preparations")
        relay = self._relay(release_id, tag, target_sha)
        if relay is not None and all((relay.get(field) or {}).get("id") == OWNER_ID
                                     for field in ("actor", "triggering_actor")):
            raise ReleaseError("Owner relay provenance exists. D17 does not apply")
        if (_publication_checks(self.github, {"release_id": release_id, "tag": tag, "target": target_sha})
                or (record["operation"] != "draft" and release["author"]["id"] != OWNER_ID)):
            raise ReleaseError("D17 cannot replace automated publication recovery")
        release["publication_actor"] = {
            "preparation_pr": preparation_pr, "preparation_check": check_run_id,
            "reason": "missing historical relay" if relay is None else "missing publisher provenance",
            "route": "D17 Owner dispatch",
            "triggering_actor_id": run["triggering_actor"]["id"],
            "id": run["actor"]["id"],
            "run_id": str(run["id"]),
            "controller_sha": run["head_sha"],
            "run_attempt": run["run_attempt"],
            "original_ui_actor": "not observed",
        }
        disposition = self.promote(release, record["source_sha"], required)
        disposition.update({"d17_run_id": run["id"], "d17_run_attempt": run["run_attempt"],
                            "release_id": release_id, "tag": tag,
                            "target_sha": target_sha, "preparation_pr": preparation_pr,
                            "preparation_check_run": check_run_id})
        self._summary(disposition)
        return disposition

    def handle_release_event(self, source_run_id: str) -> dict[str, Any]:
        current = self.authorize_controller_workflow()
        _, required = self.preflight()
        event_path = os.environ.get("GITHUB_EVENT_PATH", "")
        try:
            event = json.loads(Path(event_path).read_text())
        except (OSError, json.JSONDecodeError) as error:
            raise ReleaseError("Controller workflow event payload is unavailable") from error
        workflow_run = event.get("workflow_run") if isinstance(event, dict) else None
        event_source_id = workflow_run.get("id") if isinstance(workflow_run, dict) else None
        if str(event_source_id) != str(source_run_id):
            raise ReleaseError("Release relay identity does not match the trusted workflow_run event")
        source = self.github.current_run(source_run_id)
        if source.get("event") != "release" or source.get("run_attempt") != 1:
            raise ReleaseError("Release relay run is not an original published-release event")
        if source.get("path") != ".github/workflows/release-event-relay.yml":
            raise ReleaseError("Release event did not originate from the secretless relay")
        if source.get("conclusion") != "success":
            raise ReleaseError("Release event relay did not complete successfully")
        source_actor = source.get("actor", {}).get("id")
        source_trigger = source.get("triggering_actor", {}).get("id")
        if source_actor != OWNER_ID or source_trigger != OWNER_ID:
            raise ReleaseError("Published release event was not triggered by the Owner")
        tag = source.get("head_branch")
        if not isinstance(tag, str) or not Version.from_tag(tag):
            raise ReleaseError("Release relay did not identify a final SemVer tag")
        source_repo = (source.get("head_repository") or {}).get("full_name", "")
        if source_repo.casefold() != self.repository.casefold():
            raise ReleaseError("Release relay run belongs to another repository")
        title = source.get("display_title", "")
        match = re.fullmatch(r"release-id=([0-9]+) tag=(v[0-9]+\.[0-9]+\.[0-9]+)", title)
        if not match or match.group(2) != tag:
            raise ReleaseError("Release relay title does not bind the native release identity")
        release = self.github.api(f"/repos/{self.repository}/releases/tags/{quote(tag, safe='')}",
                                  token="github")
        if not isinstance(release, dict):
            raise ReleaseError("Published release record could not be resolved from the relay tag")
        if release.get("id") != int(match.group(1)):
            raise ReleaseError("Release relay identity differs from the native release record")
        target_sha = self.github.resolve_tag(tag)
        if source.get("head_sha") != target_sha:
            raise ReleaseError("Release relay ran from a different commit than the published tag")
        verified = self.verify_published(
            release["id"], tag, target_sha, retry_attestation_availability=True,
            timeout_recovery="publish",
        )
        record = verified["preparation_record"]
        if not self._verify_preparation_record(record, int(record["preparation_pr"]),
                                               int(record["preparation_check_run"]), required,
                                               allow_durable_evidence=True):
            raise ReleaseError("Published release preparation evidence is incomplete")
        verified["publication_actor"] = {
            "route": "release-event",
            "id": source_actor,
            "triggering_actor_id": source_trigger,
            "login": source.get("actor", {}).get("login"),
            "relay_run_id": source_run_id,
            "controller_run_id": current["id"],
            "controller_sha": current["head_sha"],
            "run_attempt": source["run_attempt"],
        }
        disposition = self.promote(verified, record["source_sha"], required)
        disposition.update({"relay_run_id": source_run_id,
                            "relay_run_attempt": source["run_attempt"],
                            "controller_run_id": current["id"]})
        self._summary(disposition)
        return disposition

    def authorize_controller_workflow(self) -> dict[str, Any]:
        run_id = os.environ.get("GITHUB_RUN_ID", "")
        attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "")
        workflow_ref = os.environ.get("GITHUB_WORKFLOW_REF", "")
        expected = f"{self.repository}/.github/workflows/native-skill-release-controller.yml@refs/heads/main"
        if (not run_id.isdigit() or not attempt.isdigit()
                or os.environ.get("GITHUB_REF") != "refs/heads/main" or workflow_ref != expected):
            raise ReleaseError("Privileged controller workflow is not running from trusted main")
        run = self.github.current_run(run_id)
        workflow_sha = os.environ.get("GITHUB_WORKFLOW_SHA", "")
        if (run.get("id") != int(run_id) or run.get("event") != "workflow_run"
                or run.get("run_attempt") != int(attempt) or run.get("run_attempt") != 1
                or run.get("head_branch") != "main"
                or run.get("head_sha") != workflow_sha
                or (run.get("actor") or {}).get("id") != OWNER_ID
                or (run.get("triggering_actor") or {}).get("id") != OWNER_ID
                or run.get("path") != ".github/workflows/native-skill-release-controller.yml"):
            raise ReleaseError("Controller workflow run identity is not trusted")
        return run

    def _verify_preparation_record(self, record: dict[str, str], preparation_pr: int,
                                   check_run_id: int, required: list[str],
                                   *, require_merged: bool = True,
                                   allow_durable_evidence: bool = False,
                                   published_release=None, before_publication=False) -> bool:
        if int(record["preparation_pr"]) != preparation_pr or int(record["preparation_check_run"]) != check_run_id:
            return False
        if allow_durable_evidence and not require_merged:
            return False
        validate_durable_qualification_evidence(record)
        evidence = json.loads(record["qualification_evidence"])
        if required and sorted(required) != evidence["required"]:
            return False
        required = evidence["required"]
        _operation_evidence(self.github, record, allow_durable_evidence)
        _app_check(self.github, record, allow_durable_evidence)
        prepared = _prepared(record)
        version = Version.parse(record["version"][1:])
        validate_prepared_lineage(self.git, prepared, version, self.repository)
        if self._previous(prepared.source_sha) != prepared.previous_tag:
            return False
        main_sha = self.github.api(f"/repos/{self.repository}/branches/main",
                                   token="github")["commit"]["sha"]
        if not self.git.first_parent_contains(record["operation_workflow_sha"], prepared.base_sha):
            return False
        source, checks = _verify_source_eligibility(
            self.git, self.github, prepared.source_sha, main_sha, required)
        record_version = "v2" if "source_inventory" in record else "v1"
        base_inventory = declared_inventory(self.git, prepared.base_sha)
        validate_inventory(self.git, prepared.base_sha, base_inventory)
        if (source["number"] != int(record["source_pr"])
                or source["acceptance"] != record["source_acceptance"]
                or normalize_check_evidence(checks) != evidence["source"]
                or self._compatibility(source, prepared.source_sha) != record["compatibility"]):
            return False
        if record_version == "v2":
            if (source["revision_inventory"] != record["source_inventory"]
                    or base_inventory != record["base_inventory"]
                    or source.get("threat_model_blob") != (
                        None if record["threat_model_blob"] == "none"
                        else record["threat_model_blob"])
                    or source.get("compatibility_reference") != record["compatibility_reference"]
                    or source.get("compatibility_reference_evidence")
                    != record["compatibility_reference_evidence"]
                    or source.get("compatibility_baseline") != record["compatibility_baseline"]
                    or source.get("compatibility_baseline_evidence")
                    != record["compatibility_baseline_evidence"]):
                return False
        elif (source["revision_inventory"] != LEGACY_INVENTORY
              or base_inventory != LEGACY_INVENTORY):
            return False
        pr = self.github.api(f"/repos/{self.repository}/pulls/{preparation_pr}", token="github")
        branch = f"skill-release/prepare-v{version}-{record['operation_run_id']}"
        slug = os.environ.get("RELEASE_APP_SLUG")
        if (not slug or pr["user"]["login"] != slug + "[bot]"
                or pr["number"] != preparation_pr or pr["base"]["ref"] != "main"
                or pr["head"]["sha"] != prepared.bridge_sha
                or pr["head"]["ref"] not in (branch, branch + "-refresh-1")
                or pr["head"]["repo"]["full_name"] != self.repository
                or "release-administration" not in {item["name"] for item in pr["labels"]}
                or parse_release_record(pr["body"]) != record):
            return False
        if require_merged:
            merge = pr.get("merge_commit_sha")
            if (not pr.get("merged_at") or pr["state"] != "closed"
                    or pr["merged_by"]["id"] != 41898282
                    or not self.git.first_parent_contains(merge, main_sha)
                    or self.git.parents(merge) != [prepared.base_sha, prepared.bridge_sha]
                    or self.git.tree(merge) != prepared.bridge_tree
                    or _seal(pr["body"]) not in self.git.run("log", "-1", "--format=%B", merge).splitlines()):
                return False
        elif pr["state"] != "open" or pr.get("merged_at"):
            return False
        workflow_blob = None
        if record_version == "v1" and self.repository != SANDBOX:
            workflow_blob = self.git.blob_sha(prepared.bridge_sha, ".github/workflows/ci.yml")
        _ci_evidence(self.github, evidence["prepared"], required, prepared.bridge_sha,
                     retained=allow_durable_evidence, candidate=True, workflow_blob=workflow_blob)
        if not allow_durable_evidence:
            checks = self.github.required_pr_checks(preparation_pr, required)
            if normalize_check_evidence(checks) != evidence["prepared"]:
                return False
        if published_release is not None or before_publication:
            status = self._production_results(record, source, main_sha, published_release)
            if published_release is not None:
                if record["compatibility"] == PRODUCTION_PENDING:
                    published_release["production_discovery"] = status
                else:
                    self._check_published_hosts(published_release, source["published_host_checks"])
        return True

    def _previous(self, source):
        """A reachable SemVer-shaped Git ref alone is not a published predecessor."""
        tag = select_previous_tag(self.git, source)
        if tag:
            previous = self.github.release_by_tag(tag)
            if (previous.get("draft") is not False or previous.get("prerelease") is not False
                    or previous.get("immutable") is not True or previous.get("tag_name") != tag
                    or self.github.resolve_tag(tag) != self.git.resolve("refs/tags/" + tag)):
                raise ReleaseError("Missing or ambiguous published SemVer predecessor")
        return tag

    def _compatibility_contract(self, commit, inventory):
        """Return the host discovery and installation contract for one inventory."""
        manifest = _decode_json(
            self.git.show(commit, f"{PACKAGE}/plugin.json"), "Plugin manifest")
        manifest.pop("version", None)
        discovery = []
        for skill in inventory_skills(inventory):
            path = f"{PACKAGE}/skills/{skill}"
            discovery.append(self.git.show(commit, path + "/SKILL.md").split(b"\n---\n", 1)[0])
            discovery.append(self.git.show(commit, path + "/agents/openai.yaml"))
        guide = self.git.show(commit, "docs/skill-releases.md")
        instructions = guide.split(b"## 5. ", 1)[1].split(b"## 6. ", 1)[0]
        catalog = _load_catalog(self.git, commit)
        if self.repository == SANDBOX and _catalog_tag(catalog) is None:
            catalog = catalog_with_release(
                catalog, self.repository, Version.parse("0.0.0"), "v0.0.0")
        for plugin in catalog["plugins"]:
            if plugin["name"] == "development-process":
                plugin["source"].pop("ref", None)
        common, chat = instructions.split(b"### ChatGPT Workspace", 1)
        chat, codex = chat.split(b"### Codex CLI and Desktop", 1)
        codex, other = codex.split(b"### Claude Code", 1)
        migration = other.split(b"### Owner-controlled migration", 1)[1]
        shared = (manifest, discovery, catalog, common, migration)
        return {"ChatGPT Workspace": (shared, chat), "Codex": (shared, codex)}

    def _prior_integration(self, reference: str, substantive_base: str | None) -> str:
        """Require reuse to name the head of a prior substantive PR merged into base history."""
        if not substantive_base:
            raise ReleaseError("Missing substantive base for compatibility reuse")
        lines = self.git.run(
            "rev-list", "--first-parent", "--parents", substantive_base,
        ).splitlines()
        merges = []
        for line in lines:
            fields = line.split()
            if len(fields) == 3 and fields[2] == reference:
                merges.append(fields[0])
        if len(merges) != 1:
            if not merges:
                raise ReleaseError("Compatibility reference is not a prior integrated PR head")
            raise ReleaseError("Ambiguous prior integrated compatibility reference")
        pr, prior_base, head = _source_pr(self.git, self.github, merges[0])
        if head != reference:
            raise ReleaseError("Compatibility reference is not a prior integrated PR head")
        slug = os.environ.get("RELEASE_APP_SLUG", "")
        login = (pr.get("user") or {}).get("login", "")
        if not login or login.endswith("[bot]") or (slug and login == slug + "[bot]"):
            raise ReleaseError("Compatibility reference is not a prior substantive integration")
        if (pr.get("merged_by") or {}).get("id") != OWNER_ID:
            raise ReleaseError("Compatibility reference lacks authenticated Owner integration")

        return prior_base

    def _verify_inherited_history(self, qualified, base):
        """Each inherited result must already be integrated at its consumer's base."""
        while qualified.get("inherited_from"):
            parent = qualified["inherited_from"]
            if parent["reference"] == qualified["reference"]:
                raise ReleaseError("Inheritance requires a distinct prior integrated head")
            base = self._prior_integration(parent["reference"], base)
            qualified = parent

    def _qualified_reference(self, reference, evidence_id, inventory,
                             acceptance_identity, acceptance_created_at,
                             *, allow_historical, seen=None, consumer_order=None):
        """Validate a reusable host-compatibility reference and its evidence chain."""
        supported = {"ChatGPT Workspace", "Codex"}
        if not SHA.fullmatch(reference):
            raise ReleaseError("Compatibility reference is not an exact commit")
        seen = set(seen or ())
        key = (reference, evidence_id, inventory)
        if key in seen:
            raise ReleaseError("Cyclic compatibility inheritance")
        seen.add(key)
        acceptance_deadline = None
        if acceptance_created_at:
            acceptance_moment = _api_timestamp(acceptance_created_at, "Acceptance evidence")
            acceptance_comment = None
            match_acceptance = re.match(r"issuecomment-([1-9][0-9]*)", str(acceptance_identity or ""))
            if match_acceptance:
                acceptance_comment = int(match_acceptance.group(1))
            acceptance_deadline = (acceptance_moment, acceptance_comment)
        if evidence_id.startswith("historical:"):
            if not allow_historical or inventory != LEGACY_INVENTORY:
                raise ReleaseError("Historical compatibility evidence has the wrong inventory")
            historical = historical_compatibility_record(evidence_id, reference)
            if historical["inventory"] != inventory:
                raise ReleaseError("Historical compatibility evidence has the wrong inventory")
            validate_inventory(self.git, reference, LEGACY_INVENTORY)
            hosts = set(historical["hosts"])
            return {
                "inventory": LEGACY_INVENTORY,
                "coverage": set(hosts),
                "pass_hosts": set(hosts),
                "scope": " and ".join(sorted(hosts)),
                "reference": reference,
                "baseline": reference,
                "baseline_evidence": evidence_id,
                "baseline_inventory": LEGACY_INVENTORY,
            }
        match = re.fullmatch(r"issuecomment-([1-9][0-9]*)", evidence_id)
        if not match:
            raise ReleaseError("Missing compatibility observation identity")
        comment_id = int(match.group(1))
        result = self.github.api(
            f"/repos/{self.repository}/issues/comments/{comment_id}", token="github")
        if (result.get("user", {}).get("id") != OWNER_ID
                or result.get("id") != comment_id
                or result.get("issue_url") != f"https://api.github.com/repos/{self.repository}/issues/59"
                or result.get("created_at") != result.get("updated_at")):
            raise ReleaseError("Compatibility observation is not authenticated or was edited")
        created = _api_timestamp(result.get("created_at"), "Compatibility observation")
        updated = _api_timestamp(result.get("updated_at"), "Compatibility observation")
        if created != updated:
            raise ReleaseError("Compatibility observation is not authenticated or was edited")
        observation_order = (created, comment_id)
        if acceptance_deadline is not None:
            acceptance_moment, acceptance_comment = acceptance_deadline
            if created > acceptance_moment:
                raise ReleaseError("Compatibility observation postdates acceptance")
            if (created == acceptance_moment and acceptance_comment is not None
                    and comment_id >= acceptance_comment):
                raise ReleaseError("Compatibility observation does not precede acceptance")
        if consumer_order is not None and observation_order >= consumer_order:
            if created > consumer_order[0]:
                raise ReleaseError("Compatibility observation postdates dependent observation")
            raise ReleaseError("Compatibility observation does not precede dependent observation")
        lines = (result.get("body") or "").splitlines()
        if not lines:
            raise ReleaseError("Compatibility observation is empty")
        header = re.fullmatch(
            r"Compatibility PASS ([0-9a-f]{40}) "
            r"(ChatGPT Workspace and Codex|ChatGPT Workspace|Codex)", lines[0])
        if not header:
            raise ReleaseError("Compatibility observation has an invalid result header")
        fields = {}
        seen_fields = set()
        host_results = {}
        for line in lines[1:]:
            if not line.strip():
                continue
            matched = False
            for key, prefix in (
                    ("inventory", "Inventory: "),
                    ("reference", "Reference: "),
                    ("baseline", "Baseline: "),
                    ("baseline_evidence", "Baseline evidence: "),
                    ("skills", "Skills: "),
                    ("threat_model", "Threat model: ")):
                if line.startswith(prefix):
                    if key in seen_fields:
                        raise ReleaseError("Compatibility observation has duplicate fields")
                    seen_fields.add(key)
                    fields[key] = line.removeprefix(prefix).strip()
                    matched = True
                    break
            if matched:
                continue
            for host in supported:
                if line.startswith(host + ": "):
                    if host in host_results:
                        raise ReleaseError("Compatibility observation has contradictory host results")
                    host_results[host] = line.removeprefix(host + ": ").strip()
                    matched = True
                    break
            if not matched:
                raise ReleaseError("Compatibility observation has an unknown field")
        if fields.get("inventory") != inventory or fields.get("reference") != reference:
            raise ReleaseError("Compatibility observation does not bind the reference")
        if header.group(1) != self.git.tree(reference):
            raise ReleaseError("Compatibility observation does not bind the reference tree")
        if tuple(item.strip() for item in fields.get("skills", "").split(",")) != inventory_skills(inventory):
            raise ReleaseError("Compatibility observation does not bind the approved inventory")
        if not fields.get("baseline") or not fields.get("baseline_evidence"):
            raise ReleaseError("Compatibility observation lacks its baseline")
        baseline = fields["baseline"]
        if baseline == reference:
            raise ReleaseError("Observation baseline must be a distinct prior integrated revision")
        baseline_evidence = fields["baseline_evidence"]
        if baseline_evidence.startswith("historical:"):
            baseline_inventory = historical_compatibility_record(
                baseline_evidence, baseline,
            )["inventory"]
        else:
            baseline_inventory = declared_inventory(self.git, baseline)
        baseline_result = self._qualified_reference(
            baseline, baseline_evidence, baseline_inventory,
            acceptance_identity, acceptance_created_at,
            allow_historical=True, seen=seen,
            consumer_order=observation_order,
        )
        validate_inventory(self.git, reference, inventory)
        if inventory == CURRENT_INVENTORY:
            if fields.get("threat_model") != self.git.blob_sha(
                    reference, "docs/THREAT_MODEL.md"):
                raise ReleaseError("Compatibility observation does not bind the threat model")
        elif fields.get("threat_model") not in (None, "none"):
            raise ReleaseError("Legacy compatibility observation binds a threat model")
        reference_contract = self._compatibility_contract(reference, inventory)
        baseline_contract = self._compatibility_contract(baseline, baseline_inventory)
        coverage = set()
        pass_hosts = set()
        for host in supported:
            value = host_results.get(host, "")
            if value == "PASS":
                pass_hosts.add(host)
                coverage.add(host)
            elif value.startswith("INHERITED"):
                inherited_match = re.fullmatch(r"INHERITED ([0-9a-f]{40})", value)
                if not inherited_match:
                    raise ReleaseError("Compatibility observation has an invalid inherited disposition")
                inherited = inherited_match.group(1)
                if (inherited != baseline
                        or host not in baseline_result["coverage"]
                        or baseline_contract[host] != reference_contract[host]):
                    raise ReleaseError("Compatibility inheritance is not contract-equivalent")
                if not self.git.is_ancestor(baseline, reference):
                    raise ReleaseError("Compatibility inheritance baseline is not an ancestor of the reference")
                coverage.add(host)
            else:
                raise ReleaseError("Compatibility observation lacks a host disposition")
        expected_scope = " and ".join(sorted(pass_hosts))
        if header.group(2) != expected_scope:
            raise ReleaseError("Compatibility observation scope does not match PASS results")
        return {
            "inventory": inventory,
            "coverage": coverage,
            "pass_hosts": pass_hosts,
            "scope": expected_scope,
            "reference": reference,
            "baseline": baseline,
            "baseline_evidence": baseline_evidence,
            "baseline_inventory": baseline_inventory,
            "inherited_from": baseline_result if supported - pass_hosts else None,
        }

    def _compatibility(self, source, sha):
        """Compare distribution contracts, ignoring version pins and ordinary Skill prose."""
        disposition = source["compatibility"]
        supported = {"ChatGPT Workspace", "Codex"}
        affected = set(source.get("affected_hosts", []))
        if not affected <= supported:
            raise ReleaseError("Unsupported host compatibility scope")
        protocol = source.get("acceptance_protocol", 1)
        inventory = source.get("inventory", LEGACY_INVENTORY)
        if protocol == 1:
            fallback = (BASELINE if self.repository == "danielbyon/development-process"
                        else os.environ["QUALIFIED_FIXTURE_SHA"])
            if source.get("historical_acceptance"):
                reference = source.get("compatibility_reference") or fallback
            else:
                reference = fallback
            if not SHA.fullmatch(reference):
                raise ReleaseError("Missing exact compatibility baseline")
            accepted = self._compatibility_contract(reference, inventory)
            proposed = self._compatibility_contract(sha, inventory)
            affected.update(host for host in supported if accepted[host] != proposed[host])
            if disposition == "reuse" and not affected:
                return COMPATIBILITY_DISPOSITION
            if (not affected or not isinstance(disposition, str)
                    or not re.fullmatch(
                        r"focused-pass:issuecomment-[1-9][0-9]*", disposition)):
                raise ReleaseError("Host integration lacks an applicable compatibility disposition")
            comment_id = disposition.split("-")[-1]
            result = self.github.api(
                f"/repos/{self.repository}/issues/comments/{comment_id}", token="github")
            header, _, details = result["body"].partition("\n")
            scope = " and ".join(sorted(affected))
            if (result["user"]["id"] != OWNER_ID or result["id"] != int(comment_id)
                    or result["issue_url"] != f"https://api.github.com/repos/{self.repository}/issues/59"
                    or header != f"Compatibility PASS {source['substantive_tree']} {scope}"
                    or not details.strip()):
                raise ReleaseError("Focused compatibility result does not cover the affected paths")
            return disposition

        if protocol != 2:
            raise ReleaseError("Unsupported acceptance protocol")
        reference = source["compatibility_reference"]
        reference_evidence = source["compatibility_reference_evidence"]
        baseline = source["compatibility_baseline"]
        baseline_evidence = source["compatibility_baseline_evidence"]
        substantive_head = source.get("substantive_head") or source["head"]["sha"]
        substantive_base = source.get("substantive_base")
        acceptance_identity = source.get("acceptance")
        acceptance_created_at = source.get("acceptance_created_at")
        if disposition == PRODUCTION_PENDING:
            if (inventory != CURRENT_INVENTORY or reference != substantive_head
                    or baseline != substantive_base or reference_evidence != PRODUCTION_PENDING
                    or baseline_evidence != PRODUCTION_PENDING or source.get("published_host_checks")):
                raise ReleaseError("Invalid pending production identity")
            proposed = self._compatibility_contract(sha, inventory)
            before = self._compatibility_contract(baseline, declared_inventory(self.git, baseline))
            if any(before[host] != proposed[host] and host not in affected for host in supported):
                raise ReleaseError("Pending production scope omits changed discovery paths")
            return PRODUCTION_PENDING
        if baseline_evidence.startswith("historical:"):
            baseline_inventory = historical_compatibility_record(
                baseline_evidence, baseline,
            )["inventory"]
        else:
            baseline_inventory = declared_inventory(self.git, baseline)
        baseline_result = self._qualified_reference(
            baseline, baseline_evidence, baseline_inventory,
            acceptance_identity, acceptance_created_at,
            allow_historical=True,
        )
        if baseline_inventory != inventory:
            affected.update(supported)
            baseline_contract = None
        else:
            baseline_contract = self._compatibility_contract(baseline, inventory)
            proposed = self._compatibility_contract(sha, inventory)
            affected.update(
                host for host in supported if baseline_contract[host] != proposed[host])
        if disposition == "reuse":
            if reference != baseline or reference_evidence != baseline_evidence:
                raise ReleaseError("Reuse does not name the qualified baseline")
            if reference == sha or reference == substantive_head or reference == source["head"]["sha"]:
                raise ReleaseError("Compatibility reference cannot be the current integration")
            if not self.git.is_ancestor(reference, sha):
                raise ReleaseError("Compatibility reference is not prior integrated evidence")
            prior_base = self._prior_integration(reference, substantive_base)
            qualified = baseline_result
            self._verify_inherited_history(qualified, prior_base)
            if qualified["coverage"] != supported:
                raise ReleaseError("Compatibility reference lacks full host coverage")
            if affected:
                raise ReleaseError("Host integration lacks an applicable compatibility disposition")
            return COMPATIBILITY_DISPOSITION
        if not re.fullmatch(r"focused-pass:issuecomment-[1-9][0-9]*", disposition):
            raise ReleaseError("Host integration lacks an applicable compatibility disposition")
        if disposition != f"focused-pass:{reference_evidence}":
            raise ReleaseError("Focused compatibility evidence does not match the reference")
        if reference != substantive_head:
            raise ReleaseError("Focused compatibility must qualify the final PR head")
        qualified = self._qualified_reference(
            reference, reference_evidence, inventory,
            acceptance_identity, acceptance_created_at,
            allow_historical=False,
        )
        if (qualified["baseline"] != baseline
                or qualified["baseline_evidence"] != baseline_evidence):
            raise ReleaseError("Focused compatibility baseline does not match acceptance")
        self._verify_inherited_history(qualified, substantive_base)
        if not affected:
            raise ReleaseError("Focused compatibility has no affected host")
        if set(qualified["scope"].split(" and ")) != affected:
            raise ReleaseError("Focused compatibility does not cover the affected paths")
        if affected - qualified["pass_hosts"]:
            raise ReleaseError("Focused compatibility lacks affected-host observations")
        if qualified["coverage"] != supported:
            raise ReleaseError("Focused compatibility lacks reusable host coverage")
        return disposition

    def _find_catalog_pr(self, version: Version, release: dict[str, Any],
                         record: dict[str, str], base_sha: str,
                         expected_catalog: dict[str, Any],
                         replacing: dict[str, Any] | None = None) -> tuple[dict[str, Any], str] | None:
        """Resume one exact App-authored catalog PR if a prior run stopped mid-promotion."""
        title = f"chore(catalog): promote v{version}"
        app_slug = os.environ.get("RELEASE_APP_SLUG", "")
        expected_login = f"{app_slug}[bot]" if app_slug else ""
        branch_prefix = f"skill-release/catalog-v{version}-"
        matching: list[dict[str, Any]] = []
        closed = []
        expected_fields = (
            f"Release: `{record['version']}` (ID `{release['id']}`)",
            f"Target candidate: `{record['candidate_sha']}` / tree `{record['candidate_tree']}`",
            f"Selected source: `{record['source_sha']}` / tree `{record['source_tree']}`",
        )
        for pr in self.github.list_pull_requests():
            author = (pr.get("user") or {}).get("login")
            branch = (pr.get("head") or {}).get("ref", "")
            if pr.get("state") != "open":
                # Closing a failed PR and opening its successor are separate API calls.
                # A lost response must never turn a retry into a new first attempt.
                if (author != expected_login or pr.get("merged_at")
                        or (pr.get("title") != title and not branch.startswith(branch_prefix))):
                    continue
                if not (pr.get("base") or {}).get("sha"):
                    raise ReleaseError("Unknown closed catalog base requires reconciliation")
                if pr["base"]["sha"] != base_sha:
                    continue
                closed.append(pr)
            elif pr.get("title") != title:
                if author == expected_login and branch.startswith(branch_prefix):
                    raise ReleaseError("Renamed catalog attempt requires reconciliation")
                continue
            if not expected_login or author != expected_login:
                raise ReleaseError("Open catalog promotion PR was not authored by release App")
            body = pr.get("body") or ""
            if not all(field in body for field in expected_fields):
                raise ReleaseError("Another release already claims catalog promotion for this version")
            if pr.get("state") != "open":
                continue
            labels = {item.get("name") for item in pr.get("labels", [])
                      if isinstance(item, dict)}
            if "catalog-promotion" not in labels:
                self.github.add_label(pr["number"], "catalog-promotion")
            matching.append(pr)
        if len(matching) > 1:
            raise ReleaseError("Multiple open catalog PRs claim the same immutable release")
        if len(closed) > 1:
            raise ReleaseError("Multiple closed catalog attempts require reconciliation")
        if replacing is not None:
            if (matching or not closed or closed[0]["number"] != replacing["number"]
                    or closed[0].get("state") != "closed"
                    or closed[0]["head"]["sha"] != replacing["head"]["sha"]
                    or closed[0]["body"] != replacing["body"]):
                raise ReleaseError("Unconfirmed catalog closure requires reconciliation")
        elif closed and not matching:
            raise ReleaseError("Interrupted catalog replacement requires reconciliation")
        if not matching:
            return None
        pr = matching[0]
        if pr.get("base", {}).get("sha") != base_sha:
            if closed:
                raise ReleaseError("Conflicting catalog attempts require reconciliation")
            self.github.close_pull_request(pr["number"])
            return None
        head = pr.get("head") or {}
        branch = head.get("ref", "")
        head_repo = (head.get("repo") or {}).get("full_name", "")
        if (not branch.startswith(f"skill-release/catalog-v{version}-")
                or head_repo.casefold() != self.repository.casefold()
                or not SHA.fullmatch(str(head.get("sha", "")))):
            raise ReleaseError("Catalog recovery PR has an unexpected source branch identity")
        remote_ref = f"refs/remotes/origin/{branch}"
        self.git.run("fetch", "origin", f"+refs/heads/{branch}:{remote_ref}")
        head_sha = self.git.resolve(remote_ref)
        if head_sha != head["sha"]:
            raise ReleaseError("Catalog recovery branch moved while it was being inspected")
        if (self.git.parents(head_sha) != [base_sha]
                or self.git.tree(head_sha) != self._catalog_tree(base_sha, expected_catalog)):
            raise ReleaseError("Recovered catalog head has unexpected parents or catalog tree")
        if closed:
            prior = closed[0]
            subject = self.git.run("log", "-1", "--format=%s", head_sha).strip()
            if (not branch.endswith("-refresh-1")
                    or prior["head"]["ref"].endswith("-refresh-1")
                    or subject != f"{title} (supersedes #{prior['number']})"):
                raise ReleaseError("Unproven catalog replacement requires reconciliation")
        self._validate_catalog_only(base_sha, self.git.tree(head_sha), expected_catalog)
        return pr, head_sha

    def _close_stale_catalog_pr(self, version: Version, release: dict[str, Any],
                                record: dict[str, str]) -> None:
        """Close only an open App-authored promotion PR for this exact stale release."""
        title = f"chore(catalog): promote v{version}"
        expected_login = f"{os.environ.get('RELEASE_APP_SLUG', '')}[bot]"
        expected_fields = (
            f"Release: `{record['version']}` (ID `{release['id']}`)",
            f"Target candidate: `{record['candidate_sha']}` / tree `{record['candidate_tree']}`",
            f"Selected source: `{record['source_sha']}` / tree `{record['source_tree']}`",
        )
        for pr in self.github.list_pull_requests():
            if pr.get("title") != title or pr.get("state") != "open":
                continue
            if (not expected_login or (pr.get("user") or {}).get("login") != expected_login
                    or not all(field in (pr.get("body") or "") for field in expected_fields)):
                raise ReleaseError("A conflicting open catalog PR prevents stale-release cleanup")
            self.github.close_pull_request(pr["number"])

    def _production_history(self):
        """Return authenticated observations and edits whose original scope is unknown."""
        edits = []
        decisions = []
        decision_prefix = "Production edit reconciliation: "
        prefix = "Production discovery: "
        page = 1
        observations = []
        while True:
            batch = self.github.api(
                f"/repos/{self.repository}/issues/59/comments?per_page=100&page={page}", token="github")
            if not isinstance(batch, list):
                raise ReleaseError("Missing Issue #59 production history")
            for comment in batch:
                if (comment.get("user", {}).get("id") != OWNER_ID
                        or comment.get("issue_url") != f"https://api.github.com/repos/{self.repository}/issues/59"):
                    continue
                body = comment.get("body") or ""
                order = _comment_order(comment, "Production discovery")
                updated = _api_timestamp(comment.get("updated_at"), "Production discovery")
                if updated != order[0]:
                    edits.append((max(updated, order[0]), comment))
                    continue
                markers = _record_marker_count(body, prefix)
                if not markers:
                    if (body.startswith(decision_prefix) and len(body.splitlines()) == 1
                            and _record_marker_count(body, decision_prefix) == 1):
                        try:
                            data = _decode_json(body[len(decision_prefix):].encode(),
                                                "Production edit reconciliation", unique_keys=True)
                        except ReleaseError:
                            # Invalid grants have no authority. A new decision can replace them.
                            continue
                        decisions.append((order[0], data))
                    continue
                if markers != 1 or not body.startswith(prefix) or len(body.splitlines()) != 1:
                    raise ReleaseError("Ambiguous production discovery marker")
                data = _decode_json(body[len(prefix):].encode(), "Production discovery", unique_keys=True)
                if (data.keys() != {"release_id", "tag", "target", "catalog_merge", "inventory",
                                    "skills", "host", "method", "result", "limits"}
                        or type(data["release_id"]) is not int or data["release_id"] <= 0
                        or not isinstance(data["tag"], str) or not Version.from_tag(data["tag"])
                        or any(not isinstance(data[key], str) or not SHA.fullmatch(data[key])
                               for key in ("target", "catalog_merge"))
                        or data["inventory"] != CURRENT_INVENTORY or data["skills"] != list(SKILLS)
                        or data["host"] not in PRODUCTION_HOSTS
                        or data["method"] not in ("manual-refresh", "automatic-update")
                        or data["result"] not in ("PASS", "FAIL")
                        or not isinstance(data["limits"], str) or not data["limits"].strip()):
                    raise ReleaseError("Invalid production discovery evidence")
                observations.append((order, data))
            if len(batch) < 100:
                break
            page += 1
        return observations, edits, decisions

    def _edit_reconciled(self, edit, decisions, outgoing, prior_main, record, source):
        """Only a newer, independently accepted correction may address an unknown edit."""
        if (record["compatibility"] != PRODUCTION_PENDING
                or set(source["affected_hosts"]) != set(PRODUCTION_HOSTS)
                or Version.from_tag(record["version"]) <= Version.from_tag(outgoing["tag_name"])):
            return False
        when, comment = edit
        accepted = _api_timestamp(source["acceptance_created_at"], "Corrective readiness")
        if not when < accepted or not decisions:
            return False
        target = self.github.resolve_tag(outgoing["tag_name"])
        selection, _, selected_at = self._production_selection(
            prior_main, dict(outgoing, resolved_target_sha=target))
        if not self.git.first_parent_contains(selection, source["substantive_base"]):
            return False
        expected = {
            "decision": "RECONCILE_FORWARD", "edit": _record_identity(comment),
            "updated_at": comment["updated_at"], "release_id": outgoing["id"],
            "tag": outgoing["tag_name"], "target": target, "catalog_merge": selection,
            "version": record["version"], "base": source["substantive_base"],
            "head": source["substantive_head"], "tree": source["substantive_tree"],
            "affected_hosts": list(PRODUCTION_HOSTS),
        }
        return any(max(when, selected_at) < issued < accepted
                   and type(data.get("release_id")) is int and data == expected
                   for issued, data in decisions)

    def _selection_change(self, main):
        """Find the pin change, skipping edits that preserve the complete plugin source."""
        catalog = _load_catalog(self.git, main)
        tag = _catalog_tag(catalog)
        for commit in self.git.run("rev-list", "--first-parent", main, "--", CATALOG).splitlines():
            parents = self.git.parents(commit)
            if not parents:
                break
            before = _load_catalog(self.git, parents[0])
            if _catalog_tag(before) != tag:
                if len(parents) != 2:
                    break
                return commit, parents[0]
            if _catalog_source(before) != _catalog_source(catalog):
                raise ReleaseError("Catalog source changed without a new qualified selection")
        raise ReleaseError("Unknown previous catalog selection")

    def _prior_correction(self, main, failed_tag, host, when):
        """A later pin alone cannot retire a failure. Verify the intervening readiness."""
        failed = Version.from_tag(failed_tag)
        while (tag := _catalog_tag(_load_catalog(self.git, main))):
            if Version.from_tag(tag) <= failed:
                break
            item = self.github.release_by_tag(tag)
            verified = self.verify_published(item["id"], tag, self.github.resolve_tag(tag))
            _, main, selected = self._production_selection(main, verified)
            if selected <= when:
                break
            prior = verified["preparation_record"]
            if prior["compatibility"] != PRODUCTION_PENDING:
                continue
            if not self._verify_preparation_record(
                    prior, int(prior["preparation_pr"]), int(prior["preparation_check_run"]),
                    [], allow_durable_evidence=True):
                raise ReleaseError("Cannot verify corrective release")
            acceptance, _ = _verify_source_eligibility(
                self.git, self.github, prior["source_sha"], main,
                json.loads(prior["qualification_evidence"])["required"])
            if (acceptance["acceptance"] == prior["source_acceptance"]
                    and host in acceptance["affected_hosts"]
                    and when < _api_timestamp(acceptance["acceptance_created_at"], "Corrective readiness") < selected):
                return True
        return False

    def _production_results(self, record, source, main_sha, release=None):
        """Keep failure checks live across publication, selection and reconciliation."""
        observations, edits, decisions = self._production_history()
        tag = record["version"]
        current = _catalog_tag(_load_catalog(self.git, main_sha))
        selected = current == tag
        pending = record["compatibility"] == PRODUCTION_PENDING
        status = dict.fromkeys(PRODUCTION_HOSTS, "UNVERIFIED")
        prior_main = main_sha
        if selected and (observations or edits):
            _, prior_main = self._selection_change(main_sha)
        previous = _catalog_tag(_load_catalog(self.git, prior_main))

        # An edit can hide a veto on the outgoing pin even before the next publication.
        if edits:
            for item in (release, self.github.release_by_tag(previous) if previous else None):
                if not item or not item.get("published_at"):
                    continue
                published = _api_timestamp(item["published_at"], "Production publication")
                relevant = [edit for edit in edits if edit[0] >= published]
                if not relevant:
                    continue
                if item is release:
                    applicable = pending
                else:
                    # Direct UI publication may have omitted the sealed preparation body.
                    body = item.get("body") or ""
                    if contains_record_marker(body):
                        prior_record = parse_release_record(body)
                    else:
                        verified = self.verify_published(item["id"], previous, self.github.resolve_tag(previous))
                        prior_record = verified["preparation_record"]
                    applicable = prior_record["compatibility"] == PRODUCTION_PENDING
                if applicable:
                    for edit in relevant:
                        if item is release or not self._edit_reconciled(
                                edit, decisions, item, prior_main, record, source):
                            raise ReleaseError(f"Reconcile edited production evidence {edit[1]['id']}")

        for (when, _), data in observations:
            if (data["tag"] == tag or data["target"] == record["candidate_sha"]
                    or (release and data["release_id"] == release["id"])):
                if (not release or data["tag"] != tag or data["release_id"] != release["id"]
                        or data["target"] != record["candidate_sha"]):
                    raise ReleaseError("Conflicting production release identity")
                if data["result"] == "FAIL":
                    status[data["host"]] = "FAIL"
            elif data["result"] == "FAIL":
                fresh = (pending and data["host"] in source["affected_hosts"]
                         and Version.from_tag(tag) > Version.from_tag(data["tag"])
                         and when < _api_timestamp(source["acceptance_created_at"], "Acceptance"))
                if not fresh and not self._prior_correction(prior_main, data["tag"], data["host"], when):
                    raise ReleaseError("Production failure requires fresh readiness for the affected host")

        if "FAIL" in status.values():
            raise ReleaseError(f"Production discovery failed for {tag}: {status}. Stop distribution")
        if pending and release:
            if selected and observations:
                self._apply_production_results(status, observations, source, main_sha, release)
            self._summary({"production_tag": tag, **status})
        return status

    def _production_selection(self, main, release):
        """Bind a result to the App's sealed selection on protected first-parent history."""
        merge, _ = self._selection_change(main)
        pr, base, head = _source_pr(self.git, self.github, merge)
        body = pr.get("body") or ""
        if (pr["user"]["login"] != os.environ["RELEASE_APP_SLUG"] + "[bot]"
                or pr.get("merged_by", {}).get("id") != 41898282
                or body.count(PROMOTION_MARKER) != 1
                or _seal(body) not in self.git.run("log", "-1", "--format=%B", merge).splitlines()):
            raise ReleaseError("Unverified production selection")
        data = _decode_json(body.split(PROMOTION_MARKER)[1].encode(), "Catalog promotion", unique_keys=True)
        tag = release["tag_name"]
        canonical = catalog_with_release(_load_catalog(self.git, base), self.repository, Version.from_tag(tag), tag)
        if _load_catalog(self.git, merge) != canonical:
            raise ReleaseError("Selected production source differs from the verified catalog")
        expected = {"base": base, "head": head, "tree": self.git.tree(merge),
                    "release_id": release["id"], "tag": release["tag_name"],
                    "target": release["resolved_target_sha"]}
        if any(data.get(k) != value for k, value in expected.items()):
            raise ReleaseError("Production selection differs from publication")
        _publication_evidence(self.github, data)
        return merge, base, _api_timestamp(pr["merged_at"], "Catalog selection")

    def _apply_production_results(self, status, observations, source, main_sha, release):
        """Only credit the current selection or its immediately preceding verified pin."""
        tag = release["tag_name"]
        selection, base, selected_at = self._production_selection(main_sha, release)
        previous = _catalog_tag(_load_catalog(self.git, base))
        prior = None
        for (observed, _), data in observations:
            host = data["host"]
            if data["tag"] == tag:
                if (data["catalog_merge"] == selection
                        and observed > max(selected_at, _api_timestamp(release["published_at"], "Publication"))
                        and status[host] != "FAIL"):
                    status[host] = "PASS"
            elif (previous and data["tag"] == previous and host not in source["affected_hosts"]
                  and status[host] == "UNVERIFIED" and observed < selected_at):
                if any(row["tag"] == previous and row["host"] == host and row["result"] == "FAIL"
                       for _, row in observations):
                    continue
                if prior is None:
                    prior_tag = self.github.release_by_tag(previous)
                    prior = self.verify_published(prior_tag["id"], previous, self.github.resolve_tag(previous))
                    record = prior["preparation_record"]
                    if (record["compatibility"] != PRODUCTION_PENDING or not self._verify_preparation_record(
                            record, int(record["preparation_pr"]), int(record["preparation_check_run"]),
                            [], allow_durable_evidence=True)):
                        raise ReleaseError("Prior production evidence lacks a verified pending release")
                    prior_merge, _, prior_selected = self._production_selection(base, prior)
                    prior_time = max(prior_selected, _api_timestamp(prior["published_at"], "Previous publication"))
                if (data["catalog_merge"] == prior_merge and data["release_id"] == prior["id"]
                        and data["target"] == prior["resolved_target_sha"]
                        and prior_time < observed < _api_timestamp(source["acceptance_created_at"], "Acceptance")
                        and self._compatibility_contract(data["target"], CURRENT_INVENTORY)[host]
                        == self._compatibility_contract(release["resolved_target_sha"], CURRENT_INVENTORY)[host]):
                    status[host] = f"REUSED {previous}"

    def _check_published_hosts(self, release, checks):
        """Read tag-specific results only for checks in the sealed acceptance."""
        if not checks:
            return {}
        published = _api_timestamp(release.get("published_at"), "Release publication")
        prefix = "Published host check: "
        expected = {"release_id": release["id"], "tag": release["tag_name"],
                    "target": release["resolved_target_sha"]}
        results = {}
        ambiguous_since = published
        page = 1
        while True:
            batch = self.github.api(
                f"/repos/{self.repository}/issues/59/comments?per_page=100&page={page}",
                token="github")
            if not isinstance(batch, list):
                raise ReleaseError("Missing Issue #59 host evidence")
            for comment in batch:
                body = comment.get("body") or ""
                if (comment.get("user", {}).get("id") != OWNER_ID
                        or comment.get("issue_url") != f"https://api.github.com/repos/{self.repository}/issues/59"):
                    continue
                order = _comment_order(comment, "Published host check")
                if order[0] <= published:
                    continue
                # A moved marker or edited failure cannot establish its original scope.
                # Require a fresh observation after the edit before taking credit.
                updated = _api_timestamp(comment.get("updated_at"), "Published host check")
                if updated != order[0]:
                    ambiguous_since = max(ambiguous_since, updated, order[0])
                    continue
                markers = _record_marker_count(body, prefix)
                if not markers:
                    continue
                if markers != 1 or not body.startswith(prefix):
                    ambiguous_since = max(ambiguous_since, order[0])
                    continue
                data = _decode_json(body[len(prefix):].encode(), "Published host check", unique_keys=True)
                host = data.get("host")
                if (not isinstance(host, str) or host not in checks
                        or data.get("check") != checks[host]
                        or type(data.get("release_id")) is not int
                        or any(data.get(key) != value for key, value in expected.items())):
                    continue
                passed = data == dict(expected, host=host, check=checks[host], result="PASS")
                if host not in results or order > results[host][0]:
                    results[host] = (order, passed)
            if len(batch) < 100:
                break
            page += 1
        pending = [f"{host} {check}" for host, check in checks.items()
                   if host not in results or not results[host][1] or results[host][0][0] <= ambiguous_since]
        if pending:
            self._summary({**expected, "promotion": "BLOCKED", "pending": ", ".join(pending)})
            raise ReleaseError(f"Published {expected}. Promotion requires " + ", ".join(pending))

        return {host: order[0] for host, (order, _) in results.items()}

    def _host_failure_resolved(self, release, pr, base, head, required):
        """Replace a failed first attempt only for a proven, now-resolved host gate."""
        context, workflow, path = ci_identity(self.repository)
        if required != [context] or pr["head"]["ref"].endswith("-refresh-1"):
            return False
        rows = [row for row in _commit_checks(self.github, head) if row.get("name") == context]
        if len(rows) != 1:
            return False
        check, = rows
        failed = {"head_sha": head, "status": "completed", "conclusion": "failure"}
        if (any(check.get(key) != value for key, value in failed.items())
                or check.get("app", {}).get("slug") != "github-actions"
                or not any(ref.get("number") == pr["number"] and ref.get("base", {}).get("sha") == base
                           and ref.get("head", {}).get("sha") == head
                           for ref in check.get("pull_requests", []))):
            return False
        repo = f"/repos/{self.repository}"
        job_id = check["id"]
        job = self.github.api(f"{repo}/actions/jobs/{job_id}", token="github")
        if job.get("id") != job_id or job.get("name") != context or type(job.get("run_id")) is not int:
            return False
        run = self.github.api(f"{repo}/actions/runs/{job['run_id']}", token="github")
        if (run.get("id") != job["run_id"] or run.get("event") != "pull_request"
                or run.get("path") != path or run.get("name") != workflow
                or any(row.get("run_attempt") != 1 or any(row.get(k) != v for k, v in failed.items())
                       for row in (job, run))):
            return False
        steps = job.get("steps", [])
        if ([s.get("name") for s in steps if s.get("conclusion") == "failure"] != [CATALOG_GUARD]
                or [s.get("conclusion") for s in steps if s.get("name") == CATALOG_GUARD] != ["failure"]
                or [s.get("conclusion") for s in steps
                    if s.get("name") == "Verify revision and check committed diff"] != ["success"]):
            return False
        finished = _api_timestamp(job.get("completed_at"), "Failed catalog job")
        annotations = self.github.api(
            f"{repo}/check-runs/{job_id}/annotations?per_page=100", token="github",
        )
        if (not isinstance(annotations, list)
                or len(annotations) != check.get("output", {}).get("annotations_count")):
            return False
        # Match the controller's exact failure for this immutable publication.
        identity = {"release_id": release["id"], "tag": release["tag_name"],
                    "target": release["resolved_target_sha"]}
        prefix = f"Published {identity}. Promotion requires "
        reasons = [a["message"] for a in annotations if a.get("annotation_level") == "failure"
                   and a.get("message") != "Process completed with exit code 1."]
        if len(reasons) != 1 or not reasons[0].startswith(prefix):
            return False
        pending = reasons[0][len(prefix):].split(", ")
        source, _ = _verify_source_eligibility(
            self.git, self.github, release["preparation_record"]["source_sha"], base, required,
        )
        checks = source["published_host_checks"]
        affected = [host for host, name in checks.items() if f"{host} {name}" in pending]
        if not affected or len(affected) != len(pending):
            return False
        self._catalog_authority(release, head)
        results = self._check_published_hosts(release, checks)
        return all(results[host] > finished for host in affected)

    def _check_promotion(self, release, required):
        self._check_hold()
        record = release["preparation_record"]
        if not self._verify_preparation_record(
                record, int(record["preparation_pr"]), int(record["preparation_check_run"]),
                required, allow_durable_evidence=True, published_release=release):
            raise ReleaseError("Preparation evidence changed before catalog promotion")

    def promote(self, release: dict[str, Any], source_sha: str,
                required: list[str]) -> dict[str, Any]:
        self._check_promotion(release, required)
        record = release["preparation_record"]
        version = Version.parse(record["version"].removeprefix("v"))
        body = _promotion_pr_body(
            record, release, release.get("attestation_result", "verified"),
        )
        run_id = os.environ.get("GITHUB_RUN_ID", "run")
        prior_pr: dict[str, Any] | None = None
        for refresh in range(2):
            self.git.run("fetch", "origin", "+refs/heads/main:refs/remotes/origin/main", "--tags")
            base_sha = self.git.resolve("refs/remotes/origin/main")
            catalog = _load_catalog(self.git, base_sha)
            current_tag = _catalog_tag(catalog)
            current_tag_sha = self.github.resolve_tag(current_tag) if current_tag else None
            if current_tag == release["tag_name"]:
                if current_tag_sha != release["resolved_target_sha"]:
                    raise ReleaseError("Current catalog tag resolves to a different release target")
                if record["compatibility"] == PRODUCTION_PENDING:
                    # A matching tag does not authenticate a previous, possibly interrupted write.
                    try:
                        self._production_selection(base_sha, release)
                    except (ReleaseError, OSError, subprocess.SubprocessError, KeyError, ValueError) as error:
                        self._summary({"promotion": "BLOCKED", "observed_tag": current_tag,
                                       "release_id": release["id"], "reason": str(error)})
                        raise ReleaseError(
                            f"Stop distribution, observed selection {current_tag}. Reconcile before replay. {error}"
                        ) from error
                return {
                    "promotion": "PASS — already promoted",
                    "production_discovery": release.get("production_discovery", "historical rules"),
                    "release_id": release["id"], "tag": release["tag_name"],
                    "target_sha": release["resolved_target_sha"],
                    "previous_catalog_tag": current_tag,
                }
            if current_tag and Version.parse(current_tag.removeprefix("v")) >= version:
                self._close_stale_catalog_pr(version, release, record)
                return {"promotion": "BLOCKED — production already selects a newer version"}
            if not promotion_is_forward(self.git, source_sha, current_tag_sha):
                self._close_stale_catalog_pr(version, release, record)
                result = {
                    "promotion": "BLOCKED — source is behind or not descended from the current production tag",
                    "release_id": release["id"], "tag": release["tag_name"],
                    "target_sha": release["resolved_target_sha"],
                    "source_sha": source_sha, "current_catalog_tag": current_tag,
                }
                self._summary(result)
                return result
            self.github.ensure_label(
                "catalog-promotion",
                "Mechanical OpenAI/Codex catalog advancement for a verified native release.",
                "5319e7",
            )
            updated = catalog_with_release(catalog, self.repository, version, release["tag_name"])
            tree = self._catalog_tree(base_sha, updated)
            self._validate_catalog_only(base_sha, tree, updated)
            recovered_pr = self._find_catalog_pr(
                version, release, record, base_sha, updated,
                replacing=prior_pr if prior_pr and prior_pr["base"]["sha"] == base_sha else None,
            )
            if recovered_pr is not None:
                pr, commit = recovered_pr
            else:
                message = f"chore(catalog): promote v{version}"
                if prior_pr:
                    message += f" (supersedes #{prior_pr['number']})"
                commit = self.git.commit_tree(tree, [base_sha], message)
                suffix = "" if refresh == 0 else f"-refresh-{refresh}"
                branch = f"skill-release/catalog-v{version}-{run_id}{suffix}"
                self.git.run("push", "origin", f"{commit}:refs/heads/{branch}")
                self._catalog_authority(release, commit, create=True)
                pr = self.github.create_pull_request(
                    f"chore(catalog): promote v{version}", body, branch,
                )
                self.github.add_label(pr["number"], "catalog-promotion")
            try:
                self.github.wait_for_required_checks(pr["number"], required)
            except ReleaseError:
                current_main = self.github.api(
                    f"/repos/{self.repository}/branches/main", token="github",
                )
                if refresh == 0 and current_main.get("commit", {}).get("sha") != base_sha:
                    prior_pr = pr
                    continue
                if (refresh == 0 and recovered_pr and current_main["commit"]["sha"] == base_sha
                        and self._host_failure_resolved(release, pr, base_sha, commit, required)):
                    self._check_promotion(release, required)
                    latest = self.github.api(f"/repos/{self.repository}/pulls/{pr['number']}", token="github")
                    if (latest.get("state") != "open" or latest.get("body") != pr["body"]
                            or latest.get("user", {}).get("login") != pr["user"]["login"]
                            or latest.get("head", {}).get("sha") != commit
                            or latest.get("base", {}).get("ref") != "main"
                            or latest.get("base", {}).get("sha") != base_sha):
                        raise ReleaseError("Failed catalog PR changed during recovery")
                    self.github.close_pull_request(pr["number"])
                    prior_pr = pr
                    continue
                raise
            current_main = self.github.api(
                f"/repos/{self.repository}/branches/main", token="github",
            )
            if current_main.get("commit", {}).get("sha") != base_sha:
                if refresh == 1:
                    raise ReleaseError("Catalog base advanced twice; bounded replacement limit reached")
                prior_pr = pr
                continue
            latest_pr = self.github.api(
                f"/repos/{self.repository}/pulls/{pr['number']}", token="github",
            )
            if (latest_pr.get("user", {}).get("login") != os.environ["RELEASE_APP_SLUG"] + "[bot]"
                    or latest_pr.get("head", {}).get("sha") != commit
                    or latest_pr.get("base", {}).get("ref") != "main"
                    or latest_pr.get("base", {}).get("sha") != base_sha):
                raise ReleaseError("Catalog PR head changed after its single-file diff was verified")
            if validate_protection(self.github.rulesets(), "main", "main") != required:
                raise ReleaseError("Main protection changed during catalog promotion")
            checks = self.github.required_pr_checks(pr["number"], required)
            _ci_evidence(self.github, checks, required, commit, retained=False)
            data = {"base": base_sha, "head": commit, "tree": tree, "checks": checks,
                    "release_id": release["id"], "tag": record["version"],
                    "preparation_pr": record["preparation_pr"],
                    "preparation_check": record["preparation_check_run"],
                    "target": record["candidate_sha"], "publication": release["publication_actor"]}
            checked_actor = self._catalog_authority(release, commit)
            if checked_actor != data["publication"]:
                if recovered_pr and data["publication"]["route"] == "D17 Owner dispatch":
                    data["catalog_dispatch"] = checked_actor
                elif data["publication"]["route"] != "promotion recovery":
                    raise ReleaseError("Catalog PR belongs to a different publication operation")
            _publication_evidence(self.github, data, retained=False)
            accepted = body + "\n\n" + PROMOTION_MARKER + json.dumps(data, sort_keys=True)
            saved = self.github.update_pull_request_body(pr["number"], accepted)
            if _digest(saved["body"]) != _digest(accepted):
                raise ReleaseError("Promotion PR does not retain the checked evidence")
            latest_release = self.verify_published(
                int(release["id"]), release["tag_name"],
                release["resolved_target_sha"],
                expected_preparation_pr=int(record["preparation_pr"]),
                expected_check_run=int(record["preparation_check_run"]),
            )
            if latest_release["preparation_record"] != record:
                raise ReleaseError("Published release evidence changed during catalog promotion")
            if not promotion_is_forward(self.git, source_sha, current_tag_sha):
                raise ReleaseError("Catalog source is no longer a forward move")
            self._check_hold()
            if (self.git.parents(commit) != [base_sha] or self.git.tree(commit) != tree
                    or validate_protection(self.github.rulesets(), "main", "main") != required
                    or self.github.api(f"/repos/{self.repository}/branches/main",
                                       token="github")["commit"]["sha"] != base_sha):
                raise ReleaseError("Protected promotion base changed")
            self._check_promotion(latest_release, required)
            # The server can commit a write before the client loses its response.
            try:
                merged = self.github.merge_pull_request(pr["number"], commit, accepted)
            except (ReleaseError, OSError, subprocess.SubprocessError, ValueError) as error:
                self._reconcile_catalog(latest_release, required, pr["number"], error=error)
                raise
            self._reconcile_catalog(
                latest_release, required, pr["number"], merged=merged, expected=updated,
                parents=[base_sha, commit], tree=tree, seal=_seal(accepted),
            )
            # Reconciliation reads a fresh publication. Return its post-write observations.
            if "production_discovery" in latest_release:
                release["production_discovery"] = latest_release["production_discovery"]
            return {
                "promotion": "PASS",
                "production_discovery": latest_release.get("production_discovery", "historical rules"),
                "release_id": release["id"], "tag": release["tag_name"],
                "target_sha": release["resolved_target_sha"],
                "catalog_pr": pr["number"], "catalog_merge_sha": merged.get("sha"),
                "previous_catalog_tag": current_tag,
            }
        raise ReleaseError("Protected catalog promotion did not integrate")

    def _reconcile_catalog(self, release, required, number, *, error=None, merged=None,
                           expected=None, parents=None, tree=None, seal=None):
        """Withhold success on either an uncertain write or a failed observation."""
        problems = [str(error)] if error is not None else []
        tag = "unknown"
        failures = (ReleaseError, OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError)
        try:
            self.git.run("fetch", "origin", "+refs/heads/main:refs/remotes/origin/main", "--tags")
            fetched = _load_catalog(self.git, self.git.resolve("refs/remotes/origin/main"))
            after = self.github.api(
                f"/repos/{self.repository}/contents/{CATALOG}?ref=main", token="github",
            )
            content = after["content"]
            if not isinstance(content, (bytes, str)):
                raise ReleaseError("Missing catalog contents")
            if isinstance(content, str):
                content = content.encode("ascii")
            raw = base64.b64decode(b"".join(content.split()), validate=True)
            actual = _decode_json(raw, "Observed catalog", unique_keys=True)
            if actual != fetched:
                raise ReleaseError("Fetched catalog disagrees with the protected main response")
            tag = _catalog_tag(actual) or "none"
            if error is None and (
                    actual != expected or self.git.parents(merged["sha"]) != parents
                    or self.git.tree(merged["sha"]) != tree
                    or seal not in self.git.run("log", "-1", "--format=%B", merged["sha"]).splitlines()):
                raise ReleaseError("Protected catalog merge did not select the verified release")
        except failures as observation:
            problems.append(f"Catalog verification failed: {observation}")
        try:
            self._check_promotion(release, required)
        except failures as veto:
            problems.append(str(veto))
        if problems:
            reason = " | ".join(problems)
            self._summary({"promotion": "BLOCKED", "catalog_pr": number, "observed_tag": tag,
                           "release_id": release["id"], "reason": reason})
            raise ReleaseError(
                f"Release {release['id']}, catalog PR #{number}, observed selection {tag}. "
                f"Stop distribution. Reconcile before authorized forward recovery. {reason}"
            ) from error

    def _catalog_tree(self, base_sha: str, catalog: dict[str, Any]) -> str:
        changed = json.dumps(catalog, indent=2, ensure_ascii=False) + "\n"
        blob = self.runner.run(
            ["git", "hash-object", "-w", "--stdin"], cwd=self.git.root,
            input_data=changed,
        ).stdout.strip()
        with tempfile.TemporaryDirectory(prefix="native-skill-catalog-index-") as directory:
            env = {"GIT_INDEX_FILE": str(Path(directory) / "index")}
            self.git.run("read-tree", base_sha, env=env)
            self.git.run("update-index", "--cacheinfo", f"100644,{blob},{CATALOG}", env=env)
            return self.git.run("write-tree", env=env)

    def _validate_catalog_only(self, base_sha: str, tree: str,
                               expected: dict[str, Any]) -> None:
        actual_blob = self.runner.run(
            ["git", "show", f"{tree}:{CATALOG}"], cwd=self.git.root,
        ).stdout
        actual = _decode_json(actual_blob.encode("utf-8"), "Prepared OpenAI/Codex catalog")
        if actual != expected:
            raise ReleaseError("Prepared catalog does not match the authorized target entry")
        claude_before = self.git.show(base_sha, CLAUDE_CATALOG)
        claude_after = self.runner.run(
            ["git", "show", f"{tree}:{CLAUDE_CATALOG}"], cwd=self.git.root,
        ).stdout.encode("utf-8")
        if claude_before != claude_after:
            raise ReleaseError("Claude catalog changed during OpenAI/Codex promotion")
        # The tree is based on main and only the OpenAI catalog blob was replaced.
        diff = self.git.run("diff", "--name-only", base_sha, tree).splitlines()
        if diff != [CATALOG]:
            raise ReleaseError("Catalog promotion changes paths outside the OpenAI/Codex catalog")

    def _summary(self, values: dict[str, Any]) -> None:
        summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary_path:
            lines = ["## Native Skill release result", ""]
            for key, value in values.items():
                lines.append(f"- {key.replace('_', ' ')}: `{value}`")
            with open(summary_path, "a", encoding="utf-8") as summary:
                summary.write("\n".join(lines) + "\n")


def validate_candidate(git: GitRepository, base: str, bridge: str, repository: str,
                       *, tree_identical_preparation: bool = False,
                       head_ref: str | None = None) -> None:
    """Run only in read-only PR CI. Read selected Git blobs using current validators."""
    import runpy
    import yaml
    import jsonschema

    candidate, parent = git.parents(bridge)
    source, = git.parents(candidate)
    if parent != base or git.tree("HEAD") != git.tree(bridge):
        raise ReleaseError("Candidate CI is not testing the proposed bridge on its protected base")
    source_inventory = declared_inventory(git, source)
    base_inventory = declared_inventory(git, base)
    tree_identical = git.tree(bridge) == git.tree(base)
    preparation_ref = re.fullmatch(
        r"skill-release/prepare-v((?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*))-[1-9][0-9]*(?:-refresh-1)?",
        head_ref or "",
    )
    if tree_identical:
        if not tree_identical_preparation:
            raise ReleaseError("Tree-identical preparation lacks authenticated provenance")
        if source_inventory == base_inventory:
            raise ReleaseError("Tree-identical preparation requires a mixed inventory bridge")
        if not preparation_ref:
            raise ReleaseError("Tree-identical preparation lacks authenticated preparation ref")
        if (declared_inventory(git, candidate) != source_inventory
                or declared_inventory(git, bridge) != base_inventory):
            raise ReleaseError("Tree-identical preparation inventory mismatch")
    elif tree_identical_preparation:
        raise ReleaseError("Tree-identical preparation flag does not match the bridge tree")
    prepared = PreparedRevision(
        source, git.tree(source), candidate, git.tree(candidate),
        bridge, git.tree(bridge), base, git.tree(base), None,
        source_inventory, base_inventory,
    )
    manifest = _decode_json(git.show(candidate, f"{PACKAGE}/plugin.json"), "Candidate manifest")
    version = Version.parse(manifest["version"])
    if tree_identical_preparation and preparation_ref.group(1) != str(version):
        raise ReleaseError("Tree-identical preparation ref does not match the candidate version")
    validate_prepared_lineage(git, prepared, version, repository)
    root = Path(__file__).resolve().parents[1]
    schema = json.loads((root / "tests/fixtures/agent-plugin-schema-1.0.0.json").read_text())
    if manifest.get("$schema") != schema["$id"]:
        raise ReleaseError("Candidate has the wrong manifest schema")
    jsonschema.validate(manifest, schema)
    validate = runpy.run_path(str(root / "scripts/vendor/quick_validate.py"))["validate_skill"]
    validate_inventory(git, candidate, source_inventory)
    validate_inventory(git, bridge, base_inventory)
    paths = package_paths(source_inventory)
    entries = git.run("ls-tree", "-r", candidate, "--", PACKAGE).splitlines()
    if (any(not line.startswith("100644 blob ") for line in entries)
            or {line.split("\t", 1)[1] for line in entries} != paths):
        raise ReleaseError("Unexpected candidate package contents or file modes")
    documents = ["docs/PROCESS.md", "docs/skill-releases.md"]
    if source_inventory == CURRENT_INVENTORY:
        documents.append("docs/THREAT_MODEL.md")
    for doc in documents:
        if not git.show(candidate, doc).strip():
            raise ReleaseError("Missing candidate policy or release guide")
    with tempfile.TemporaryDirectory() as directory:
        for name in inventory_skills(source_inventory):
            path = f"{PACKAGE}/skills/{name}"
            content = git.show(candidate, path + "/SKILL.md")
            (Path(directory) / "SKILL.md").write_bytes(content)
            ok, reason = validate(directory)
            metadata = yaml.safe_load(git.show(candidate, path + "/agents/openai.yaml"))
            if (not ok or yaml.safe_load(content.decode().split("---", 2)[1])["name"] != name
                    or not metadata["interface"]["short_description"]
                    or re.search(rb"(?m)^(Source|Policy|Builder) revision:|\{\{(?:release_tag|source_revision|policy_revision|builder_revision)", content)):
                raise ReleaseError(f"Invalid candidate Skill {name}: {reason}")
    print(f"Validated exact candidate {candidate} tree {prepared.candidate_tree} via bridge {bridge}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prepare = sub.add_parser("prepare", help="prepare a release draft and optionally publish it")
    prepare.add_argument("--version", required=True)
    prepare.add_argument("--source-ref", default=None)
    prepare.add_argument("--operation", choices=("draft", "publish"), required=True)
    event = sub.add_parser("published-event", help="verify an Owner-published release from the relay")
    event.add_argument("--source-run-id", required=True)
    reconcile = sub.add_parser("reconcile", help="verify and promote an exact D17 release")
    reconcile.add_argument("--release-id", type=int, required=True)
    reconcile.add_argument("--tag", required=True)
    reconcile.add_argument("--target-sha", required=True)
    reconcile.add_argument("--preparation-pr", type=int, required=True)
    reconcile.add_argument("--check-run-id", type=int, required=True)
    candidate = sub.add_parser("validate-candidate")
    candidate.add_argument("--base-sha", required=True)
    candidate.add_argument("--bridge", required=True)
    candidate.add_argument("--tree-identical-preparation", action="store_true")
    candidate.add_argument("--head-ref", default=None)
    catalog = sub.add_parser(
        "validate-catalog-promotion",
        help="enforce forward-only catalog changes in the protected PR CI check",
    )
    catalog.add_argument("--base-sha", required=True)
    catalog.add_argument("--integration-sha", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "validate-candidate":
        validate_candidate(GitRepository(Path.cwd()), args.base_sha, args.bridge,
                           os.environ["GITHUB_REPOSITORY"],
                           tree_identical_preparation=args.tree_identical_preparation,
                           head_ref=args.head_ref)
        return 0
    if args.command == "validate-catalog-promotion":
        repository = os.environ.get("GITHUB_REPOSITORY", "")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
            print("::error::GITHUB_REPOSITORY is required for native catalog qualification.", file=sys.stderr)
            return 1
        controller = ReleaseController(Path.cwd(), repository, CommandRunner())
        try:
            validate_catalog_promotion(
                GitRepository(Path.cwd()), args.base_sha, args.integration_sha,
                controller.verify_catalog_release, repository,
            )
        except (ReleaseError, OSError, subprocess.SubprocessError, ValueError, KeyError) as error:
            print(f"::error::{error}", file=sys.stderr)
            return 1
        return 0
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        print("GITHUB_REPOSITORY is invalid", file=sys.stderr)
        return 2
    controller = ReleaseController(Path.cwd(), repository)
    try:
        if args.command == "prepare":
            controller.prepare(args.version, args.source_ref, args.operation)
        elif args.command == "published-event":
            controller.handle_release_event(args.source_run_id)
        else:
            controller.reconcile_published(
                args.release_id, args.tag, args.target_sha,
                args.preparation_pr, args.check_run_id,
            )
    except (ReleaseError, OSError, subprocess.SubprocessError, ValueError, KeyError) as error:
        print(f"::error::{error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
