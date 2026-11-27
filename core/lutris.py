"""core.lutris — GameBox Installer."""
from core.i18n import t, tf
from core.lutris_api import prepare_lutris_api
from core.umu import find_umu
import os
import re
import shutil
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from core import settings as app_state
from core.install_session import active_prefix
from core.libraries import prefix_root_checked
from core.paths import exe_path, path_from
from core.settings import APPDATA

def lutris_running():
    # Nie zabijamy procesów. Wykrywamy natywnego klienta, nie nasz kreator.
    for p in Path('/proc').glob('[0-9]*'):
        try:
            if p.stat().st_uid != os.getuid() or p.name == str(os.getpid()):
                continue
            args = (p / 'cmdline').read_bytes().split(b'\0')
            if any(Path(os.fsdecode(a)).name in ('lutris', 'lutris.py') for a in args[:2] if a):
                return True
        except (OSError, ValueError):
            continue
    return False


def runner_command(runner, prefix, executable, args):
    env = os.environ.copy()
    for k in ('WINEARCH', 'WINEDLLOVERRIDES', 'WINE', 'WINELOADER', 'WINESERVER', 'PROTONPATH',
              'STEAM_COMPAT_DATA_PATH', 'LD_PRELOAD', 'GAMEID', 'STORE', 'PROTON_VERB'):
        env.pop(k, None)
    env['WINEPREFIX'] = str(prefix)
    if runner['kind'] == 'proton':
        umu = find_umu()
        if not umu or not (Path(runner['path']) / 'proton').is_file():
            raise ValueError(t('Brakuje umu-run lub wybranego Protona.'))
        env.update(PROTONPATH=runner['path'], GAMEID='umu-default', PROTON_VERB='waitforexitandrun')
        return [umu, str(executable), *args], env
    wine = Path(runner['path'])
    if not wine.is_file():
        raise ValueError(t('Nie znaleziono wybranego Wine.'))
    env['WINEARCH'] = 'win64'
    return [str(wine), str(executable), *args], env


OPTION_KEYS = ('dxvk','vkd3d','esync','fsync','Graphics')


PROFILES = {
    'Własny / domyślny': {},
    'Nowoczesna gra (Proton)': {'dxvk': True},
    'Klasyczna gra (Wine / WineD3D)': {'dxvk':False},
    'Problemy z synchronizacją': {'esync':False,'fsync':False},
    'Medal of Honor: Allied Assault (Mesa)': {'env':{'MESA_EXTENSION_MAX_YEAR':'2002'}},
}


PROTECTED_ENV = {'WINEPREFIX','WINEARCH','WINE','WINELOADER','WINESERVER','PROTONPATH','GAMEID','STORE','STEAM_COMPAT_DATA_PATH','PROTON_VERB','LD_PRELOAD','LD_LIBRARY_PATH','PATH'}


def parse_env(text):
    result = {}
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith('#'): continue
        key, sep, value = line.partition('='); key = key.strip()
        if not sep or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', key) or key in PROTECTED_ENV or '\x00' in value:
            raise ValueError(t('Nieprawidłowa lub chroniona zmienna: ') + key)
        if key in result: raise ValueError(t('Powtórzona zmienna: ') + key)
        result[key] = value
    return result


def apply_options(cfg, options, env, replace_env=False):
    for key in OPTION_KEYS:
        if key in options:
            value = options[key]
            if value is None: cfg.raw_runner_config.pop(key, None)
            else: cfg.raw_runner_config[key] = value
    if env or replace_env:
        merged = {} if replace_env else dict(cfg.raw_system_config.get('env') or {})
        merged.update(env)
        cfg.raw_system_config['env'] = merged
    cfg.update_cascaded_config()


def get_game_config(game_id):
    prepare_lutris_api()
    from lutris.game import Game
    g = Game(int(game_id)); cfg = g.config
    if not g.is_installed or g.runner_name != 'wine' or not cfg:
        raise ValueError(t('Gra nie jest zainstalowaną grą Wine.'))
    path = Path(cfg.game_config_path)
    if not path.is_file() or path.is_symlink(): raise ValueError(t('Brak zwykłego pliku konfiguracji gry.'))
    import hashlib
    return g, cfg, path, hashlib.sha256(path.read_bytes()).hexdigest()


def compatibility_read(game_id):
    g,cfg,path,digest = get_game_config(game_id)
    if int(g.id) != int(game_id): raise ValueError(t('Lutris zwrócił inny identyfikator gry.'))
    return {'id':int(g.id),'name':g.name,'config':str(path.resolve()),'digest':digest,'version':str(cfg.runner_config.get('version') or ''),
            'options':{k:cfg.raw_runner_config[k] for k in OPTION_KEYS if k in cfg.raw_runner_config},
            'env':dict(cfg.raw_system_config.get('env') or {})}


def compatibility_save(payload):
    if lutris_running(): raise ValueError(t('Zamknij Lutris całkowicie przed zapisem.'))
    g,cfg,path,digest = get_game_config(payload['id'])
    if int(g.id) != int(payload['id']) or str(path.resolve()) != payload['config'] or digest != payload['digest']:
        raise ValueError(t('Wpis lub plik konfiguracji zmienił się od odczytu. Wczytaj ponownie.'))
    prefix = str(cfg.game_config.get('prefix') or '').replace('$GAMEDIR',str(g.directory or ''))
    if not prefix or '$' in prefix: raise ValueError(t('Nieznany prefiks.'))
    pre=path_from(prefix)
    if not (pre/'system.reg').is_file() or not (pre/'drive_c').is_dir() or active_prefix(pre): raise ValueError(t('Niepełny lub używany prefiks.'))
    options = payload['options']; env = payload['env']
    if set(options)-set(OPTION_KEYS): raise ValueError(t('Nieobsługiwane opcje.'))
    # Nie zmieniamy runnera istniejącej gry, tylko jej ustawienia.
    backup = APPDATA / 'backups' / ('config-'+str(g.id)+'-'+uuid.uuid4().hex[:12]+'.yml')
    backup.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(path,backup)
    apply_options(cfg, options, env, True)
    cfg.save()
    print(t('Kopia konfiguracji:'),backup,flush=True)


def register(payload):
    """Uruchamiane jako osobny proces systemowego Pythona, przez API klienta Lutris."""
    if lutris_running():
        raise RuntimeError(t('Zamknij Lutris przed zapisem nowej gry (także ikonę w zasobniku).'))
    prepare_lutris_api()
    from lutris import settings
    from lutris.config import LutrisConfig
    from lutris.game import Game
    db = Path(settings.DB_PATH)
    if not db.is_file():
        raise RuntimeError(t('Nie znaleziono bazy Lutris. Uruchom go przynajmniej raz.'))
    p = payload
    prefix = path_from(p['prefix'])
    if not (prefix / 'drive_c').is_dir() or not (prefix / 'system.reg').is_file():
        raise ValueError(t('Prefiks nie został prawidłowo zainicjalizowany.'))
    exe = exe_path(p['exe'])
    work = path_from(p['work'])
    if not work.is_dir():
        raise ValueError(t('Katalog roboczy nie istnieje.'))
    if prefix.parent != prefix_root_checked(app_state.PREFIXES):
        raise ValueError(t('Nieprawidłowy prefiks.'))
    backup_dir = APPDATA / 'backups'
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = backup_dir / ('pga-' + datetime.now().strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:6] + '.db')
    with sqlite3.connect(db.as_uri() + '?mode=ro', uri=True) as src:
        existing = src.execute('SELECT id, name FROM games WHERE slug = ? OR directory = ?',
                               (p['slug'], str(prefix))).fetchall()
        if existing:
            raise RuntimeError(t('Istnieje już wpis o tej nazwie/slug lub prefiksie: ') + str(existing))
        with sqlite3.connect(backup) as dst:
            src.backup(dst)
    print(t('Kopia bazy:'), backup, flush=True)
    cfg_id = p['slug'] + '-lgi-' + uuid.uuid4().hex[:12]
    cfg = LutrisConfig(runner_slug='wine', game_config_id=cfg_id)
    cfg.raw_game_config.update(exe=str(exe), working_dir=str(work), prefix=str(prefix), arch='win64')
    if p['runner']:
        cfg.raw_runner_config['version'] = p['runner']
    cfg.raw_system_config.update(mangohud=p['mango'], gamemode=p['mode'])
    apply_options(cfg, p.get('options', {}), p.get('env', {}))
    game = Game()
    game.name = p['name']
    game.slug = p['slug']
    game.runner_name = 'wine'
    game.directory = str(prefix)  # odinstalowanie Lutris nie powinno usuwać plików z zewnętrznej biblioteki
    game.is_installed = True
    game.config = cfg
    game.save()
    # Weryfikacja odczytem, bez bezpośrednich modyfikacji SQLite.
    saved = Game(game.id)
    if not saved.is_installed or not saved.config or saved.config.game_config.get('exe') != str(exe):
        raise RuntimeError(t('Nie udało się potwierdzić zapisu. Sprawdź bibliotekę Lutris przed ponowieniem.'))
    if saved.config.runner_config.get('version') != p['runner']:
        raise RuntimeError(t('Wpis zapisano, ale runner różni się od wybranego. Sprawdź ustawienia Lutris.'))
    print(t('Zapisano grę:'), saved.name, 'ID:', saved.id, flush=True)
