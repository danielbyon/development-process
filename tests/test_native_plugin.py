"""Check the committed portable package and catalog references without installing it."""
from __future__ import annotations

import json
from pathlib import Path
import re
import runpy
import subprocess
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = Path('plugins/development-process')
SKILLS = ('development-orchestrator', 'development-review', 'delegation-executor')
CATALOGS = ('.agents/plugins/marketplace.json', '.claude-plugin/marketplace.json')
REPOSITORY = 'https://github.com/danielbyon/development-process.git'


def git(root: Path, *args: str) -> str:
    return subprocess.run(['git', *args], cwd=root, check=True, capture_output=True,
                          text=True).stdout.strip()


def validate_catalog(catalog: dict, repository: Path) -> None:
    """Inspect the pinned package in a local Git object database, never the worktree."""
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
        for name in SKILLS:
            skill = git(repository, 'show', f'{revision}:{path}/skills/{name}/SKILL.md')
            if f'Release SemVer: {manifest["version"]}' not in skill:
                raise ValueError('Referenced Skill version disagrees with manifest')
            policy = f'https://github.com/danielbyon/development-process/blob/{ref}/docs/PROCESS.md'
            if policy not in skill:
                raise ValueError('Referenced Skill policy disagrees with tag')


class NativePluginTests(unittest.TestCase):
    def test_portable_package_contains_only_manifest_skills_and_presentation_metadata(self):
        package = ROOT / PACKAGE
        self.assertTrue((package / 'plugin.json').is_file(), 'Portable manifest is missing')
        manifest = json.loads((package / 'plugin.json').read_text())
        self.assertEqual(manifest['name'], 'development-process')
        self.assertEqual(manifest['version'], '1.0.0')
        self.assertEqual(manifest['$schema'], 'https://agent-plugins.org/schemas/1.0.0/plugin.schema.json')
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
                self.assertEqual(skill.count('Release SemVer: 1.0.0'), 1)
                self.assertIn('https://github.com/danielbyon/development-process/blob/v1.0.0/docs/PROCESS.md', skill)
                self.assertNotRegex(skill, r'\{\{(?:release_tag|source_revision|policy_revision|builder_revision)\}\}')
                self.assertNotRegex(skill, r'(?m)^(?:Source|Policy|Builder) revision:')
                metadata = yaml.safe_load((paths[0].parent / 'agents/openai.yaml').read_text())
                self.assertTrue(metadata['interface']['short_description'])

    def test_orchestrator_skills_name_all_supported_installation_hosts(self):
        for name in ('development-orchestrator', 'development-review'):
            skill = (ROOT / PACKAGE / 'skills' / name / 'SKILL.md').read_text()
            paragraph = next(p for p in skill.split('\n\n')
                             if p.startswith('Successful release qualification does not install'))
            with self.subTest(skill=name):
                for host in ('ChatGPT Workspace', 'Codex', 'Claude Code', 'Grok Build'):
                    self.assertIn(host, paragraph)

    def test_release_guide_qualifies_grok_from_the_immutable_tag(self):
        guide = (ROOT / 'docs' / 'skill-releases.md').read_text()
        self.assertIn(
            'grok plugin install "$QUALIFICATION_CHECKOUT/plugins/development-process" --trust',
            guide,
        )
        self.assertIn('grok inspect --json', guide)
        self.assertIn(
            'it does not qualify Grok marketplace distribution or automatic updates.',
            guide,
        )

    def test_native_update_observation_is_authorized_and_isolated(self):
        guide = (ROOT / 'docs' / 'skill-releases.md').read_text()
        for requirement in (
            'separate Owner authorization',
            'isolated evaluator profile or workspace',
            'temporary qualification catalog revision',
            'unavailable to ordinary consumers',
            'retain the prior production ref',
        ):
            with self.subTest(requirement=requirement):
                self.assertIn(requirement, guide)

    def test_catalogs_have_stable_identity_and_no_unqualified_production_entries(self):
        for path in CATALOGS:
            with self.subTest(catalog=path):
                self.assertTrue((ROOT / path).is_file(), 'Native catalog is missing')
                catalog = json.loads((ROOT / path).read_text())
                self.assertEqual(catalog['name'], 'danielbyon-development-process')
                self.assertEqual(catalog['plugins'], [])
                validate_catalog(catalog, ROOT)
        if all((ROOT / path).is_file() for path in CATALOGS):
            self.assertEqual(json.loads((ROOT / CATALOGS[0]).read_text())['interface']['displayName'], 'Development Process')
            self.assertEqual(json.loads((ROOT / CATALOGS[1]).read_text())['owner']['name'], 'danielbyon')

    def test_catalog_validation_reads_older_tag_not_newer_development_checkout(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            git(root, 'init', '-q')
            git(root, 'config', 'user.name', 'Plugin contract test')
            git(root, 'config', 'user.email', 'plugin-test@example.invalid')
            package = root / PACKAGE
            package.mkdir(parents=True)
            manifest = package / 'plugin.json'
            manifest.write_text(json.dumps({'name': 'development-process', 'version': '1.0.0'}))
            for name in SKILLS:
                skill = package / 'skills' / name / 'SKILL.md'
                skill.parent.mkdir(parents=True)
                skill.write_text('Release SemVer: 1.0.0\nCanonical policy: https://github.com/danielbyon/development-process/blob/v1.0.0/docs/PROCESS.md\n')
            git(root, 'add', '.')
            git(root, 'commit', '-qm', 'Release package fixture')
            git(root, 'tag', 'v1.0.0')
            manifest.write_text(json.dumps({'name': 'development-process', 'version': '2.0.0'}))
            git(root, 'add', '.')
            git(root, 'commit', '-qm', 'Newer development fixture')
            entry = {'name': 'development-process', 'version': '1.0.0', 'source': {
                'source': 'git-subdir', 'url': REPOSITORY,
                'path': './plugins/development-process', 'ref': 'v1.0.0'}}
            validate_catalog({'plugins': [entry]}, root)
            entry['version'] = '2.0.0'
            with self.assertRaisesRegex(ValueError, 'version disagrees'):
                validate_catalog({'plugins': [entry]}, root)
            entry['version'] = '1.0.0'
            entry['source']['ref'] = 'main'
            with self.assertRaisesRegex(ValueError, 'release tag'):
                validate_catalog({'plugins': [entry]}, root)
            entry['source']['ref'] = 'v9.0.0'
            with self.assertRaises(subprocess.CalledProcessError):
                validate_catalog({'plugins': [entry]}, root)

    def test_ci_preserves_integration_diff_guard_and_runs_retained_suites(self):
        workflow = yaml.safe_load((ROOT / '.github/workflows/ci.yml').read_text())
        job = workflow['jobs']['committed-pr-diff']
        self.assertEqual(job['name'], 'Validate committed PR integration diff')
        for suite in ('test_native_plugin.py', 'test_workflow_contract.py', 'test_primary_main_fast_forward.py'):
            steps = [s for s in job['steps'] if suite in s.get('run', '')]
            self.assertEqual(len(steps), 1, f'Missing mandatory suite {suite}')
            self.assertNotIn('if', steps[0])
            self.assertNotIn('continue-on-error', steps[0])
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


if __name__ == '__main__':
    unittest.main()
