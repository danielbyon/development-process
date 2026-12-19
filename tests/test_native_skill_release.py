"""Exercise deterministic release preparation and fail-closed promotion guards."""
from __future__ import annotations

import base64
import contextlib
import importlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
release = importlib.import_module("native_skill_release")


def _native_attestation_evidence(
    target_sha: str,
    *,
    repository: str = "owner/repo",
    release_id: int = 71,
    tag: str = "v1.2.3",
    predicate_type: str = "https://in-toto.io/attestation/release/v0.2",
) -> str:
    purl = f"pkg:github/{repository}@{tag}"
    release_id_field = "releaseId" if predicate_type.endswith("/v0.1") else "databaseId"
    statement = {
        "_type": "https://in-toto.io/Statement/v1",
        "subject": [{"uri": purl, "digest": {"sha1": target_sha}}, {"name": "release-assets.zip", "digest": {"sha256": "b" * 64}}],
        "predicateType": predicate_type,
        "predicate": {
            "ownerId": "123456",
            "purl": purl,
            release_id_field: str(release_id),
            "repository": repository,
            "repositoryId": "987654321",
            "tag": tag,
        },
    }
    payload = base64.b64encode(json.dumps(statement).encode()).decode()
    return json.dumps({
        "attestation": {
            "bundle": {
                "dsseEnvelope": {
                    "payloadType": "application/vnd.in-toto+json",
                    "payload": payload,
                },
            },
        },
        "verificationResult": {
            "signature": {
                "certificate": {
                    "certificateIssuer": "CN=sigstore-intermediate,O=sigstore.dev",
                    "subjectAlternativeName": (
                        f"https://github.com/{repository}/.github/workflows/release.yml@refs/tags/{tag}"
                    ),
                    "issuer": "https://token.actions.githubusercontent.com",
                },
            },
            "verifiedTimestamps": [{
                "type": "Tlog",
                "uri": "https://rekor.sigstore.dev",
                "timestamp": "2026-12-14T12:00:00Z",
            }],
            "statement": statement,
        },
    })


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=root, check=True, capture_output=True, text=True,
    ).stdout.strip()


def rewrite_commit(git_repo, base: str, *, remove: set[str] | None = None,
                   files: dict[str, bytes | str] | None = None,
                   message: str) -> str:
    """Create a commit with selected removals and replacements."""
    remove = remove or set()
    files = files or {}
    with tempfile.TemporaryDirectory(prefix="native-release-index-") as directory:
        env = {"GIT_INDEX_FILE": str(Path(directory) / "index")}
        git_repo.run("read-tree", base, env=env)
        if remove:
            git_repo.run(
                "update-index", "--force-remove", "--", *sorted(remove), env=env,
            )
        for path, content in sorted(files.items()):
            if isinstance(content, str):
                content = content.encode("utf-8")
            blob = git_repo.runner.run(
                ["git", "hash-object", "-w", "--stdin"],
                cwd=git_repo.root, input_data=content.decode("utf-8"),
            ).stdout.strip()
            git_repo.run(
                "update-index", "--add", "--cacheinfo",
                f"100644,{blob},{path}", env=env,
            )
        tree = git_repo.run("write-tree", env=env)
    return git_repo.commit_tree(tree, [base], message)


class GitFixture:
    """Build a small first-parent history with a native package and catalogs."""

    def __init__(self, directory: str, inventory: str = release.CURRENT_INVENTORY):
        self.root = Path(directory)
        self.inventory = inventory
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "config", "user.name", "Release contract test")
        git(self.root, "config", "user.email", "release-test@example.invalid")
        self.write_package("1.0.0")
        (self.root / release.CATALOG).parent.mkdir(parents=True)
        (self.root / release.CATALOG).write_text(json.dumps({
            "name": "danielbyon-development-process",
            "interface": {"displayName": "Development Process"},
            "plugins": [],
        }, indent=2) + "\n")
        (self.root / release.CLAUDE_CATALOG).parent.mkdir(parents=True)
        (self.root / release.CLAUDE_CATALOG).write_text(json.dumps({
            "name": "danielbyon-development-process", "plugins": [],
        }, indent=2) + "\n")
        (self.root / "docs").mkdir()
        (self.root / "docs/PROCESS.md").write_text(
            f"policy\n\nSkill inventory contract: {inventory}\n"
        )
        (self.root / "docs/skill-releases.md").write_text("release guide\n")
        (self.root / "docs/THREAT_MODEL.md").write_text("universal threat model\n")
        git(self.root, "add", ".")
        git(self.root, "-c", "commit.gpgsign=false", "commit", "-qm", "Initial release")
        self.initial = git(self.root, "rev-parse", "HEAD")
        git(self.root, "tag", "v1.0.0")
        (self.root / "unrelated.txt").write_text("preserve this file\n")
        git(self.root, "add", "unrelated.txt")
        git(self.root, "-c", "commit.gpgsign=false", "commit", "-qm", "Integrated content")
        self.main = git(self.root, "rev-parse", "HEAD")
        self.git = release.GitRepository(self.root)

    def write_package(self, version: str) -> None:
        package = self.root / release.PACKAGE
        package.mkdir(parents=True, exist_ok=True)
        (package / "plugin.json").write_text(json.dumps({
            "name": "development-process", "version": version,
        }, indent=2) + "\n")
        for name in release.inventory_skills(self.inventory):
            path = package / "skills" / name / "SKILL.md"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                f"---\nname: {name}\ndescription: Test Skill\n---\n"
                f"Release SemVer: {version}\n"
                f"Policy: https://github.com/danielbyon/development-process/blob/v{version}/docs/PROCESS.md\n"
                f"Release guide: https://github.com/danielbyon/development-process/blob/v{version}/docs/skill-releases.md\n"
                f"Threat model: https://github.com/danielbyon/development-process/blob/v{version}/docs/THREAT_MODEL.md\n"
            )
            (path.parent / "agents").mkdir(exist_ok=True)
            (path.parent / "agents" / "openai.yaml").write_text(
                'interface: {short_description: "Test Skill"}\n'
            )


class VersionAndMetadataTests(unittest.TestCase):
    def test_final_semver_parser_rejects_prereleases_and_leading_zeroes(self):
        self.assertEqual(str(release.Version.parse("1.2.3")), "1.2.3")
        for invalid in ("v1.2.3", "01.2.3", "1.02.3", "1.2.03", "1.2", "1.2.3-rc.1", "1.2.3+build"):
            with self.subTest(value=invalid), self.assertRaises(release.ReleaseError):
                release.Version.parse(invalid)
        self.assertIsNone(release.Version.from_tag("v1.2.3-rc.1"))

    def test_metadata_transform_changes_only_the_current_inventory_allowlist(self):
        files = {f"{release.PACKAGE}/plugin.json": (
            b'{\n  "name": "development-process",\n  "version": "1.0.0"\n}\n'
        )}
        for name in release.SKILLS:
            files[f"{release.PACKAGE}/skills/{name}/SKILL.md"] = (
                b"Release SemVer: 1.0.0\n"
                b"https://github.com/danielbyon/development-process/blob/v1.0.0/docs/PROCESS.md\n"
                b"https://github.com/danielbyon/development-process/blob/v1.0.0/docs/skill-releases.md\n"
                b"https://github.com/danielbyon/development-process/blob/v1.0.0/docs/THREAT_MODEL.md\n"
            )
        files["unrelated.txt"] = b"untouched\n"
        transformed = release.update_package_metadata(
            files, release.Version.parse("1.1.0"), "danielbyon/development-process",
        )
        self.assertEqual(set(transformed), set(release.METADATA_PATHS))
        release.validate_package_metadata(
            transformed, release.Version.parse("1.1.0"), "danielbyon/development-process",
        )
        for path in release.SKILLS:
            text = transformed[f"{release.PACKAGE}/skills/{path}/SKILL.md"].decode()
            self.assertEqual(text.count("Release SemVer: 1.1.0"), 1)
            self.assertIn("blob/v1.1.0/docs/PROCESS.md", text)
            self.assertIn("blob/v1.1.0/docs/skill-releases.md", text)
            self.assertIn("blob/v1.1.0/docs/THREAT_MODEL.md", text)

    def test_metadata_transform_rejects_duplicate_fields_and_missing_skill_files(self):
        files = {path: b"Release SemVer: 1.0.0\n" for path in release.METADATA_PATHS}
        files[f"{release.PACKAGE}/plugin.json"] = (
            b'{"name":"development-process","version":"1.0.0",'
            b'"version":"1.0.0"}'
        )
        for name in release.SKILLS:
            files[f"{release.PACKAGE}/skills/{name}/SKILL.md"] = (
                b"Release SemVer: 1.0.0\n"
                b"https://github.com/danielbyon/development-process/blob/v1.0.0/docs/PROCESS.md\n"
                b"https://github.com/danielbyon/development-process/blob/v1.0.0/docs/skill-releases.md\n"
                b"https://github.com/danielbyon/development-process/blob/v1.0.0/docs/THREAT_MODEL.md\n"
            )
        with self.assertRaisesRegex(release.ReleaseError, "duplicated"):
            release.update_package_metadata(
                files, release.Version.parse("1.1.0"), "danielbyon/development-process",
            )
        files[f"{release.PACKAGE}/plugin.json"] = b'{"name":"development-process","version":"1.0.0"}'
        del files[release.METADATA_PATHS[-1]]
        with self.assertRaisesRegex(release.ReleaseError, "missing"):
            release.update_package_metadata(
                files, release.Version.parse("1.1.0"), "danielbyon/development-process",
            )

    def test_active_references_accept_standalone_and_markdown_but_reject_suffixes(self):
        repository = "danielbyon/development-process"
        version = "1.2.0"
        prefix = f"https://github.com/{repository}/blob/v{version}/docs"
        documents = {
            "PROCESS.md": ("Policy: ", f"{prefix}/PROCESS.md"),
            "skill-releases.md": ("Release guide: ", f"{prefix}/skill-releases.md"),
            "THREAT_MODEL.md": ("Threat model: ", f"{prefix}/THREAT_MODEL.md"),
        }
        defaults = {
            document: f"{label}{url}\n"
            for document, (label, url) in documents.items()
        }
        for document, (label, url) in documents.items():
            forms = (
                ("standalone", f"{label}{url}"),
                ("markdown", f"{label}[docs/{document}]({url})"),
            )
            for form, line in forms:
                text = "".join(dict(defaults, **{document: line + "\n"}).values())
                with self.subTest(document=document, form=form):
                    self.assertEqual(release._active_links(text, repository, version), text)
                suffixed = "".join(dict(
                    defaults, **{document: line.replace(url, f"{url}.bak") + "\n"},
                ).values())
                with self.subTest(document=document, form=form, suffix=True):
                    with self.assertRaises(release.ReleaseError) as raised:
                        release._active_links(suffixed, repository, version)
                    self.assertEqual(
                        str(raised.exception), f"Wrong active {document} reference",
                    )

    def test_package_metadata_rejects_suffixed_active_reference(self):
        repository = "danielbyon/development-process"
        version = "1.2.0"
        prefix = f"https://github.com/{repository}/blob/v{version}/docs"
        files = {
            f"{release.PACKAGE}/plugin.json": (
                b'{"name":"development-process","version":"1.2.0"}\n'
            ),
        }
        for name in release.SKILLS:
            files[f"{release.PACKAGE}/skills/{name}/SKILL.md"] = (
                "Release SemVer: 1.2.0\n"
                f"Policy: [policy]({prefix}/PROCESS.md)\n"
                f"Release guide: [guide]({prefix}/skill-releases.md)\n"
                f"Threat model: [model]({prefix}/THREAT_MODEL.md)\n"
            ).encode()
        release.validate_package_metadata(
            files, release.Version.parse(version), repository,
        )
        bad = dict(files)
        skill_path = release.METADATA_PATHS[1]
        bad[skill_path] = files[skill_path].replace(
            f"{prefix}/PROCESS.md)".encode(), f"{prefix}/PROCESS.md.bak)".encode(),
        )
        with self.assertRaises(release.ReleaseError) as raised:
            release.validate_package_metadata(
                bad, release.Version.parse(version), repository,
            )
        self.assertEqual(str(raised.exception), "Wrong active PROCESS.md reference")


class GitLineageTests(unittest.TestCase):
    def test_candidate_and_bridge_have_exact_source_and_base_lineage(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = GitFixture(directory)
            prepared = release.prepare_revisions(
                fixture.git, fixture.initial, fixture.main, "1.1.0",
                "danielbyon/development-process",
            )
            for change in ({"candidate_sha": fixture.initial}, {"bridge_sha": fixture.main},
                           {"candidate_tree": prepared.base_tree}, {"bridge_tree": prepared.source_tree}):
                with self.subTest(change=change), self.assertRaises(release.ReleaseError):
                    release.validate_prepared_lineage(
                        fixture.git, replace(prepared, **change), release.Version.parse("1.1.0"),
                        "danielbyon/development-process")
            self.assertEqual(fixture.git.parents(prepared.candidate_sha), [fixture.initial])
            self.assertEqual(
                fixture.git.parents(prepared.bridge_sha),
                [prepared.candidate_sha, fixture.main],
            )
            self.assertEqual(prepared.previous_tag, "v1.0.0")
            self.assertEqual(
                fixture.git.run("diff", "--name-only", fixture.initial, prepared.candidate_sha).splitlines(),
                sorted(release.METADATA_PATHS),
            )
            self.assertEqual(
                fixture.git.run("diff", "--name-only", fixture.main, prepared.bridge_sha).splitlines(),
                sorted(release.METADATA_PATHS),
            )
            self.assertEqual(
                fixture.git.show(prepared.bridge_sha, "unrelated.txt"),
                b"preserve this file\n",
            )

    def test_recorded_source_and_base_trees_must_match_their_commit_identities(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = GitFixture(directory)
            prepared = release.prepare_revisions(
                fixture.git, fixture.initial, fixture.main, "1.1.0",
                "danielbyon/development-process",
            )
            version = release.Version.parse("1.1.0")
            for changed in (
                replace(prepared, source_tree="0" * 40),
                replace(prepared, base_tree="0" * 40),
            ):
                with self.subTest(source_tree=changed.source_tree, base_tree=changed.base_tree):
                    with self.assertRaisesRegex(release.ReleaseError, "source or protected-base tree"):
                        release.validate_prepared_lineage(
                            fixture.git, changed, version,
                            "danielbyon/development-process",
                        )

    def test_refresh_bridge_preserves_candidate_and_uses_new_protected_base(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = GitFixture(directory)
            prepared = release.prepare_revisions(
                fixture.git, fixture.initial, fixture.main, "1.1.0",
                "danielbyon/development-process",
            )
            (fixture.root / "later.txt").write_text("later main change\n")
            git(fixture.root, "add", "later.txt")
            git(fixture.root, "-c", "commit.gpgsign=false", "commit", "-qm", "Later main change")
            newer_base = git(fixture.root, "rev-parse", "HEAD")
            refreshed = release.rebuild_bridge(
                fixture.git, prepared, newer_base, release.Version.parse("1.1.0"),
                "danielbyon/development-process",
            )
            self.assertEqual(refreshed.candidate_sha, prepared.candidate_sha)
            self.assertEqual(fixture.git.parents(refreshed.bridge_sha), [prepared.candidate_sha, newer_base])
            self.assertEqual(fixture.git.show(refreshed.bridge_sha, "later.txt"), b"later main change\n")

    def test_bridge_tampering_and_non_first_parent_sources_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = GitFixture(directory)
            prepared = release.prepare_revisions(
                fixture.git, fixture.initial, fixture.main, "1.1.0",
                "danielbyon/development-process",
            )
            tree = fixture.git.write_tree(prepared.base_sha, {
                **{path: fixture.git.show(prepared.bridge_sha, path)
                   for path in release.METADATA_PATHS},
                "unauthorized.txt": b"unapproved\n",
            })
            changed = fixture.git.commit_tree(
                tree, [prepared.candidate_sha, prepared.base_sha], "tampered bridge",
            )
            tampered = release.PreparedRevision(
                prepared.source_sha, prepared.source_tree,
                prepared.candidate_sha, prepared.candidate_tree,
                changed, tree, prepared.base_sha, prepared.base_tree, prepared.previous_tag,
            )
            with self.assertRaisesRegex(release.ReleaseError, "outside"):
                release.validate_prepared_lineage(
                    fixture.git, tampered, release.Version.parse("1.1.0"),
                    "danielbyon/development-process",
                )
            with self.assertRaisesRegex(release.ReleaseError, "first-parent"):
                release.prepare_revisions(
                    fixture.git, prepared.candidate_sha, fixture.main, "1.2.0",
                    "danielbyon/development-process",
                )

    def test_threat_model_must_be_regular_and_legacy_inventory_is_exempt(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = GitFixture(directory)
            self.assertEqual(
                release.validate_inventory(
                    fixture.git, fixture.main, release.CURRENT_INVENTORY,
                ),
                {
                    "inventory": release.CURRENT_INVENTORY,
                    "threat_model_blob": fixture.git.blob_sha(
                        fixture.main, "docs/THREAT_MODEL.md",
                    ),
                },
            )
            threat_model = fixture.root / "docs/THREAT_MODEL.md"
            threat_model.unlink()
            threat_model.symlink_to("PROCESS.md")
            git(fixture.root, "add", "-A")
            git(fixture.root, "-c", "commit.gpgsign=false", "commit", "-qm",
                "Symlink threat model")
            symlink_revision = git(fixture.root, "rev-parse", "HEAD")
            self.assertEqual(
                git(fixture.root, "ls-tree", symlink_revision, "--",
                    "docs/THREAT_MODEL.md").split()[0],
                "120000",
            )
            with self.assertRaises(release.ReleaseError) as raised:
                release.validate_inventory(
                    fixture.git, symlink_revision, release.CURRENT_INVENTORY,
                )
            self.assertEqual(
                str(raised.exception), "Universal threat model must be a regular file",
            )
            threat_model.unlink()
            threat_model.mkdir()
            (threat_model / "PROCESS.md").write_text("directory entry\n")
            git(fixture.root, "add", "-A")
            git(fixture.root, "-c", "commit.gpgsign=false", "commit", "-qm",
                "Directory threat model")
            directory_revision = git(fixture.root, "rev-parse", "HEAD")
            self.assertEqual(
                git(fixture.root, "ls-tree", directory_revision, "--",
                    "docs/THREAT_MODEL.md").split()[0],
                "040000",
            )
            with self.assertRaises(release.ReleaseError) as raised:
                release.validate_inventory(
                    fixture.git, directory_revision, release.CURRENT_INVENTORY,
                )
            self.assertEqual(
                str(raised.exception), "Universal threat model must be a regular file",
            )

        with tempfile.TemporaryDirectory() as directory:
            legacy = GitFixture(directory, release.LEGACY_INVENTORY)
            threat_model = legacy.root / "docs/THREAT_MODEL.md"
            threat_model.unlink()
            git(legacy.root, "add", "-A")
            git(legacy.root, "-c", "commit.gpgsign=false", "commit", "-qm",
                "Legacy missing threat model")
            missing_revision = git(legacy.root, "rev-parse", "HEAD")
            self.assertEqual(
                release.validate_inventory(
                    legacy.git, missing_revision, release.LEGACY_INVENTORY,
                ),
                {"inventory": release.LEGACY_INVENTORY, "threat_model_blob": None},
            )
            threat_model.symlink_to("PROCESS.md")
            git(legacy.root, "add", "-A")
            git(legacy.root, "-c", "commit.gpgsign=false", "commit", "-qm",
                "Legacy symlink threat model")
            symlink_revision = git(legacy.root, "rev-parse", "HEAD")
            self.assertEqual(
                release.validate_inventory(
                    legacy.git, symlink_revision, release.LEGACY_INVENTORY,
                ),
                {"inventory": release.LEGACY_INVENTORY, "threat_model_blob": None},
            )

    def test_mixed_inventory_bridge_preserves_base_pins_and_rejects_tampering(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = GitFixture(directory, release.LEGACY_INVENTORY)
            source = fixture.main
            (fixture.root / "docs/PROCESS.md").write_text(
                "policy\n\nSkill inventory contract: five-v2\n",
            )
            fixture.inventory = release.CURRENT_INVENTORY
            fixture.write_package("1.0.0")
            git(fixture.root, "add", ".")
            git(fixture.root, "-c", "commit.gpgsign=false", "commit", "-qm",
                "Adopt five-skill inventory")
            base = git(fixture.root, "rev-parse", "HEAD")
            prepared = release.prepare_revisions(
                fixture.git, source, base, "1.1.0", "danielbyon/development-process",
            )
            self.assertEqual(prepared.source_inventory, release.LEGACY_INVENTORY)
            self.assertEqual(prepared.base_inventory, release.CURRENT_INVENTORY)
            self.assertEqual(prepared.bridge_tree, prepared.base_tree)
            for path in release.metadata_paths(release.CURRENT_INVENTORY):
                self.assertEqual(
                    fixture.git.show(prepared.bridge_sha, path),
                    fixture.git.show(base, path),
                )
            skill = f"{release.PACKAGE}/skills/{release.LEGACY_SKILLS[0]}/SKILL.md"
            bridge_skill = fixture.git.show(prepared.bridge_sha, skill)
            self.assertIn(b"/blob/v1.0.0/docs/PROCESS.md", bridge_skill)
            self.assertNotIn(b"/blob/v1.1.0/docs/PROCESS.md", bridge_skill)

            version = release.Version.parse("1.1.0")
            base_files = {
                path: fixture.git.show(base, path)
                for path in release.metadata_paths(release.CURRENT_INVENTORY)
            }
            tampered_files = release.update_package_metadata(
                base_files, version, "danielbyon/development-process",
                release.CURRENT_INVENTORY,
            )
            tampered_tree = fixture.git.write_tree(base, tampered_files)
            tampered_sha = fixture.git.commit_tree(
                tampered_tree, [prepared.candidate_sha, base], "tampered mixed bridge",
            )
            tampered = replace(
                prepared, bridge_sha=tampered_sha, bridge_tree=tampered_tree,
            )
            with self.assertRaisesRegex(
                release.ReleaseError, "outside the release metadata contract",
            ):
                release.validate_prepared_lineage(
                    fixture.git, tampered, version, "danielbyon/development-process",
                )


class AuthorizationAndProtectionTests(unittest.TestCase):
    def setUp(self):
        self.ruleset = {
            "enforcement": "active",
            "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
            "bypass_actors": [],
            "rules": [
                {"type": "required_status_checks", "parameters": {
                    "strict_required_status_checks_policy": True,
                    "required_status_checks": [{"context": "Validate committed PR integration diff"}],
                }},
                {"type": "pull_request", "parameters": {"allowed_merge_methods": ["merge"]}},
            ],
        }

    def test_protection_requires_strict_checks_no_bypass_and_merge_method(self):
        required = release.validate_protection([self.ruleset], "main", "main")
        self.assertEqual(required, ["Validate committed PR integration diff"])
        for mutate in (
            lambda item: item["rules"][0]["parameters"].update(strict_required_status_checks_policy=False),
            lambda item: item.update(bypass_actors=[{"actor_id": 1}]),
            lambda item: item["rules"][1]["parameters"].update(allowed_merge_methods=["squash"]),
        ):
            invalid = json.loads(json.dumps(self.ruleset))
            mutate(invalid)
            with self.subTest(invalid=invalid), self.assertRaises(release.ReleaseError):
                release.validate_protection([invalid], "main", "main")
        self.assertFalse(release.ruleset_targets_branch(self.ruleset, "release", "main"))

    def test_sandbox_ruleset_explicit_refs_and_exclusions(self):
        refs = self.ruleset["conditions"]["ref_name"]
        refs["include"] = ["refs/heads/main"]
        params = self.ruleset["rules"][0]["parameters"]
        params["required_status_checks"] = [{"context": "qualification-required-ci", "integration_id": 15368}]
        self.assertEqual(release.validate_protection([self.ruleset], "main", "main"),
                         ["qualification-required-ci"])
        refs["exclude"] = ["refs/heads/main"]
        with self.assertRaisesRegex(release.ReleaseError, "No active"):
            release.validate_protection([self.ruleset], "main", "main")

    def test_owner_dispatch_is_exact_and_reruns_are_rejected(self):
        run = {
            "id": 23, "run_attempt": 1,
            "actor": {"id": release.OWNER_ID},
            "triggering_actor": {"id": release.OWNER_ID},
        }
        release.authorize_owner_run(run, "23", "1", "refs/heads/main")
        for changed, expected in (
            ({"run_attempt": 2}, "reruns"),
            ({"actor": {"id": 1}}, "Owner"),
        ):
            invalid = {**run, **changed}
            with self.subTest(changed=changed), self.assertRaisesRegex(release.ReleaseError, expected):
                release.authorize_owner_run(invalid, "23", str(invalid["run_attempt"]), "refs/heads/main")
        with self.assertRaisesRegex(release.ReleaseError, "from main"):
            release.authorize_owner_run(run, "23", "1", "refs/heads/feature")

    def test_persisted_dispatch_must_be_the_original_trusted_main_controller_run(self):
        run = {
            "id": 23, "run_attempt": 1, "event": "workflow_dispatch",
            "head_branch": "main",
            "path": ".github/workflows/native-skill-release-controller.yml",
            "actor": {"id": release.OWNER_ID},
            "triggering_actor": {"id": release.OWNER_ID},
        }
        release.validate_recorded_owner_dispatch(run, "23", "1")
        for changed in (
            {"event": "push"},
            {"head_branch": "feature"},
            {"path": ".github/workflows/other.yml"},
            {"triggering_actor": {"id": 1}},
        ):
            with self.subTest(changed=changed), self.assertRaises(release.ReleaseError):
                release.validate_recorded_owner_dispatch({**run, **changed}, "23", "1")

    def test_required_ci_rejects_skipped_missing_and_conflicting_duplicates(self):
        required = ["Validate committed PR integration diff"]
        release.validate_required_checks([{"name": required[0], "bucket": "pass", "state": "SUCCESS"}], required)
        for checks in (
            [],
            [{"name": required[0], "bucket": "skipping"}],
            [{"name": required[0], "bucket": "pass"}, {"name": required[0], "bucket": "fail"}],
        ):
            with self.subTest(checks=checks), self.assertRaises(release.ReleaseError):
                release.validate_required_checks(checks, required)


@patch.dict(os.environ, {"GITHUB_TOKEN": "private-github", "APP_TOKEN": "private-app",
                         "RELEASE_APP_ID": "19"})
class AppCheckVisibilityTests(unittest.TestCase):
    def setUp(self):
        self.github = release.GitHub("owner/repo")
        self.run = self.enterContext(patch.object(subprocess, "run"))
        self.sleep = self.enterContext(patch.object(release.time, "sleep"))
        self.stderr = self.enterContext(patch.object(sys, "stderr"))
        self.sha = "a" * 40
        self.record = dict(operation_run_id="44", preparation_check_run="302",
                           candidate_sha=self.sha, version="v1.1.0", bridge_sha="b" * 40)
        self.check = dict(id=302, name=release.CHECK_NAME, head_sha=self.sha,
                          app={"id": 19}, status="completed", conclusion="success",
                          details_url=release._run_url("owner/repo", "44"),
                          external_id="release-preparation:44:v1.1.0:" + "b" * 40)

    def failure(self, status):
        return subprocess.CompletedProcess(
            [], 1, "private-github", f"gh: private-app (HTTP {status})\n",
        )

    def listing(self, *rows, total=None):
        value = {"total_count": len(rows) if total is None else total, "check_runs": rows}
        return subprocess.CompletedProcess([], 0, json.dumps(value), "")

    def test_pr_update_failure_reports_role_and_status_without_replay_or_credentials(self):
        for status in (403, 404):
            with self.subTest(status=status):
                self.run.reset_mock()
                self.run.return_value = self.failure(status)
                with self.assertRaises(release.GitHubAPIError) as caught:
                    self.github.update_pull_request_body(7, "private-body")
                self.assertEqual(str(caught.exception),
                                 f"GitHub API PATCH /repos/owner/repo/pulls/7 (HTTP {status}, role=App installation)")
                self.run.assert_called_once()
                self.assertFalse(self.run.call_args.kwargs["check"])
        self.sleep.assert_not_called()

    def test_api_errors_never_echo_query_credentials_or_cli_payload(self):
        for path in ("/safe?key=private-github", "/private-app", "/bad\nprivate-github"):
            for reply in (self.failure(500), subprocess.CompletedProcess([], 0, "private-app", "")):
                self.run.return_value = reply
                with self.assertRaises(release.GitHubAPIError) as caught:
                    self.github.api(path, token="github")
                self.assertNotIn("private", str(caught.exception))
                self.assertNotIn("\n", str(caught.exception))

    def test_fresh_get_404_requires_exact_id_and_all_preparation_predicates(self):
        wrong_id = dict(self.check, id=303)
        self.run.side_effect = [self.failure(404), self.listing(wrong_id),
                                self.listing(wrong_id, self.check)]
        release._app_check(self.github, self.record, False, created=True)
        self.assertEqual([c.args[0][3:] for c in self.run.call_args_list], [
            ["GET", "/repos/owner/repo/check-runs/302"],
            *[["GET", f"/repos/owner/repo/commits/{self.sha}/check-runs?filter=all&per_page=100"]] * 2,
        ])
        self.sleep.assert_called_once_with(1)
        self.assertIn("HTTP 404, role=GITHUB_TOKEN", str(self.stderr.write.call_args_list))
        for field in self.check.keys() - {"id"}:
            with self.subTest(field=field):
                self.run.side_effect = [self.failure(404), self.listing(dict(self.check, **{field: {}}))]
                with self.assertRaisesRegex(release.ReleaseError, "Contradictory"):
                    release._app_check(self.github, self.record, False, created=True)

    def test_listing_is_bounded_and_rejects_ambiguous_or_incomplete_evidence(self):
        for reply in (self.listing(self.check, self.check), self.listing(self.check, total=101),
                      self.failure(404), self.failure(403)):
            self.run.side_effect = [self.failure(404), reply]
            with self.assertRaises(release.ReleaseError):
                release._app_check(self.github, self.record, False, created=True)
            self.sleep.assert_not_called()
        self.run.side_effect = [self.failure(404)] + [self.listing()] * 3
        with self.assertRaisesRegex(release.ReleaseError, "not visible"):
            release._app_check(self.github, self.record, False, created=True)
        self.assertEqual([c.args for c in self.sleep.call_args_list], [(1,), (2,)])

    def test_no_fallback_for_existing_check_or_other_errors(self):
        for status, created in ((404, False), (403, True), (410, True), (500, True), ("timeout", True)):
            self.run.reset_mock()
            self.run.return_value = self.failure(status)
            with self.assertRaises(release.GitHubAPIError):
                release._app_check(self.github, self.record, False, created=created)
            self.run.assert_called_once()
            self.sleep.assert_not_called()

    def test_publication_listing_cannot_substitute_contradictory_authority(self):
        data = dict(release_id=2, target=self.sha, tag="v1.1.0")
        actor = dict(authorization_check=402, run_id="44", controller_sha="c" * 40)
        proof = dict(self.check, id=402, name=release.PUBLICATION_CHECK,
                     external_id=release._publication_key(data) + "44:" + actor["controller_sha"])
        for field in proof.keys() - {"id"}:
            with self.subTest(field=field):
                wrong = {"id": 20} if field == "app" else "wrong"
                self.run.side_effect = [self.failure(404), self.listing(dict(proof, **{field: wrong}))]
                with self.assertRaisesRegex(release.ReleaseError, "Invalid App publication"):
                    release._verify_publication_check(self.github, data, actor, False, created=True)


@patch.dict(os.environ, {"GITHUB_TOKEN": "fixture"})
class NativeAttestationVerificationTests(unittest.TestCase):
    def setUp(self):
        self.github = release.GitHub("owner/repo")
        self.run = self.enterContext(patch.object(subprocess, "run"))
        self.clock = self.enterContext(patch.object(release, "time"))
        self.now = 100.0
        self.clock.monotonic.side_effect = lambda: self.now
        self.clock.sleep.side_effect = self.advance
        self.tag = "v1.2.3"
        self.release_id = 71
        self.target_sha = "a" * 40
        self.source_sha = "b" * 40

    def advance(self, seconds):
        self.now += seconds

    def _result(self, returncode=0, stdout=None, stderr=""):
        if stdout is None and returncode == 0:
            stdout = _native_attestation_evidence(
                self.target_sha, repository=self.github.repository,
                release_id=self.release_id, tag=self.tag,
            )
        return subprocess.CompletedProcess(["gh"], returncode, stdout, stderr)

    def _verify(self, *, retry=True, timeout_recovery="publish"):
        return self.github.verify_native_attestation(
            self.release_id, self.tag, self.target_sha, self.source_sha,
            retry_availability=retry,
            timeout_recovery=timeout_recovery if retry else None,
            preparation_pr=2,
            check_run_id=302,
        )

    def test_immediate_native_verification_succeeds_without_sleep(self):
        self.run.return_value = self._result()

        result = self._verify()

        self.assertIn("gh release verify passed", result)
        self.clock.sleep.assert_not_called()
        command, kwargs = self.run.call_args
        self.assertEqual(command[0], [
            "gh", "release", "verify", self.tag, "--repo", "owner/repo", "--format", "json",
        ])
        self.assertEqual(kwargs["env"]["GH_TOKEN"], "fixture")
        self.assertEqual(kwargs["timeout"], release.NATIVE_VERIFY_COMMAND_TIMEOUT)
        self.assertFalse(kwargs["check"])

    def test_exact_diagnostic_retries_then_succeeds_without_claiming_absence(self):
        diagnostic = f"no attestations for tag {self.tag} (sha1:{self.target_sha})\n"
        self.run.side_effect = [
            self._result(1, "", diagnostic),
            self._result(1, "", diagnostic),
            self._result(),
        ]
        log = io.StringIO()

        with contextlib.redirect_stderr(log):
            result = self._verify()

        self.assertIn("after 2 retry-eligible diagnostic(s)", result)
        self.assertIn("does not establish the underlying cause", result)
        self.assertEqual(log.getvalue().count("underlying cause is unknown"), 2)
        self.assertEqual([call.args[0] for call in self.clock.sleep.call_args_list], [10, 10])
        self.assertEqual([call.kwargs["timeout"] for call in self.run.call_args_list], [90, 90, 90])

    def test_nonmatching_process_results_are_terminal_and_sanitized(self):
        exact = f"no attestations for tag {self.tag} (sha1:{self.target_sha})\n"
        cases = (
            (2, "", exact),
            (1, "unexpected stdout", exact),
            (1, "", exact.replace(self.tag, "v9.9.9")),
            (1, "", exact.replace(self.target_sha, "c" * 40)),
            (1, "", exact + "extra\n"),
            (1, "", "authorization failed: secret-token\n"),
        )
        for returncode, stdout, stderr in cases:
            with self.subTest(returncode=returncode, stdout=stdout, stderr=stderr):
                self.run.reset_mock()
                self.run.return_value = self._result(returncode, stdout, stderr)
                with self.assertRaisesRegex(release.ReleaseError, "did not match") as raised:
                    self._verify()
                self.assertNotIn("secret-token", str(raised.exception))
                self.run.assert_called_once()
                self.clock.sleep.assert_not_called()

    def test_exact_diagnostic_at_independent_gate_does_not_retry(self):
        diagnostic = f"no attestations for tag {self.tag} (sha1:{self.target_sha})\n"
        self.run.return_value = self._result(1, "", diagnostic)

        with self.assertRaisesRegex(release.ReleaseError, "single-attempt gate"):
            self._verify(retry=False)

        self.run.assert_called_once()
        self.clock.sleep.assert_not_called()

    def test_invalid_release_and_retry_route_identities_are_rejected_before_cli(self):
        invalid_calls = (
            lambda: self.github.verify_native_attestation(
                0, self.tag, self.target_sha, self.source_sha,
                retry_availability=True, timeout_recovery="publish",
            ),
            lambda: self._verify(timeout_recovery=None),
            lambda: self.github.verify_native_attestation(
                self.release_id, self.tag, self.target_sha, self.source_sha,
                retry_availability=False, timeout_recovery="publish",
            ),
            lambda: self.github.verify_native_attestation(
                self.release_id, self.tag, self.target_sha, self.source_sha,
                retry_availability=True, timeout_recovery="reconcile",
            ),
        )
        messages = (
            "exact positive release ID",
            "authorized recovery route",
            "requires availability retries",
            "exact preparation PR and Check Run IDs",
        )
        for call, message in zip(invalid_calls, messages, strict=True):
            with self.subTest(message=message), self.assertRaisesRegex(release.ReleaseError, message):
                call()
        self.run.assert_not_called()

    def test_success_evidence_must_bind_each_native_release_identity_field(self):
        legacy_predicate = "https://in-toto.io/attestation/release/v0.1"
        cases = (
            ("missing repository", None, False, lambda statement: statement["predicate"].pop("repository")),
            ("contradictory repository", None, False, lambda statement: statement["predicate"].update(repository="attacker/repo")),
            ("missing v0.2 database ID", None, False, lambda statement: statement["predicate"].pop("databaseId")),
            ("contradictory v0.2 database ID", None, False, lambda statement: statement["predicate"].update(databaseId=str(self.release_id + 1))),
            ("missing current v0.1 database ID", legacy_predicate, True, lambda statement: statement["predicate"].pop("databaseId")),
            ("contradictory current v0.1 database ID", legacy_predicate, True, lambda statement: statement["predicate"].update(databaseId=str(self.release_id + 1))),
            ("missing legacy v0.1 release ID", legacy_predicate, False, lambda statement: statement["predicate"].pop("releaseId")),
            ("contradictory legacy v0.1 release ID", legacy_predicate, False, lambda statement: statement["predicate"].update(releaseId=str(self.release_id + 1))),
            ("missing final tag", None, False, lambda statement: statement["predicate"].pop("tag")),
            ("contradictory final tag", None, False, lambda statement: statement["predicate"].update(tag="v9.9.9")),
            ("missing PURL", None, False, lambda statement: statement["predicate"].pop("purl")),
            ("contradictory PURL", None, False, lambda statement: statement["predicate"].update(purl="pkg:github/attacker/repo@v9.9.9")),
            ("missing release-tag subject URI", None, False, lambda statement: statement["subject"][0].pop("uri")),
            ("contradictory release-tag subject URI", None, False, lambda statement: statement["subject"][0].update(uri="pkg:github/attacker/repo@v9.9.9")),
            ("missing target digest", None, False, lambda statement: statement["subject"][0]["digest"].pop("sha1")),
            ("truncated target digest", None, False, lambda statement: statement["subject"][0]["digest"].update(sha1=self.target_sha[:-1])),
            ("contradictory target digest", None, False, lambda statement: statement["subject"][0]["digest"].update(sha1="0" * 40 if self.target_sha != "0" * 40 else "1" * 40)),
        )
        for case, predicate_type, current_schema, corrupt in cases:
            with self.subTest(case=case):
                fixture_options = {} if predicate_type is None else {"predicate_type": predicate_type}
                evidence = _native_attestation_evidence(
                    self.target_sha, repository=self.github.repository,
                    release_id=self.release_id, tag=self.tag,
                    **fixture_options,
                )
                output = json.loads(evidence)
                envelope = output["attestation"]["bundle"]["dsseEnvelope"]
                statement = json.loads(base64.b64decode(envelope["payload"]))
                if current_schema:
                    repository_id = str(self.release_id + 1000)
                    statement["predicate"].update(
                        ownerId="398027", repositoryId=repository_id,
                        releaseId=repository_id, databaseId=str(self.release_id),
                    )
                corrupt(statement)
                envelope["payload"] = base64.b64encode(json.dumps(statement).encode("utf-8")).decode("ascii")
                self.run.return_value = self._result(0, json.dumps(output), "")
                with self.assertRaises(release.ReleaseError):
                    self._verify()
                self.run.assert_called_once()
                self.clock.sleep.assert_not_called()
                self.run.reset_mock()

    def test_unsupported_predicate_type_cannot_supply_release_identity(self):
        output = json.loads(self._result().stdout)
        envelope = output["attestation"]["bundle"]["dsseEnvelope"]
        statement = json.loads(base64.b64decode(envelope["payload"]))
        statement["predicateType"] = "https://attacker.invalid/attestation/release/v99"
        statement["predicate"]["databaseId"] = str(self.release_id)
        envelope["payload"] = base64.b64encode(json.dumps(statement).encode()).decode()
        self.run.return_value = self._result(0, json.dumps(output), "")

        with self.assertRaisesRegex(release.ReleaseError, "contradictory evidence"):
            self._verify()

        self.run.assert_called_once()
        self.clock.sleep.assert_not_called()



    def test_native_release_tag_and_asset_subjects_are_accepted(self):
        predicate_type = "https://in-toto.io/attestation/release/v0.1"
        evidence = _native_attestation_evidence(
            self.target_sha, repository=self.github.repository,
            release_id=self.release_id, tag=self.tag,
            predicate_type=predicate_type,
        )
        output = json.loads(evidence)
        statement = json.loads(base64.b64decode(
            output["attestation"]["bundle"]["dsseEnvelope"]["payload"],
        ))
        repository_id = str(self.release_id + 1000)
        statement["predicate"].update(
            ownerId="398027", repositoryId=repository_id,
            releaseId=repository_id, databaseId=str(self.release_id),
        )
        subjects = statement["subject"]
        self.assertEqual(len(subjects), 2)
        self.assertEqual(set(subjects[0]), {"uri", "digest"})
        self.assertEqual(set(subjects[1]), {"name", "digest"})
        self.assertEqual(subjects[0]["uri"], f"pkg:github/{self.github.repository}@{self.tag}")
        self.assertEqual(subjects[0]["digest"]["sha1"], self.target_sha)
        envelope = output["attestation"]["bundle"]["dsseEnvelope"]
        envelope["payload"] = base64.b64encode(json.dumps(statement).encode("utf-8")).decode("ascii")
        self.run.return_value = self._result(0, json.dumps(output), "")
        self.assertIn("gh release verify passed", self._verify())
        self.run.assert_called_once()


    def test_timestamp_parser_overflow_and_os_errors_fail_closed(self):
        for exception_type in (TypeError, OverflowError, OSError):
            with self.subTest(exception=exception_type.__name__):
                self.run.return_value = self._result()

                def fail_parse(_value):
                    raise exception_type("sensitive malformed timestamp")

                parser = type("TimestampParser", (), {"fromisoformat": staticmethod(fail_parse)})
                with patch.object(release, "datetime", parser):
                    with self.assertRaisesRegex(release.ReleaseError, "malformed or incomplete evidence") as raised:
                        self._verify()
                self.assertNotIn("sensitive malformed timestamp", str(raised.exception))
                self.run.assert_called_once()
                self.clock.sleep.assert_not_called()
                self.run.reset_mock()




    def test_bundle_payload_and_native_result_statement_each_bind_identity(self):
        output = json.loads(self._result().stdout)
        payload = output["attestation"]["bundle"]["dsseEnvelope"]["payload"]
        statement = json.loads(base64.b64decode(payload))
        statement["predicate"]["repository"] = "other/repo"
        output["verificationResult"]["statement"] = statement
        self.run.return_value = self._result(0, json.dumps(output), "")
        with self.assertRaisesRegex(release.ReleaseError, "expected release identity"):
            self._verify()

        output = json.loads(self._result().stdout)
        envelope = output["attestation"]["bundle"]["dsseEnvelope"]
        statement = json.loads(base64.b64decode(envelope["payload"]))
        statement["predicate"]["databaseId"] = "72"
        envelope["payload"] = base64.b64encode(json.dumps(statement).encode()).decode()
        self.run.return_value = self._result(0, json.dumps(output), "")
        with self.assertRaisesRegex(release.ReleaseError, "expected release identity"):
            self._verify()

    def test_success_requires_native_signature_and_timestamp_evidence(self):
        for failure in (
            "missing signature", "missing certificate",
            "missing verified timestamps", "empty verified timestamps",
        ):
            with self.subTest(failure=failure):
                output = json.loads(self._result().stdout)
                verification = output["verificationResult"]
                if failure == "missing signature":
                    verification.pop("signature")
                elif failure == "missing certificate":
                    verification["signature"].pop("certificate")
                elif failure == "missing verified timestamps":
                    verification.pop("verifiedTimestamps")
                else:
                    verification["verifiedTimestamps"] = []
                self.run.return_value = self._result(0, json.dumps(output), "")
                with self.assertRaisesRegex(release.ReleaseError, "malformed or incomplete evidence"):
                    self._verify()
                self.run.assert_called_once()
                self.clock.sleep.assert_not_called()
                self.run.reset_mock()

    def test_malformed_native_certificate_and_timestamp_evidence_fails_closed(self):
        malformed = {
            "certificate placeholder": lambda output: output["verificationResult"]["signature"].update(
                certificate={"placeholder": True}),
            "certificate issuer has wrong type": lambda output: output["verificationResult"]["signature"][
                "certificate"].update(certificateIssuer=None),
            "certificate SAN has wrong shape": lambda output: output["verificationResult"]["signature"][
                "certificate"].update(subjectAlternativeName={"value": "https://example.invalid"}),
            "certificate SAN is empty": lambda output: output["verificationResult"]["signature"][
                "certificate"].update(subjectAlternativeName=" "),
            "null timestamp": lambda output: output["verificationResult"]["verifiedTimestamps"].__setitem__(0, None),
            "timestamp without fields": lambda output: output["verificationResult"]["verifiedTimestamps"].__setitem__(
                0, {}),
            "timestamp with invalid date": lambda output: output["verificationResult"]["verifiedTimestamps"][
                0].update(timestamp="not a timestamp"),
            "timestamp without timezone": lambda output: output["verificationResult"]["verifiedTimestamps"][
                0].update(timestamp="2026-12-14T12:00:00"),
        }
        for case, corrupt in malformed.items():
            with self.subTest(case=case):
                output = json.loads(self._result().stdout)
                corrupt(output)
                self.run.return_value = self._result(0, json.dumps(output), "")
                with self.assertRaisesRegex(release.ReleaseError, "malformed or incomplete evidence"):
                    self._verify()
                self.run.assert_called_once()
                self.clock.sleep.assert_not_called()
                self.run.reset_mock()

    def test_legacy_release_predicate_binds_its_release_id_field(self):
        evidence = _native_attestation_evidence(
            self.target_sha, repository=self.github.repository,
            release_id=self.release_id, tag=self.tag,
            predicate_type="https://in-toto.io/attestation/release/v0.1",
        )
        self.run.return_value = self._result(0, evidence, "")
        self.assertIn("gh release verify passed", self._verify())

    def test_malformed_subprocess_json_text_fails_closed(self):
        self.run.return_value = self._result(0, "not JSON", "")
        with self.assertRaisesRegex(release.ReleaseError, "malformed or incomplete evidence"):
            self._verify()
        self.run.assert_called_once()
        self.clock.sleep.assert_not_called()

    def test_non_text_subprocess_output_fails_closed(self):
        self.run.return_value = subprocess.CompletedProcess(["gh"], 0, object(), "")
        with self.assertRaisesRegex(release.ReleaseError, "malformed or incomplete evidence"):
            self._verify()
        self.run.assert_called_once()
        self.clock.sleep.assert_not_called()

    def test_malformed_subprocess_text_decoding_fails_closed(self):
        self.run.side_effect = UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte")
        with self.assertRaisesRegex(release.ReleaseError, "malformed text output") as raised:
            self._verify()
        self.assertNotIn("invalid start byte", str(raised.exception))
        self.run.assert_called_once()
        self.clock.sleep.assert_not_called()

    def test_malformed_decoded_attestation_payload_fails_closed(self):
        output = json.loads(self._result().stdout)
        envelope = output["attestation"]["bundle"]["dsseEnvelope"]
        envelope["payload"] = base64.b64encode(b"\xff").decode()
        self.run.return_value = self._result(0, json.dumps(output), "")
        with self.assertRaisesRegex(release.ReleaseError, "malformed or incomplete evidence"):
            self._verify()
        self.run.assert_called_once()
        self.clock.sleep.assert_not_called()

    def test_non_object_decoded_attestation_payload_fails_closed(self):
        output = json.loads(self._result().stdout)
        envelope = output["attestation"]["bundle"]["dsseEnvelope"]
        envelope["payload"] = base64.b64encode(b"[]").decode()
        self.run.return_value = self._result(0, json.dumps(output), "")

        with self.assertRaisesRegex(release.ReleaseError, "malformed or incomplete evidence"):
            self._verify()

        self.run.assert_called_once()
        self.clock.sleep.assert_not_called()

    def test_malformed_base64_attestation_payload_fails_closed(self):
        output = json.loads(self._result().stdout)
        envelope = output["attestation"]["bundle"]["dsseEnvelope"]
        envelope["payload"] = "%%%"
        self.run.return_value = self._result(0, json.dumps(output), "")
        with self.assertRaisesRegex(release.ReleaseError, "malformed or incomplete evidence"):
            self._verify()
        self.run.assert_called_once()
        self.clock.sleep.assert_not_called()

    def test_success_return_after_deadline_is_rejected_before_evidence_processing(self):
        def late_success(*args, **kwargs):
            self.now = 400.0
            return self._result()

        self.run.side_effect = late_success
        with patch.object(
            release.GitHub, "_validate_native_attestation_evidence",
        ) as validate, self.assertRaisesRegex(release.ReleaseError, "five-minute availability budget"):
            self._verify()
        validate.assert_not_called()
        self.run.assert_called_once()

    def test_deadline_exhausted_during_evidence_processing_rejects_success(self):
        def process_evidence(*args):
            self.advance(200)

        self.run.return_value = self._result()
        with patch.object(
            release.GitHub, "_validate_native_attestation_evidence", side_effect=process_evidence,
        ) as validate:
            def respond(command, **kwargs):
                self.advance(199)
                return self._result()

            self.run.side_effect = respond
            with self.assertRaisesRegex(release.ReleaseError, "five-minute availability budget"):
                self._verify()
        validate.assert_called_once()
        self.run.assert_called_once()

    def test_retry_sleep_uses_deadline_remaining_after_diagnostic_logging(self):
        diagnostic = f"no attestations for tag {self.tag} (sha1:{self.target_sha})\n"
        self.run.return_value = self._result(1, "", diagnostic)

        def slow_log(*args, **kwargs):
            self.advance(295)

        with patch("builtins.print", side_effect=slow_log):
            with self.assertRaisesRegex(release.ReleaseError, "five-minute availability budget"):
                self._verify()

        self.assertEqual([call.args[0] for call in self.clock.sleep.call_args_list], [5])
        self.assertEqual(self.now, 400.0)
        self.run.assert_called_once()

    def test_retry_stops_when_diagnostic_logging_exhausts_deadline(self):
        diagnostic = f"no attestations for tag {self.tag} (sha1:{self.target_sha})\n"
        self.run.return_value = self._result(1, "", diagnostic)

        def slow_log(*args, **kwargs):
            self.advance(300)

        with patch("builtins.print", side_effect=slow_log):
            with self.assertRaisesRegex(release.ReleaseError, "five-minute availability budget"):
                self._verify()

        self.clock.sleep.assert_not_called()
        self.assertEqual(self.now, 400.0)
        self.run.assert_called_once()

    def test_subprocess_time_counts_toward_deadline_and_final_timeout_is_clamped(self):
        diagnostic = f"no attestations for tag {self.tag} (sha1:{self.target_sha})\n"
        durations = [80, 80, 70, 40]

        def respond(command, *, timeout, **kwargs):
            duration = durations[self.run.call_count - 1]
            if duration >= timeout:
                self.advance(timeout)
                raise subprocess.TimeoutExpired(command, timeout)
            self.advance(duration)
            return self._result(1, "", diagnostic)

        self.run.side_effect = respond

        with self.assertRaisesRegex(release.ReleaseError, "five-minute availability budget"):
            self._verify()

        self.assertEqual([call.kwargs["timeout"] for call in self.run.call_args_list], [90, 90, 90, 40])
        self.assertEqual([call.args[0] for call in self.clock.sleep.call_args_list], [10, 10, 10])
        self.assertEqual(self.now, 400.0)
        self.assertEqual(self.run.call_count, 4)

    def test_subprocess_timeout_before_deadline_is_terminal(self):
        def timed_out(command, *, timeout, **kwargs):
            self.advance(timeout)
            raise subprocess.TimeoutExpired(command, timeout)

        self.run.side_effect = timed_out

        with self.assertRaisesRegex(release.ReleaseError, "90-second command timeout"):
            self._verify()

        self.run.assert_called_once()
        self.clock.sleep.assert_not_called()

    def test_invalid_tag_or_target_is_rejected_before_native_command(self):
        for tag, target in (("v1.2.3-rc.1", self.target_sha), (self.tag, "a" * 39)):
            with self.subTest(tag=tag, target=target), self.assertRaises(release.ReleaseError):
                self.github.verify_native_attestation(
                    self.release_id, tag, target, self.source_sha,
                    retry_availability=True, timeout_recovery="publish",
                )
        self.run.assert_not_called()


@patch.dict(os.environ, {"GITHUB_TOKEN": "fixture"})
class RequiredCheckWaitTests(unittest.TestCase):
    def setUp(self):
        self.github = release.GitHub("owner/repo")
        self.missing = subprocess.CompletedProcess(
            [], 1, "", "no checks reported on the 'skill-release/prepare-v0.1.0-49185498327' branch\n",
        )
        self.passed = [{"name": "ci", "bucket": "pass", "state": "SUCCESS"}]
        self.run = self.enterContext(patch.object(subprocess, "run"))
        self.clock = self.enterContext(patch.object(release, "time"))
        self.now = 100.0
        self.clock.monotonic.side_effect = lambda: self.now
        self.clock.sleep.side_effect = self.advance

    def advance(self, seconds):
        self.now += seconds

    def test_delayed_registration_watches_then_verifies_with_remaining_budget(self):
        def respond(command, **kwargs):
            self.assertEqual(kwargs["env"]["GH_TOKEN"], "fixture")
            self.assertEqual(command[:7], ["gh", "pr", "checks", "5", "--repo", "owner/repo", "--required"])
            self.assertEqual(kwargs["timeout"], 580 - self.now)
            if self.run.call_count <= 2:
                return self.missing
            if self.run.call_count == 3:
                self.assertEqual(command[7:], ["--watch", "--fail-fast"])
                self.advance(75)
                return subprocess.CompletedProcess(command, 0, "", "")
            self.assertEqual(command[7:], ["--json", "name,state,bucket,link,workflow"])
            return subprocess.CompletedProcess(command, 0, json.dumps(self.passed), "")

        self.run.side_effect = respond
        self.assertEqual(self.github.wait_for_required_checks(5, ["ci"]), self.passed)
        self.assertEqual(self.run.call_count, 4)
        self.assertEqual(self.clock.sleep.call_count, 2)

    def test_registration_timeout_blocks_without_watching_forever(self):
        self.run.return_value = self.missing
        with self.assertRaisesRegex(release.ReleaseError, "register"):
            self.github.wait_for_required_checks(5, ["ci"])
        self.assertEqual(self.now, 160)
        self.assertEqual(self.run.call_count, 12)

    def test_watch_failure_or_api_error_is_not_retried(self):
        for detail in ("ci failed", "HTTP 403: forbidden"):
            with self.subTest(detail=detail):
                self.run.reset_mock()
                self.run.return_value = subprocess.CompletedProcess([], 1, "", detail)
                with self.assertRaisesRegex(release.ReleaseError, detail):
                    self.github.wait_for_required_checks(5, ["ci"])
                self.run.assert_called_once()
                self.clock.sleep.assert_not_called()

    def test_exhausted_watch_budget_blocks_before_final_query(self):
        def slow_watch(command, **kwargs):
            self.advance(kwargs["timeout"])
            return subprocess.CompletedProcess(command, 0, "", "")

        self.run.side_effect = slow_watch
        with self.assertRaisesRegex(release.ReleaseError, "timed out"):
            self.github.wait_for_required_checks(5, ["ci"])
        self.run.assert_called_once()

    def test_watch_success_cannot_override_skipped_final_check(self):
        skipped = [{"name": "ci", "state": "SKIPPED", "bucket": "skipping"}]
        self.run.side_effect = [
            subprocess.CompletedProcess([], 0, "", ""),
            subprocess.CompletedProcess([], 0, json.dumps(skipped), ""),
        ]
        with self.assertRaisesRegex(release.ReleaseError, "Required CI"):
            self.github.wait_for_required_checks(5, ["ci"])
        self.clock.sleep.assert_not_called()


@patch.dict(os.environ, {"RELEASE_APP_ID": "19", "RELEASE_APP_SLUG": "release-app", "OPERATION": "draft"})
class NativeEvidenceTests(unittest.TestCase):
    def _record(self) -> tuple[release.PreparedRevision, release.Version, dict, str]:
        version = release.Version.parse("1.1.0")
        prepared = release.PreparedRevision(
            "a" * 40, "b" * 40, "c" * 40, "d" * 40,
            "e" * 40, "f" * 40, "1" * 40, "2" * 40, "v1.0.0",
        )
        run = {
            "id": 44, "run_attempt": 1,
            "actor": {"id": release.OWNER_ID},
            "triggering_actor": {"id": release.OWNER_ID},
            "event": "workflow_dispatch", "head_branch": "main",
            "path": ".github/workflows/native-skill-release-controller.yml",
            "head_sha": "3" * 40,
        }
        check_link = "https://github.com/danielbyon/development-process/actions/runs/40"
        source_checks = [{
            "name": "CI", "state": "SUCCESS", "bucket": "pass",
            "link": check_link, "workflow": "CI",
        }]
        body = release.release_record_body(
            prepared, version, 50, 60, "v1.0.0", release.COMPATIBILITY_DISPOSITION,
            40, [check_link], source_checks, source_checks, ["CI"], run, "pullrequestreview-40",
        )
        return prepared, version, release.parse_release_record(body), body

    def test_durable_record_rejects_incomplete_or_contradictory_assurance(self):
        _, _, record, original_body = self._record()
        self.assertEqual(release.parse_release_record(original_body), record)
        self.assertEqual(release.release_record_version(original_body), "v2")
        start, end = release.RECORD_MARKERS["v2"]

        def serialized(fields: dict[str, str], extra: tuple[str, ...] = ()) -> str:
            lines = [f"{key}={value}" for key, value in fields.items()]
            lines.extend(extra)
            return "\n\n".join([start, *lines, end])

        evidence = json.loads(record["qualification_evidence"])
        cases = (
            ("extra field", serialized(record, ("extra=1",)),
             "Preparation record fields are incomplete or unexpected"),
            ("triggering actor", serialized({**record, "operation_triggering_actor_id": "1"}),
             "Preparation record has incomplete authorization identities"),
            ("run attempt", serialized({**record, "operation_run_attempt": "2"}),
             "Preparation record has incomplete authorization identities"),
            ("prerelease version", serialized({**record, "version": "v1.2.3-rc"}),
             "Preparation record does not identify a final SemVer release"),
            ("short candidate sha", serialized({**record, "candidate_sha": "short"}),
             "Preparation record has an invalid candidate_sha"),
            ("wrong check host",
             serialized({**record, "source_check_links": "https://example.com/wrong"}),
             "Preparation record has invalid source check links"),
            ("invalid source inventory", serialized({**record, "source_inventory": "four-v9"}),
             "Preparation record has an invalid inventory contract"),
            ("mixed candidate inventory",
             serialized({**record, "candidate_inventory": "five-v2"}),
             "Preparation record mixes source and candidate inventory"),
            ("invalid threat-model blob",
             serialized({**record, "threat_model_blob": "not-a-sha"}),
             "Preparation record has an invalid threat-model blob"),
            ("invalid compatibility reference",
             serialized({**record, "compatibility_reference": "short"}),
             "Preparation record has an invalid compatibility_reference"),
            ("unknown compatibility evidence",
             serialized({**record, "compatibility_reference_evidence": "historical:UNKNOWN"}),
             "Preparation record has an invalid compatibility_reference_evidence"),
            ("invalid qualification json",
             serialized({**record, "qualification_evidence": "invalid"}),
             "Preparation record has invalid durable qualification evidence"),
            ("incomplete qualification evidence",
             serialized({**record, "qualification_evidence": "{}"}),
             "Preparation record has incomplete durable qualification evidence"),
            ("empty required checks",
             serialized({**record, "qualification_evidence": json.dumps(
                 dict(evidence, required=[]))}),
             "Preparation record has invalid durable source-check evidence"),
            ("missing prepared checks",
             serialized({**record, "qualification_evidence": json.dumps(
                 dict(evidence, prepared=[]))}),
             "Preparation record preparation PR checks do not match the accepted required set"),
            ("skipped source check",
             serialized({**record, "qualification_evidence": json.dumps(
                 dict(evidence, source=[dict(evidence["source"][0], state="SKIPPED")]))}),
             "Preparation record contains missing or failed source check evidence"),
        )
        for label, body, message in cases:
            with self.subTest(case=label), self.assertRaises(release.ReleaseError) as raised:
                release.parse_release_record(body)
            self.assertEqual(str(raised.exception), message)

        duplicate_body = serialized(
            record, (f"version={record['version']}",),
        )
        with self.subTest(case="duplicate field"), self.assertRaises(release.ReleaseError) as raised:
            release.parse_release_record(duplicate_body)
        self.assertEqual(str(raised.exception), "Preparation record contains a duplicate or empty field")

        v3_body = original_body.replace("native-skill-release-record-v2",
                                        "native-skill-release-record-v3")
        with self.subTest(case="unsupported v3 markers"), self.assertRaises(
            release.ReleaseError,
        ) as raised:
            release.parse_release_record(v3_body)
        self.assertEqual(
            str(raised.exception),
            "Release contains malformed or unsupported preparation record markers",
        )

        mismatched_body = original_body.replace(start, release.RECORD_MARKERS["v1"][0], 1)
        with self.subTest(case="mixed marker versions"), self.assertRaises(
            release.ReleaseError,
        ) as raised:
            release.parse_release_record(mismatched_body)
        self.assertEqual(
            str(raised.exception), "Release contains ambiguous preparation record markers",
        )

    def test_release_record_binds_exact_version_and_rejects_duplicates(self):
        prepared, version, record, _ = self._record()
        self.assertEqual(record["candidate_sha"], prepared.candidate_sha)
        body = release.release_record_body(
            prepared, version, 50, 60, "v1.0.0", release.COMPATIBILITY_DISPOSITION,
            40, ["https://github.com/danielbyon/development-process/actions/runs/40"],
            [{"name": "CI", "state": "SUCCESS", "bucket": "pass",
              "link": "https://github.com/danielbyon/development-process/actions/runs/40",
              "workflow": "CI"}],
            [{"name": "CI", "state": "SUCCESS", "bucket": "pass",
              "link": "https://github.com/danielbyon/development-process/actions/runs/41",
              "workflow": "CI"}], ["CI"],
            {"id": 44, "run_attempt": 1,
             "actor": {"id": release.OWNER_ID},
             "triggering_actor": {"id": release.OWNER_ID},
             "event": "workflow_dispatch", "head_branch": "main",
             "path": ".github/workflows/native-skill-release-controller.yml",
             "head_sha": "3" * 40}, "pullrequestreview-40",
        )
        with self.assertRaisesRegex(release.ReleaseError, "duplicate"):
            release.parse_release_record(body.replace("version=v1.1.0", "version=v1.1.0\nversion=v1.1.0"))
        with self.assertRaises(release.ReleaseError):
            release.parse_release_record(body.replace("v1.0.0", "v1.0.0-rc.1"))
        with self.assertRaisesRegex(release.ReleaseError, "compatibility"):
            release.parse_release_record(
                body.replace(release.COMPATIBILITY_DISPOSITION, "unreviewed compatibility claim"),
            )

    def test_release_record_preserves_passing_check_dispositions_for_t4(self):
        _, _, record, _ = self._record()
        evidence = json.loads(record["qualification_evidence"])
        self.assertEqual(evidence["required"], ["CI"])
        self.assertEqual(evidence["source"][0]["bucket"], "pass")
        self.assertEqual(evidence["prepared"][0]["bucket"], "pass")
        self.assertEqual(evidence["app_check"]["sha"], record["candidate_sha"])
        self.assertEqual(evidence["app_check"]["tree"], record["candidate_tree"])
        self.assertEqual(evidence["app_check"]["conclusion"], "success")

        failed_source = json.loads(record["qualification_evidence"])
        failed_source["source"][0]["bucket"] = "fail"
        with self.assertRaisesRegex(release.ReleaseError, "failed source check"):
            release.validate_durable_qualification_evidence({
                **record,
                "qualification_evidence": json.dumps(failed_source),
            })

        failed_prepared = json.loads(record["qualification_evidence"])
        failed_prepared["prepared"][0]["bucket"] = "fail"
        with self.assertRaisesRegex(release.ReleaseError, "failed preparation PR check"):
            release.validate_durable_qualification_evidence({
                **record,
                "qualification_evidence": json.dumps(failed_prepared),
            })

        failed_preparation = json.loads(record["qualification_evidence"])
        failed_preparation["app_check"]["conclusion"] = "failure"
        with self.assertRaisesRegex(release.ReleaseError, "passing App Check Run"):
            release.validate_durable_qualification_evidence({
                **record,
                "qualification_evidence": json.dumps(failed_preparation),
            })

    def test_catalog_release_verification_uses_immutable_and_durable_checks(self):
        _, _, record, _ = self._record()
        controller = release.ReleaseController.__new__(release.ReleaseController)
        controller.github = Mock()
        controller.github.release_by_tag.return_value = {"id": 99}
        controller.verify_published = Mock(return_value={"preparation_record": record})
        controller._verify_preparation_record = Mock(return_value=True)

        controller.git = Mock()
        controller._catalog_authority = Mock()
        controller.verify_catalog_release("v1.1.0", record["candidate_sha"])
        controller.git.resolve.assert_called_once_with("HEAD^2")
        controller._catalog_authority.assert_called_once_with(
            controller.verify_published.return_value, controller.git.resolve.return_value)

        controller.verify_published.assert_called_once_with(
            99, "v1.1.0", record["candidate_sha"],
        )
        self.assertTrue(
            controller._verify_preparation_record.call_args.kwargs["allow_durable_evidence"],
        )

    def test_retention_distinguishes_native_absence_from_permission_and_transport_failures(self):
        runner = Mock()
        github = release.GitHub("danielbyon/development-process", runner)
        with patch.dict(os.environ, {"GITHUB_TOKEN": "fixture"}):
            for status in (404, 410, 403, 500, 429, "timeout"):
                runner.run.return_value = subprocess.CompletedProcess([], 1, "", f"gh: error (HTTP {status})")
                if status in (404, 410):
                    self.assertIsNone(github.api("/fixture", token="github", check=False))
                else:
                    with self.assertRaises(release.ReleaseError):
                        github.api("/fixture", token="github", check=False)

    def test_published_release_requires_exact_immutable_final_identity(self):
        expected = {
            "id": 71, "tag_name": "v1.1.0", "draft": False,
            "immutable": True, "prerelease": False,
            "resolved_target_sha": "a" * 40,
        }
        release.validate_release_record(
            expected, release_id=71, tag="v1.1.0", target_sha="a" * 40,
        )
        for changed, message in (
            ({"id": 72}, "ID or tag"),
            ({"immutable": False}, "immutable"),
            ({"prerelease": True}, "final releases"),
            ({"resolved_target_sha": "b" * 40}, "different target"),
        ):
            with self.subTest(changed=changed), self.assertRaisesRegex(release.ReleaseError, message):
                release.validate_release_record(
                    {**expected, **changed}, release_id=71, tag="v1.1.0", target_sha="a" * 40,
                )

    def test_catalog_update_preserves_other_entries_and_only_forward_sources_promote(self):
        catalog = {
            "name": "danielbyon-development-process",
            "interface": {"displayName": "Development Process"},
            "plugins": [{"name": "other", "source": {"ref": "main"}}],
        }
        updated = release.catalog_with_release(
            catalog, "danielbyon/development-process",
            release.Version.parse("1.1.0"), "v1.1.0",
        )
        self.assertEqual(updated["plugins"][0], catalog["plugins"][0])
        self.assertEqual(updated["plugins"][1]["source"]["ref"], "v1.1.0")
        self.assertEqual(len(catalog["plugins"]), 1)
        with self.assertRaisesRegex(release.ReleaseError, "duplicate"):
            release.catalog_with_release(
                {**catalog, "plugins": [
                    {"name": "development-process", "source": {"source": "git-subdir", "url": "https://github.com/danielbyon/development-process.git", "path": "./plugins/development-process", "ref": "v1.0.0"}},
                    {"name": "development-process", "source": {"source": "git-subdir", "url": "https://github.com/danielbyon/development-process.git", "path": "./plugins/development-process", "ref": "v1.0.0"}},
                ]}, "danielbyon/development-process", release.Version.parse("1.1.0"), "v1.1.0",
            )
        with tempfile.TemporaryDirectory() as directory:
            fixture = GitFixture(directory)
            later = fixture.main
            self.assertTrue(release.promotion_is_forward(fixture.git, later, fixture.initial))
            self.assertFalse(release.promotion_is_forward(fixture.git, fixture.initial, later))

    def test_native_api_calls_bind_generated_notes_and_merge_head(self):
        github = release.GitHub("danielbyon/development-process")
        github.api = Mock(side_effect=[
            {"name": "title", "body": "Generated notes"},
            {"id": 99, "draft": True, "body": "Generated notes\n\nrecord"},
        ])
        result = github.generate_draft("v1.1.0", "a" * 40, "v1.0.0", "record", lambda: None)
        self.assertEqual(result["id"], 99)
        payload = github.api.call_args_list[0].kwargs["body"]
        self.assertTrue(github.api.call_args_list[0].args[0].endswith("/releases/generate-notes"))
        self.assertNotIn("previous_tag_name", github.api.call_args_list[1].kwargs["body"])
        self.assertTrue(github.api.call_args_list[1].kwargs["body"]["draft"])
        self.assertEqual(payload["previous_tag_name"], "v1.0.0")
        github.api = Mock(return_value={"merged": True, "sha": "m" * 40})
        github.merge_pull_request(12, "a" * 40, "checked")
        self.assertEqual(github.api.call_args.kwargs["body"]["sha"], "a" * 40)

    def test_app_installation_is_exact_and_extra_permissions_fail_closed(self):
        github = release.GitHub("danielbyon/development-process")
        expected = {"administration": "read", "checks": "write",
                    "pull_requests": "write", "metadata": "read"}
        github.api = Mock(return_value={"total_count": 1, "repositories": [{
            "full_name": github.repository, "permissions": expected,
        }]})
        with patch.dict(os.environ, {"RELEASE_INSTALLATION_PERMISSIONS": json.dumps(expected)}):
            self.assertEqual(github.app_permissions(), expected)
        github.api = Mock(return_value={"total_count": 2, "repositories": [
            {"full_name": github.repository, "permissions": expected},
            {"full_name": "other/repository", "permissions": expected},
        ]})
        with self.assertRaisesRegex(release.ReleaseError, "exactly one repository"):
            github.app_permissions()
        github.api = Mock(return_value={"total_count": 1, "repositories": [{
            "full_name": github.repository,
            "permissions": {**expected, "contents": "write"},
        }]})
        with patch.dict(os.environ, {"RELEASE_INSTALLATION_PERMISSIONS": json.dumps(
                {**expected, "contents": "write"})}), self.assertRaisesRegex(
                    release.ReleaseError, "outside its approved scope"):
            github.app_permissions()

    def test_check_run_reuse_is_bound_to_the_release_app(self):
        github = release.GitHub("danielbyon/development-process")
        check = {"id": 81, "name": "Native Skill release qualification",
                 "external_id": "operation", "status": "completed",
                 "conclusion": "success", "app": {"id": 19}}
        with unittest.mock.patch.dict(os.environ, {"RELEASE_APP_ID": "19", "GITHUB_TOKEN": "t"}):
            github.api = Mock(return_value={"check_runs": [check]})
            self.assertEqual(github.create_check("a" * 40, "ready", "summary", "url", "operation"), (81, False))
            self.assertEqual(github.api.call_count, 1)
            github.api = Mock(side_effect=[{"check_runs": []}, {"id": 82, "app": {"id": 19}}])
            self.assertEqual(github.create_check("a" * 40, "ready", "summary", "url", "operation"), (82, True))
            self.assertEqual(github.api.call_count, 2)

    def test_shared_verifier_checks_native_release_and_rejects_prerelease(self):
        prepared, version, _, _ = self._record()
        body = release.release_record_body(
            prepared, version, 50, 60, "v1.0.0", release.COMPATIBILITY_DISPOSITION,
            40, ["https://github.com/danielbyon/development-process/actions/runs/40"],
            [{"name": "CI", "state": "SUCCESS", "bucket": "pass",
              "link": "https://github.com/danielbyon/development-process/actions/runs/40",
              "workflow": "CI"}],
            [{"name": "CI", "state": "SUCCESS", "bucket": "pass",
              "link": "https://github.com/danielbyon/development-process/actions/runs/41",
              "workflow": "CI"}], ["CI"],
            {"id": 44, "run_attempt": 1,
             "actor": {"id": release.OWNER_ID},
             "triggering_actor": {"id": release.OWNER_ID},
             "event": "workflow_dispatch", "head_branch": "main",
             "path": ".github/workflows/native-skill-release-controller.yml",
             "head_sha": "3" * 40}, "pullrequestreview-40",
        )
        controller = release.ReleaseController(Path("."), "danielbyon/development-process")
        controller.github.release = Mock(return_value={
            "id": 71, "tag_name": "v1.1.0", "draft": False, "immutable": True,
            "prerelease": False, "assets": [], "body": body,
        })
        controller.github.resolve_tag = Mock(return_value=prepared.candidate_sha)
        controller.github.verify_native_attestation = Mock(return_value="verified")
        with patch("native_skill_release.validate_inventory"):
            verified = controller.verify_published(
                71, "v1.1.0", prepared.candidate_sha,
                expected_preparation_pr=50, expected_check_run=60,
            )
        self.assertEqual(verified["preparation_record"]["candidate_sha"], prepared.candidate_sha)
        self.assertEqual(verified["attestation_result"], "verified")
        controller.github.release = Mock(return_value={
            "id": 71, "tag_name": "v1.1.0", "draft": False, "immutable": True,
            "prerelease": True, "assets": [], "body": body,
        })
        with self.assertRaisesRegex(release.ReleaseError, "final releases"):
            controller.verify_published(71, "v1.1.0", prepared.candidate_sha)

    def test_promotion_record_distinguishes_release_author_from_actual_publication_route(self):
        _, _, record, _ = self._record()
        automated = release._promotion_pr_body(record, {
            "id": 71, "author": {"login": "github-actions[bot]"},
            "publication_actor": {
                "route": "GITHUB_TOKEN controller", "id": release.OWNER_ID,
                "run_id": "55", "run_attempt": 1,
            },
        }, "verified")
        self.assertIn("Release author: `github-actions[bot]`", automated)
        self.assertIn("publishing Owner dispatch `55`", automated)
        self.assertNotIn("Owner authorization run `44`", automated)

        d17 = release._promotion_pr_body(record, {
            "id": 72, "author": {"login": "danielbyon"},
            "publication_actor": {
                "route": "D17 Owner dispatch", "run_id": "56",
                "original_ui_actor": "not observed",
            },
        }, "verified")
        self.assertIn("original UI publisher not observed", d17)
        self.assertIn("reconciliation run `56`", d17)

    def test_draft_creation_is_checked_against_the_native_tag_and_record(self):
        prepared, version, record, _ = self._record()
        body = release.release_record_body(
            prepared, version, 50, 60, "v1.0.0", release.COMPATIBILITY_DISPOSITION,
            40, ["https://github.com/danielbyon/development-process/actions/runs/40"],
            [{"name": "CI", "state": "SUCCESS", "bucket": "pass",
              "link": "https://github.com/danielbyon/development-process/actions/runs/40",
              "workflow": "CI"}],
            [{"name": "CI", "state": "SUCCESS", "bucket": "pass",
              "link": "https://github.com/danielbyon/development-process/actions/runs/41",
              "workflow": "CI"}], ["CI"],
            {"id": 44, "run_attempt": 1,
             "actor": {"id": release.OWNER_ID},
             "triggering_actor": {"id": release.OWNER_ID},
             "event": "workflow_dispatch", "head_branch": "main",
             "path": ".github/workflows/native-skill-release-controller.yml",
             "head_sha": "3" * 40}, "pullrequestreview-40",
        )
        controller = release.ReleaseController(Path("."), "danielbyon/development-process")
        controller.github.list_releases = Mock(return_value=[])
        controller.github.tag_exists = Mock(return_value=False)
        controller.github.generate_draft = Mock(return_value={
            "id": 72, "tag_name": "v1.1.0", "draft": True, "prerelease": False,
            "body": "notes\n" + body, "author": {"id": 41898282}, "assets": [],
            "target_commitish": prepared.candidate_sha,
        })
        controller.github.resolve_tag = Mock(side_effect=AssertionError("No draft tag exists"))
        draft = controller._create_or_resume_draft("v1.1.0", prepared.candidate_sha, "v1.0.0", body)
        self.assertEqual(draft["id"], 72)
        controller.github.generate_draft.return_value["target_commitish"] = "f" * 40
        with self.assertRaisesRegex(release.ReleaseError, "exact candidate"):
            controller._create_or_resume_draft("v1.1.0", prepared.candidate_sha, "v1.0.0", body)


class WorkflowBoundaryTests(unittest.TestCase):
    def test_controller_is_main_trusted_scoped_and_serialized(self):
        import yaml
        path = ROOT / ".github/workflows/native-skill-release-controller.yml"
        text = path.read_text()
        workflow = yaml.safe_load(text)
        triggers = workflow.get("on", workflow.get(True))
        self.assertIn("workflow_dispatch", triggers)
        self.assertIn("workflow_run", triggers)
        self.assertEqual(workflow["concurrency"]["queue"], "max")
        self.assertEqual(workflow["permissions"], {})
        jobs = workflow["jobs"]
        self.assertEqual(jobs["authorize"]["timeout-minutes"], 10)
        self.assertEqual(jobs["operate"]["timeout-minutes"], 55)
        self.assertEqual(jobs["operate"]["environment"], "release-administration")
        self.assertEqual(jobs["operate"]["permissions"]["contents"], "write")
        self.assertEqual(jobs["operate"]["permissions"]["pull-requests"], "read")
        checkout = next(step for step in jobs["operate"]["steps"] if step.get("uses", "").startswith("actions/checkout@"))
        self.assertEqual(checkout["with"]["ref"], "${{ github.workflow_sha }}")
        app = next(step for step in jobs["operate"]["steps"] if step.get("id") == "app-token")
        self.assertEqual(app["with"]["permission-administration"], "read")
        self.assertEqual(app["with"]["permission-checks"], "write")
        self.assertEqual(app["with"]["permission-pull-requests"], "write")
        self.assertNotIn("permission-contents", app["with"])
        self.assertNotIn("$ENV", text)
        self.assertIn("WORKFLOW_SHA: ${{ github.workflow_sha }}", text)
        self.assertIn(".head_sha == $workflow_sha", text)
        self.assertIn(".commit.sha == $workflow_sha", text)
        self.assertIn(
            "Trusted controller revision is stale relative to protected main",
            (ROOT / "scripts/native_skill_release.py").read_text(),
        )
        for step in jobs["operate"]["steps"]:
            action = step.get("uses")
            if action:
                self.assertRegex(action.rsplit("@", 1)[1], r"^[0-9a-f]{40}$")

    def test_release_event_relay_has_no_credentials_or_checkout(self):
        import yaml
        path = ROOT / ".github/workflows/release-event-relay.yml"
        text = path.read_text()
        workflow = yaml.safe_load(text)
        self.assertEqual(workflow["permissions"], {})
        self.assertEqual(workflow["jobs"]["relay"]["permissions"], {})
        self.assertNotIn("secrets.", text)
        self.assertNotIn("actions/checkout", text)
        self.assertEqual(workflow.get("on", workflow.get(True))["release"]["types"], ["published"])


@patch.dict(os.environ, {"RELEASE_APP_ID": "19", "RELEASE_APP_SLUG": "release-app", "OPERATION": "draft"})
class RecoveryAndPromotionTests(unittest.TestCase):
    def _record_body(self):
        prepared = release.PreparedRevision(
            "a" * 40, "b" * 40, "c" * 40, "d" * 40,
            "e" * 40, "f" * 40, "1" * 40, "2" * 40, "v1.0.0",
        )
        version = release.Version.parse("1.1.0")
        run = {"id": 44, "run_attempt": 1,
               "actor": {"id": release.OWNER_ID},
               "triggering_actor": {"id": release.OWNER_ID},
               "event": "workflow_dispatch", "head_branch": "main",
               "path": ".github/workflows/native-skill-release-controller.yml",
               "head_sha": "3" * 40}
        check_link = "https://github.com/danielbyon/development-process/actions/runs/40"
        source_checks = [{"name": "CI", "state": "SUCCESS", "bucket": "pass",
                          "link": check_link, "workflow": "CI"}]
        preparation_checks = [{"name": "CI", "state": "SUCCESS", "bucket": "pass",
                               "link": check_link + "/attempts/1", "workflow": "CI"}]
        body = release.release_record_body(
            prepared, version, 50, 60, "v1.0.0", release.COMPATIBILITY_DISPOSITION,
            40, [check_link], source_checks, preparation_checks, ["CI"], run, "pullrequestreview-40",
        )
        return prepared, body, release.parse_release_record(body)

    def test_open_preparation_pr_resumes_and_merges_only_its_recorded_head(self):
        with tempfile.TemporaryDirectory() as directory, unittest.mock.patch.dict(
            os.environ, {"RELEASE_APP_SLUG": "release-app"},
        ):
            fixture = GitFixture(directory)
            controller = release.ReleaseController(fixture.root, "danielbyon/development-process")
            prepared, body, record = self._record_body()
            pr = {"number": 50, "title": "chore(release): prepare v1.1.0",
                  "state": "open", "merged_at": None, "body": body,
                  "user": {"login": "release-app[bot]"},
                  "labels": [{"name": "release-administration"}]}
            controller.github.list_releases = Mock(return_value=[])
            controller.github.list_pull_requests = Mock(return_value=[pr])
            controller._verify_preparation_record = Mock(return_value=True)
            controller.github.wait_for_required_checks = Mock()
            controller.github.required_pr_checks = Mock(return_value=json.loads(record["qualification_evidence"])["prepared"])
            controller.github.merge_pull_request = Mock(return_value={"merged": True, "sha": "9" * 40})
            controller.github.resolve_tag = Mock(return_value=prepared.candidate_sha)
            controller.github.rulesets = Mock(return_value=[])
            controller._create_or_resume_draft = Mock(return_value={"id": 72, "draft": True})
            pr_reads = 0
            labels = []
            def api(path, **kwargs):
                if path.endswith("/branches/main"):
                    return {"commit": {"sha": record["base_sha"]}}
                nonlocal pr_reads
                if path.endswith("/pulls/50"):
                    pr_reads += 1
                    if pr_reads == 1:
                        return {**pr, "labels": labels, "head": {"sha": prepared.bridge_sha},
                                "base": {"ref": "main", "sha": record["base_sha"]}}
                    return {**pr, "state": "closed", "merged_at": "2026-12-13T00:00:00Z"}
                return None
            controller.github.api = Mock(side_effect=api)
            original_run = controller.git.run
            controller.git.run = lambda *args, **kwargs: "" if args[:1] == ("fetch",) else original_run(*args, **kwargs)
            with unittest.mock.patch("native_skill_release.validate_protection", return_value=[]):
                with self.assertRaisesRegex(release.ReleaseError, "release-administration"):
                    controller._recover_preparation(
                        release.Version.parse("1.1.0"), record["source_sha"], [], "publish",
                    )
                controller.github.merge_pull_request.assert_not_called()
                controller._create_or_resume_draft.assert_not_called()
                pr_reads = 0
                labels = pr["labels"]
                recovered = controller._recover_preparation(
                    release.Version.parse("1.1.0"), record["source_sha"], [], "publish",
                )
            self.assertEqual(recovered[0]["id"], 72)
            controller.github.merge_pull_request.assert_called_once_with(50, prepared.bridge_sha, body)

    def test_promotion_runs_production_preparation_verification_before_catalog_mutation(self):
        with tempfile.TemporaryDirectory() as directory, unittest.mock.patch.dict(
            os.environ, {"RELEASE_APP_SLUG": "release-app"},
        ):
            fixture = GitFixture(directory)
            controller = release.ReleaseController(
                fixture.root, "danielbyon/development-process",
            )
            prepared, _, record = self._record_body()
            controller.github.api = Mock(
                side_effect=release.ReleaseError("missing live App evidence"),
            )
            controller.github.list_pull_requests = Mock()
            controller.github.ensure_label = Mock()
            with self.assertRaisesRegex(
                release.ReleaseError, "missing live App evidence",
            ):
                controller.promote({
                    "id": 81, "tag_name": "v1.1.0",
                    "resolved_target_sha": prepared.candidate_sha,
                    "author": {"login": "github-actions[bot]"},
                    "preparation_record": record,
                    "attestation_result": "verified",
                }, record["source_sha"], [])
            controller.github.api.assert_called_once_with(
                "/repos/danielbyon/development-process/actions/runs/44",
                token="github",
                check=False,
            )
            controller.github.list_pull_requests.assert_not_called()
            controller.github.ensure_label.assert_not_called()

    def test_promotion_blocks_source_older_than_the_current_catalog(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = GitFixture(directory)
            catalog = json.loads((fixture.root / release.CATALOG).read_text())
            catalog["plugins"].append({
                "name": "development-process",
                "source": {"source": "git-subdir",
                           "url": "https://github.com/danielbyon/development-process.git",
                           "path": "./plugins/development-process", "ref": "v2.0.0"},
                "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
                "category": "Developer Tools",
            })
            (fixture.root / release.CATALOG).write_text(json.dumps(catalog, indent=2) + "\n")
            git(fixture.root, "add", release.CATALOG)
            git(fixture.root, "-c", "commit.gpgsign=false", "commit", "-qm", "Promote v2.0.0")
            current = git(fixture.root, "rev-parse", "HEAD")
            git(fixture.root, "tag", "v2.0.0")
            git(fixture.root, "update-ref", "refs/remotes/origin/main", current)
            controller = release.ReleaseController(fixture.root, "danielbyon/development-process")
            controller.github.ensure_label = Mock()
            controller.github.resolve_tag = Mock(return_value=current)
            controller.github.list_pull_requests = Mock(return_value=[])
            controller._verify_preparation_record = Mock(return_value=True)
            original_run = controller.git.run
            controller.git.run = lambda *args, **kwargs: "" if args[:1] == ("fetch",) else original_run(*args, **kwargs)
            prepared, _, record = self._record_body()
            result = controller.promote({
                "id": 81, "tag_name": "v1.1.0", "resolved_target_sha": prepared.candidate_sha,
                "author": {"login": "github-actions[bot]"},
                "preparation_record": record, "attestation_result": "verified",
            }, record["source_sha"], [])
            self.assertIn("BLOCKED", result["promotion"])
            controller.github.list_pull_requests.assert_called_once_with()

    def test_stale_source_closes_its_exact_open_app_promotion_pr(self):
        with tempfile.TemporaryDirectory() as directory, unittest.mock.patch.dict(
            os.environ, {"RELEASE_APP_SLUG": "release-app"},
        ):
            fixture = GitFixture(directory)
            catalog = json.loads((fixture.root / release.CATALOG).read_text())
            catalog["plugins"].append({
                "name": "development-process",
                "source": {"source": "git-subdir",
                           "url": "https://github.com/danielbyon/development-process.git",
                           "path": "./plugins/development-process", "ref": "v2.0.0"},
                "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
                "category": "Developer Tools",
            })
            (fixture.root / release.CATALOG).write_text(json.dumps(catalog, indent=2) + "\n")
            git(fixture.root, "add", release.CATALOG)
            git(fixture.root, "-c", "commit.gpgsign=false", "commit", "-qm", "Promote v2.0.0")
            current = git(fixture.root, "rev-parse", "HEAD")
            git(fixture.root, "tag", "v2.0.0")
            git(fixture.root, "update-ref", "refs/remotes/origin/main", current)
            controller = release.ReleaseController(fixture.root, "danielbyon/development-process")
            controller.github.ensure_label = Mock()
            controller.github.resolve_tag = Mock(return_value=current)
            prepared, _, record = self._record_body()
            release_record = {
                "id": 81, "tag_name": "v1.1.0",
                "resolved_target_sha": prepared.candidate_sha,
                "preparation_record": record, "attestation_result": "verified",
            }
            pr = {
                "number": 99, "title": "chore(catalog): promote v1.1.0", "state": "open",
                "user": {"login": "release-app[bot]"},
                "body": "\n".join((
                    "Release: `v1.1.0` (ID `81`)",
                    f"Target candidate: `{record['candidate_sha']}` / tree `{record['candidate_tree']}`",
                    f"Selected source: `{record['source_sha']}` / tree `{record['source_tree']}`",
                )),
            }
            controller.github.list_releases = Mock(return_value=[])
            controller.github.list_pull_requests = Mock(return_value=[pr])
            controller.github.close_pull_request = Mock()
            controller._verify_preparation_record = Mock(return_value=True)
            original_run = controller.git.run
            controller.git.run = lambda *args, **kwargs: "" if args[:1] == ("fetch",) else original_run(*args, **kwargs)

            result = controller.promote(release_record, record["source_sha"], [])

            self.assertIn("BLOCKED", result["promotion"])
            controller.github.close_pull_request.assert_called_once_with(99)


class CatalogPromotionCITests(unittest.TestCase):
    def _catalogued_v1_base(self, fixture: GitFixture) -> str:
        catalog = json.loads(fixture.git.show(fixture.main, release.CATALOG))
        catalog = release.catalog_with_release(
            catalog, "danielbyon/development-process",
            release.Version.parse("1.0.0"), "v1.0.0",
        )
        (fixture.root / release.CATALOG).write_text(json.dumps(catalog, indent=2) + "\n")
        git(fixture.root, "add", release.CATALOG)
        git(fixture.root, "-c", "commit.gpgsign=false", "commit", "-qm", "Catalog v1.0.0")
        return git(fixture.root, "rev-parse", "HEAD")

    def test_forward_catalog_target_is_integrated_and_descends_from_previous_release(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = GitFixture(directory)
            base = self._catalogued_v1_base(fixture)
            fixture.write_package("1.1.0")
            git(fixture.root, "add", release.PACKAGE)
            git(fixture.root, "-c", "commit.gpgsign=false", "commit", "-qm", "Prepare v1.1.0")
            candidate = git(fixture.root, "rev-parse", "HEAD")
            git(fixture.root, "tag", "v1.1.0", candidate)
            catalog = json.loads((fixture.root / release.CATALOG).read_text())
            catalog = release.catalog_with_release(
                catalog, "danielbyon/development-process",
                release.Version.parse("1.1.0"), "v1.1.0",
            )
            (fixture.root / release.CATALOG).write_text(json.dumps(catalog, indent=2) + "\n")
            git(fixture.root, "add", release.CATALOG)
            git(fixture.root, "-c", "commit.gpgsign=false", "commit", "-qm", "Promote v1.1.0")
            integration = git(fixture.root, "rev-parse", "HEAD")

            with self.assertRaisesRegex(release.ReleaseError, "PR base"):
                release.validate_catalog_promotion(fixture.git, base, integration, Mock())
            base = candidate
            verified: list[tuple[str, str]] = []
            release.validate_catalog_promotion(
                fixture.git, base, integration,
                lambda tag, sha: verified.append((tag, sha)),
            )
            self.assertEqual(verified, [("v1.1.0", candidate)])

            def reject_unqualified(tag: str, sha: str) -> None:
                raise release.ReleaseError(f"{tag} is not a verified native release at {sha}")

            with self.assertRaisesRegex(release.ReleaseError, "not a verified native release"):
                release.validate_catalog_promotion(
                    fixture.git, base, integration, reject_unqualified,
                )

    def test_first_selection_cannot_skip_immutable_verification(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = GitFixture(directory)
            integrated = self._catalogued_v1_base(fixture)
            verifier = Mock(side_effect=release.ReleaseError("not immutable"))
            with self.assertRaisesRegex(release.ReleaseError, "not immutable"):
                release.validate_catalog_promotion(fixture.git, fixture.main, integrated, verifier)
            verifier.assert_called_once_with("v1.0.0", fixture.initial)

    def test_catalog_ci_rejects_semver_downgrade(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = GitFixture(directory)
            base = self._catalogued_v1_base(fixture)
            git(fixture.root, "tag", "v0.9.0", fixture.initial)
            catalog = json.loads((fixture.root / release.CATALOG).read_text())
            catalog = release.catalog_with_release(
                catalog, "danielbyon/development-process",
                release.Version.parse("0.9.0"), "v0.9.0",
            )
            (fixture.root / release.CATALOG).write_text(json.dumps(catalog, indent=2) + "\n")
            git(fixture.root, "add", release.CATALOG)
            git(fixture.root, "-c", "commit.gpgsign=false", "commit", "-qm", "Downgrade catalog")
            integration = git(fixture.root, "rev-parse", "HEAD")

            with self.assertRaisesRegex(release.ReleaseError, "increase"):
                release.validate_catalog_promotion(fixture.git, base, integration, lambda tag, sha: None)

    def test_catalog_ci_rejects_higher_semver_from_disconnected_history(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = GitFixture(directory)
            base = self._catalogued_v1_base(fixture)
            orphan = fixture.git.commit_tree(
                fixture.git.tree(fixture.initial), [], "Unrelated v2.0.0 candidate",
            )
            git(fixture.root, "tag", "v2.0.0", orphan)
            catalog = json.loads((fixture.root / release.CATALOG).read_text())
            catalog = release.catalog_with_release(
                catalog, "danielbyon/development-process",
                release.Version.parse("2.0.0"), "v2.0.0",
            )
            catalog_bytes = (json.dumps(catalog, indent=2) + "\n").encode()
            bridge_tree = fixture.git.write_tree(base, {release.CATALOG: catalog_bytes})
            bridge = fixture.git.commit_tree(
                bridge_tree, [orphan, base], "Synthetic protected catalog bridge",
            )
            integration = fixture.git.commit_tree(
                bridge_tree, [base, bridge], "Synthetic protected integration",
            )

            with self.assertRaisesRegex(release.ReleaseError, "PR base"):
                release.validate_catalog_promotion(fixture.git, base, integration, lambda tag, sha: None)

    def test_preparation_rechecks_the_version_floor_after_main_advances(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = GitFixture(directory)
            fixture.write_package("2.0.0")
            git(fixture.root, "add", release.PACKAGE)
            git(fixture.root, "-c", "commit.gpgsign=false", "commit", "-qm", "Integrate v2.0.0")
            current = git(fixture.root, "rev-parse", "HEAD")
            git(fixture.root, "tag", "v2.0.0")
            git(fixture.root, "update-ref", "refs/remotes/origin/main", current)
            git(fixture.root, "remote", "add", "origin", str(fixture.root))
            controller = release.ReleaseController(fixture.root, "danielbyon/development-process")
            controller.github.api = Mock(return_value={"commit": {"sha": current}})
            controller.github.list_releases = Mock(return_value=[])
            controller.github.close_pull_request = Mock()

            with self.assertRaisesRegex(release.ReleaseError, "no longer newer than current v2.0.0"):
                controller._refresh_preparation_base(
                    fixture.initial, release.Version.parse("1.5.0"), {"number": 71},
                )

            controller.github.close_pull_request.assert_called_once_with(71)



class ControlledGitHub(release.GitHub):
    """Model GitHub at the HTTP and CLI boundaries. Git commits and merges are real."""

    def __init__(self, root, inventory=release.CURRENT_INVENTORY):
        import shutil
        super().__init__("danielbyon/fixture")
        self.root = root
        self.git = release.GitRepository(root)
        self.prs, self.releases, self.native, self.checks = {}, {}, {}, {}
        self.attestation_retry_modes = []
        self.attestation_recovery_modes = []
        self._attestation_release_id = None
        self.permissions = {"administration": "read", "checks": "write",
                            "pull_requests": "write", "metadata": "read"}
        self.owner = {"id": release.OWNER_ID}
        self.actions = {"id": 41898282, "login": "github-actions[bot]"}
        self.immutable = True
        self.read_only = False
        self.issue_comments = {}
        self.rules = AuthorizationAndProtectionTests()
        self.rules.setUp()
        git(root, "init", "-q", "-b", "main")
        git(root, "config", "user.name", "Fixture")
        git(root, "config", "user.email", "fixture@example.invalid")
        shutil.copytree(ROOT / release.PACKAGE, root / release.PACKAGE)
        for path in (release.CATALOG, release.CLAUDE_CATALOG, "docs/PROCESS.md",
                     "docs/skill-releases.md", "docs/THREAT_MODEL.md",
                     *release.METADATA_PATHS):
            dest = root / path
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_text((ROOT / path).read_text().replace("danielbyon/development-process", self.repository))
        metadata_paths = release.metadata_paths(inventory)
        if inventory == release.LEGACY_INVENTORY:
            process = root / "docs/PROCESS.md"
            process.write_text(process.read_text().replace(
                f"Skill inventory contract: {release.CURRENT_INVENTORY}",
                f"Skill inventory contract: {release.LEGACY_INVENTORY}",
            ))
            for name in set(release.SKILLS) - set(release.LEGACY_SKILLS):
                shutil.rmtree(root / release.PACKAGE / "skills" / name)
        # The exercise stays valid on the preparation and promotion PRs themselves.
        manifest = json.loads((root / release.METADATA_PATHS[0]).read_text())
        current = manifest["version"]
        for path in metadata_paths:
            dest = root / path
            dest.write_text(dest.read_text().replace(f'"version": "{current}"', '"version": "1.0.0"')
                            .replace("Release SemVer: " + current, "Release SemVer: 1.0.0")
                            .replace("/blob/v" + current + "/", "/blob/v1.0.0/"))
        catalog = root / release.CATALOG
        data = json.loads(catalog.read_text())
        data["plugins"][0]["source"]["ref"] = "v1.0.0"
        catalog.write_text(json.dumps(data, indent=2) + "\n")
        git(root, "add", ".")
        git(root, "-c", "commit.gpgsign=false", "commit", "-qm", "Initial release")
        git(root, "tag", "v1.0.0")
        self.releases[1] = {"id": 1, "tag_name": "v1.0.0", "draft": False,
                            "immutable": True, "prerelease": False}
        base = self.git.resolve("main")
        tree = self.git.write_tree(base, {"feature.txt": b"reviewed\n"})
        head = self.git.commit_tree(tree, [base], "Substantive implementation")
        self.source = self.git.commit_tree(tree, [base, head], "Owner-approved integration")
        self.prs[1] = {"number": 1, "title": "Implementation", "base": {"ref": "main", "sha": base},
                       "head": {"sha": head}, "merge_commit_sha": self.source,
                       "state": "closed", "merged_at": "2026-01-02", "merged_by": self.owner,
                       "user": {"login": "maintainer"}, "body": "Substantive PR"}
        self.add_ci(1, head)
        self.acceptance = {"verdict": "READY", "base": base, "head": head, "tree": tree,
                           "independent_review": "accepted", "orchestrator_inspection": "accepted",
                           "required_ci": "passed", "checks": self.checks[1], "compatibility": "reuse"}
        self.acceptance.update({
            "inventory": inventory,
            "threat_model_blob": (
                self.git.blob_sha(self.source, "docs/THREAT_MODEL.md")
                if inventory == release.CURRENT_INVENTORY else None
            ),
            "compatibility_reference": self.source,
            "compatibility_reference_evidence": "historical:BASELINE",
            "compatibility_baseline": self.source,
            "compatibility_baseline_evidence": "historical:BASELINE",
        })
        git(root, "checkout", "-q", "--detach")
        git(root, "update-ref", "refs/heads/main", self.source)
        git(root, "remote", "add", "origin", str(root))
        self.start(44, "publish")

    def start(self, run, operation, event="workflow_dispatch"):
        main = self.git.resolve("main")
        path = ".github/workflows/native-skill-release-controller.yml"
        os.environ.update(GITHUB_REF="refs/heads/main", GITHUB_RUN_ID=str(run),
                          GITHUB_RUN_ATTEMPT="1", GITHUB_WORKFLOW_SHA=main,
                          GITHUB_WORKFLOW_REF=f"{self.repository}/{path}@refs/heads/main",
                          GITHUB_REPOSITORY=self.repository, OPERATION=operation,
                          RELEASE_APP_ID="19", RELEASE_APP_SLUG="fixture",
                          RELEASE_INSTALLATION_PERMISSIONS=json.dumps(self.permissions),
                          QUALIFIED_FIXTURE_SHA=self.source, RELEASE_COMPATIBILITY_HOLD="")
        self.native[f"actions/runs/{run}"] = {
            "id": run, "run_attempt": 1, "event": event, "head_branch": "main",
            "display_title": "Native Skill release " + operation,
            "head_sha": main, "actor": self.owner, "triggering_actor": self.owner, "path": path}

        if operation == "reconcile":
            item = self.releases[max(self.releases)]
            self.native[f"actions/runs/{run}"]["display_title"] = (
                f"Native Skill release reconcile {item['id']} {item['tag_name']} "
                f"{item['target_commitish']} 2 302")

    def add_ci(self, number, head):
        run, job = 100 + number, 200 + number
        common = {"head_sha": head, "status": "completed", "conclusion": "success", "run_attempt": 1}
        self.native[f"actions/runs/{run}"] = dict(common, id=run, event="pull_request",
                                                  path=".github/workflows/ci.yml")
        self.native[f"actions/jobs/{job}"] = dict(common, id=job, run_id=run, name=release.CI_CONTEXT,
            steps=[{"name": n, "conclusion": "success"} for n in (
                "Verify revision and check committed diff", "Validate exact release candidate",
                    *release.RELEASE_CI_STEPS)])
        self.native[f"check-runs/{job}"] = dict(common, id=job, name=release.CI_CONTEXT,
                                               app={"slug": "github-actions"})
        self.checks[number] = [{"name": release.CI_CONTEXT, "state": "SUCCESS",
                                "bucket": "pass", "workflow": "CI",
                                "link": release._run_url(self.repository, f"{run}/job/{job}")}]

    def command(self, *args, token="app", **kwargs):
        assert token == "github"
        assert args[:2] == ("pr", "checks")
        return json.dumps(self.checks[int(args[2])])

    def _command_result(self, *args, token, timeout, check):
        assert token == "github"
        assert args == (
            "release", "verify", args[2], "--repo", self.repository, "--format", "json",
        )
        target_sha = self.git.resolve(args[2])
        return subprocess.CompletedProcess(
            ["gh", *args], 0,
            _native_attestation_evidence(
                target_sha, repository=self.repository,
                release_id=self._attestation_release_id, tag=args[2],
            ),
            "",
        )

    def verify_native_attestation(
        self, release_id, tag, target_sha, source_sha, *, retry_availability=False,
        timeout_recovery=None, preparation_pr=None, check_run_id=None,
    ):
        self.attestation_retry_modes.append(retry_availability)
        self.attestation_recovery_modes.append(timeout_recovery)
        self._attestation_release_id = release_id
        return super().verify_native_attestation(
            release_id, tag, target_sha, source_sha,
            retry_availability=retry_availability, timeout_recovery=timeout_recovery,
            preparation_pr=preparation_pr, check_run_id=check_run_id,
        )

    def api(self, path, *, method="GET", body=None, token="app", check=True):
        if self.read_only:
            assert token == "github" and method == "GET", (method, path, token)
        key = path.removeprefix(f"/repos/{self.repository}/").split("?")[0]
        if key in self.native:
            return self.native[key].copy()
        if key == "actions/runs":
            rows = [r for r in self.native.values() if r.get("event") == "release"]
            return {"workflow_runs": rows, "total_count": len(rows)}
        if key == "branches/main":
            return {"commit": {"sha": self.git.resolve("main")}}
        if key == "rulesets":
            return [{"id": 1}]
        if key == "rulesets/1":
            return self.rules.ruleset
        if key == "immutable-releases":
            return {"enabled": self.immutable}
        if key == "actions/permissions/workflow":
            return {"default_workflow_permissions": "read", "can_approve_pull_request_reviews": False}
        if key == "/installation/repositories":
            return {"total_count": 1, "repositories": [{"full_name": self.repository}]}
        if key.startswith("labels/"):
            return {"name": key.split("/")[1]}
        if key.startswith("issues/") and key.endswith("/labels"):
            self.prs[int(key.split("/")[1])]["labels"] = [{"name": body["labels"][0]}]
            return []
        if key.endswith("/pulls") and key.startswith("commits/"):
            return [pr for pr in self.prs.values() if pr.get("merge_commit_sha") == key.split("/")[1]]
        if key.startswith("issues/") and key.endswith("/comments"):
            issue = int(key.split("/")[1])
            if issue in self.issue_comments:
                return [dict(item) for item in self.issue_comments[issue]]
            if issue == 1:
                return [{"id": 7, "user": self.owner,
                         "issue_url": f"https://api.github.com/repos/{self.repository}/issues/1",
                         "created_at": "2026-01-01", "updated_at": "2026-01-01",
                         "body": "Readiness\nAccepted integration: " + json.dumps(self.acceptance) + "\nREADY"}]
            return []
        if key == "pulls":
            if method == "GET":
                return list(self.prs.values())
            assert token == "app"
            head = self.git.resolve(body["head"])
            base = self.git.resolve("main")
            n = len(self.prs) + 1
            self.prs[n] = dict(body, number=n, state="open", user={"login": "fixture[bot]"},
                head={"sha": head, "ref": body["head"], "repo": {"full_name": self.repository}},
                base={"ref": "main", "sha": base}, labels=[])
            integration = self.git.commit_tree(self.git.tree(head), [base, head], "Synthetic PR CI")
            git(self.root, "checkout", "--detach", "-q", integration)
            if body["head"].startswith("skill-release/prepare-"):
                # Opening CI starts before the controller can label its new PR.
                import yaml
                workflow = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())
                guard = next(step["run"] for step in workflow["jobs"]["committed-pr-diff"]["steps"]
                             if step.get("id") == "diff_guard")
                pr = self.prs[n]
                with tempfile.TemporaryDirectory() as directory:
                    output = Path(directory) / "output"
                    env = dict(os.environ, EXPECTED_BASE_SHA=base, EXPECTED_HEAD_SHA=head,
                               EXPECTED_TEST_SHA=integration, PR_AUTHOR=pr["user"]["login"],
                               HEAD_BRANCH=pr["head"]["ref"], BASE_REF=pr["base"]["ref"],
                               HEAD_REPO=pr["head"]["repo"]["full_name"], BASE_REPO=self.repository,
                               EXPECTED_APP_SLUG=os.environ["RELEASE_APP_SLUG"],
                               PR_LABELS=",".join(item["name"] for item in pr["labels"]),
                               GITHUB_OUTPUT=str(output))
                    result = subprocess.run(["bash", "-c", guard], cwd=self.root,
                                            env=env, text=True, capture_output=True)
                    if result.returncode:
                        raise release.ReleaseError(result.stdout + result.stderr)
                    tree_identical = "tree_identical_preparation=true" in output.read_text().splitlines()
                release.validate_candidate(
                    self.git, base, head, self.repository,
                    tree_identical_preparation=tree_identical,
                    head_ref=body["head"],
                )
            self.catalog_ci(base, integration)
            self.add_ci(n, head)
            return self.prs[n].copy()
        if key.startswith("pulls/"):
            pr = self.prs[int(key.split("/")[1])]
            if key.endswith("/merge"):
                head = pr["head"]["sha"]
                base = self.git.resolve("main")
                assert token == "github" and body["sha"] == head and base == pr["base"]["sha"]
                sha = self.git.commit_tree(self.git.tree(head), [base, head], body["commit_message"])
                git(self.root, "update-ref", "refs/heads/main", sha)
                pr.update(state="closed", merged_by=self.actions, merged_at="2026-01-03", merge_commit_sha=sha)
                return {"merged": True, "sha": sha}
            if method == "PATCH":
                pr.update(body)
            return pr.copy()
        if key.endswith("/check-runs"):
            checks = [r for k, r in self.native.items() if k.startswith("check-runs/")
                      and r["head_sha"] == key.split("/")[1]]
            return {"total_count": len(checks), "check_runs": checks}
        if key == "check-runs" and method == "POST":
            assert token == "app"
            number = {release.PUBLICATION_CHECK: 400, "Native Skill catalog publication evidence": 500}.get(
                body["name"], 300) + len(self.prs)
            self.native[f"check-runs/{number}"] = dict(body, id=number, app={"id": 19})
            return self.native[f"check-runs/{number}"]
        if key.startswith("git/ref/tags/"):
            return None
        if key.startswith("commits/refs/tags/"):
            return {"sha": self.git.resolve(key.removeprefix("commits/"))}
        if key.startswith("contents/"):
            return {"content": release.base64.b64encode(self.git.show("main", release.CATALOG))}
        if key == "releases/generate-notes":
            self.notes = body
            return {"name": "Native title", "body": "Native notes"}
        if key == "releases":
            if method == "GET":
                return list(self.releases.values())
            n = len(self.releases) + 1
            self.releases[n] = dict(body, id=n, author=self.actions, assets=[], immutable=False)
            return self.releases[n].copy()
        if key.startswith("releases/tags/"):
            return next(r for r in self.releases.values() if r["tag_name"] == key.split("/")[-1])
        if key.startswith("releases/"):
            n = int(key.split("/")[1])
            if method == "PATCH":
                assert token == "github" and body == {"draft": False}
                self.publish_fixture(n)
            return self.releases[n].copy()
        if key.startswith(("actions/", "check-runs/")):
            if check:
                raise release.ReleaseError("Native evidence unavailable")
            return None
        raise AssertionError((method, key))

    def publish_fixture(self, number):
        item = self.releases[number]
        git(self.root, "tag", item["tag_name"], item["target_commitish"])
        item.update(immutable=True, draft=False, published_at="2026-01-05T00:00:00Z")

    def catalog_ci(self, base, integration):
        controller = release.ReleaseController(self.root, self.repository)
        controller.github = self
        self.read_only = True
        try:
            release.validate_catalog_promotion(self.git, base, integration,
                                               controller.verify_catalog_release, self.repository)
        finally:
            self.read_only = False


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        env = patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("GITHUB_STEP_SUMMARY", None)
        self.root = Path(directory.name)
        self.hub = ControlledGitHub(self.root, release.LEGACY_INVENTORY)
        self.controller = release.ReleaseController(self.root, self.hub.repository)
        self.controller.github = self.hub

    def test_preparation_losing_label_while_checks_run_cannot_merge(self):
        hub = self.hub
        hub.start(44, "draft")
        wait = hub.wait_for_required_checks

        def remove_label(number, required):
            result = wait(number, required)
            hub.prs[number]["labels"] = []
            return result

        with patch.object(hub, "wait_for_required_checks", side_effect=remove_label), \
                patch.object(hub, "merge_pull_request", wraps=hub.merge_pull_request) as merge:
            with self.assertRaisesRegex(release.ReleaseError, "release-administration"):
                self.controller.prepare("1.1.0", None, "draft")
            merge.assert_not_called()
        self.assertEqual(len(hub.releases), 1)

    def test_new_app_checks_can_lag_without_repeating_any_write(self):
        api = self.hub.api
        verify_command = self.hub._command_result
        posts, missed = [], []
        diagnostics = []

        def diagnostic_once(*args, **kwargs):
            if args[:2] == ("release", "verify") and not diagnostics:
                tag = args[2]
                target_sha = self.hub.git.resolve(tag)
                diagnostic = f"no attestations for tag {tag} (sha1:{target_sha})\n"
                diagnostics.append(diagnostic)
                return subprocess.CompletedProcess(["gh", *args], 1, "", diagnostic)
            return verify_command(*args, **kwargs)

        def delayed(path, **kwargs):
            if path.endswith(("/check-runs/302", "/check-runs/402")) and path not in missed:
                missed.append(path)
                raise release.GitHubAPIError("GET", path, kwargs["token"], 404)
            result = api(path, **kwargs)
            if path.endswith("/check-runs") and kwargs.get("method") == "POST":
                posts.append(result["id"])
            if "check-runs?filter=all" in path and len(missed) == 2 and len(posts) == 3:
                if any(row["id"] == 502 for row in result["check_runs"]):
                    missed.append(path)
                    return {"total_count": 0, "check_runs": []}
            return result

        with (patch.object(self.hub, "api", side_effect=delayed),
              patch.object(self.hub, "_command_result", side_effect=diagnostic_once) as native_verify,
              patch.object(release.time, "sleep") as sleep,
              patch.object(self.hub, "publish", wraps=self.hub.publish) as publish,
              contextlib.redirect_stderr(io.StringIO())):
            result = self.controller.prepare("1.1.0", None, "publish")
        self.assertEqual(posts, [302, 402, 502])
        self.assertEqual(len(missed), 3)
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [10, 1])
        self.assertEqual(len(diagnostics), 1)
        self.assertEqual(native_verify.call_count, 4)
        publish.assert_called_once()
        self.assertEqual(result["publication_actor"]["authorization_check"], 402)
        self.assertTrue(self.hub.prs[3]["merged_at"])
        self.assertEqual(self.hub.attestation_retry_modes, [True, False, False])

    def test_attestation_timeout_preserves_release_and_catalog_then_fresh_dispatch_recovers(self):
        hub = self.hub
        now = 100.0
        diagnostic_tag = "v1.1.0"
        catalog_before = (self.root / release.CATALOG).read_bytes()

        def monotonic():
            return now

        def advance(seconds):
            nonlocal now
            now += seconds

        def unavailable(*args, **kwargs):
            tag = args[2]
            target_sha = hub.git.resolve(tag)
            diagnostic = f"no attestations for tag {tag} (sha1:{target_sha})\n"
            return subprocess.CompletedProcess(["gh", *args], 1, "", diagnostic)

        with (patch.object(release.time, "monotonic", side_effect=monotonic),
              patch.object(release.time, "sleep", side_effect=advance),
              patch.object(hub, "publish", wraps=hub.publish) as publish):
            with (patch.object(hub, "_command_result", side_effect=unavailable) as native_calls,
                  contextlib.redirect_stderr(io.StringIO())):
                with self.assertRaisesRegex(
                    release.ReleaseError, "five-minute availability budget",
                ) as raised:
                    self.controller.prepare("1.1.0", None, "publish")

                published = next(item for item in hub.releases.values()
                                 if item.get("tag_name") == diagnostic_tag)
                record = release.parse_release_record(published["body"])
                self.assertFalse(published["draft"])
                self.assertTrue(published["immutable"])
                self.assertIn("fresh Owner-authorized publish dispatch from trusted main", str(raised.exception))
                self.assertIn(f"operation=publish, source_ref={record['source_sha']}", str(raised.exception))
                self.assertIn("version=1.1.0", str(raised.exception))
                self.assertNotIn("operation=reconcile", str(raised.exception))
                self.assertNotIn("no attestations for tag", str(raised.exception))
                self.assertEqual(native_calls.call_count, 30)
                self.assertEqual(now, 400.0)
                self.assertEqual(hub.attestation_retry_modes, [True])
                self.assertEqual((self.root / release.CATALOG).read_bytes(), catalog_before)
                self.assertFalse(any(
                    pr.get("title") == "chore(catalog): promote v1.1.0"
                    for pr in hub.prs.values()
                ))

            hub.start(45, "publish")
            recovered = self.controller.prepare("1.1.0", record["source_sha"], "publish")

        publish.assert_called_once()
        self.assertEqual(recovered["publication_actor"]["route"], "promotion recovery")
        self.assertEqual(hub.attestation_retry_modes, [True, True, False, False])
        self.assertEqual(len([item for item in hub.releases.values()
                              if item.get("tag_name") == diagnostic_tag]), 1)
        self.assertEqual(
            release._catalog_tag(json.loads((self.root / release.CATALOG).read_text())),
            diagnostic_tag,
        )

    def test_historical_merge_uses_existing_closeout_and_final_job(self):
        repo = "danielbyon/development-process"
        merged = "86d150e3ad53506518d3030ddb8dfaacabe8b668"
        base = "3efdb726ebafae838f4043abaf07290235bfafb5"
        head = "afe52af95f9b73bda18307e9d48549e10f05bc17"
        tree = "d5f869cc919f3a965acea0342bcad496fad1aa05"
        git_repo = Mock()
        git_repo.parents.return_value = [base, head]
        git_repo.tree.return_value = tree
        git_repo.is_ancestor.return_value = git_repo.first_parent_contains.return_value = True
        pr = dict(self.hub.prs[1], number=68, merge_commit_sha=merged, head={"sha": head})
        record = {"id": 7653180830, "issue_url": f"https://api.github.com/repos/{repo}/issues/67",
                  "user": self.hub.owner,
                  "body": (ROOT / "tests/fixtures/integration-closeout.md").read_text().rstrip()}
        rows = {f"commits/{merged}/pulls": [pr], "pulls/68": pr, "issues/comments/7653180830": record,
                "actions/runs/48982204430": None, "actions/jobs/150657437587": None,
                "check-runs/150657437587": None}
        api = Mock(repository=repo)
        api.api.side_effect = lambda path, **kw: rows[path.removeprefix(f"/repos/{repo}/")]

        def eligibility():
            with patch("native_skill_release.validate_inventory"), patch(
                    "native_skill_release.declared_inventory",
                    return_value=release.LEGACY_INVENTORY):
                return release._verify_source_eligibility(
                    git_repo, api, merged, release.BASELINE, [release.CI_CONTEXT])

        source, checks = eligibility()
        self.assertEqual(source["acceptance"], "issuecomment-7653180830")
        self.assertEqual(source["checked_tree"], tree)
        self.assertEqual(source["compatibility_reference"], release.HOST_QUALIFICATION)
        evidence_id = source["compatibility_reference_evidence"]
        self.assertEqual(evidence_id, release.HISTORICAL_REFERENCE_EVIDENCE[release.HOST_QUALIFICATION])
        self.assertEqual(
            release.historical_compatibility_record(evidence_id, release.HOST_QUALIFICATION)["revision"],
            release.HOST_QUALIFICATION,
        )
        self.assertEqual(source["substantive_head"], head)
        self.assertEqual(source["substantive_base"], base)
        self.assertTrue(checks[0]["link"].endswith("/48982204430/job/150657437587"))
        for change in ({"body": record["body"].replace("48982204430", "48955760098")},
                       {"issue_url": record["issue_url"] + "0"}, {"user": {"id": 1}}):
            with patch.dict(record, change), self.assertRaisesRegex(release.ReleaseError, "Historical"):
                eligibility()
        rows["actions/jobs/150657437587"] = {"conclusion": "skipped"}
        with self.assertRaisesRegex(release.ReleaseError, "Contradictory"):
            eligibility()

    def test_readiness_must_match_exact_premerge_orchestrator_comment(self):
        hub = self.hub
        pr = hub.prs[1]
        args = (hub.git, hub, pr, pr["base"]["sha"], pr["head"]["sha"], hub.git.tree(hub.source))
        comment, = hub.api("issues/1/comments")
        for change in ({"user": {"id": 1}}, {"issue_url": "elsewhere"}, {"updated_at": "2026-01-03"},
                       {"body": "READY"}, {"body": comment["body"].replace("READY", "BLOCKED")},
                       {"body": comment["body"].replace(pr["head"]["sha"], hub.source)}):
            with patch.object(hub, "api", return_value=[dict(comment, **change)]):
                with self.assertRaises(release.ReleaseError):
                    release._accepted_review(*args)
        with patch.object(hub, "api", return_value=[comment, comment]):
            with self.assertRaisesRegex(release.ReleaseError, "ambiguous"):
                release._accepted_review(*args)
        with patch.object(hub, "api", side_effect=[[{"user": {"id": 1}}] * 100, [comment]]):
            self.assertEqual(release._accepted_review(*args)["checks"], hub.checks[1])
        with patch.dict(pr, merged_by={"id": 1}), self.assertRaisesRegex(release.ReleaseError, "Owner"):
            release._accepted_review(*args)

    def test_catalog_ci_needs_live_authority_even_with_immutable_qualified_release(self):
        hub = self.hub
        result = self.controller.prepare("1.1.0", None, "publish")
        self.assertTrue(hub.releases[2]["immutable"])
        self.assertEqual(result["publication_actor"]["authorization_check"], 402)
        self.assertTrue(hub.prs[3]["merged_at"])
        base, integration = hub.prs[3]["base"]["sha"], hub.git.resolve("HEAD")
        for key, change in (
            ("check-runs/502", None), ("check-runs/502", {"app": {"id": 3}}),
            ("check-runs/502", {"external_id": "wrong"}), ("check-runs/402", None),
            ("check-runs/402", {"conclusion": "failure"}), ("check-runs/402", {"head_sha": base}),
            ("actions/runs/44", {"triggering_actor": {"id": 1}}),
            ("actions/runs/44", {"display_title": "Native Skill release draft"}),
        ):
            with self.subTest(key=key, change=change), patch.dict(hub.native):
                if change is None:
                    del hub.native[key]
                else:
                    hub.native[key] = dict(hub.native[key], **change)
                with self.assertRaisesRegex(release.ReleaseError, "publication|Native evidence|Owner"):
                    hub.catalog_ci(base, integration)
        hub.catalog_ci(base, integration)

    def test_controller_identity_and_preflight_refuse_untrusted_mutation(self):
        hub, controller = self.hub, self.controller
        for variable, value in (("GITHUB_RUN_ID", ""), ("GITHUB_WORKFLOW_REF", "wrong"),
                                ("GITHUB_RUN_ATTEMPT", "2"), ("GITHUB_WORKFLOW_SHA", "stale")):
            with patch.dict(os.environ, {variable: value}), self.assertRaises(release.ReleaseError):
                controller.authorize_dispatch()
        with patch.dict(hub.native["actions/runs/44"], event="push"), self.assertRaises(release.ReleaseError):
            controller.authorize_dispatch()
        for variable in ("GITHUB_REF", "GITHUB_WORKFLOW_SHA", "RELEASE_APP_ID", "RELEASE_APP_SLUG"):
            with patch.dict(os.environ, {variable: ""}), self.assertRaises(release.ReleaseError):
                controller.preflight()
        for path, value in (("branches/main", {}), ("immutable-releases", {"enabled": False}),
                            ("actions/permissions/workflow", {"default_workflow_permissions": "write"})):
            with patch.dict(hub.native, {path: value}), self.assertRaises(release.ReleaseError):
                controller.preflight()
        hub.start(45, "", "workflow_run")
        with patch.dict(os.environ, GITHUB_WORKFLOW_REF="fork/" + os.environ["GITHUB_WORKFLOW_REF"]):
            with self.assertRaises(release.ReleaseError):
                controller.authorize_controller_workflow()
        for field in ("triggering_actor", "actor"):
            with patch.dict(hub.native["actions/runs/45"], {field: {"id": 0}}):
                with self.assertRaises(release.ReleaseError):
                    controller.authorize_controller_workflow()
        self.assertEqual(len(hub.prs), 1)

    def interrupted_v1(self):
        """Create a three-Skill bridge on the original four-suite workflow."""
        import yaml

        hub = self.hub
        path = ".github/workflows/ci.yml"
        workflow = (ROOT / "tests/fixtures/ci-07e4446.yml").read_bytes()
        blob = subprocess.check_output(["git", "hash-object", "--stdin"], input=workflow)
        self.assertEqual(blob.decode().strip(), "6f3e836acd293982806bc4c0e0b4fae2cb46e4df")
        tree = hub.git.write_tree(hub.source, {path: workflow})
        base = hub.git.commit_tree(tree, [hub.source], "Historical production workflow")
        git(self.root, "update-ref", "refs/heads/main", base)
        hub.start(44, "draft")
        with patch.object(hub, "merge_pull_request", side_effect=release.ReleaseError("interruption")):
            with self.assertRaisesRegex(release.ReleaseError, "interruption"):
                self.controller.prepare("1.1.0", hub.source, "draft")
        pr = hub.prs[2]
        record = release.parse_release_record(pr["body"])
        for key in ("source_inventory", "candidate_inventory", "base_inventory", "bridge_inventory",
                    "threat_model_blob", "compatibility_reference", "compatibility_reference_evidence",
                    "compatibility_baseline", "compatibility_baseline_evidence"):
            del record[key]
        start, end = release.RECORD_MARKERS["v1"]
        pr["body"] = "\n\n".join([start, *(f"{k}={v}" for k, v in record.items()), end])
        self.assertEqual(release.parse_versioned_release_record(pr["body"]), ("v1", record))
        steps = yaml.safe_load(workflow)["jobs"]["committed-pr-diff"]["steps"]
        hub.native["actions/jobs/202"]["steps"] = [
            {"name": step["name"], "conclusion": "success"} for step in steps if "name" in step
        ]
        return base

    def test_live_v1_preparation_uses_original_checks_without_weakening_recovery(self):
        self.interrupted_v1()
        hub = self.hub
        hub.start(45, "draft")
        job = hub.native["actions/jobs/202"]
        original = job["steps"]
        self.assertEqual(len([s for s in original if s["name"].startswith("Run ")]), 4)
        for step in original:
            if step["name"].startswith(("Run ", "Enforce ", "Validate exact", "Verify revision")):
                for variant in ([s for s in original if s != step], original + [step],
                                [dict(s, conclusion="skipped") if s == step else s for s in original]):
                    with self.subTest(step=step["name"]), patch.dict(job, steps=variant), \
                            self.assertRaisesRegex(release.ReleaseError, "validation step did not pass"):
                        release._ci_evidence(hub, hub.checks[2], [release.CI_CONTEXT],
                                             hub.prs[2]["head"]["sha"], retained=False,
                                             candidate=True, workflow_blob=release.V1_CI)
        with patch.dict(job, steps=[s for s in original if "primary-main" not in s["name"]]):
            with self.assertRaisesRegex(release.ReleaseError, "validation step did not pass"):
                self.controller.prepare("1.1.0", hub.source, "draft")
        self.assertEqual(hub.prs[2]["state"], "open")
        draft = self.controller.prepare("1.1.0", hub.source, "draft")
        self.assertTrue(draft["draft"])
        self.assertTrue(hub.prs[2]["merged_at"])
        self.assertEqual(len(hub.prs), 2)

    def test_live_v1_preparation_with_stale_base_gets_a_new_bridge(self):
        hub = self.hub
        base = self.interrupted_v1()
        tree = hub.git.write_tree(base, {".github/workflows/ci.yml": (ROOT / ".github/workflows/ci.yml").read_bytes()})
        latest = hub.git.commit_tree(tree, [base], "Current production workflow")
        git(self.root, "update-ref", "refs/heads/main", latest)
        hub.start(45, "draft")
        self.assertTrue(self.controller.prepare("1.1.0", hub.source, "draft")["draft"])
        self.assertEqual(hub.prs[2]["state"], "closed")
        self.assertFalse(hub.prs[2].get("merged_at"))
        self.assertEqual(hub.prs[3]["base"]["sha"], latest)
        self.assertTrue(hub.prs[3]["merged_at"])

    def test_open_preparation_resumes_only_after_rechecking_evidence(self):
        hub = self.hub
        hub.start(44, "draft")
        with patch.object(hub, "merge_pull_request", side_effect=release.ReleaseError("interruption")):
            with self.assertRaisesRegex(release.ReleaseError, "interruption"):
                self.controller.prepare("1.1.0", "main", "draft")
        self.assertEqual(hub.prs[2]["state"], "open")
        hub.start(45, "draft")
        for change in ({"user": hub.owner}, {"body": "untrusted"},
                       {"head": dict(hub.prs[2]["head"], sha=hub.source)}):
            with patch.dict(hub.prs[2], change), self.assertRaises(release.ReleaseError):
                self.controller.prepare("1.1.0", hub.source, "draft")
        with patch.dict(hub.prs, {3: hub.prs[2]}), self.assertRaisesRegex(release.ReleaseError, "Multiple"):
            self.controller.prepare("1.1.0", hub.source, "draft")
        hub.prs[2]["labels"] = []
        draft = self.controller.prepare("1.1.0", hub.source, "draft")
        self.assertTrue(hub.prs[2]["merged_at"])
        hub.start(46, "draft")
        self.assertEqual(self.controller.prepare("1.1.0", hub.source, "draft")["id"], draft["id"])
        with self.assertRaisesRegex(release.ReleaseError, "different source"):
            self.controller.prepare("1.1.0", None, "draft")
        self.assertEqual(len(hub.prs), 2)

    def test_superseded_writer_mutation_blocks_preparation_resume(self):
        hub = self.hub
        hub.start(44, "draft")
        with patch.object(
                hub, "merge_pull_request",
                side_effect=release.ReleaseError("interruption")):
            self.assertRaisesRegex(
                release.ReleaseError, "interruption",
                self.controller.prepare, "1.1.0", "main", "draft",
            )
        preparation_pr = hub.prs[2]
        self.assertEqual(preparation_pr["state"], "open")
        original_head = preparation_pr["head"]["sha"]
        stale_head = hub.git.commit_tree(
            hub.git.write_tree(original_head, {"stale-writer.txt": b"mutated\n"}),
            [original_head], "Stale writer mutation",
        )
        preparation_pr["head"]["sha"] = stale_head
        hub.start(45, "draft")
        with patch.object(hub, "merge_pull_request") as merge_pull_request:
            with self.assertRaisesRegex(
                    release.ReleaseError,
                    "Interrupted preparation PR does not have complete verifiable evidence"):
                self.controller.prepare("1.1.0", hub.source, "draft")
            merge_pull_request.assert_not_called()
        self.assertFalse(preparation_pr.get("merged_at"))
        self.assertFalse(any(
            item.get("tag_name") == "v1.1.0" for item in hub.releases.values()
        ))

    def test_publish_after_protected_base_race_and_recover_open_catalog(self):
        hub = self.hub
        wait = hub.wait_for_required_checks

        def race(number, required):
            if number == 2:
                tree = hub.git.write_tree(hub.source, {"concurrent": b"later"})
                later = hub.git.commit_tree(tree, [hub.source], "Concurrent work")
                git(self.root, "update-ref", "refs/heads/main", later)
                raise release.ReleaseError("stale base")
            if number == 4:
                raise release.ReleaseError("stopped after catalog opened")
            return wait(number, required)

        with patch.object(hub, "wait_for_required_checks", side_effect=race):
            with self.assertRaisesRegex(release.ReleaseError, "stopped after catalog"):
                self.controller.prepare("1.1.0", None, "publish")
        self.assertEqual(hub.prs[2]["state"], "closed")
        self.assertTrue(hub.prs[3]["merged_at"])
        self.assertEqual(hub.prs[4]["state"], "open")
        hub.start(45, "publish")
        with patch.object(hub, "publish", side_effect=AssertionError("Republished")):
            self.controller.prepare("1.1.0", hub.source, "publish")
        self.assertTrue(hub.prs[4]["merged_at"])
        self.assertEqual(len(hub.prs), 4)
        self.assertNotIn("concurrent", git(self.root, "ls-tree", "-r", "v1.1.0"))

    def test_cli_requires_repository_and_reports_failed_authority(self):
        hub = self.hub
        args = ["validate-catalog-promotion", "--base-sha", hub.source,
                "--integration-sha", hub.source]
        with patch("sys.stderr"), patch.object(Path, "cwd", return_value=hub.root):
            with patch.dict(os.environ, GITHUB_REPOSITORY=""):
                self.assertEqual(release.main(args), 1)
                self.assertEqual(release.main(["published-event", "--source-run-id", "1"]), 2)
            self.assertEqual(release.main(args), 0)
            self.assertEqual(release.main(args[:-1] + ["missing"]), 1)
            with patch.object(release, "ReleaseController", return_value=self.controller):
                self.assertEqual(release.main(["published-event", "--source-run-id", "1"]), 1)
                self.assertEqual(release.main(["reconcile", "--release-id", "2", "--tag", "v1.1.0",
                                               "--target-sha", hub.source, "--preparation-pr", "2",
                                               "--check-run-id", "302"]), 1)
                self.assertEqual(release.main(["prepare", "--version", "1.0.0", "--operation", "draft"]), 1)
                hub.start(44, "draft")
                self.assertEqual(release.main(["prepare", "--version", "1.1.0", "--operation", "draft"]), 0)
                self.assertTrue(hub.releases[2]["draft"])
                self.assertEqual(release.main(["validate-candidate", "--base-sha", hub.source,
                                               "--bridge", hub.prs[2]["head"]["sha"]]), 0)

    def test_transport_and_app_credentials_fail_closed(self):
        runner = Mock()
        client = release.GitHub(self.hub.repository, runner)
        with patch.dict(os.environ, APP_TOKEN="", GITHUB_TOKEN=""):
            with self.assertRaises(release.ReleaseError):
                client.api("/installation/repositories")
            with self.assertRaises(release.ReleaseError):
                client.verify_native_attestation(1, "v1.0.0", "a" * 40, "b" * 40)
            runner.run.assert_not_called()
        with patch.dict(os.environ, APP_TOKEN="app-test", GITHUB_TOKEN="job-test"):
            for response in ("", "invalid", "[]"):
                runner.run.return_value = subprocess.CompletedProcess([], 0, response, "")
                with self.assertRaises(release.ReleaseError):
                    client.release(1)
                self.assertEqual(runner.run.call_args.kwargs["env"]["GH_TOKEN"], "job-test")
            with self.assertRaises(release.ReleaseError):
                client.verify_native_attestation(1, "v1.0.0", "a" * 40, "b" * 40)
            runner.run.return_value = subprocess.CompletedProcess([], 0, "null", "")
            for call in (client.rulesets, client.list_releases, client.list_pull_requests,
                         lambda: client.resolve_tag("v1.0.0"),
                         lambda: client.create_pull_request("title", "body", "branch"),
                         lambda: client.update_pull_request_body(1, "body"),
                         lambda: client.merge_pull_request(1, self.hub.source, "evidence"),
                         lambda: client.release_by_tag("v1.0.0")):
                with self.assertRaises(release.ReleaseError):
                    call()
            with self.assertRaises(release.ReleaseError):
                client.generate_draft("v1.1.0", self.hub.source, None, "record", self.fail)
            self.assertEqual(runner.run.call_args.kwargs["env"]["GH_TOKEN"], "job-test")
            client.api("/installation/repositories")
            self.assertEqual(runner.run.call_args.kwargs["env"]["GH_TOKEN"], "app-test")
        for permissions in ({"checks": "read"}, {"contents": "write"}):
            with patch.dict(os.environ, RELEASE_INSTALLATION_PERMISSIONS=json.dumps(
                    {**self.hub.permissions, **permissions})), self.assertRaises(release.ReleaseError):
                self.hub.app_permissions()

    def test_relay_missing_ambiguous_or_not_owner(self):
        hub = self.hub
        data = {"id": 55, "head_sha": hub.source, "event": "release", "head_branch": "v1.1.0",
                "path": ".github/workflows/release-event-relay.yml", "run_attempt": 1,
                "display_title": "release-id=2 tag=v1.1.0", "head_repository": {"full_name": hub.repository},
                "actor": hub.owner, "triggering_actor": hub.owner}
        hub.native["actions/runs/55"] = data
        for change in ({"actor": {"id": 1}}, {"triggering_actor": {"id": 1}},
                       {"run_attempt": 2}, {"display_title": "other"}):
            with patch.dict(data, change), self.assertRaises(release.ReleaseError):
                self.controller._relay(2, "v1.1.0", hub.source)
        with patch.dict(hub.native, {"actions/runs/56": dict(data, id=56)}):
            with self.assertRaisesRegex(release.ReleaseError, "Conflicting"):
                self.controller._relay(2, "v1.1.0", hub.source)
        with patch.dict(hub.native, {"actions/runs": {"total_count": 1, "workflow_runs": []}}):
            with self.assertRaisesRegex(release.ReleaseError, "Incomplete"):
                self.controller._relay(2, "v1.1.0", hub.source)

    def test_rollback_is_blocked_after_publication_and_retry_is_idempotent(self):
        hub = self.hub
        os.environ["GITHUB_STEP_SUMMARY"] = str(self.root / "result")
        self.controller.prepare("1.1.0", None, "publish")
        hub.start(45, "publish")
        self.controller.prepare("1.1.0", hub.source, "publish")
        self.assertIn("already promoted", (self.root / "result").read_text())
        with self.assertRaisesRegex(release.ReleaseError, "original full source"):
            self.controller.prepare("1.1.0", None, "publish")
        hub.start(46, "publish")
        self.controller.prepare("1.2.0", hub.source, "publish")
        self.assertTrue(hub.releases[3]["immutable"])
        self.assertIn("BLOCKED", (self.root / "result").read_text())
        self.assertEqual(release._catalog_tag(release._load_catalog(hub.git, "main")), "v1.1.0")
        self.assertEqual(len(hub.prs), 4)

    def test_sandbox_first_catalog_entry_must_match_the_approved_source(self):
        hub = self.hub
        self.controller.repository = release.SANDBOX
        catalog = release._load_catalog(hub.git, hub.source)
        catalog["plugins"] = []

        def with_catalog(value):
            return hub.git.write_tree(hub.source, {release.CATALOG: json.dumps(value).encode()})

        os.environ["QUALIFIED_FIXTURE_SHA"] = with_catalog(catalog)
        first = release.catalog_with_release(catalog, release.SANDBOX,
                                             release.Version.parse("1.1.0"), "v1.1.0")
        self.assertEqual(self.controller._compatibility({"compatibility": "reuse"}, with_catalog(first)),
                         release.COMPATIBILITY_DISPOSITION)
        first["plugins"][0]["source"]["url"] = "wrong"
        with self.assertRaisesRegex(release.ReleaseError, "Host integration"):
            self.controller._compatibility({"compatibility": "reuse"}, with_catalog(first))

    def test_source_and_candidate_metadata_fail_closed_before_integration(self):
        hub, controller = self.hub, self.controller
        self.assertEqual(controller.resolve_source("refs/heads/main", hub.source), hub.source)
        with self.assertRaises(release.ReleaseError):
            controller.resolve_source("invalid branch", hub.source)
        with self.assertRaises(release.ReleaseError):
            controller.prepare("1.1.0", None, "unknown")
        with self.assertRaises(release.ReleaseError):
            controller.prepare("1.1.0", hub.prs[1]["head"]["sha"], "publish")
        inventory = release.declared_inventory(hub.git, hub.source)
        paths = release.metadata_paths(inventory)
        manifest, skill, *_ = paths
        files = {p: hub.git.show(hub.source, p) for p in paths}
        version = release.Version.parse("1.1.0")
        updated = release.update_package_metadata(files, version, hub.repository, inventory)
        self.assertEqual(set(updated), set(paths))
        self.assertEqual(len(updated), 4)
        for change, reason in (
            ({}, "Source is missing .*plugin.json"),
            ({manifest: b"[]"}, "Plugin manifest must be a JSON object"),
            ({manifest: b"invalid"}, "Plugin manifest is not valid JSON"),
            ({manifest: b"{}"}, "Plugin manifest identity or version is invalid"),
            ({manifest: files[manifest]}, "Source is missing .*SKILL.md"),
            ({**files, skill: b" " * 1000001}, "Skill source is too large"),
            ({**files, skill: b"missing"}, "Expected one active SemVer declaration"),
        ):
            with self.subTest(reason=reason), self.assertRaisesRegex(release.ReleaseError, reason):
                release.update_package_metadata(change, version, hub.repository, inventory)
        for item in (None, {}, {"ref": 2}):
            with self.assertRaises(release.ReleaseError):
                release._catalog_tag({"plugins": [{"name": "development-process", "source": item}]})
        for plugins in (None, [{"name": "development-process"}] * 2):
            with self.assertRaises(release.ReleaseError):
                release._catalog_tag({"plugins": plugins})

    def test_ci_identity_and_retained_publication_conflicts(self):
        hub = self.hub
        head = hub.prs[1]["head"]["sha"]
        for change in ({"link": "https://github.com/other/actions/runs/101/job/201"},
                       {"workflow": "other"}):
            with patch.dict(hub.checks[1][0], change), self.assertRaises(release.ReleaseError):
                release._ci_evidence(hub, hub.checks[1], [release.CI_CONTEXT], head, retained=True)
        for path, change in (("actions/jobs/201", {"run_attempt": 2}),
                             ("check-runs/201", {"app": {"slug": "other"}})):
            with patch.dict(hub.native[path], change), self.assertRaises(release.ReleaseError):
                release._ci_evidence(hub, hub.checks[1], [release.CI_CONTEXT], head, retained=True)
        actor = {"route": "promotion recovery", "id": release.OWNER_ID,
                 "triggering_actor_id": release.OWNER_ID, "run_attempt": 1, "prior_relay": None,
                 "original_authorization": None}
        for change in ({"id": 1}, {"route": "unknown"}, {},
                       {"prior_relay": 55, "original_authorization": {"run_id": 3}}):
            with self.assertRaises(release.ReleaseError):
                release._publication_evidence(hub, {"publication": dict(actor, **change)})

    def test_recovered_preparation_cannot_redirect_native_publication(self):
        hub = self.hub
        hub.start(44, "draft")
        with patch.object(hub, "generate_draft", side_effect=release.ReleaseError("interrupted")):
            with self.assertRaisesRegex(release.ReleaseError, "interrupted"):
                self.controller.prepare("1.1.0", None, "draft")
        hub.start(45, "draft")
        with self.assertRaisesRegex(release.ReleaseError, "different source"):
            self.controller.prepare("1.1.0", None, "draft")
        draft = self.controller.prepare("1.1.0", hub.source, "draft")
        record = release.parse_release_record(draft["body"])
        for pr, check, required, options in ((2, 0, [], {}), (2, 302, ["other"], {}),
                                            (2, 302, [], {"require_merged": False}),
                                            (2, 302, [], {"require_merged": False,
                                                          "allow_durable_evidence": True})):
            self.assertFalse(self.controller._verify_preparation_record(record, pr, check, required, **options))
        with patch.dict(hub.prs[2], merged_by=hub.owner):
            self.assertFalse(self.controller._verify_preparation_record(record, 2, 302, []))
        hub.publish_fixture(2)
        args = (2, "v1.1.0", record["candidate_sha"])
        for change in ({"expected_check_run": 999}, {"expected_preparation_pr": 3}):
            with self.assertRaises(release.ReleaseError):
                self.controller.verify_published(*args, **change)
        with patch.dict(hub.releases[2], assets=["unexpected"]), self.assertRaises(release.ReleaseError):
            self.controller.verify_published(*args)
        with patch.object(hub, "verify_native_attestation", return_value=""):
            with self.assertRaises(release.ReleaseError):
                self.controller.verify_published(*args)
        with patch.dict(hub.releases[2], body="Owner"), patch.dict(hub.prs, {3: hub.prs[2]}):
            with self.assertRaisesRegex(release.ReleaseError, "unique"):
                self.controller.verify_published(*args)
        hub.start(46, "publish")
        with self.assertRaisesRegex(release.ReleaseError, "original publication authorization"):
            self.controller.prepare("1.1.0", hub.source, "publish")

    def test_automated_historical_release_and_next_promotion_merge_as_source(self):
        hub = self.hub
        new_tree = hub.git.write_tree(hub.source, {"later.txt": b"not released\n"})
        later = hub.git.commit_tree(new_tree, [hub.source], "Later work")
        git(self.root, "update-ref", "refs/heads/main", later)
        hub.start(45, "publish")
        first = self.controller.prepare("1.1.0", hub.source, "publish")
        self.assertEqual(hub.notes["previous_tag_name"], "v1.0.0")
        self.assertEqual(first["preparation_record"]["source_sha"], hub.source)
        self.assertNotIn("later.txt", git(self.root, "ls-tree", "-r", "v1.1.0"))
        self.assertIn("later.txt", git(self.root, "ls-tree", "-r", "main"))
        self.assertEqual(release._catalog_tag(release._load_catalog(hub.git, "main")), "v1.1.0")

    def test_candidate_ci_rejects_historical_package_damage_hidden_by_current_main(self):
        hub = self.hub
        source = hub.source
        repository = hub.git
        broken = repository.write_tree(source, {
            f"{release.PACKAGE}/skills/development-review/agents/openai.yaml":
            b'interface: {short_description: ""}\n'})
        historical = repository.commit_tree(broken, [source], "Bad historical discovery metadata")
        base = repository.commit_tree(repository.tree(source), [historical], "Restored discovery")
        prepared = release.prepare_revisions(repository, historical, base, "1.2.0", hub.repository)
        git(self.root, "checkout", "--detach", "-q", prepared.bridge_sha)
        with self.assertRaisesRegex(release.ReleaseError, "Invalid candidate Skill"):
            release.validate_candidate(repository, base, prepared.bridge_sha, hub.repository)

    def test_sandbox_context_rejects_placeholder_and_accepts_real_candidate_ci(self):
        hub = self.hub
        hub.repository = release.SANDBOX
        context = "qualification-required-ci"
        hub.native["actions/runs/101"]["path"] = ".github/workflows/qualification-ci.yml"
        for path in ("actions/jobs/201", "check-runs/201"):
            hub.native[path]["name"] = context
        checks = [{"name": context, "workflow": "Qualification CI", "bucket": "pass",
                   "state": "SUCCESS", "link": release._run_url(hub.repository, "101/job/201")}]
        head = hub.prs[1]["head"]["sha"]
        with patch.dict(hub.native["actions/jobs/201"], steps=[
                {"name": "Record the App-created PR check", "conclusion": "success"}]):
            with self.assertRaisesRegex(release.ReleaseError, "candidate validation"):
                release._ci_evidence(hub, checks, [context], head, retained=False, candidate=True)
        # Pinned qualification-ci.yml at 6e0c9de uses synthetic distribution validation.
        names = ("Verify revision and check committed diff", "Validate exact release candidate",
                 "Enforce forward-only release catalog promotions", "Validate synthetic distribution")
        original = [{"name": name, "conclusion": "success"} for name in names]
        job = hub.native["actions/jobs/201"]
        for retained in (True, False):
            def verify():
                release._ci_evidence(hub, checks, [context], head, retained=retained,
                                     candidate=True)

            with patch.dict(job, steps=original):
                verify()
            for step in original:
                for variant in ([s for s in original if s != step], original + [step],
                                [dict(s, conclusion="skipped") if s == step else s for s in original]):
                    with self.subTest(step=step["name"], retained=retained), patch.dict(job, steps=variant), \
                            self.assertRaisesRegex(release.ReleaseError, "validation step did not pass"):
                        verify()

    def test_focus_requires_all_affected_host_paths(self):
        hub = self.hub
        changed = hub.git.write_tree(hub.source, {
            f"{release.PACKAGE}/skills/delegation-executor/agents/openai.yaml": b"changed"})
        evidence = {"compatibility": "focused-pass:issuecomment-42", "substantive_tree": changed}
        result = {"id": 42, "user": hub.owner,
                  "issue_url": f"https://api.github.com/repos/{hub.repository}/issues/59",
                  "body": f"Compatibility PASS {changed} Codex\nChecked discovery"}
        hub.native["issues/comments/42"] = result
        with self.assertRaisesRegex(release.ReleaseError, "affected paths"):
            self.controller._compatibility(evidence, changed)
        result["body"] = f"Compatibility PASS {changed} ChatGPT Workspace and Codex\nChecked both"
        self.assertEqual(self.controller._compatibility(evidence, changed), evidence["compatibility"])
        evidence.update(affected_hosts=["Codex"], substantive_tree=hub.git.tree(hub.source))
        result["body"] = f"Compatibility PASS {evidence['substantive_tree']} Codex\nChecked refresh"
        self.assertEqual(self.controller._compatibility(evidence, hub.source), evidence["compatibility"])

    def test_catalog_recovery_rejects_stale_parent_extra_parent_and_equivalent_bytes(self):
        hub = self.hub
        version = release.Version.parse("1.1.0")
        base = hub.source
        expected = release.catalog_with_release(release._load_catalog(hub.git, base),
                                                hub.repository, version, "v1.1.0")
        tree = self.controller._catalog_tree(base, expected)
        altered = hub.git.write_tree(base, {release.CATALOG: json.dumps(expected).encode()})
        branch = "skill-release/catalog-v1.1.0-44"
        record = {"version": "v1.1.0", "candidate_sha": "a", "candidate_tree": "b",
                  "source_sha": "c", "source_tree": "d"}
        pr = {"number": 5, "state": "open", "title": "chore(catalog): promote v1.1.0",
              "user": {"login": "fixture[bot]"}, "base": {"sha": base},
              "labels": [{"name": "catalog-promotion"}],
              "body": "Release: `v1.1.0` (ID `2`) Target candidate: `a` / tree `b` Selected source: `c` / tree `d`"}
        hub.prs[5] = pr
        for change in ({"user": hub.owner}, {"body": "different"}, {"head": {"ref": "fork"}}):
            with patch.dict(pr, change), self.assertRaises(release.ReleaseError):
                self.controller._find_catalog_pr(version, {"id": 2}, record, base, expected)
        with patch.dict(hub.prs, {6: pr}), self.assertRaisesRegex(release.ReleaseError, "Multiple"):
            self.controller._find_catalog_pr(version, {"id": 2}, record, base, expected)
        old = hub.git.parents(base)[0]
        with patch.dict(pr, base={"sha": old}, labels=[]):
            self.assertIsNone(self.controller._find_catalog_pr(version, {"id": 2}, record, base, expected))
            self.assertEqual(pr["state"], "closed")
        for content, parents in ((tree, [old]), (tree, [base, old]), (altered, [base])):
            head = hub.git.commit_tree(content, parents, "Unexpected recovery head")
            git(self.root, "update-ref", f"refs/heads/{branch}", head)
            pr["head"] = {"ref": branch, "sha": head, "repo": {"full_name": hub.repository}}
            with self.assertRaisesRegex(release.ReleaseError, "unexpected parents"):
                self.controller._find_catalog_pr(version, {"id": 2}, record, base, expected)

    def test_deferred_documentation_does_not_invalidate_supported_integrations(self):
        hub = self.hub
        guide = "docs/skill-releases.md"
        original = hub.git.show(hub.source, guide)
        for section in (b"### Claude Code", b"### Grok Build"):
            updated = original.replace(section, section + b"\nChanged deferred instructions")
            self.assertNotEqual(updated, original)
            sha = hub.git.write_tree(hub.source, {guide: updated})
            self.assertEqual(self.controller._compatibility({"compatibility": "reuse"}, sha),
                             release.COMPATIBILITY_DISPOSITION)
        updated = original.replace(b"### Owner-controlled migration", b"### Owner-controlled migration changed")
        with self.assertRaisesRegex(release.ReleaseError, "Host integration"):
            self.controller._compatibility({"compatibility": "reuse"}, hub.git.write_tree(
                hub.source, {guide: updated}))

    def test_recovery_inspects_prior_relay_even_when_recovery_dispatch_expired(self):
        hub = self.hub
        data = {"publication": {"route": "promotion recovery", "prior_relay": 55,
                                "original_authorization": None, "run_attempt": 1,
                                "id": 327737, "triggering_actor_id": 327737, "run_id": "56"},
                "release_id": 2, "target": hub.source, "tag": "v1.1.0"}
        release._publication_evidence(hub, data)
        hub.native["actions/runs/55"] = {"id": 55, "run_attempt": 1, "actor": hub.owner,
                                       "triggering_actor": {"id": 0}}
        with self.assertRaises(release.ReleaseError):
            release._publication_evidence(hub, data)

    def test_interrupted_later_publish_dispatch_recovers_with_separate_authority(self):
        hub = self.hub
        hub.start(42, "draft")
        self.controller.prepare("1.1.0", None, "draft")
        hub.start(43, "publish")
        with patch.object(self.controller, "promote", side_effect=release.ReleaseError("interrupted")):
            with self.assertRaisesRegex(release.ReleaseError, "interrupted"):
                self.controller.prepare("1.1.0", hub.source, "publish")
        hub.start(45, "publish")
        with patch.object(hub, "publish", side_effect=AssertionError("Must not republish")):
            result = self.controller.prepare("1.1.0", hub.source, "publish")
        actor = result["publication_actor"]
        self.assertEqual(actor["original_authorization"]["run_id"], "43")
        self.assertEqual(result["preparation_record"]["operation"], "draft")
        data = {"publication": actor, "release_id": 2, "target": result["resolved_target_sha"],
                "tag": "v1.1.0"}
        del hub.native["actions/runs/45"]
        with patch.dict(hub.native["actions/runs/43"], display_title="Native Skill release draft"):
            with self.assertRaisesRegex(release.ReleaseError, "controller identity"):
                release._publication_evidence(hub, data)
        del hub.native["actions/runs/43"]
        with patch.dict(hub.native["check-runs/402"], conclusion="failure"):
            with self.assertRaisesRegex(release.ReleaseError, "App publication"):
                release._publication_evidence(hub, data)
        del hub.native["check-runs/402"]
        release._publication_evidence(hub, data)

    def test_interrupted_automated_promotion_resumes_without_d17_or_republication(self):
        hub = self.hub
        with patch.object(self.controller, "promote", side_effect=release.ReleaseError("interrupted")):
            with self.assertRaisesRegex(release.ReleaseError, "interrupted"):
                self.controller.prepare("1.1.0", None, "publish")
        hub.start(45, "publish")
        with patch.object(hub, "publish", side_effect=AssertionError("Must not republish")):
            result = self.controller.prepare("1.1.0", hub.source, "publish")
        self.assertEqual(result["publication_actor"]["route"], "promotion recovery")
        self.assertEqual(release._catalog_tag(release._load_catalog(hub.git, "main")), "v1.1.0")

    def test_consecutive_release_uses_actual_catalog_merge_as_source(self):
        hub = self.hub
        self.controller.prepare("1.1.0", None, "publish")
        main = hub.git.resolve("main")
        self.assertEqual(main, hub.prs[3]["merge_commit_sha"])
        hub.start(45, "publish")
        second = self.controller.prepare("1.2.0", None, "publish")
        self.assertEqual(second["preparation_record"]["source_sha"], main)
        self.assertEqual(hub.notes["previous_tag_name"], "v1.1.0")
        self.assertEqual(release._catalog_tag(release._load_catalog(hub.git, "main")), "v1.2.0")

    def test_manual_draft_d17_retention_and_surviving_native_conflicts(self):
        hub = self.hub
        later = hub.git.commit_tree(hub.git.tree(hub.source), [hub.source], "Later main")
        git(self.root, "update-ref", "refs/heads/main", later)
        hub.start(44, "draft")
        draft = self.controller.prepare("1.1.0", hub.source, "draft")
        self.assertTrue(draft["draft"])
        self.assertFalse(draft["immutable"])
        self.assertEqual(release._catalog_tag(release._load_catalog(hub.git, "main")), "v1.0.0")
        hub.publish_fixture(2)
        hub.start(46, "reconcile")
        for key, field in (("actions/runs/44", "head_sha"), ("actions/jobs/201", "conclusion"),
                           ("actions/runs/102", "event"), ("check-runs/302", "head_sha"),
                           ("check-runs/202", "conclusion")):
            with self.subTest(record=key), patch.dict(hub.native[key], {field: "conflict"}):
                with self.assertRaises(release.ReleaseError):
                    self.controller.verify_catalog_release("v1.1.0", draft["target_commitish"])
        hub.native = {"actions/runs/46": hub.native["actions/runs/46"]}
        args = (2, "v1.1.0", draft["target_commitish"], 2, 302)

        now = 100.0

        def monotonic():
            return now

        def advance(seconds):
            nonlocal now
            now += seconds

        def unavailable(*command, **kwargs):
            target_sha = hub.git.resolve(command[2])
            diagnostic = f"no attestations for tag {command[2]} (sha1:{target_sha})\n"
            return subprocess.CompletedProcess(["gh", *command], 1, "", diagnostic)

        catalog_before = (self.root / release.CATALOG).read_bytes()
        with (patch.object(release.time, "monotonic", side_effect=monotonic),
              patch.object(release.time, "sleep", side_effect=advance),
              patch.object(hub, "_command_result", side_effect=unavailable) as native_calls,
              patch.object(hub, "publish", side_effect=AssertionError("Must not republish")),
              contextlib.redirect_stderr(io.StringIO())):
            with self.assertRaisesRegex(
                release.ReleaseError, "five-minute availability budget",
            ) as raised:
                self.controller.reconcile_published(*args)

        message = str(raised.exception)
        self.assertIn("fresh Owner-authorized D17 reconcile dispatch from trusted main", message)
        self.assertIn(
            f"operation=reconcile, release_id=2, tag=v1.1.0, target_sha={draft['target_commitish']}, "
            "preparation_pr=2, check_run_id=302",
            message,
        )
        self.assertNotIn("operation=publish", message)
        self.assertEqual(native_calls.call_count, 30)
        self.assertEqual(now, 400.0)
        self.assertEqual(hub.attestation_retry_modes[-1:], [True])
        self.assertFalse(hub.releases[2]["draft"])
        self.assertTrue(hub.releases[2]["immutable"])
        self.assertEqual((self.root / release.CATALOG).read_bytes(), catalog_before)
        self.assertFalse(any(pr.get("title") == "chore(catalog): promote v1.1.0"
                             for pr in hub.prs.values()))

        hub.start(47, "reconcile")
        with patch.object(hub, "merge_pull_request", side_effect=release.ReleaseError("interrupted")):
            with self.assertRaisesRegex(release.ReleaseError, "interrupted"):
                self.controller.reconcile_published(*args)
        self.assertEqual(hub.prs[3]["state"], "open")
        original_head = hub.prs[3]["head"]["sha"]
        hub.start(48, "reconcile")
        for number in (47, 48):
            with patch.dict(hub.native[f"actions/runs/{number}"], display_title="wrong preparation"):
                with self.assertRaisesRegex(release.ReleaseError, "controller identity"):
                    self.controller.reconcile_published(*args)
        self.assertEqual(hub.prs[3]["state"], "open")
        result = self.controller.reconcile_published(*args)
        self.assertEqual(result["promotion"], "PASS")
        self.assertEqual(hub.attestation_retry_modes[-2:], [True, False])
        self.assertEqual(len(hub.prs), 3)
        sealed = json.loads(hub.prs[3]["body"].split(release.PROMOTION_MARKER)[-1])
        self.assertEqual(sealed["head"], original_head)
        self.assertEqual(sealed["catalog_dispatch"]["run_id"], "47")
        self.assertEqual(sealed["publication"]["run_id"], "48")
        with patch.dict(sealed["catalog_dispatch"], preparation_check=999):
            with self.assertRaisesRegex(release.ReleaseError, "recovery conflicts"):
                release._publication_evidence(hub, sealed)
        run = hub.native["actions/runs/47"]
        with patch.dict(hub.native):
            del hub.native["actions/runs/48"]
            with patch.dict(run, triggering_actor={"id": 1}), self.assertRaises(release.ReleaseError):
                release._publication_evidence(hub, sealed)
        del hub.native["actions/runs/47"]
        release._publication_evidence(hub, sealed)
        for change in ({"display_title": run["display_title"] + "0"}, {"run_attempt": 2},
                       {"actor": {"id": 1}}, {"triggering_actor": {"id": 1}}):
            with patch.dict(run, change), self.assertRaises(release.ReleaseError):
                hub.catalog_ci(hub.prs[3]["base"]["sha"], hub.git.resolve("HEAD"))

    def test_owner_direct_ui_with_native_notes_and_no_controller_record_in_body(self):
        hub = self.hub
        hub.start(44, "draft")
        api = hub.api

        def interrupt(path, **kwargs):
            if path.endswith("/releases") and kwargs.get("method") == "POST":
                raise release.ReleaseError("Stopped before draft creation")
            return api(path, **kwargs)

        with patch.object(hub, "api", side_effect=interrupt):
            with self.assertRaisesRegex(release.ReleaseError, "Stopped before draft"):
                self.controller.prepare("1.1.0", None, "draft")
        self.assertEqual(list(hub.releases), [1])
        self.assertTrue(hub.prs[2]["merged_at"])
        record = release.parse_release_record(hub.prs[2]["body"])
        check = hub.native["check-runs/" + record["preparation_check_run"]]
        self.assertIn("4 source metadata files and 4 protected-base metadata files",
                      check["output"]["summary"])
        draft = {"id": 9, "tag_name": "v1.1.0", "target_commitish": record["candidate_sha"],
                 "author": hub.owner, "assets": [], "draft": True, "immutable": False,
                 "prerelease": False, "name": "Owner release", "body": "Owner notes"}
        hub.releases[9] = draft
        hub.publish_fixture(9)
        hub.start(47, "", "workflow_run")
        hub.native["actions/runs/46"] = {
            "id": 46, "event": "release", "conclusion": "success", "run_attempt": 1,
            "path": ".github/workflows/release-event-relay.yml", "actor": hub.owner,
            "triggering_actor": hub.owner, "head_branch": "v1.1.0", "head_sha": draft["target_commitish"],
            "display_title": "release-id=9 tag=v1.1.0", "head_repository": {"full_name": hub.repository}}
        event = self.root / "event.json"
        event.write_text(json.dumps({"workflow_run": {"id": 46}}))
        os.environ["GITHUB_EVENT_PATH"] = str(event)
        hub.start(48, "reconcile")
        with self.assertRaisesRegex(release.ReleaseError, "historical source"):
            self.controller.reconcile_published(9, "v1.1.0", draft["target_commitish"], 2, 302)
        hub.start(47, "", "workflow_run")
        with self.assertRaisesRegex(release.ReleaseError, "workflow_run event"):
            self.controller.handle_release_event("45")
        for change in ({"event": "push"}, {"path": "wrong"}, {"conclusion": "skipped"},
                       {"actor": {"id": 2}}, {"triggering_actor": {"id": 2}},
                       {"head_branch": "latest"}, {"head_repository": {"full_name": "other/repo"}},
                       {"display_title": "invalid"}, {"display_title": "release-id=8 tag=v1.1.0"},
                       {"head_sha": hub.source}):
            with patch.dict(hub.native["actions/runs/46"], change), self.assertRaises(release.ReleaseError):
                self.controller.handle_release_event("46")
        self.assertEqual(self.controller.handle_release_event("46")["promotion"], "PASS")
        self.assertEqual(hub.attestation_retry_modes[-3:], [True, False, False])
        for key, change in (("actions/runs/46", {"triggering_actor": {"id": 1}}),
                            ("actions/runs/46", {"conclusion": "failure"}),
                            ("actions/runs/47", {"event": "push"})):
            with patch.dict(hub.native[key], change), self.assertRaises(release.ReleaseError):
                hub.catalog_ci(hub.prs[3]["base"]["sha"], hub.git.resolve("HEAD"))
        self.assertEqual(hub.releases[9]["body"], "Owner notes")

    def test_missing_acceptance_or_changed_host_contract_blocks_preparation(self):
        for field in ("independent_review", "orchestrator_inspection", "tree", "compatibility"):
            with self.subTest(field=field), patch.dict(self.hub.acceptance, {field: "unknown"}):
                with self.assertRaises(release.ReleaseError):
                    self.controller.prepare("1.1.0", None, "publish")
        git_repo = self.hub.git
        changed = git_repo.write_tree(self.hub.source, {
            f"{release.PACKAGE}/skills/delegation-executor/agents/openai.yaml": b"changed"})
        with self.assertRaisesRegex(release.ReleaseError, "Host integration"):
            self.controller._compatibility({"compatibility": "reuse"}, changed)
        with patch.dict(os.environ, {"RELEASE_COMPATIBILITY_HOLD": "broken refresh"}):
            with self.assertRaisesRegex(release.ReleaseError, "compatibility"):
                self.controller.verify_catalog_release("v1.1.0", self.hub.source)
        self.assertEqual(len(self.hub.prs), 1)

    def test_publication_rechecks_capability_collision_and_state_before_patch(self):
        hub = self.hub
        hub.start(44, "draft")
        draft = self.controller.prepare("1.1.0", None, "draft")
        record = release.parse_release_record(draft["body"])
        hub.start(45, "publish")
        for changes in ({"target_commitish": hub.source}, {"assets": [{"name": "unexpected"}]},
                        {"draft": False}, {"author": hub.owner}, {"body": "rewritten"}):
            with self.subTest(changes=changes), patch.dict(hub.releases[2], changes):
                with self.assertRaises(release.ReleaseError):
                    self.controller._publish_and_promote(draft, "v1.1.0", record, [release.CI_CONTEXT],
                                                         hub.native["actions/runs/45"])
        with patch.dict(hub.releases, {3: dict(draft, id=3)}):
            with self.assertRaisesRegex(release.ReleaseError, "Multiple releases"):
                self.controller._release_by_tag("v1.1.0")
        with patch.object(hub, "publish", side_effect=release.ReleaseError("lost before PATCH")):
            with self.assertRaisesRegex(release.ReleaseError, "lost before PATCH"):
                self.controller.prepare("1.1.0", hub.source, "publish")
        self.assertEqual(len(release._publication_checks(
            hub, {"release_id": 2, "tag": "v1.1.0", "target": record["candidate_sha"]})), 1)
        hub.immutable = False
        with self.assertRaisesRegex(release.ReleaseError, "capability"):
            self.controller._publish_and_promote(draft, "v1.1.0", record, [release.CI_CONTEXT],
                                                 hub.native["actions/runs/45"])
        self.assertTrue(hub.releases[2]["draft"])
        hub.immutable = True
        # A hold observed after authorization was recorded stops the retry without
        # creating another check or publishing the draft.
        hub.start(46, "publish")
        with patch.dict(os.environ, {"RELEASE_COMPATIBILITY_HOLD": "Codex failure"}):
            with self.assertRaisesRegex(release.ReleaseError, "compatibility evidence"):
                self.controller.prepare("1.1.0", hub.source, "publish")
        self.assertTrue(hub.releases[2]["draft"])
        self.assertEqual(len(release._publication_checks(
            hub, {"release_id": 2, "tag": "v1.1.0", "target": record["candidate_sha"]})), 1)
        # Clearing the hold permits the exact recorded authorization to be reused.
        with patch.object(hub, "publish", wraps=hub.publish) as retried:
            published = self.controller.prepare("1.1.0", hub.source, "publish")
        retried.assert_called_once()
        self.assertFalse(hub.releases[2]["draft"])
        self.assertEqual(published["publication_actor"]["authorization_check"], 402)
        self.assertEqual(len(release._publication_checks(
            hub, {"release_id": 2, "tag": "v1.1.0", "target": record["candidate_sha"]})), 1)

    def test_interrupted_publication_rejects_ambiguous_or_mismatched_authority(self):
        hub = self.hub
        hub.start(44, "draft")
        draft = self.controller.prepare("1.1.0", None, "draft")
        record = release.parse_release_record(draft["body"])
        hub.start(45, "publish")
        with patch.object(hub, "publish", side_effect=release.ReleaseError("interrupted")):
            with self.assertRaisesRegex(release.ReleaseError, "interrupted"):
                self.controller.prepare("1.1.0", hub.source, "publish")
        hub.start(46, "publish")
        original_check = dict(hub.native["check-runs/402"])
        target = record["candidate_sha"]

        hub.native["check-runs/403"] = dict(original_check, id=403)
        with self.assertRaisesRegex(release.ReleaseError, "ambiguous publication authorization"):
            self.controller.prepare("1.1.0", hub.source, "publish")
        del hub.native["check-runs/403"]

        with patch.dict(hub.native["actions/runs/45"], actor={"id": 1}):
            with self.assertRaisesRegex(release.ReleaseError, "Owner"):
                self.controller.prepare("1.1.0", hub.source, "publish")

        rogue = "a" * 40
        with patch.dict(hub.native["actions/runs/45"], head_sha=rogue), patch.dict(
                hub.native["check-runs/402"],
                external_id=release._publication_key({"release_id": 2, "tag": "v1.1.0", "target": target}) + "45:" + rogue):
            with self.assertRaisesRegex(release.ReleaseError, "outside protected history"):
                self.controller.prepare("1.1.0", hub.source, "publish")

        with patch.dict(hub.native["check-runs/402"], conclusion="failure"):
            with self.assertRaisesRegex(release.ReleaseError, "Invalid App publication authorization"):
                self.controller.prepare("1.1.0", hub.source, "publish")

        with patch.dict(hub.releases[2], body="rewritten draft notes"):
            with self.assertRaises(release.ReleaseError):
                self.controller.prepare("1.1.0", hub.source, "publish")
        self.assertTrue(hub.releases[2]["draft"])
        self.assertEqual(len(release._publication_checks(
            hub, {"release_id": 2, "tag": "v1.1.0", "target": target})), 1)

    def test_mixed_inventory_preparation_reaches_draft_and_enforces_fresh_version(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            hub = ControlledGitHub(root)
            controller = release.ReleaseController(root, hub.repository)
            controller.github = hub
            initial = hub.prs[1]["base"]["sha"]
            process = hub.git.show(initial, "docs/PROCESS.md").decode("utf-8")
            legacy_process = process.replace(
                "Skill inventory contract: five-v2",
                "Skill inventory contract: three-v1",
            )
            remove = release.package_paths(release.CURRENT_INVENTORY) - release.package_paths(
                release.LEGACY_INVENTORY
            )
            legacy_head = rewrite_commit(
                hub.git, initial, remove=remove,
                files={"docs/PROCESS.md": legacy_process},
                message="Older eligible three-Skill source",
            )
            source = hub.git.commit_tree(
                hub.git.tree(legacy_head), [initial, legacy_head],
                "Owner-approved legacy source integration",
            )
            restored = {
                path: hub.git.show(initial, path)
                for path in release.package_paths(release.CURRENT_INVENTORY)
            }
            restored["docs/PROCESS.md"] = process
            base = rewrite_commit(
                hub.git, source, files=restored,
                message="Newer five-Skill protected base",
            )
            git(root, "update-ref", "refs/heads/main", base)
            hub.prs[10] = {
                "number": 10, "title": "Legacy implementation",
                "base": {"ref": "main", "sha": initial},
                "head": {"sha": legacy_head}, "merge_commit_sha": source,
                "state": "closed", "merged_at": "2026-01-02", "merged_by": hub.owner,
                "user": {"login": "maintainer"}, "body": "Substantive legacy PR",
            }
            hub.add_ci(10, legacy_head)
            acceptance = {
                "verdict": "READY", "base": initial, "head": legacy_head,
                "tree": hub.git.tree(source),
                "independent_review": "accepted", "orchestrator_inspection": "accepted",
                "required_ci": "passed", "checks": hub.checks[10],
                "compatibility": "reuse", "affected_hosts": [],
                "inventory": release.LEGACY_INVENTORY, "threat_model_blob": None,
            }
            hub.issue_comments[10] = [{
                "id": 7001, "user": hub.owner,
                "issue_url": f"https://api.github.com/repos/{hub.repository}/issues/10",
                "created_at": "2026-01-01", "updated_at": "2026-01-01",
                "body": "Readiness\nAccepted integration: " + json.dumps(acceptance) + "\nREADY",
            }]
            with patch.dict(os.environ, {"QUALIFIED_FIXTURE_SHA": source}):
                hub.start(44, "draft")
                os.environ["QUALIFIED_FIXTURE_SHA"] = source
                with self.assertRaisesRegex(release.ReleaseError, "must be newer"):
                    controller.prepare("0.9.0", source, "draft")
                draft = controller.prepare("1.2.0", source, "draft")
                record = release.parse_release_record(draft["body"])
                self.assertEqual(record["source_inventory"], release.LEGACY_INVENTORY)
                self.assertEqual(record["base_inventory"], release.CURRENT_INVENTORY)
                self.assertEqual(record["candidate_inventory"], release.LEGACY_INVENTORY)
                self.assertEqual(record["bridge_inventory"], release.CURRENT_INVENTORY)
                preparation_pr = next(
                    pr for pr in hub.prs.values()
                    if pr.get("title") == "chore(release): prepare v1.2.0"
                )
                self.assertEqual(preparation_pr["labels"], [{"name": "release-administration"}])
                check = hub.native["check-runs/" + record["preparation_check_run"]]
                self.assertIn("4 source metadata files and 0 protected-base metadata files",
                              check["output"]["summary"])
                bridge = preparation_pr["head"]["sha"]
                self.assertEqual(hub.git.tree(bridge), hub.git.tree(base))
                self.assertEqual(hub.git.parents(bridge), [record["candidate_sha"], base])
                # A competing higher version invalidates the preserved-base floor.
                hub.releases[9] = {"id": 9, "tag_name": "v1.3.0", "draft": False,
                                   "immutable": True, "prerelease": False}
                hub.start(45, "publish")
                os.environ["QUALIFIED_FIXTURE_SHA"] = source
                with self.assertRaisesRegex(release.ReleaseError, "Stale version"):
                    controller.prepare("1.2.0", source, "publish")
                self.assertTrue(hub.releases[2]["draft"])
                del hub.releases[9]
                hub.start(46, "publish")
                os.environ["QUALIFIED_FIXTURE_SHA"] = source
                published = controller.prepare("1.2.0", source, "publish")
                self.assertFalse(hub.releases[2]["draft"])
                self.assertEqual(published["publication_actor"]["route"], "GITHUB_TOKEN controller")
                self.assertEqual(
                    release._catalog_tag(release._load_catalog(hub.git, "main")),
                    "v1.2.0",
                )

    def test_tree_identical_candidate_validation_requires_provenance_and_exact_ref(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            hub = ControlledGitHub(root)
            initial = hub.prs[1]["base"]["sha"]
            process = hub.git.show(initial, "docs/PROCESS.md").decode("utf-8")
            legacy_process = process.replace(
                "Skill inventory contract: five-v2",
                "Skill inventory contract: three-v1",
            )
            remove = release.package_paths(release.CURRENT_INVENTORY) - release.package_paths(
                release.LEGACY_INVENTORY
            )
            source = rewrite_commit(
                hub.git, initial, remove=remove,
                files={"docs/PROCESS.md": legacy_process},
                message="Legacy source",
            )
            restored = {
                path: hub.git.show(initial, path)
                for path in release.package_paths(release.CURRENT_INVENTORY)
            }
            restored["docs/PROCESS.md"] = process
            base = rewrite_commit(
                hub.git, source, files=restored,
                message="Protected five-Skill base",
            )
            prepared = release.prepare_revisions(
                hub.git, source, base, "1.2.0", hub.repository,
                release.LEGACY_INVENTORY, release.CURRENT_INVENTORY,
            )
            git(root, "checkout", "--detach", "-q", prepared.bridge_sha)
            ref = "skill-release/prepare-v1.2.0-44"
            release.validate_candidate(
                hub.git, base, prepared.bridge_sha,
                hub.repository,
                tree_identical_preparation=True, head_ref=ref,
            )
            with self.assertRaisesRegex(release.ReleaseError, "authenticated provenance"):
                release.validate_candidate(
                    hub.git, base, prepared.bridge_sha,
                    hub.repository, head_ref=ref,
                )
            for bad_ref in ("feature/prep", "skill-release/prepare-v01.2.0-44",
                            "skill-release/prepare-v1.2.0-0",
                            "skill-release/prepare-v1.1.0-44"):
                with self.subTest(ref=bad_ref), self.assertRaises(release.ReleaseError):
                    release.validate_candidate(
                        hub.git, base, prepared.bridge_sha,
                        hub.repository,
                        tree_identical_preparation=True, head_ref=bad_ref,
                    )
            # Same-inventory tree-identical bridges have no valid preparation use.
            same_candidate = hub.git.commit_tree(
                hub.git.tree(base), [base], "Candidate",
            )
            same_bridge = hub.git.commit_tree(
                hub.git.tree(base), [same_candidate, base],
                "Synthetic same-inventory bridge",
            )
            git(root, "checkout", "--detach", "-q", same_bridge)
            with self.assertRaisesRegex(release.ReleaseError, "mixed inventory"):
                release.validate_candidate(
                    hub.git, base, same_bridge,
                    hub.repository,
                    tree_identical_preparation=True, head_ref=ref,
                )
class SourceAcceptanceOwnerGuardTests(unittest.TestCase):
    def test_five_v2_acceptance_rejects_non_owner_merge_account(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = GitFixture(directory)
            base, head = fixture.initial, fixture.main
            tree = fixture.git.tree(head)
            merged = fixture.git.commit_tree(
                tree, [base, head], "Synthetic Owner integration",
            )
            repository = "danielbyon/fixture"
            evidence = {
                "base": base, "head": head, "tree": tree,
                "acceptance_protocol": 2,
                "verdict": "READY",
                "independent_review": "accepted",
                "orchestrator_inspection": "accepted",
                "required_ci": "passed",
                "checks": [{
                    "name": release.CI_CONTEXT, "workflow": "CI",
                    "state": "SUCCESS", "bucket": "pass",
                    "link": f"https://github.com/{repository}/actions/runs/1/job/2",
                }],
                "mandatory_feedback": "resolved",
                "inventory": release.CURRENT_INVENTORY,
                "threat_model_blob": fixture.git.blob_sha(head, "docs/THREAT_MODEL.md"),
                "supersedes": [],
                "resolves": [],
                "compatibility": "reuse",
                "compatibility_reference": base,
                "compatibility_reference_evidence": "historical:BASELINE",
                "compatibility_baseline": base,
                "compatibility_baseline_evidence": "historical:BASELINE",
                "affected_hosts": ["ChatGPT Workspace", "Codex"],
            }
            comment = {
                "id": 7, "user": {"id": release.OWNER_ID},
                "issue_url": f"https://api.github.com/repos/{repository}/issues/1",
                "created_at": "2026-01-01T00:00:00Z",
                "updated_at": "2026-01-01T00:00:00Z",
                "body": "Accepted integration: " + json.dumps(evidence),
            }
            github = Mock(repository=repository)
            github.api.return_value = [comment]
            pr = {
                "number": 1, "base": {"sha": base}, "head": {"sha": head},
                "merge_commit_sha": merged, "merged_at": "2026-01-02T00:00:00Z",
                "merged_by": {"id": release.OWNER_ID},
            }
            accepted = release._accepted_review(
                fixture.git, github, pr, base, head, tree,
            )
            self.assertEqual(accepted["inventory"], release.CURRENT_INVENTORY)
            self.assertEqual(accepted["acceptance_protocol"], 2)
            guarded = dict(pr, merged_by={"id": release.OWNER_ID + 1})
            with self.assertRaisesRegex(
                release.ReleaseError, "Missing Owner merge authorization",
            ):
                release._accepted_review(
                    fixture.git, github, guarded, base, head, tree,
                )
            self.assertEqual(github.api.call_count, 1)


if __name__ == "__main__":
    unittest.main()
