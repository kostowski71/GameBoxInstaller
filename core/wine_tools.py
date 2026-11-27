"""core.wine_tools — GameBox Installer."""
from core.i18n import t, tf
from core.lutris_api import prepare_lutris_api
import os
import re
import shutil
import sqlite3
from pathlib import Path
from core.lutris import runner_command
from core.paths import path_from
from core.runner_discovery import runners
from core.settings import HOME

COMPONENTS = [
    ('Visual C++', 'vcrun2005', 'Visual C++ 2005 — msvcr80, msvcp80'),
    ('Visual C++', 'vcrun2008', 'Visual C++ 2008 — msvcr90, msvcp90'),
    ('Visual C++', 'vcrun2010', 'Visual C++ 2010 — msvcr100, msvcp100'),
    ('Visual C++', 'vcrun2012', 'Visual C++ 2012 — msvcr110, msvcp110'),
    ('Visual C++', 'vcrun2013', 'Visual C++ 2013 — msvcr120, msvcp120'),
    ('Visual C++', 'vcrun2022', t('Visual C++ 2015–2022 — współczesny pakiet runtime')),
    ('DirectX', 'd3dx9', t('Dodatkowe biblioteki D3DX9; nie zastępuje DXVK')),
    ('DirectX', 'd3dx9_43', t('D3DX9_43.dll — ostatnia wersja D3DX9')),
    ('DirectX', 'd3dx10', t('Dodatkowe biblioteki D3DX10')),
    ('DirectX', 'd3dx11_43', t('Dodatkowa biblioteka D3DX11_43.dll')),
    ('DirectX', 'd3dcompiler_43', t('Kompilator shaderów DirectX 43')),
    ('DirectX', 'd3dcompiler_47', t('Kompilator shaderów DirectX 47')),
    ('DirectX', 'xact', t('Starsze biblioteki audio XACT/XAudio')),
    ('DirectX', 'xinput', t('Biblioteki XInput dla kontrolerów')),
    ('Multimedia', 'physx', t('NVIDIA PhysX — starsze gry korzystające z tego silnika')),
    ('Multimedia', 'openal', t('OpenAL — przestrzenny dźwięk')),
    ('Multimedia', 'quartz', t('Microsoft DirectShow — multimedia i filmy')),
    ('.NET', 'dotnet35', t('.NET Framework 3.5 — może zmienić konfigurację prefiksu')),
    ('.NET', 'dotnet40', t('.NET Framework 4.0 — tylko gdy wymagany')),
    ('.NET', 'dotnet48', t('.NET Framework 4.8 — tylko gdy wymagany')),
    ('Czcionki', 'corefonts', t('Podstawowe czcionki Microsoft, np. Arial i Times New Roman')),
    ('Czcionki', 'tahoma', t('Tahoma — czcionka starszych programów i menu')),
]


def resolve_tool_runner(version, arch='win64'):
    version = str(version or '')
    if version.lower() in ('system', 'system wine', 'winehq-staging', 'winehq-devel', 'wine-development'):
        binary = shutil.which('wine')
        if binary:
            return {'name': version, 'kind': 'wine', 'path': binary, 'arch': arch}
    matches = [r for r in runners() if r['name'] == version]
    if not matches and version:
        matches = [r for r in runners() if r['name'].removesuffix('-x86_64') == version.removesuffix('-x86_64')]
    if len(matches) == 1:
        r = dict(matches[0], arch=arch)
        if r['kind'] == 'proton' and arch == 'win32':
            raise ValueError(t('Proton nie obsługuje samodzielnego prefiksu win32.'))
        return r
    raise ValueError(t('Nie można jednoznacznie ustalić lokalnego runnera: ') + (version or t('(domyślny)')) + t('. Ustaw konkretną wersję w Lutris i odśwież.'))


def library_games():
    prepare_lutris_api()
    from lutris import settings
    from lutris.game import Game
    db = Path(settings.DB_PATH)
    with sqlite3.connect(db.as_uri() + '?mode=ro', uri=True) as conn:
        rows = conn.execute("SELECT id, name FROM games WHERE installed = 1 AND runner = 'wine' ORDER BY name COLLATE NOCASE").fetchall()
    games = []
    for game_id, name in rows:
        entry = {'id': game_id, 'name': name, 'prefix': '', 'version': '', 'arch': 'win64', 'error': ''}
        try:
            g = Game(game_id)
            cfg = g.config
            prefix = cfg.game_config.get('prefix')
            if not prefix: raise ValueError(t('Brak jawnej ścieżki prefiksu w konfiguracji Lutris.'))
            prefix = str(prefix).replace('$GAMEDIR', str(g.directory or ''))
            if '$' in prefix: raise ValueError(t('Nierozpoznana zmienna w ścieżce prefiksu.'))
            p = path_from(prefix)
            if p == HOME or p == Path('/') or not (p / 'drive_c').is_dir() or not (p / 'system.reg').is_file():
                raise ValueError(t('Brak prawidłowego istniejącego prefiksu Wine.'))
            entry['prefix'] = str(p)
            entry['version'] = str(cfg.runner_config.get('version') or '')
            # Rejestr prefiksu jest źródłem architektury (ustawienie auto nie wystarcza).
            with (p / 'system.reg').open(errors='replace') as reg:
                head = reg.read(2048)
            entry['arch'] = 'win32' if '#arch=win32' in head else 'win64'
            entry['runner'] = resolve_tool_runner(entry['version'], entry['arch'])
        except Exception as e:
            entry['error'] = str(e)
        games.append(entry)
    return games


def installed_verbs(prefix):
    # Winetricks zapisuje nazwy wykonanych verbs w winetricks.log.
    log = Path(prefix) / 'winetricks.log'
    if not log.is_file(): return set()
    return {line.strip() for line in log.read_text(errors='replace').splitlines() if re.fullmatch(r'[a-zA-Z0-9_]+', line.strip())}


def tool_command(game, tool, args):
    prefix = path_from(game['prefix'])
    if not (prefix / 'system.reg').is_file() or not (prefix / 'drive_c').is_dir():
        raise ValueError(t('Prefiks nie istnieje lub jest niepełny.'))
    runner = resolve_tool_runner(game['version'], game['arch'])
    if runner['kind'] == 'proton':
        return runner_command(runner, prefix, tool, args)
    wine = Path(runner['path'])
    command, env = runner_command(runner, prefix, tool, args)
    env.pop('WINEARCH', None)  # nie zmieniamy architektury istniejącego prefiksu
    if tool == 'winetricks':
        wt = shutil.which('winetricks')
        if not wt: raise ValueError(t('Brak systemowego winetricks. Zainstaluj: sudo dnf install winetricks'))
        env['WINE'] = str(wine)
        if (wine.parent / 'wineserver').is_file(): env['WINESERVER'] = str(wine.parent / 'wineserver')
        env['PATH'] = str(wine.parent) + os.pathsep + env.get('PATH', '')
        command = [wt, *args]
    return command, env
