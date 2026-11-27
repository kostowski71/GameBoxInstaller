"""Per-user deployment backend for install.sh / uninstall.sh (stdlib only)."""
import contextlib
import fcntl
import io
import os
from pathlib import Path
import shutil
import shlex
import stat
import subprocess
import sys
import tempfile

APP = 'gamebox-installer'
LEGACY_APP = 'lutris-game-installer'
MARKER = '.gamebox-install'
LEGACY_MARKER = '.lgi-install'
SIGNATURE = b'GameBox Installer managed installation\n'
LEGACY_SIGNATURE = b'Lutris Game Installer managed installation\n'
SOURCE = Path(__file__).resolve().parent
FILES = ('main.py', 'gamebox_installer.py', 'launch.sh', 'install.sh',
         'uninstall.sh', 'deployment.py', 'README.md', 'README.en.md', 'requirements.txt',
         'LICENSE', 'THIRD_PARTY_NOTICES.md', 'DEVELOPMENT.md')
DIRS = ('core', 'ui', 'translations', 'resources')


def exists(path):
    return os.path.lexists(path)


def read_regular(path):
    if not exists(path):
        return None
    if not stat.S_ISREG(path.lstat().st_mode) or path.stat().st_uid != os.getuid():
        raise RuntimeError(f'Refusing to modify unexpected file: {path}')
    return path.read_bytes()


def write_atomic(path, content):
    if content is None:
        if exists(path):
            path.unlink()
        return
    fd, tmp = tempfile.mkstemp(prefix='.gamebox-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(content)
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def desktop_exec(path):
    # Desktop Entry Exec escaping: literal percent, quote and reserved chars.
    text = str(path).replace('%', '%%')
    text = ''.join('\\' + c if c in '\\"`$' else c for c in text)
    return '"' + text.replace('\\', '\\\\') + '"'


def active(target):
    prefix = os.fsencode(str(target) + '/')
    for entry in Path('/proc').glob('[0-9]*'):
        try:
            if int(entry.name) == os.getpid() or entry.stat().st_uid != os.getuid():
                continue
            args = (entry / 'cmdline').read_bytes().split(b'\0')
            # Ignore this installation's own shell and helper process.
            if any(arg.startswith(prefix) and arg.endswith((b'/main.py', b'/lutris_game_installer.py', b'/gamebox_installer.py')) for arg in args):
                return True
        except (OSError, ValueError):
            continue
    return False


def owned_dir(target):
    return (not target.is_symlink() and target.is_dir() and target.stat().st_uid == os.getuid()
            and read_regular(target / MARKER) == SIGNATURE)


def copy_payload(stage):
    for name in FILES:
        path = SOURCE / name
        if path.is_symlink() or not path.is_file():
            raise RuntimeError(f'Missing or invalid source: {path}')
        shutil.copy2(path, stage / name)
    for name in DIRS:
        path = SOURCE / name
        if path.is_symlink() or not path.is_dir():
            raise RuntimeError(f'Missing or invalid source: {path}')
        for item in path.rglob('*'):
            if item.is_symlink():
                raise RuntimeError(f'Source contains a symlink: {item}')
        shutil.copytree(path, stage / name, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '.git'))
    for name in ('launch.sh', 'install.sh', 'uninstall.sh'):
        (stage / name).chmod(0o755)
    (stage / MARKER).write_bytes(SIGNATURE)


def installed_here():
    target = Path.home().resolve() / '.local/opt' / APP
    try:
        return os.getuid() != 0 and SOURCE == target.resolve() and owned_dir(target)
    except (OSError, RuntimeError):
        return False


def legacy_owned(target):
    return (not target.is_symlink() and target.is_dir() and target.stat().st_uid == os.getuid()
            and read_regular(target / LEGACY_MARKER) == LEGACY_SIGNATURE)


def safe_directory(path):
    if path.is_symlink() or not path.is_dir() or path.stat().st_uid != os.getuid():
        raise RuntimeError(f'Unexpected directory: {path}')


def data_root(home, variable, fallback):
    path = Path(os.environ.get(variable) or home / fallback)
    if not path.is_absolute():
        raise RuntimeError(f'{variable} must be absolute.')
    return path.resolve()


def run(action, *, remove_shortcut=True, remove_settings=False, keep_previous=False):
    if os.getuid() == 0:
        raise RuntimeError('Run as your normal user, not root.')
    home = Path.home().resolve()
    data = data_root(home, 'XDG_DATA_HOME', '.local/share')
    config = data_root(home, 'XDG_CONFIG_HOME', '.config')
    opt = home / '.local/opt'
    bin_dir = home / '.local/bin'
    applications = data / 'applications'
    icons = data / 'icons/hicolor/scalable/apps'
    png_icons = data / 'icons/hicolor/256x256/apps'
    qt_dir = config / 'LocalTools'
    for directory in (opt, bin_dir, applications, icons, png_icons, qt_dir):
        directory.mkdir(parents=True, exist_ok=True)
    opt, bin_dir, applications, icons, png_icons, qt_dir = (d.resolve() for d in (opt, bin_dir, applications, icons, png_icons, qt_dir))
    target, old_target = opt / APP, opt / LEGACY_APP
    appdata, old_data = data / APP, data / LEGACY_APP
    launcher, old_launcher = bin_dir / APP, bin_dir / LEGACY_APP
    desktop, old_desktop = applications / (APP + '.desktop'), applications / (LEGACY_APP + '.desktop')
    icon, old_icon = icons / (APP + '.svg'), icons / (LEGACY_APP + '.svg')
    png_icon = png_icons / (APP + '.png')
    old_dev = applications / (LEGACY_APP + '.desktop.lgi-original')
    dev = applications / (APP + '.desktop.previous-development')
    qt, old_qt = qt_dir / 'GameBoxInstaller.conf', qt_dir / 'LutrisGameInstaller.conf'
    # Prevent deleting, replacing or moving overlapping locations, including unusual XDG roots.
    directories = (target, old_target, appdata, old_data)
    files = (launcher, old_launcher, desktop, old_desktop, icon, old_icon, png_icon, old_dev, dev, qt, old_qt)
    if len(set(directories + files)) != len(directories + files):
        raise RuntimeError('Installation paths overlap.')
    for d in directories:
        if any(d != other and (d in other.parents or other in d.parents) for other in directories):
            raise RuntimeError('Installation and user data overlap.')
        if any(d == f or d in f.parents for f in files):
            raise RuntimeError('Integration files overlap an application directory.')
        if exists(d): safe_directory(d)
    for path in directories + files:
        if any(ord(c) < 32 for c in str(path)):
            raise RuntimeError('Control characters in installation paths are unsupported.')
    # Lock both versions when the old lock exists; never remove a live lock inode.
    lockfile = opt / '.gamebox-installer.lock'
    old_lock = opt / '.lutris-game-installer.lock'
    with contextlib.ExitStack() as stack:
        for lock_path in ([old_lock] if exists(old_lock) else []) + [lockfile]:
            lock = stack.enter_context(os.fdopen(os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600), 'r+'))
            if lock_path.stat().st_uid != os.getuid(): raise RuntimeError('Unexpected deployment lock.')
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        had_target, had_old = exists(target), exists(old_target)
        if had_target and not owned_dir(target): raise RuntimeError(f'Unmanaged installation: {target}')
        if had_old and not legacy_owned(old_target): raise RuntimeError(f'Unmanaged old installation: {old_target}')
        if active(target) or active(old_target): raise RuntimeError('Close GameBox Installer and wait for its operations to finish, then retry.')
        if keep_previous and (action != 'install' or not had_target or had_old or exists(old_data)):
            raise RuntimeError('Automatic updates require an existing managed installation without pending legacy migration.')
        if action == 'uninstall' and not had_target:
            print('No managed installation found. User data unchanged.'); return
        if action == 'install' and exists(old_data) and exists(appdata):
            raise RuntimeError('Both old and new data directories exist. No data was merged or replaced. Resolve the conflict manually.')
        # Snapshot only our known integration files. Never touch a foreign shortcut or executable.
        snapshots = {p:read_regular(p) for p in (desktop, icon, png_icon, old_desktop, old_icon, old_dev, dev, qt, old_qt)}
        def managed(p, signature): return snapshots[p] is not None and signature in snapshots[p]
        def dev_shortcut(content):
            return content is not None and b'Name=Lutris Game Installer\n' in content and any(line.startswith(b'Exec=') and b'lutris_game_installer.py' in line for line in content.splitlines())
        if snapshots[desktop] is not None and not managed(desktop,b'X-GameBox-Managed=true\n'): raise RuntimeError(f'Foreign shortcut: {desktop}')
        if snapshots[icon] is not None and not managed(icon,b'<!-- GameBox managed asset -->'): raise RuntimeError(f'Foreign icon: {icon}')
        if snapshots[png_icon] is not None and not managed(png_icon,b'GameBox managed asset'):
            raise RuntimeError(f'Foreign icon: {png_icon}')
        if action == 'install':
            if snapshots[old_desktop] is not None and not (managed(old_desktop,b'X-LGI-Managed=true\n') or dev_shortcut(snapshots[old_desktop])): raise RuntimeError(f'Foreign old shortcut: {old_desktop}')
            if snapshots[old_icon] is not None and not managed(old_icon,b'<!-- LGI managed asset -->'): raise RuntimeError(f'Foreign old icon: {old_icon}')
            if snapshots[old_dev] is not None and not dev_shortcut(snapshots[old_dev]): raise RuntimeError(f'Unknown old shortcut backup: {old_dev}')
            if snapshots[qt] is not None and snapshots[old_qt] is not None: raise RuntimeError('Both old and new Qt settings exist; resolve the conflict manually.')
        links = {}
        for p in (launcher, old_launcher):
            if exists(p):
                if not p.is_symlink() or p.lstat().st_uid != os.getuid(): raise RuntimeError(f'Foreign command: {p}')
                dest = os.readlink(p)
                allowed = (str(target / 'launch.sh'),str(old_target / 'launch.sh')) if action == 'install' else (str(target / 'launch.sh'),)
                if dest not in allowed: raise RuntimeError(f'Foreign command: {p}')
                links[p]=dest
            else: links[p]=None
        work = Path(tempfile.mkdtemp(prefix='.gamebox-deploy-', dir=opt))
        stage = work / 'new'; previous = work / 'previous'; previous_old = work / 'previous-old'
        changed = set(); changed_links = set(); moved_data=False; published=False
        def change(p, content):
            changed.add(p); write_atomic(p, content)
        def link(p, dest):
            changed_links.add(p)
            if exists(p): p.unlink()
            if dest is not None: p.symlink_to(dest)
        try:
            if action == 'install':
                stage.mkdir(); copy_payload(stage)
                # Migrate data as a whole, without rewriting game or historical paths.
                if exists(old_data):
                    old_data.rename(appdata); moved_data=True
                if snapshots[old_qt] is not None:
                    change(qt,snapshots[old_qt]); change(old_qt,None)
                dev_content=snapshots[old_dev] or (snapshots[old_desktop] if dev_shortcut(snapshots[old_desktop]) else None)
                if dev_content is not None:
                    if snapshots[dev] not in (None,dev_content): raise RuntimeError('Conflicting development shortcut backups.')
                    change(dev,dev_content)
                if had_target: target.rename(previous)
                if had_old: old_target.rename(previous_old)
                stage.rename(target); published=True
                # Use a real PNG with an absolute desktop-entry path, not theme lookup.
                icon_value = str(png_icon).replace('\\', '\\\\')
                entry = ('[Desktop Entry]\nType=Application\nName=GameBox Installer\n'
                         'Comment=Install and manage Windows games in Lutris\n'
                         'Comment[pl]=Instaluj i zarządzaj grami Windows w Lutris\n'
                         f'Exec={desktop_exec(launcher)}\nIcon={icon_value}\nTerminal=false\n'
                         'Categories=Game;Utility;\nStartupNotify=true\nX-GameBox-Managed=true\n').encode()
                link(launcher,str(target / 'launch.sh')); link(old_launcher,None)
                change(desktop,entry); change(icon,(target / 'resources' / (APP+'.svg')).read_bytes())
                change(png_icon,(target / 'resources' / (APP+'.png')).read_bytes())
                for p in (old_desktop,old_icon,old_dev):
                    if snapshots[p] is not None: change(p,None)
            else:
                # Only settings files are optional deletions; never remove the data tree or backups.
                if remove_settings:
                    for p in (appdata/'settings.json',appdata/'libraries.json'):
                        snapshots[p]=read_regular(p)
                    for p in (appdata/'settings.json',appdata/'libraries.json',qt):
                        if snapshots[p] is not None: change(p,None)
                target.rename(previous)
                link(launcher,None)
                if remove_shortcut:
                    for p in (desktop,icon,png_icon):
                        if snapshots[p] is not None: change(p,None)
        except BaseException:
            try:
                if published: target.rename(stage)
                if previous.exists(): previous.rename(target)
                if previous_old.exists(): previous_old.rename(old_target)
                for p in changed_links:
                    if exists(p): p.unlink()
                    if links[p] is not None: p.symlink_to(links[p])
                for p in changed: write_atomic(p,snapshots[p])
                if moved_data: appdata.rename(old_data)
            except BaseException:
                print(f'Rollback incomplete; recovery files kept at {work}',file=sys.stderr); raise
            shutil.rmtree(work); raise
        if keep_previous:
            print(f'Previous program retained: {previous}')
            print(f'Restore after closing GameBox: bash {shlex.quote(str(previous / "install.sh"))} --no-deps')
        else:
            shutil.rmtree(work)
    if action == 'install':
        print(f'Installed: {target}\nLaunch from the application menu or run:\n  {launcher}')
        if moved_data: print(f'Migrated user data: {appdata}')
        if str(launcher.parent) not in os.environ.get('PATH','').split(os.pathsep): print(f'Note: {launcher.parent} is not in PATH.')
    else:
        print('Application removed. Games, runners, prefixes and backups preserved.')
        print('Settings and library list removed.' if remove_settings else 'User settings and library list preserved.')
        print('Menu shortcut and icon removed.' if remove_shortcut else 'Menu shortcut and icon retained; reinstall before using it.')
    print(f'User data: {appdata}')


def gui_uninstall(*, remove_shortcut=True, remove_settings=False):
    """Qt-free uninstall; retain result in user data even without a terminal."""
    output = io.StringIO()
    code = 0
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
        try:
            if not installed_here():
                raise RuntimeError('No managed installation at the running program location.')
            run('uninstall', remove_shortcut=remove_shortcut, remove_settings=remove_settings)
        except (OSError, RuntimeError) as exc:
            print(f'GameBox: {exc}', file=sys.stderr)
            code = 1
    report = output.getvalue()
    print(report, end='')
    log = None
    try:
        if os.getuid() == 0:
            raise RuntimeError('Refusing to write user logs as root.')
        data = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
        if not data.is_absolute():
            raise RuntimeError('XDG_DATA_HOME must be absolute.')
        directory = (data / APP).resolve()
        target = (Path.home() / '.local/opt' / APP).resolve()
        if directory == target or directory in target.parents or target in directory.parents:
            raise RuntimeError('User data overlaps installation.')
        directory.mkdir(parents=True, exist_ok=True)
        candidate = directory / 'uninstall.log'
        read_regular(candidate)
        write_atomic(candidate, report.encode('utf-8'))
        log = candidate
    except (OSError, RuntimeError) as exc:
        print(f'Could not save uninstall log: {exc}', file=sys.stderr)
    notify = shutil.which('notify-send')
    if notify:
        pl = os.environ.get('GAMEBOX_UI_LANGUAGE') == 'pl'
        title = ('GameBox Installer — odinstalowanie' if pl else 'GameBox Installer — uninstall')
        message = (('Nie udało się odinstalować aplikacji.' if pl else 'Uninstall failed.') if code else
                   ('Aplikacja usunięta. Gry i kopie zachowano.' if pl else 'Application removed. Games and backups preserved.'))
        if log is not None:
            message += '\n' + str(log)
        elif code:
            message += '\n' + report[-500:]
        try:
            subprocess.run([notify, '--', title, message], timeout=5, check=False,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (OSError, subprocess.TimeoutExpired):
            pass
    return code


if __name__ == '__main__':
    import argparse
    parser=argparse.ArgumentParser(description='GameBox Installer deployment')
    parser.add_argument('action',choices=('install','uninstall','uninstall-gui'))
    parser.add_argument('--keep-shortcut',action='store_true')
    parser.add_argument('--remove-settings',action='store_true')
    args=parser.parse_args()
    if args.action == 'install' and (args.keep_shortcut or args.remove_settings): parser.error('Uninstall options are not valid during installation.')
    options={'remove_shortcut':not args.keep_shortcut,'remove_settings':args.remove_settings}
    if args.action == 'uninstall-gui': sys.exit(gui_uninstall(**options))
    try: run(args.action,**options)
    except (OSError, RuntimeError) as exc: sys.exit(f'GameBox: {exc}')
