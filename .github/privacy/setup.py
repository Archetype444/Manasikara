#!/usr/bin/env python3
"""Install the owner's private commit identity and local privacy hooks."""
import os
from pathlib import Path
import subprocess

ROOT = Path(subprocess.check_output(['git', 'rev-parse', '--show-toplevel']).decode().strip())
os.chdir(ROOT)
hooks = '.github/privacy/hooks'
current = subprocess.run(['git', 'config', '--local', '--get', 'core.hooksPath'], capture_output=True, text=True)
if current.returncode == 0 and current.stdout.strip() != hooks:
    raise SystemExit('Existing hooks are configured. Integrate the privacy hooks without removing existing protections.')
for key, value in [('user.name', 'Archetype444'), ('user.email', '235738739+Archetype444@users.noreply.github.com'), ('user.useConfigOnly', 'true'), ('core.hooksPath', hooks)]:
    subprocess.run(['git', 'config', '--local', key, value], check=True)
for path in (ROOT / hooks).iterdir():
    path.chmod(path.stat().st_mode | 0o111)
print('Configured noreply commits and privacy hooks for this checkout.')
