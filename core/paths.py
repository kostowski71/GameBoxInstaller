"""core.paths — GameBox Installer."""
from core.i18n import t, tf
import re
import unicodedata
from pathlib import Path

def slugify(name):
    text = unicodedata.normalize('NFKD', name.replace('ł', 'l').replace('Ł', 'L'))
    return re.sub(r'[^a-z0-9]+', '-', text.encode('ascii', 'ignore').decode().lower()).strip('-')


def natural(name):
    return [(1, int(x)) if x.isdigit() else (0, x.lower()) for x in re.split(r'(\d+)', name)]


def path_from(text):
    if not text.strip():
        raise ValueError(t('Uzupełnij ścieżkę.'))
    p = Path(text.strip()).expanduser()
    if not p.is_absolute():
        raise ValueError(t('Podaj pełną ścieżkę bezwzględną.'))
    # Lutris interpretuje zmienne w ścieżkach niektórych konfiguracji.
    if '\n' in str(p) or '\r' in str(p):
        raise ValueError(t('Niedozwolony znak w ścieżce.'))
    return p.resolve()


def exe_path(text):
    p = path_from(text)
    if not p.is_file() or p.suffix.lower() != '.exe':
        raise ValueError(t('Wskaż istniejący plik EXE gry.'))
    return p
