"""core.settings — GameBox Installer."""
from core.i18n import t, tf
import json
import os
import tempfile
from pathlib import Path

HOME = Path.home()


DATA = Path(os.environ.get('XDG_DATA_HOME', HOME / '.local/share'))


# Preserve existing game paths; only new installations use the new default.
ROOT = HOME / ('Games/Lutris' if (HOME / 'Games/Lutris').is_dir() else 'Games/GameBox')


PREFIXES = ROOT / 'Prefixes'


STANDALONE = ROOT / 'Standalone'


APPDATA = DATA / 'gamebox-installer'


DEFAULT_PREFIXES = PREFIXES


SETTINGS_FILE = APPDATA / 'settings.json'


DEFAULT_SETTINGS = {'prefix_root':str(DEFAULT_PREFIXES),'prefix_roots':[], 'backup_folder':str(HOME),
    'library':'','game_runner':'','setup_runner':'','options':{},'auto_disc':True,'remember_dirs':True,'language':'auto'}


def app_settings():
    try: data=json.loads(SETTINGS_FILE.read_text(encoding='utf-8'))
    except FileNotFoundError: data={}
    if not isinstance(data,dict): raise ValueError(t('Nieprawidłowy plik settings.json.'))
    return {**DEFAULT_SETTINGS,**data}


def save_app_settings(data):
    APPDATA.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.settings-',dir=APPDATA)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f: json.dump(data,f,ensure_ascii=False,indent=2)
        os.replace(tmp,SETTINGS_FILE)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)


PREFIXES=Path(app_settings()['prefix_root'])


ENTRYPOINT = Path(__file__).resolve().parent.parent / 'gamebox_installer.py'
