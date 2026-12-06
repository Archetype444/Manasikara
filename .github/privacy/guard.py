#!/usr/bin/env python3
"""Check Git data without printing private values into public CI logs."""
import hashlib
from pathlib import Path
import re
import subprocess
import sys

OWNER = 'Archetype444'
NOREPLY = '235738739+Archetype444@users.noreply.github.com'
PRIVATE_EMAIL_HASHES = {'9e19f2d8048247c6452dee80ccc65f65f1922a28ebd43fdfe27ac764efccf7d4'}
LOCAL = re.compile(rb'[A-Za-z0-9._%+\-]+$')
DOMAIN = re.compile(rb'[A-Za-z0-9.\-]{1,253}\.[A-Za-z]{2,32}')
LOCAL_CHARS = frozenset(b'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._%+-')
DOMAIN_START = frozenset(b'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789')
IDENTITY = re.compile(rb'^(?:author|committer) (.*?) <([^>]+)> ', re.M)


def git(*args, data=None):
    return subprocess.check_output(['git', *args], input=data, stderr=subprocess.DEVNULL)


def private_value(data):
    """Recognize the known address, including ordinary UTF-16 representations."""
    if b'@' not in data:
        return False
    data = data.replace(b'\0', b'')
    # Start at @ signs instead of retrying a greedy email pattern at every byte.
    for marker in re.finditer(b'@', data):
        pos = marker.start()
        if pos == 0 or pos + 1 == len(data) or data[pos - 1] not in LOCAL_CHARS or data[pos + 1] not in DOMAIN_START:
            continue
        local = LOCAL.search(data[max(0, pos - 64):pos])
        domain = DOMAIN.match(data[pos + 1:pos + 255])
        if local and domain and hashlib.sha256((local[0] + b'@' + domain[0]).lower()).hexdigest() in PRIVATE_EMAIL_HASHES:
            return True
    return False


def owner_identity(data):
    return any(name.decode('utf-8', 'replace').casefold() == OWNER.casefold()
               and email.lower() != NOREPLY.encode().lower()
               for name, email in IDENTITY.findall(data.split(b'\n\n', 1)[0]))


def check_objects(tips):
    """Inspect full ancestry, so old clones cannot quietly restore old identities."""
    if not tips:
        return True
    oids = git('rev-list', '--objects', '--no-object-names', *tips).splitlines()
    process = subprocess.Popen(['git', 'cat-file', '--batch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    bad_identity = bad_value = False
    for oid in oids:
        process.stdin.write(oid + b'\n'); process.stdin.flush()
        header = process.stdout.readline().split()
        if len(header) != 3:
            raise RuntimeError('Incomplete Git object inspection')
        kind, size = header[1], int(header[2])
        data = process.stdout.read(size); process.stdout.read(1)
        bad_value |= private_value(data)
        if kind == b'commit':
            bad_identity |= owner_identity(data)
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError('Git object inspection failed')
    if bad_identity or bad_value:
        print('PRIVACY BLOCK: private contact data or an unsafe owner commit identity was found. Nothing sensitive is printed here.', file=sys.stderr)
        return False
    return True


def staged():
    for kind in ('GIT_AUTHOR_IDENT', 'GIT_COMMITTER_IDENT'):
        identity = git('var', kind)
        email = re.search(rb'<([^>]+)>', identity)
        if not email or email[1].decode().lower() != NOREPLY.lower():
            print('PRIVACY BLOCK: configure the repository noreply identity with setup.py before committing.', file=sys.stderr)
            return False
    paths = git('diff', '--cached', '--name-only', '--diff-filter=ACMR', '-z').split(b'\0')
    for path in filter(None, paths):
        if private_value(path) or private_value(git('show', ':' + path.decode('utf-8', 'surrogateescape'))):
            print('PRIVACY BLOCK: staged contact data was detected; no private values are printed.', file=sys.stderr)
            return False
    return True


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if mode == 'staged':
        okay = staged()
    elif mode == 'message':
        okay = not private_value(Path(sys.argv[2]).read_bytes())
        if not okay:
            print('PRIVACY BLOCK: remove private contact data from the commit message.', file=sys.stderr)
    elif mode == 'push':
        tips = []
        for line in sys.stdin:
            fields = line.split()
            if len(fields) != 4:
                raise RuntimeError('Invalid pre-push input')
            if set(fields[1]) != {'0'}:
                tips.append(fields[1])
        okay = check_objects(sorted(set(tips)))
    elif mode == 'all':
        tips = git('for-each-ref', '--format=%(objectname)', 'refs/heads', 'refs/remotes/origin', 'refs/tags').decode().splitlines()
        okay = check_objects(sorted(set(tips)))
    else:
        raise RuntimeError('Unknown privacy check mode')
    if okay:
        print('Privacy check passed.')
    return 0 if okay else 1


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception:
        print('PRIVACY BLOCK: verification could not complete. Resolve the check before publishing.', file=sys.stderr)
        sys.exit(1)
