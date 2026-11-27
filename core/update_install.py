"""Install a verified official release without executing downloaded Python or shell code.
The running GUI is replaced by this Qt-free helper before deployment.
"""
import ast
import contextlib
import hashlib
import io
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import deployment
from core.updates import VERSION, MAX_PACKAGE, version_key

MAX_EXPANDED = 128 * 1024 * 1024


def private_package(path):
    p = Path(path)
    if not p.is_absolute() or p.name != 'release.zip' or not p.parent.name.startswith('gamebox-update-'):
        raise ValueError('Unexpected update path.')
    parent = p.parent
    if parent.parent.resolve() != Path(tempfile.gettempdir()).resolve() or parent.is_symlink():
        raise ValueError('Unexpected update directory.')
    info = parent.stat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError('Update directory is not private.')
    f = p.lstat()
    if not stat.S_ISREG(f.st_mode) or f.st_uid != os.getuid() or f.st_size > MAX_PACKAGE:
        raise ValueError('Invalid update file.')
    return p


def discard(path):
    try:
        p = private_package(path)
        p.unlink()
        p.parent.rmdir()
    except (OSError, ValueError):
        pass


def extract_verified(p, digest, tag, destination):
    if not re.fullmatch(r'[a-f0-9]{64}', digest) or version_key(tag) <= version_key(VERSION):
        raise ValueError('Invalid update digest or version.')
    # Open once, hash and unpack from the exact same bytes (bounded ZIP size).
    with p.open('rb') as file:
        payload = file.read(MAX_PACKAGE + 1)
    if len(payload) > MAX_PACKAGE or hashlib.sha256(payload).hexdigest() != digest:
        raise ValueError('Update SHA-256 mismatch.')
    allowed = set(deployment.FILES) | set(deployment.DIRS) | {'docs', 'tests', '.gitignore', 'RELEASE_CHECKLIST.md'}
    with zipfile.ZipFile(io.BytesIO(payload)) as z:
        seen = set(); total = 0
        if len(z.infolist()) > 4000:
            raise ValueError('Too many archive entries.')
        for entry in z.infolist():
            name = entry.filename.rstrip('/')
            parts = name.split('/')
            mode = (entry.external_attr >> 16) & 0o170000
            if (not name or any(part in ('', '.', '..') for part in parts) or '\\' in name
                    or any(ord(c) < 32 for c in name) or parts[0] not in allowed
                    or name in seen or mode not in (0, stat.S_IFREG, stat.S_IFDIR)
                    or (mode == stat.S_IFDIR and not entry.is_dir())):
                raise ValueError('Unsafe archive entry: ' + name)
            seen.add(name); total += entry.file_size
            if total > MAX_EXPANDED:
                raise ValueError('Expanded update exceeds limit.')
            dest = destination.joinpath(*parts)
            if entry.is_dir():
                dest.mkdir(parents=True, exist_ok=True)
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                with z.open(entry) as source, dest.open('xb') as out:
                    shutil.copyfileobj(source, out)
    for name in deployment.FILES:
        if not (destination / name).is_file(): raise ValueError('Missing application file: ' + name)
    for name in deployment.DIRS:
        if not (destination / name).is_dir(): raise ValueError('Missing application directory: ' + name)
    version_ast = ast.parse((destination / 'core/updates.py').read_text(encoding='utf-8'))
    values = [ast.literal_eval(n.value) for n in version_ast.body if isinstance(n, ast.Assign)
              and any(isinstance(t, ast.Name) and t.id == 'VERSION' for t in n.targets)]
    if len(values) != 1 or not isinstance(values[0], str) or version_key(values[0]) != version_key(tag):
        raise ValueError('Package version does not match release tag.')
    for path in destination.rglob('*.py'):
        compile(path.read_bytes(), str(path), 'exec')


def handoff(info):
    if not deployment.installed_here(): raise RuntimeError('No managed installation.')
    p = private_package(info['path'])
    sys.stdout.flush(); sys.stderr.flush()
    os.execv(sys.executable, [sys.executable, str(Path(__file__).resolve()), str(p), info['sha256'], info['tag']])


def install(path, digest, tag):
    if not deployment.installed_here(): raise RuntimeError('No managed installation.')
    p = private_package(path)
    try:
        with tempfile.TemporaryDirectory(prefix='gamebox-update-stage-') as d:
            stage = Path(d)
            extract_verified(p, digest, tag, stage)
            # Only the trusted CURRENT deployment backend runs, not downloaded scripts.
            old = deployment.SOURCE
            try:
                deployment.SOURCE = stage
                deployment.run('install', keep_previous=True)
            finally:
                deployment.SOURCE = old
    finally:
        discard(p)


def main():
    output = io.StringIO(); code = 0
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
        try: install(*sys.argv[1:])
        except Exception as exc:
            print(f'Update failed: {exc}', file=sys.stderr); code = 1
    report = output.getvalue(); print(report, end='')
    log = None
    try:
        directory = deployment.data_root(Path.home().resolve(), 'XDG_DATA_HOME', '.local/share') / deployment.APP
        if os.getuid() == 0: raise RuntimeError('Root is unsupported.')
        directory.mkdir(parents=True, exist_ok=True); deployment.safe_directory(directory)
        target = ROOT.resolve(); resolved = directory.resolve()
        if resolved == target or target in resolved.parents or resolved in target.parents: raise RuntimeError('Data overlaps installation.')
        log = directory / 'update.log'; deployment.read_regular(log); deployment.write_atomic(log, report.encode())
    except Exception as exc:
        log = None; print(f'Cannot write update log: {exc}', file=sys.stderr)
    notify = shutil.which('notify-send')
    if notify:
        pl = os.environ.get('GAMEBOX_UI_LANGUAGE') == 'pl'
        title = ('Aktualizacja GameBox' if pl else 'GameBox update')
        msg = (('Aktualizacja nie powiodła się.' if pl else 'Update failed.') if code else ('Zaktualizowano. Uruchom ponownie GameBox z menu.' if pl else 'Updated. Launch GameBox again from the menu.'))
        try: subprocess.run([notify, '--', title, msg + '\n' + (str(log) if log else report[-400:])], timeout=5, check=False)
        except (OSError, subprocess.TimeoutExpired): pass
    return code


if __name__ == '__main__': sys.exit(main())
