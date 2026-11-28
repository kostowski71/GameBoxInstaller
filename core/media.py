"""core.media — GameBox Installer."""
from core.i18n import t, tf
import json
import os
import re
import shutil
import subprocess
import tempfile
import uuid
import time
from pathlib import Path
from core.libraries import library_mount, library_records
from core.paths import path_from, slugify
from core.settings import HOME

def media_devices():
    result = subprocess.run(['lsblk', '-J', '-p', '-o', 'NAME,TYPE,FSTYPE,LABEL,MOUNTPOINTS'], capture_output=True, text=True, timeout=8)
    if result.returncode: raise RuntimeError(result.stderr.strip())
    devices = []
    def visit(row, image=False):
        typ = row.get('type'); fs = (row.get('fstype') or '').lower()
        image = image or typ == 'loop'
        if typ == 'rom' or (image and fs in ('iso9660', 'udf')):
            devices.append({'device':row['name'], 'label':row.get('label') or '', 'type':typ,
                            'mount':next((m for m in row.get('mountpoints') or [] if m), ''), 'fs':fs})
        for child in row.get('children') or []: visit(child, image)
    for row in json.loads(result.stdout).get('blockdevices', []): visit(row)
    return devices


def udisks(*args):
    binary = shutil.which('udisksctl')
    if not binary: raise ValueError(t('Brakuje udisksctl (pakiet udisks2). Możesz zamontować nośnik w Dolphinie.'))
    result = subprocess.run([binary, *args], capture_output=True, text=True, timeout=35,
                            env=dict(os.environ, LC_ALL='C'))
    if result.returncode: raise RuntimeError((result.stderr or result.stdout).strip())
    return result.stdout.strip()


def mount_device(device):
    row = next((d for d in media_devices() if d['device'] == device), None)
    if not row: raise ValueError(t('Urządzenie nie jest wykrywane jako nośnik optyczny/ISO.'))
    if not row['mount']:
        udisks('mount', '-b', device, '--options', 'ro')
        row = next((d for d in media_devices() if d['device'] == device), None)
    if not row or not row['mount']: raise RuntimeError(t('Nie znaleziono punktu montowania. Odśwież listę.'))
    return path_from(row['mount'])


def optical_blockers(device, root=''):
    """Best-effort, without root and without terminating any process."""
    fuser = shutil.which('fuser')
    if not fuser: return t('Brak fuser (pakiet psmisc).')
    args = [fuser, '-vm', '--', root] if root else [fuser, '-v', '--', device]
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=5, env=dict(os.environ, LC_ALL='C'))
        return (result.stdout + '\n' + result.stderr).strip() or t('Nie wykryto procesów dostępnych dla bieżącego użytkownika.')
    except (OSError, subprocess.SubprocessError) as e:
        return t('Diagnostyka fuser: ') + str(e)


def eject_optical(device):
    if not re.fullmatch(r'/dev/sr[0-9]+', device):
        raise ValueError(t('Wysuwanie dotyczy wyłącznie fizycznych napędów CD/DVD/BD.'))
    row = next((r for r in media_devices() if r['device'] == device and r['type'] == 'rom'), None)
    if not row: raise ValueError(t('Nie wykryto wybranego napędu optycznego.'))
    eject = shutil.which('eject')
    if not eject: raise ValueError(t('Brak polecenia eject. Zainstaluj pakiet eject lub util-linux (zależnie od dystrybucji).'))
    try:
        if row['mount']:
            udisks('unmount', '-b', device)
        # Standardowy eject również sprawdza montowanie i zajętość. Bez -f/-m.
        result = subprocess.run([eject, device], capture_output=True, text=True, timeout=15,
                                env=dict(os.environ, LC_ALL='C'))
        if result.returncode:
            raise RuntimeError((result.stderr or result.stdout).strip() or t('eject: kod ') + str(result.returncode))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as e:
        raise RuntimeError(str(e) + t('\nProcesy blokujące nośnik (jeśli widoczne):\n') + optical_blockers(device, row['mount'] if Path(row['mount'] or '/').is_mount() and row['mount'] else '')) from e
    return t('Wysunięto ') + device


def installer_env(env):
    # Only the setup processes: Lutris handles its own shortcuts.
    env = dict(env)
    old = env.get('WINEDLLOVERRIDES', '')
    env['WINEDLLOVERRIDES'] = ';'.join(x for x in (old, 'winemenubuilder.exe=d') if x)
    return env


def mount_iso(image):
    image = path_from(str(image))
    if not image.is_file() or image.suffix.lower() != '.iso': raise ValueError(t('Wskaż istniejący obraz ISO.'))
    out = udisks('loop-setup', '--read-only', '-f', str(image))
    match = re.search(r'/dev/loop\d+\b', out)
    if not match: raise RuntimeError(t('Nie udało się ustalić urządzenia ISO: ') + out)
    dev = match.group()
    try:
        # Udev może potrzebować chwili na rozpoznanie systemu plików.
        for _ in range(10):
            if any(d['device'] == dev for d in media_devices()): break
            time.sleep(.2)
        return mount_device(dev)
    except Exception as e:
        raise RuntimeError(tf('Obraz podpięto jako {1}, ale montowanie nie powiodło się. Sprawdź go w Dolphinie lub odłącz ręcznie. {3}', {1: f'{dev}', 3: f'{e}'})) from e


def mounted_root(path):
    p = path_from(str(path))
    if not p.is_dir(): raise ValueError(t('Katalog nośnika nie istnieje.'))
    if not p.is_mount() or p == Path('/') or p == HOME or any(p == Path(r['mount']['target']) for r in library_records()):
        raise ValueError(t('Wskaż główny katalog zamontowanego nośnika, a nie podkatalog.'))
    if library_mount(p)['fs'] not in ('iso9660','udf'): raise ValueError(t('Wskaż zamontowaną płytę lub obraz ISO/UDF.'))
    return p


def infer_media(src):
    for parent in Path(src).parents:
        if parent.is_mount() and parent != Path('/'):
            if parent.is_relative_to(Path('/run/media')) or parent.is_relative_to(Path('/media')):
                return parent
            break
    return None


def prefix_ready(prefix):
    """wineboot can exit before the Wine server finishes writing the registry."""
    p = Path(prefix)
    try:
        return (p / 'drive_c').is_dir() and (p / 'dosdevices').is_dir() and all(
            (p / name).is_file() and (p / name).stat().st_size > 0
            for name in ('system.reg', 'user.reg', 'userdef.reg'))
    except OSError:
        return False


def map_disc(prefix, root):
    prefix = path_from(str(prefix)); root = mounted_root(root)
    dosdevices = prefix / 'dosdevices'
    registry = prefix / 'system.reg'
    if not registry.is_file() or registry.is_symlink() or not dosdevices.is_dir() or dosdevices.is_symlink():
        raise ValueError(t('Niepełny lub nietypowy prefiks Wine.'))
    link = dosdevices / 'd:'
    marker = prefix / '.lgi-disc-d.json'
    if marker.is_symlink() or (marker.exists() and not marker.is_file()):
        raise ValueError(t('Nieprawidłowy plik informacji o mapowaniu D:.'))
    current = os.readlink(link) if link.is_symlink() else None
    if link.exists() and current is None: raise ValueError(t('D: nie jest zwykłym mapowaniem Wine; nie zmieniamy go.'))
    owned = None
    if marker.is_file():
        try:
            data = json.loads(marker.read_text())
            if isinstance(data, dict): owned = data.get('target')
        except (ValueError, OSError): pass
    if current is not None and current != str(root) and current != owned:
        raise ValueError(t('D: jest już zajęte przez inne mapowanie. Zmień je ręcznie w Winecfg lub odznacz opcję D:.'))
    if current != str(root):
        tmp = link.parent / ('.lgi-d-' + uuid.uuid4().hex)
        try:
            tmp.symlink_to(root, target_is_directory=True)
            os.replace(tmp, link)
        finally:
            if tmp.is_symlink(): tmp.unlink()
    # Replace the directory entry, not the contents of a possible hardlink.
    fd, tmp = tempfile.mkstemp(prefix='.gamebox-disc-', dir=prefix)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as out:
            json.dump({'target':str(root)}, out)
        os.replace(tmp, marker)
    finally:
        Path(tmp).unlink(missing_ok=True)


def scan_candidates(roots, installer=False, name='', limit=150):
    # Nie śledzimy dowiązań, nie skanujemy całego dysku. Maksymalnie 4 s / 20 tys. plików.
    candidates = {}; visited = 0; deadline = time.monotonic() + 4
    words = set(slugify(name).split('-')) - {'', 'the', 'of', 'and'}
    for root in roots:
        root = Path(root)
        if not root.is_dir() or root.is_symlink(): continue
        for folder, dirs, files in os.walk(root, followlinks=False):
            if time.monotonic() > deadline or visited >= 20000: break
            dirs[:] = sorted(d for d in dirs if not (Path(folder)/d).is_symlink())
            for file in files:
                visited += 1
                if time.monotonic() > deadline or visited >= 20000: break
                p = Path(folder)/file; low = p.stem.lower(); ext = p.suffix.lower()
                if p.is_symlink() or ext not in (('.exe', '.msi') if installer else ('.exe',)): continue
                if re.match(r'^(unins|uninst|unwise|cleanup|crashreport|crashpad|redist|vcredist|dxsetup|dotnet|repair)', low): continue
                is_setup = bool(re.search(r'(setup|install|autorun|cda_menu)', low)) or ext == '.msi'
                if installer and not is_setup: continue
                if not installer and is_setup: continue
                path_words = set(slugify(str(p.relative_to(root))).split('-'))
                score = 10 * len(words & path_words)
                if installer: score += 8 if low == 'setup' else 5 if low == 'install' else 2 if ext == '.msi' else 0
                else: score += 20 if slugify(p.stem).replace('-', '') == slugify(name).replace('-', '') else 0
                try: size = p.stat().st_size
                except OSError: continue
                candidates[str(p)] = (score, size)
    return sorted(candidates, key=lambda x: (-candidates[x][0], -candidates[x][1], x.casefold()))[:limit]
