"""core.install_session — GameBox Installer."""
from core.i18n import t, tf
import os
import re
import shutil
from pathlib import Path
from core.libraries import known_prefix_roots, prefix_root_checked

def active_prefix(prefix):
    p = Path(prefix).resolve()
    for proc in Path('/proc').glob('[0-9]*'):
        try:
            if proc.stat().st_uid != os.getuid() or proc.name == str(os.getpid()): continue
            env = (proc / 'environ').read_bytes().split(b'\0')
            for item in env:
                k, _, value = item.partition(b'=')
                if k in (b'WINEPREFIX', b'STEAM_COMPAT_DATA_PATH') and value:
                    other = Path(os.fsdecode(value)).resolve()
                    if other == p or other / 'pfx' == p or p / 'pfx' == other: return True
        except (OSError, ValueError, RuntimeError): pass
    return False


INSTALL_SESSION_ENV = 'GAMEBOX_INSTALL_SESSION'


INSTALL_QUIET_SECONDS = 5.0


def installation_processes(prefix, token, known=None, root_pid=0, excluded=(), proc_root=Path('/proc')):
    """Observe this prefix/session, not other Wine games. Also follow children
    whose environment was replaced. PID + start time protects against PID reuse.
    Return live processes, including service processes; never signal them.
    """
    prefix = Path(prefix).resolve()
    known = known or {}
    excluded = set(excluded) | {os.getpid()}
    snapshot = {}
    matched = set()
    for proc in proc_root.glob('[0-9]*'):
        try:
            pid = int(proc.name)
            if pid in excluded or proc.stat().st_uid != os.getuid(): continue
            stat = (proc / 'stat').read_text(errors='replace')
            end = stat.rfind(')')
            fields = stat[end+2:].split()
            if len(fields) < 20 or fields[0] in ('Z', 'X', 'x'): continue
            parent, start = int(fields[1]), fields[19]
            name = stat[stat.find('(')+1:end]
            try:
                argv = (proc / 'cmdline').read_bytes().split(b'\0')
                first = os.fsdecode(argv[0]).replace('\\','/').rsplit('/',1)[-1]
                if first: name = first
            except OSError: pass
            snapshot[pid] = (parent, start, name)
            if known.get(pid) == start or (root_pid and pid == root_pid): matched.add(pid)
            try:
                env = (proc / 'environ').read_bytes().split(b'\0')
            except OSError: continue
            for entry in env:
                key, _, value = entry.partition(b'=')
                if key == INSTALL_SESSION_ENV.encode() and value == token.encode():
                    matched.add(pid); break
                if key in (b'WINEPREFIX', b'STEAM_COMPAT_DATA_PATH') and value:
                    other = Path(os.fsdecode(value)).resolve()
                    if other == prefix or other / 'pfx' == prefix or prefix / 'pfx' == other:
                        matched.add(pid); break
        except (OSError, ValueError, RuntimeError, IndexError): continue
    # Parent relationships also find shell wrappers and children which strip env.
    changed = True
    while changed:
        children = {pid for pid, (parent, _, _) in snapshot.items() if parent in matched and pid not in matched}
        changed = bool(children); matched.update(children)
    return {pid: (snapshot[pid][1], snapshot[pid][2]) for pid in matched if pid in snapshot}


def installation_wait_command(command, env):
    """Use the very same classic Wine runner's server. UMU manages its own
    runtime, so do not launch its wineserver outside the runtime."""
    if not command or env.get('PROTONPATH'): return None
    binary = Path(command[0])
    if binary.name not in ('wine','wine64','wine-staging'): return None
    candidates = [binary.parent / 'wineserver', binary.resolve().parent / 'wineserver']
    for server in candidates:
        if server.is_file() and os.access(server, os.X_OK): return [str(server), '-w']
    return None


def installation_quiet(state, now, blocked):
    """Require a continuous quiet interval, reset on new activity."""
    if blocked:
        state['quiet_since'] = None
        return False
    if state['quiet_since'] is None: state['quiet_since'] = now
    return now - state['quiet_since'] >= INSTALL_QUIET_SECONDS


def owned_prefix_identity(prefix):
    """Identity of a directory created exclusively for this job."""
    import stat
    p = Path(prefix)
    st = p.lstat()
    if not stat.S_ISDIR(st.st_mode) or p.parent not in known_prefix_roots() or p.resolve() != p:
        raise ValueError(t('Prefiks nie jest zwykłym, osobnym katalogiem aplikacji.'))
    prefix_root_checked(p.parent)
    if st.st_uid != os.getuid():
        raise ValueError(t('Nie jesteś właścicielem prefiksu.'))
    return (st.st_dev, st.st_ino)


def prefix_has_mounts(prefix):
    # Also detects bind mounts, which os.path.ismount can miss.
    p = Path(prefix)
    for line in Path('/proc/self/mountinfo').read_text().splitlines():
        fields = line.split()
        if len(fields) < 5:
            raise RuntimeError(t('Nie można bezpiecznie sprawdzić punktów montowania.'))
        target = Path(re.sub(r'\\([0-7]{3})', lambda m: chr(int(m.group(1), 8)), fields[4]))
        if target == p or target.is_relative_to(p):
            return True
    return False


def cleanup_owned_prefix(job):
    """Return True on deletion, False while Wine is still using this prefix.
    Refuse unowned/replaced paths, mounted directories and uncertain registration.
    Never follow Wine's drive-letter symlinks or delete external game data.
    """
    p = Path(job['payload']['prefix'])
    if not job.get('owned_prefix') or job.get('registration_attempted'):
        raise ValueError(t('Nie można potwierdzić, że prefiks należy wyłącznie do tej operacji.'))
    if owned_prefix_identity(p) != job['owned_prefix']:
        raise ValueError(t('Katalog prefiksu został podmieniony. Nie usuwam go.'))
    if prefix_has_mounts(p):
        raise ValueError(t('W prefiksie znajduje się punkt montowania. Nie usuwam go.'))
    if active_prefix(p):
        return False
    # Python on Linux uses fd-based rmtree; never fall back to a symlink-unsafe variant.
    if not shutil.rmtree.avoids_symlink_attacks:
        raise RuntimeError(t('Brak bezpiecznej obsługi usuwania katalogów w tym Pythonie.'))
    if owned_prefix_identity(p) != job['owned_prefix']:
        raise ValueError(t('Katalog prefiksu zmienił się podczas sprawdzania.'))
    shutil.rmtree(p)
    return True
