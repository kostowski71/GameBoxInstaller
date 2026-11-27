"""Application-owned UI strings. Polish source is the fallback; external logs are untouched."""
import json
import os
import re
from functools import lru_cache
from pathlib import Path

CATALOG_DIR = Path(__file__).resolve().parent.parent / 'translations'


def resolve_language(preference='auto', env=None):
    if preference in ('pl', 'en'):
        return preference
    env = os.environ if env is None else env
    locale = next((env.get(k) for k in ('LC_ALL', 'LC_MESSAGES', 'LANGUAGE', 'LANG') if env.get(k)), '')
    return 'pl' if re.match(r'^pl(?:[_\-.@: ]|$)', locale, re.I) else 'en'


@lru_cache(maxsize=1)
def language():
    # Inherit the parent UI language for worker processes, even if a new
    # preference was saved while the application was running.
    inherited = os.environ.get('GAMEBOX_UI_LANGUAGE')
    if inherited in ('pl', 'en'):
        return inherited
    try:
        data = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
        preference = json.loads((data / 'gamebox-installer/settings.json').read_text(encoding='utf-8')).get('language', 'auto')
    except (OSError, ValueError, AttributeError, TypeError):
        preference = 'auto'
    return resolve_language(preference)


@lru_cache(maxsize=4)
def catalog(lang):
    if lang == 'pl':
        return {}
    try:
        values = json.loads((CATALOG_DIR / (lang + '.json')).read_text(encoding='utf-8'))
        return {k: v for k, v in values.items() if isinstance(v, str)}
    except (OSError, ValueError, AttributeError):
        return {}


def t(message):
    return catalog(language()).get(message, message)


def tf(message, values):
    translated = t(message)
    fields = lambda text: set(int(x) for x in re.findall(r'\{(\d+)\}', text))
    if fields(translated) != set(values):
        translated = message
    return re.sub(r'\{(\d+)\}', lambda m: values[int(m.group(1))], translated)


def library_display_name(record):
    # The stored name never changes just because the UI language changes.
    return t('Gry lokalne') if record.get('name') == 'Gry lokalne' else record.get('name', '')
