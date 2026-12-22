"""Check the committed portable package and catalog references without installing it."""
from __future__ import annotations

import importlib
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import unittest

from jsonschema.exceptions import ValidationError
from jsonschema.validators import validator_for
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
release = importlib.import_module('native_skill_release')
PACKAGE = Path('plugins/development-process')
ACTIVE_VERSION = json.loads((ROOT / PACKAGE / 'plugin.json').read_text())['version']
LEGACY_SKILLS = ('development-orchestrator', 'development-review', 'delegation-executor')
SKILLS = LEGACY_SKILLS + ('development-planner', 'independent-reviewer')
CATALOGS = ('.agents/plugins/marketplace.json', '.claude-plugin/marketplace.json')
REPOSITORY = 'https://github.com/danielbyon/development-process.git'
PLUGIN_SCHEMA_PATH = Path('tests/fixtures/agent-plugin-schema-1.0.0.json')
MARKETPLACE_NAME = 'danielbyon-development-process'


def git(root: Path, *args: str) -> str:
    return subprocess.run(['git', *args], cwd=root, check=True, capture_output=True,
                          text=True).stdout.strip()


def validate_catalog(catalog: dict, repository: Path) -> None:
    """Inspect the pinned package in a local Git object database, never the worktree."""
    git_repo = release.GitRepository(repository)
    for entry in catalog['plugins']:
        source = entry['source']
        if source['source'] != 'git-subdir' or source['url'] != REPOSITORY:
            raise ValueError('Expected the canonical Git subdirectory source')
        ref = source['ref']
        if not re.fullmatch(r'v\d+\.\d+\.\d+', ref):
            raise ValueError('Plugin source must pin a release tag')
        path = source['path'].removeprefix('./')
        if path != PACKAGE.as_posix():
            raise ValueError('Expected the canonical package path')
        revision = git(repository, 'rev-parse', '--verify', f'refs/tags/{ref}^{{commit}}')
        manifest = json.loads(git(repository, 'show', f'{revision}:{path}/plugin.json'))
        if entry['name'] != manifest['name'] or ref != 'v' + manifest['version']:
            raise ValueError('Catalog name/tag disagrees with referenced package')
        if 'version' in entry and entry['version'] != manifest['version']:
            raise ValueError('Catalog version disagrees with referenced package')
        inventory = release.declared_inventory(git_repo, revision)
        release.validate_inventory(git_repo, revision, inventory)
        metadata = {
            path: git_repo.show(revision, path)
            for path in release.metadata_paths(inventory)
        }
        release.validate_package_metadata(
            metadata, release.Version.parse(manifest['version']),
            'danielbyon/development-process', inventory,
        )
        if inventory == release.CURRENT_INVENTORY:
            entries = git_repo.run(
                'ls-tree', revision, '--', 'docs/THREAT_MODEL.md',
            ).splitlines()
            if len(entries) != 1:
                raise ValueError('Referenced tag has no unique threat-model file')
            meta, _, threat_path = entries[0].partition('\t')
            if meta.split()[:2] != ['100644', 'blob'] or threat_path != 'docs/THREAT_MODEL.md':
                raise ValueError('Referenced tag threat model is not a regular file')
            if not git_repo.show(revision, 'docs/THREAT_MODEL.md').strip():
                raise ValueError('Referenced tag threat model is empty')
        skills = release.inventory_skills(inventory)
        for name in skills:
            skill = git(repository, 'show', f'{revision}:{path}/skills/{name}/SKILL.md')
            if f'Release SemVer: {manifest["version"]}' not in skill:
                raise ValueError('Referenced Skill version disagrees with manifest')
            policy = f'https://github.com/danielbyon/development-process/blob/{ref}/docs/PROCESS.md'
            if policy not in skill:
                raise ValueError('Referenced Skill policy disagrees with tag')


def validate_catalog_metadata(catalog: dict, surface: str) -> None:
    """Check the native catalog fields required by each host's format."""
    if catalog.get('name') != MARKETPLACE_NAME or not isinstance(catalog.get('plugins'), list):
        raise ValueError('Expected the stable marketplace name and a plugin list')
    if surface == 'codex':
        if catalog.get('interface', {}).get('displayName') != 'Development Process':
            raise ValueError('Codex marketplace display name is missing or incorrect')
    elif surface == 'claude':
        if catalog.get('owner', {}).get('name') != 'danielbyon':
            raise ValueError('Claude marketplace owner is missing or incorrect')
    else:
        raise ValueError(f'Unsupported catalog surface: {surface}')

    for entry in catalog['plugins']:
        if not isinstance(entry, dict) or not isinstance(entry.get('name'), str) or not entry['name']:
            raise ValueError('Catalog plugin entry needs a name')
        if not isinstance(entry.get('source'), dict):
            raise ValueError('Catalog plugin entry needs a source object')
        if surface == 'codex':
            policy = entry.get('policy')
            if not isinstance(policy, dict) or not all(
                isinstance(policy.get(field), str) and policy[field]
                for field in ('installation', 'authentication')
            ):
                raise ValueError('Codex plugin entry needs installation and authentication policy')
            if not isinstance(entry.get('category'), str) or not entry['category']:
                raise ValueError('Codex plugin entry needs a category')


class NativePluginTests(unittest.TestCase):
    def test_delivered_skills_resolve_governing_resources(self):
        # Only the plugin subdirectory ships. Check its actual bytes and a prospective
        # version rewrite without publishing a tag or relying on an ancestor checkout.
        repository = "danielbyon/development-process"
        version = release.Version.parse(ACTIVE_VERSION)
        next_version = release.Version(version.major, version.minor, version.patch + 1)
        files = {path: (ROOT / path).read_bytes() for path in release.METADATA_PATHS}
        updated = release.update_package_metadata(files, next_version, repository)
        resources = {"PROCESS.md", "THREAT_MODEL.md", "skill-releases.md"}

        def check_links(package, target):
            release.validate_package_metadata(package, target, repository)
            expected = {f"https://github.com/{repository}/blob/v{target}/docs/{doc}"
                        for doc in resources}
            for name in SKILLS:
                path = f"{PACKAGE}/skills/{name}/SKILL.md"
                links = re.findall(r"\]\(([^)]+)\)", package[path].decode())
                self.assertTrue(expected.issubset(links), name)
                for link in links:
                    if not link.startswith("https://"):
                        self.fail(f"Unresolved package reference in {name}: {link}")

        for doc in resources:
            self.assertTrue((ROOT / "docs" / doc).is_file(), doc)
        check_links(files, version)
        check_links(updated, next_version)
        path = f"{PACKAGE}/skills/development-review/SKILL.md"
        missing = updated.copy()
        del missing[path]
        with self.assertRaisesRegex(release.ReleaseError, "missing approved inventory metadata"):
            check_links(missing, next_version)
        wrong = updated[path].replace(b"/docs/PROCESS.md)", b"/docs/MISSING.md)")
        with self.assertRaisesRegex(release.ReleaseError, "PROCESS.md"):
            check_links({**updated, path: wrong}, next_version)
        escaped = updated[path] + b"\n[Cleanup](../../../../docs/PROCESS.md)\n"
        with self.assertRaisesRegex(AssertionError, "Unresolved package reference"):
            check_links({**updated, path: escaped}, next_version)

    def test_portable_package_contains_only_manifest_skills_and_presentation_metadata(self):
        package = ROOT / PACKAGE
        self.assertTrue((package / 'plugin.json').is_file(), 'Portable manifest is missing')
        manifest = json.loads((package / 'plugin.json').read_text())
        self.assertEqual(manifest['name'], 'development-process')
        self.assertRegex(manifest['version'], r'^(?:0|[1-9]\d*)(?:\.(?:0|[1-9]\d*)){2}$')
        schema = json.loads((ROOT / PLUGIN_SCHEMA_PATH).read_text())
        self.assertEqual(manifest['$schema'], schema['$id'])
        validator = validator_for(schema)
        validator.check_schema(schema)
        manifest_validator = validator(schema)
        manifest_validator.validate(manifest)
        invalid_manifest = dict(manifest, unexpected='not allowed by the standard schema')
        with self.assertRaises(ValidationError):
            manifest_validator.validate(invalid_manifest)
        expected = {'plugin.json'} | {
            f'skills/{name}/{file}' for name in SKILLS
            for file in ('SKILL.md', 'agents/openai.yaml')
        }
        self.assertEqual({p.relative_to(package).as_posix() for p in package.rglob('*') if p.is_file()}, expected)
        self.assertFalse(any(p.is_symlink() for p in package.rglob('*')))

    def test_skill_identity_matches_manifest_and_preserves_stable_ids(self):
        package = ROOT / PACKAGE
        self.assertTrue(package.is_dir(), 'Canonical plugin package is missing')
        for name in SKILLS:
            with self.subTest(skill=name):
                paths = [ROOT / path for path in git(
                    ROOT, 'ls-files', '--cached', '--others', '--exclude-standard',
                    f'*/{name}/SKILL.md',
                ).splitlines() if (ROOT / path).is_file()]
                self.assertEqual(paths, [package / 'skills' / name / 'SKILL.md'])
                skill = paths[0].read_text()
                valid, message = runpy.run_path(str(ROOT / 'scripts/vendor/quick_validate.py'))['validate_skill'](paths[0].parent)
                self.assertTrue(valid, message)
                frontmatter = yaml.safe_load(skill.split('---', 2)[1])
                self.assertEqual(frontmatter['name'], name)
                self.assertEqual(skill.count(f'Release SemVer: {ACTIVE_VERSION}'), 1)
                self.assertIn(f'https://github.com/danielbyon/development-process/blob/v{ACTIVE_VERSION}/docs/PROCESS.md', skill)
                self.assertNotRegex(skill, r'\{\{(?:release_tag|source_revision|policy_revision|builder_revision)\}\}')
                self.assertNotRegex(skill, r'(?m)^(?:Source|Policy|Builder) revision:')
                metadata = yaml.safe_load((paths[0].parent / 'agents/openai.yaml').read_text())
                self.assertTrue(metadata['interface']['short_description'])

    def test_skill_host_references_do_not_expand_qualified_support_scope(self):
        guide = (ROOT / 'docs' / 'skill-releases.md').read_text()
        self.assertIn('Final-tag qualification passed for the initial `v1.0.0` support scope, ChatGPT Workspace and Codex', guide)
        self.assertIn('on each host in the approved scope that has a documented isolated loading path', guide)
        self.assertIn('Claude Code and Grok Build are `NOT RUN — DEFERRED` under Issue #61', guide)
        self.assertIn('these references do not qualify those hosts', guide)
        for name in ('development-orchestrator', 'development-review'):
            skill = (ROOT / PACKAGE / 'skills' / name / 'SKILL.md').read_text()
            paragraph = next(p for p in skill.split('\n\n')
                             if p.startswith('Successful release qualification does not install'))
            with self.subTest(skill=name):
                for host in ('ChatGPT Workspace', 'Codex', 'Claude Code', 'Grok Build'):
                    self.assertIn(host, paragraph)

    def test_release_guide_keeps_grok_local_import_limited_and_deferred(self):
        guide = (ROOT / 'docs' / 'skill-releases.md').read_text()
        self.assertIn('Grok Build is outside the initial `v1.0.0` support scope', guide)
        self.assertIn('remains `NOT RUN — DEFERRED` under Issue #61', guide)
        self.assertIn('grok plugin install <tag-checkout>/plugins/development-process --trust', guide)
        self.assertIn('does not qualify Grok marketplace distribution or automatic updates', guide)

    def test_chatgpt_marketplace_import_uses_the_repository_root(self):
        guide = (ROOT / 'docs' / 'skill-releases.md').read_text()
        self.assertIn('leave **Path** empty', guide)
        self.assertIn('ChatGPT resolves the repository-root marketplace manifest at `.agents/plugins/marketplace.json`', guide)
        self.assertIn('an empty **Path**', guide)

    def test_installed_skill_admission_does_not_require_provenance(self):
        policy = (ROOT / 'docs' / 'PROCESS.md').read_text()
        skill_requirements = (
            'trust the skill the active harness makes available as installed and active',
            'installation provenance, marketplace identity, source selection, host qualification',
            'are not task admission conditions',
            'release qualification and support claims remain separate',
        )
        policy_requirements = (
            'trust the skill the active harness makes available as installed and active',
            'do not require installation provenance',
            'candidate loading does not qualify a release, host, or catalog entry',
        )
        forbidden_gates = (
            'ordinary released task admission requires a documented native source',
            'if the qualified source cannot be established, stop ordinary released task admission',
            'owner-authorized, host-qualified manual tagged fallback',
        )
        release_requirements = (
            'immutable qualified tag',
            'initial support for a host or installation path requires a focused l3 compatibility check',
            'production marketplace sources track `main`',
        )
        for name in SKILLS:
            skill = (ROOT / PACKAGE / 'skills' / name / 'SKILL.md').read_text()
            for requirement in skill_requirements:
                with self.subTest(skill=name, requirement=requirement):
                    self.assertIn(requirement, skill.casefold())
            for forbidden in forbidden_gates:
                with self.subTest(skill=name, forbidden=forbidden):
                    self.assertNotIn(forbidden, skill.casefold())
        for requirement in policy_requirements:
            with self.subTest(document='policy', requirement=requirement):
                self.assertIn(requirement, policy.casefold())
        for forbidden in forbidden_gates:
            with self.subTest(document='policy', forbidden=forbidden):
                self.assertNotIn(forbidden, policy.casefold())
        for requirement in release_requirements:
            with self.subTest(document='policy', release_gate=requirement):
                self.assertIn(requirement, policy.casefold())

    def test_manual_publication_and_prepublication_boundaries_are_documented(self):
        guide = (ROOT / 'docs' / 'skill-releases.md').read_text()
        for requirement in (
            'exact integrated commit',
            'separate Owner authorization',
            'immutable releases are enabled',
            'gh release verify <tag>',
            'native release attestation',
            'no custom release assets',
            'Pre-publication candidate loading',
            'claude --plugin-dir',
            'temporary candidate catalog',
            'For a new task, use the identity embedded in the active Skill',
            'Do not investigate its installation source',
            'Candidate loading does not qualify a release or host path',
            'Repeat live checks only for the affected integration',
        ):
            with self.subTest(requirement=requirement):
                self.assertIn(requirement.casefold(), guide.casefold())

    def test_native_catalog_metadata_has_positive_and_negative_contracts(self):
        source = {
            'source': 'git-subdir',
            'url': REPOSITORY,
            'path': './plugins/development-process',
            'ref': 'v1.0.0',
        }
        codex = {
            'name': MARKETPLACE_NAME,
            'interface': {'displayName': 'Development Process'},
            'plugins': [{
                'name': 'development-process',
                'source': source,
                'policy': {'installation': 'AVAILABLE', 'authentication': 'ON_INSTALL'},
                'category': 'Developer Tools',
            }],
        }
        validate_catalog_metadata(codex, 'codex')
        invalid_codex = json.loads(json.dumps(codex))
        invalid_codex['plugins'][0].pop('category')
        with self.assertRaisesRegex(ValueError, 'category'):
            validate_catalog_metadata(invalid_codex, 'codex')
        invalid_codex = json.loads(json.dumps(codex))
        invalid_codex['interface']['displayName'] = 'Other Plugin'
        with self.assertRaisesRegex(ValueError, 'display name'):
            validate_catalog_metadata(invalid_codex, 'codex')

        claude = {
            'name': MARKETPLACE_NAME,
            'owner': {'name': 'danielbyon'},
            'plugins': [{'name': 'development-process', 'source': source}],
        }
        validate_catalog_metadata(claude, 'claude')
        invalid_claude = json.loads(json.dumps(claude))
        invalid_claude['owner']['name'] = 'other-owner'
        with self.assertRaisesRegex(ValueError, 'owner'):
            validate_catalog_metadata(invalid_claude, 'claude')

    def test_host_evidence_reuse_keeps_release_identity_and_targeted_checks(self):
        documents = {
            'policy': (ROOT / 'docs/PROCESS.md').read_text(),
            'release guide': (ROOT / 'docs/skill-releases.md').read_text(),
            **{name: (ROOT / PACKAGE / 'skills' / name / 'SKILL.md').read_text()
               for name in SKILLS},
        }
        for name, document in documents.items():
            with self.subTest(document=name):
                self.assertIn('applicable automated checks', document)
                self.assertIn('published tag and catalog', document)
                self.assertIn('intended tested revision', document)
                self.assertIn('Repeat live checks only for the affected integration', document)
                self.assertIn('concrete evidence', document)
                self.assertIn('NOT RUN — NONBLOCKING OBSERVATION', document)
                self.assertNotIn(
                    'Qualify the final immutable tag on every supported production path at L3',
                    document)
        guide = documents['release guide']
        for trigger in ('Package location, manifest format, discovery metadata',
                        'New supported host or installation path',
                        'Observed installation/update failure or documented breaking host change'):
            with self.subTest(trigger=trigger):
                self.assertIn(trigger, guide)
        self.assertIn('package path, and host mechanism does not invalidate that evidence by itself', guide)
        self.assertIn('If a required affected check fails or cannot run, leave that path', guide)

    def test_native_update_is_nonblocking_and_preserves_actual_observation(self):
        guide = (ROOT / 'docs' / 'skill-releases.md').read_text()
        section = guide.split('## 4. Native update observation', 1)[1].split('## 5.', 1)[0]
        for requirement in (
            'during normal authorized use',
            'NOT RUN — NONBLOCKING OBSERVATION',
            'does not block ordinary releases',
            'Distinguish automatic updating, explicit refresh, and manual replacement',
            'A concrete failure is evidence',
            'Do not mark an unperformed update PASS',
            'Owner merge, publication, installation, and activation boundaries remain unchanged',
        ):
            with self.subTest(requirement=requirement):
                self.assertIn(requirement, section)
        self.assertNotIn('Before enabling ordinary automatic distribution', guide)
        self.assertNotIn('require bounded L3 tag-to-tag update qualification', guide)

    def test_production_catalogs_match_the_qualified_initial_scope(self):
        for index, path in enumerate(CATALOGS):
            with self.subTest(catalog=path):
                self.assertTrue((ROOT / path).is_file(), 'Native catalog is missing')
                catalog = json.loads((ROOT / path).read_text())
                self.assertEqual(catalog['name'], 'danielbyon-development-process')
                validate_catalog_metadata(catalog, 'codex' if index == 0 else 'claude')
                validate_catalog(catalog, ROOT)
                if index == 0:
                    self.assertEqual(catalog['plugins'], [{
                        'name': 'development-process',
                        'source': {
                            'source': 'git-subdir',
                            'url': REPOSITORY,
                            'path': './plugins/development-process',
                            'ref': catalog['plugins'][0]['source']['ref'],
                        },
                        'policy': {
                            'installation': 'AVAILABLE',
                            'authentication': 'ON_INSTALL',
                        },
                        'category': 'Developer Tools',
                    }])
                else:
                    self.assertEqual(catalog['plugins'], [])
        if all((ROOT / path).is_file() for path in CATALOGS):
            self.assertEqual(json.loads((ROOT / CATALOGS[0]).read_text())['interface']['displayName'], 'Development Process')
            self.assertEqual(json.loads((ROOT / CATALOGS[1]).read_text())['owner']['name'], 'danielbyon')

    def test_catalog_validation_supports_promotion_and_newer_development(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            git(root, 'init', '-q')
            git(root, 'config', 'user.name', 'Plugin contract test')
            git(root, 'config', 'user.email', 'plugin-test@example.invalid')
            package = root / PACKAGE
            package.mkdir(parents=True)
            policy = root / 'docs' / 'PROCESS.md'
            policy.parent.mkdir(parents=True)
            policy.write_text('# Policy\n')
            guide = root / 'docs' / 'skill-releases.md'
            guide.write_text('# Release guide\n')
            threat = root / 'docs' / 'THREAT_MODEL.md'
            manifest = package / 'plugin.json'

            def write_skills(version: str, skills: tuple[str, ...], *, threat_model: bool) -> None:
                for name in skills:
                    skill = package / 'skills' / name / 'SKILL.md'
                    skill.parent.mkdir(parents=True, exist_ok=True)
                    content = (
                        f'---\nname: {name}\ndescription: Test\n---\n'
                        f'Release SemVer: {version}\n'
                        'Canonical policy: '
                        f'https://github.com/danielbyon/development-process/blob/v{version}/docs/PROCESS.md\n'
                        'Release validation is separate: [native release operations]'
                        f'(https://github.com/danielbyon/development-process/blob/v{version}/docs/skill-releases.md)\n'
                    )
                    if threat_model:
                        content += (
                            'Threat model: '
                            f'https://github.com/danielbyon/development-process/blob/v{version}/docs/THREAT_MODEL.md\n'
                        )
                    skill.write_text(content)
                    (skill.parent / 'agents').mkdir(exist_ok=True)
                    (skill.parent / 'agents' / 'openai.yaml').write_text(
                        'interface: {short_description: "Test Skill"}\n'
                    )

            manifest.write_text(json.dumps({'name': 'development-process', 'version': '1.0.0'}))
            write_skills('1.0.0', LEGACY_SKILLS, threat_model=False)
            git(root, 'add', '.')
            git(root, 'commit', '-qm', 'Release package fixture')
            git(root, 'tag', 'v1.0.0')

            policy.write_text('# Policy\n\nSkill inventory contract: five-v2\n')
            threat.write_text('Universal threat model\n')
            manifest.write_text(json.dumps({'name': 'development-process', 'version': '2.0.0'}))
            write_skills('2.0.0', SKILLS, threat_model=True)
            git(root, 'add', '.')
            git(root, 'commit', '-qm', 'Newer release fixture')
            git(root, 'tag', 'v2.0.0')

            manifest.write_text(json.dumps({'name': 'development-process', 'version': '3.0.0'}))
            write_skills('3.0.0', SKILLS, threat_model=True)
            git(root, 'add', '.')
            git(root, 'commit', '-qm', 'Newer development fixture')

            def entry_for(ref: str, version: str) -> dict:
                return {'name': 'development-process', 'version': version, 'source': {
                    'source': 'git-subdir', 'url': REPOSITORY,
                    'path': './plugins/development-process', 'ref': ref}}

            for ref, version in (('v1.0.0', '1.0.0'), ('v2.0.0', '2.0.0')):
                with self.subTest(ref=ref):
                    validate_catalog({'plugins': [entry_for(ref, version)]}, root)

            invalid_entries = (
                (entry_for('v1.0.0', '3.0.0'), 'version disagrees'),
                ({**entry_for('v1.0.0', '1.0.0'), 'name': 'other-plugin'}, 'name/tag disagrees'),
                ({**entry_for('v1.0.0', '1.0.0'), 'source': {
                    **entry_for('v1.0.0', '1.0.0')['source'], 'url': 'https://example.invalid/repo.git'}},
                 'canonical Git subdirectory source'),
                ({**entry_for('v1.0.0', '1.0.0'), 'source': {
                    **entry_for('v1.0.0', '1.0.0')['source'], 'path': './other'}},
                 'canonical package path'),
                (entry_for('main', '3.0.0'), 'release tag'),
            )
            for entry, expected_error in invalid_entries:
                with self.subTest(entry=entry):
                    with self.assertRaisesRegex(ValueError, expected_error):
                        validate_catalog({'plugins': [entry]}, root)
            with self.assertRaises(subprocess.CalledProcessError):
                validate_catalog({'plugins': [entry_for('v9.0.0', '9.0.0')]}, root)

    def test_catalog_validation_resolves_inventory_from_tagged_revision(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            git(root, 'init', '-q')
            git(root, 'config', 'user.name', 'Plugin contract test')
            git(root, 'config', 'user.email', 'plugin-test@example.invalid')
            package = root / PACKAGE
            package.mkdir(parents=True)
            manifest = package / 'plugin.json'
            policy = root / 'docs' / 'PROCESS.md'
            policy.parent.mkdir(parents=True)
            guide = root / 'docs' / 'skill-releases.md'
            threat = root / 'docs' / 'THREAT_MODEL.md'

            def write_skills(version: str, skills: tuple[str, ...], *, threat_model: bool,
                             threat_suffix: str = '', threat_tag: str | None = None,
                             threat_path: str = 'docs/THREAT_MODEL.md') -> None:
                for name in skills:
                    skill = package / 'skills' / name / 'SKILL.md'
                    skill.parent.mkdir(parents=True, exist_ok=True)
                    content = (
                        f'---\nname: {name}\ndescription: Test\n---\n'
                        f'Release SemVer: {version}\n'
                        f'Canonical policy: https://github.com/danielbyon/development-process/blob/v{version}/docs/PROCESS.md\n'
                        f'Release validation is separate: [native release operations](https://github.com/danielbyon/development-process/blob/v{version}/docs/skill-releases.md)\n'
                    )
                    if threat_model:
                        content += (
                            f'Threat model: https://github.com/danielbyon/development-process/blob/v{threat_tag or version}/{threat_path}{threat_suffix}\n'
                        )
                    skill.write_text(content)
                    (skill.parent / 'agents').mkdir(exist_ok=True)
                    (skill.parent / 'agents' / 'openai.yaml').write_text(
                        'interface: {short_description: "Test Skill"}\n'
                    )

            def commit_release(version: str, message: str, *,
                               inventory: str = release.CURRENT_INVENTORY,
                               threat_content: str | None = 'Universal threat model\n') -> None:
                manifest.write_text(json.dumps({'name': 'development-process', 'version': version}))
                policy.write_text(
                    '# Policy\n' if inventory == release.LEGACY_INVENTORY
                    else f'# Policy\n\nSkill inventory contract: {release.CURRENT_INVENTORY}\n'
                )
                guide.write_text('# Release guide\n')
                if threat.exists() or threat.is_symlink():
                    threat.unlink()
                if threat_content is not None:
                    threat.write_text(threat_content)
                git(root, 'add', '.')
                git(root, 'commit', '-qm', message)
                git(root, 'tag', f'v{version}')

            def entry_for(ref: str, version: str) -> dict:
                return {'name': 'development-process', 'version': version, 'source': {
                    'source': 'git-subdir', 'url': REPOSITORY,
                    'path': './plugins/development-process', 'ref': ref}}

            policy.write_text('# Policy\n')
            write_skills('1.0.0', LEGACY_SKILLS, threat_model=False)
            commit_release('1.0.0', 'Historical three-Skill release fixture',
                           inventory=release.LEGACY_INVENTORY, threat_content=None)

            # A newer SemVer tag with a three-Skill tree must use the documented
            # three-v1 fallback instead of assuming the five-Skill inventory.
            write_skills('1.2.0', LEGACY_SKILLS, threat_model=False)
            commit_release('1.2.0', 'Newer three-Skill release fixture',
                           inventory=release.LEGACY_INVENTORY, threat_content=None)

            # A following five-Skill tag declares five-v2 in its own policy.
            write_skills('2.0.0', SKILLS, threat_model=True)
            commit_release('2.0.0', 'Five-Skill release fixture')

            for ref, version in (('v1.0.0', '1.0.0'), ('v1.2.0', '1.2.0'), ('v2.0.0', '2.0.0')):
                with self.subTest(ref=ref):
                    validate_catalog({'plugins': [entry_for(ref, version)]}, root)

            write_skills('2.0.1', SKILLS, threat_model=True)
            skill = package / 'skills' / 'independent-reviewer' / 'SKILL.md'
            skill.write_text(re.sub(
                r'(?m)^Threat model: .*$', 'Threat model: missing', skill.read_text()))
            commit_release('2.0.1', 'Five-Skill release missing threat-model reference fixture')
            with self.assertRaisesRegex(release.ReleaseError, 'THREAT_MODEL.md reference'):
                validate_catalog({'plugins': [entry_for('v2.0.1', '2.0.1')]}, root)

            # Missing, empty, symlinked, and wrongly linked threat models fail.
            write_skills('2.0.2', SKILLS, threat_model=True)
            commit_release('2.0.2', 'Missing threat-model document', threat_content=None)
            with self.assertRaisesRegex(release.ReleaseError, 'universal threat model'):
                validate_catalog({'plugins': [entry_for('v2.0.2', '2.0.2')]}, root)

            write_skills('2.0.3', SKILLS, threat_model=True)
            commit_release('2.0.3', 'Empty threat-model document', threat_content='')
            with self.assertRaisesRegex(release.ReleaseError, 'universal threat model'):
                validate_catalog({'plugins': [entry_for('v2.0.3', '2.0.3')]}, root)

            write_skills('2.0.4', SKILLS, threat_model=True)
            commit_release('2.0.4', 'Symlinked threat-model document')
            threat.unlink()
            threat.symlink_to('PROCESS.md')
            git(root, 'add', '-A')
            git(root, 'commit', '-qm', 'Replace threat model with symlink')
            git(root, 'tag', 'v2.0.4-symlink')
            # Replace the earlier tag fixture with the exact same version after
            # recreating the commit so the tag resolves to the symlink commit.
            git(root, 'tag', '-f', 'v2.0.4', 'v2.0.4-symlink')
            with self.assertRaisesRegex(release.ReleaseError, 'regular file'):
                validate_catalog({'plugins': [entry_for('v2.0.4', '2.0.4')]}, root)

            write_skills('2.0.5', SKILLS, threat_model=True, threat_suffix='.bak')
            commit_release('2.0.5', 'Suffix threat-model link')
            with self.assertRaisesRegex(release.ReleaseError, 'THREAT_MODEL.md reference'):
                validate_catalog({'plugins': [entry_for('v2.0.5', '2.0.5')]}, root)

            write_skills('2.0.6', SKILLS, threat_model=True, threat_tag='1.0.0')
            commit_release('2.0.6', 'Wrong-tag threat-model link')
            with self.assertRaisesRegex(release.ReleaseError, 'THREAT_MODEL.md reference'):
                validate_catalog({'plugins': [entry_for('v2.0.6', '2.0.6')]}, root)

            write_skills('2.0.7', SKILLS, threat_model=True, threat_path='docs/OTHER.md')
            commit_release('2.0.7', 'Wrong-path threat-model link')
            with self.assertRaisesRegex(release.ReleaseError, 'THREAT_MODEL.md reference'):
                validate_catalog({'plugins': [entry_for('v2.0.7', '2.0.7')]}, root)

    def test_ci_preserves_integration_diff_guard_and_runs_retained_suites(self):
        workflow = yaml.safe_load((ROOT / '.github/workflows/ci.yml').read_text())
        job = workflow['jobs']['committed-pr-diff']
        self.assertEqual(job['name'], 'Validate committed PR integration diff')
        self.assertEqual(job['timeout-minutes'], 10)
        for suite in (
            'test_native_plugin.py', 'test_native_skill_release.py',
            'test_workflow_contract.py', 'test_primary_main_fast_forward.py',
            'test_autonomous_orchestration.py', 'test_autonomous_policy_contract.py',
        ):
            steps = [s for s in job['steps'] if suite in s.get('run', '')]
            self.assertEqual(len(steps), 1, f'Missing mandatory suite {suite}')
            self.assertNotIn('if', steps[0])
            self.assertNotIn('continue-on-error', steps[0])
        catalog_check = next(
            s for s in job['steps'] if s.get('name') == 'Enforce forward-only release catalog promotions'
        )
        self.assertIn('validate-catalog-promotion', catalog_check['run'])
        self.assertNotIn('if', catalog_check)
        self.assertNotIn('continue-on-error', catalog_check)
        guard = next(s['run'] for s in job['steps'] if s.get('name') == 'Verify revision and check committed diff')
        self.assertIn('git diff --check HEAD^1 HEAD', guard)
        self.assertIn('git rev-parse HEAD^1', guard)
        self.assertIn('git rev-parse HEAD^2', guard)
        subprocess.run(['bash', '-n'], input=guard, text=True, check=True)

    def test_ci_guard_accepts_only_the_recorded_nonempty_synthetic_merge(self):
        workflow = yaml.safe_load((ROOT / '.github/workflows/ci.yml').read_text())
        guard = next(s['run'] for s in workflow['jobs']['committed-pr-diff']['steps']
                     if s.get('name') == 'Verify revision and check committed diff')
        import os
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            git(root, 'init', '-q', '-b', 'main')
            git(root, 'config', 'user.name', 'Integration contract test')
            git(root, 'config', 'user.email', 'integration-test@example.invalid')
            (root / 'base.txt').write_text('base\n')
            git(root, 'add', '.')
            git(root, '-c', 'commit.gpgsign=false', 'commit', '-qm', 'Base fixture')
            base = git(root, 'rev-parse', 'HEAD')
            git(root, 'checkout', '-qb', 'candidate')
            (root / 'candidate.txt').write_text('candidate\n')
            git(root, 'add', '.')
            git(root, '-c', 'commit.gpgsign=false', 'commit', '-qm', 'Candidate fixture')
            head = git(root, 'rev-parse', 'HEAD')
            git(root, 'checkout', '-q', 'main')
            git(root, '-c', 'commit.gpgsign=false', 'merge', '--no-ff', '-qm', 'Synthetic fixture', 'candidate')
            integration = git(root, 'rev-parse', 'HEAD')
            environment = dict(os.environ, EXPECTED_BASE_SHA=base,
                               EXPECTED_HEAD_SHA=head, EXPECTED_TEST_SHA=integration)
            def run(**overrides):
                return subprocess.run(['bash', '-c', guard], cwd=root,
                                      env=dict(environment, **overrides), capture_output=True, text=True)
            accepted = run()
            self.assertEqual(accepted.returncode, 0, accepted.stderr)
            self.assertIn(integration, accepted.stdout)
            for field, value in [('EXPECTED_TEST_SHA', head), ('EXPECTED_BASE_SHA', head),
                                 ('EXPECTED_HEAD_SHA', base)]:
                with self.subTest(mismatched_event_field=field):
                    self.assertNotEqual(run(**{field: value}).returncode, 0)
            git(root, 'checkout', '-q', '--detach', head)
            self.assertNotEqual(run(EXPECTED_TEST_SHA=head).returncode, 0)
            # A two-parent commit with the base tree is not an integration diff.
            tree = git(root, 'rev-parse', base + '^{tree}')
            empty = git(root, '-c', 'commit.gpgsign=false', 'commit-tree', tree,
                        '-p', base, '-p', head, '-m', 'Empty integration fixture')
            git(root, 'checkout', '-q', '--detach', empty)
            rejected = run(EXPECTED_TEST_SHA=empty)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn('integration diff is empty', rejected.stdout)

            # Tree-identical preparation is accepted only from the authenticated
            # release App branch with a matching repo/base, before labeling.
            preparation = dict(
                PR_AUTHOR='fixture[bot]', BASE_REPO='danielbyon/development-process',
                HEAD_REPO='danielbyon/development-process', BASE_REF='main',
                HEAD_BRANCH='skill-release/prepare-v1.2.0-44',
                EXPECTED_APP_SLUG='fixture',
            )
            accepted_preparation = run(EXPECTED_TEST_SHA=empty, **preparation)
            self.assertEqual(accepted_preparation.returncode, 0, accepted_preparation.stdout)
            for field, value in (
                ('PR_AUTHOR', 'maintainer'),
                ('PR_AUTHOR', 'fixture[bot] '),
                ('BASE_REPO', 'other/repo'),
                ('BASE_REPO', ''),
                ('HEAD_REPO', 'fork/repo'),
                ('HEAD_REPO', ''),
                ('BASE_REF', 'release'),
                ('HEAD_BRANCH', 'feature/prepare'),
                ('HEAD_BRANCH', 'skill-release/prepare-v1.2.0-0'),
                ('EXPECTED_APP_SLUG', ''),
            ):
                with self.subTest(provenance=field, value=value):
                    rejected_preparation = run(
                        EXPECTED_TEST_SHA=empty,
                        **{**preparation, field: value},
                    )
                    self.assertNotEqual(rejected_preparation.returncode, 0)
                    self.assertIn('integration diff is empty', rejected_preparation.stdout)
            # Ordinary non-empty PRs still pass without preparation provenance.
            git(root, 'checkout', '-q', 'main')
            ordinary = run()
            self.assertEqual(ordinary.returncode, 0, ordinary.stderr)


if __name__ == '__main__':
    unittest.main()
