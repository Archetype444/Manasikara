"""Exercise privacy boundaries in disposable Git repositories."""
import hashlib
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('privacy_guard', HERE / 'guard.py')
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)
FAKE = 'private-test@example.invalid'


class PrivacyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=os.environ.get('TMPDIR'))
        self.root = Path(self.temp.name)
        self.env = os.environ.copy()
        for key in list(self.env):
            if key.startswith(('GIT_AUTHOR_', 'GIT_COMMITTER_')):
                self.env.pop(key)
        self.env['GIT_CONFIG_NOSYSTEM'] = '1'
        self.env['GIT_CONFIG_GLOBAL'] = str(self.root / 'empty-config')
        self.run_git('init', '-q')
        destination = self.root / '.github/privacy'
        shutil.copytree(HERE, destination, ignore=shutil.ignore_patterns('__pycache__'))
        script = destination / 'guard.py'
        text = script.read_text()
        start = text.index('PRIVATE_EMAIL_HASHES = ')
        end = text.index('\n', start)
        script.write_text(text[:start] + 'PRIVATE_EMAIL_HASHES = {' + repr(hashlib.sha256(FAKE.encode()).hexdigest()) + '}' + text[end:])
        self.guard = script
        self.run_python(destination / 'setup.py', check=True)

    def tearDown(self):
        self.temp.cleanup()

    def run_git(self, *args, check=True):
        return subprocess.run(['git', *args], cwd=self.root, env=self.env, capture_output=True, check=check)

    def run_python(self, script, *args, check=False, data=None):
        return subprocess.run([sys.executable, str(script), *args], cwd=self.root, env=self.env, input=data, capture_output=True, check=check)

    def stage(self, data):
        (self.root / 'data.txt').write_bytes(data)
        self.run_git('add', 'data.txt')

    def test_noreply_commit_succeeds(self):
        self.stage(b'ordinary application content')
        self.assertEqual(self.run_git('commit', '-qm', 'safe change', check=False).returncode, 0)

    def test_personal_identity_is_blocked(self):
        self.stage(b'content')
        self.run_git('config', 'user.email', FAKE)
        self.assertNotEqual(self.run_git('commit', '-qm', 'change', check=False).returncode, 0)

    def test_staged_private_email_is_blocked_without_echoing_it(self):
        self.stage(FAKE.upper().encode())
        result = self.run_git('commit', '-qm', 'change', check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn(FAKE.encode(), result.stderr.lower())

    def test_utf16_private_email_is_blocked(self):
        self.stage(FAKE.encode('utf-16-le'))
        self.assertNotEqual(self.run_python(self.guard, 'staged').returncode, 0)

    def test_private_commit_message_is_blocked(self):
        self.stage(b'content')
        self.assertNotEqual(self.run_git('commit', '-qm', FAKE, check=False).returncode, 0)

    def test_pre_push_checks_old_ancestry_behind_safe_tip(self):
        self.stage(b'content')
        # Deliberately fabricate an unsafe imported commit in this disposable fixture.
        self.run_git('config', 'user.email', FAKE)
        self.run_git('-c', 'core.hooksPath=/dev/null', 'commit', '-qm', 'old imported commit')
        self.run_git('config', 'user.email', guard.NOREPLY)
        self.run_git('commit', '--allow-empty', '-qm', 'safe recent commit')
        sha = self.run_git('rev-parse', 'HEAD').stdout.strip()
        result = self.run_python(self.guard, 'push', data=b'refs/heads/main ' + sha + b' refs/heads/main ' + b'0' * 40 + b'\n')
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn(FAKE.encode(), result.stderr.lower())

    def test_reintroduced_email_in_old_file_version_is_blocked(self):
        self.stage(FAKE.encode())
        self.run_git('-c', 'core.hooksPath=/dev/null', 'commit', '-qm', 'old imported content')
        self.stage(b'clean tip content')
        self.run_git('commit', '-qm', 'remove contact data')
        self.assertNotEqual(self.run_python(self.guard, 'all').returncode, 0)

    def test_hooks_stay_active_without_tracked_policy_files(self):
        shutil.rmtree(self.root / '.github')
        self.stage(FAKE.encode())
        self.assertNotEqual(self.run_git('commit', '-qm', 'upstream contribution', check=False).returncode, 0)


if __name__ == '__main__':
    unittest.main()
