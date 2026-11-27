#!/usr/bin/env python3
"""Build the updater-compatible ZIP from committed, reviewed source only."""
import ast
import hashlib
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import deployment

# Do not expand this list without considering already-installed updaters.
ALLOWED = set(deployment.FILES) | set(deployment.DIRS) | {
    'docs', 'tests', '.gitignore', 'RELEASE_CHECKLIST.md'
}

def git(*args):
    return subprocess.check_output(['git', '-C', str(ROOT), *args])

def main():
    if git('status', '--porcelain', '--untracked-files=no').strip():
        raise SystemExit('Commit or discard tracked changes before building a release.')
    tree = git('ls-tree', '-rz', 'HEAD').split(b'\0')
    paths = []
    for entry in filter(None, tree):
        info, raw = entry.split(b'\t', 1)
        name = raw.decode('utf-8')
        parts = PurePosixPath(name).parts
        if parts[0] not in ALLOWED:
            continue
        if info.split()[0] not in (b'100644', b'100755') or any(
            p in ('', '.', '..', '__pycache__') for p in parts
        ) or '\\' in name or any(ord(c) < 32 for c in name):
            raise SystemExit(f'Unexpected tracked release entry: {name!r}')
        paths.append(name)
    for name in deployment.FILES:
        if name not in paths:
            raise SystemExit(f'Missing required release file: {name}')
    for name in deployment.DIRS:
        if not any(p.startswith(name + '/') for p in paths):
            raise SystemExit(f'Missing required release directory: {name}')
    version_source = git('show', 'HEAD:core/updates.py').decode()
    versions = [ast.literal_eval(n.value) for n in ast.parse(version_source).body
                if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'VERSION' for t in n.targets)]
    if len(versions) != 1 or not isinstance(versions[0], str) or not re.fullmatch(r'\d+\.\d+\.\d+(?:\.\d+)?', versions[0]):
        raise SystemExit('Invalid committed VERSION.')
    target = ROOT / 'dist' / ('gamebox_installer_v' + versions[0].replace('.', '_') + '.zip')
    target.parent.mkdir(exist_ok=True)
    # ZIP contains only tracked, explicitly allowed paths, with executable bits retained.
    payload = git('archive', '--format=zip', 'HEAD', '--', *paths)
    import io
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        if archive.testzip() is not None or set(archive.namelist()) != set(paths) | {p for p in archive.namelist() if p.endswith('/')}:
            raise SystemExit('Invalid generated ZIP.')
    target.write_bytes(payload)
    print(f'{hashlib.sha256(payload).hexdigest()}  {target}')

if __name__ == '__main__':
    main()
