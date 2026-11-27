"""core.libraries — GameBox Installer."""
from core.i18n import t, tf
import json
import os
import subprocess
import tempfile
from pathlib import Path
from core import settings as app_state
from core.settings import APPDATA, DATA, DEFAULT_PREFIXES, HOME, ROOT, STANDALONE, app_settings

def new_prefix(p):
    base = prefix_root_checked(app_state.PREFIXES, create=True)
    if p.parent != base:
        raise ValueError(t('Prefiks musi być osobnym podkatalogiem domyślnego katalogu środowisk.'))
    if p.exists() or p.is_symlink():
        raise ValueError(t('Środowisko gry już istnieje. Jeśli instalujesz dodatek, wybierz kafelek Mody, dodatki i patche w Dodaj grę. Dla nowej gry wybierz inną nazwę. Nie nadpisujemy istniejących plików.'))
    return p


LIBRARY_FILE = APPDATA / 'libraries.json'


LIBRARY_FS = {'btrfs','ext4','ext3','ext2','xfs','f2fs','zfs','ntfs','ntfs3','fuseblk','exfat'}


def library_mount(path):
    r=subprocess.run(['findmnt','-J','-n','-T',str(path),'-o','TARGET,SOURCE,FSTYPE,UUID'],capture_output=True,text=True,timeout=3,check=True)
    x=json.loads(r.stdout)['filesystems'][0]
    return {'target':x['target'],'source':x['source'],'fs':x['fstype'],'uuid':x.get('uuid') or ''}


def library_mount_matches(a,b):
    return a['target']==b['target'] and a['fs']==b['fs'] and (a['uuid']==b['uuid'] if a['uuid'] else a['source']==b['source'])


def prefix_root_checked(path, create=False):
    p=Path(path)
    if not p.is_absolute() or p.resolve()!=p or p.is_symlink(): raise ValueError(t('Nieprawidłowy katalog prefiksów.'))
    if p==DEFAULT_PREFIXES and not p.exists() and create: p.mkdir(parents=True,exist_ok=True)
    if not p.is_dir() or p.stat().st_uid!=os.getuid() or not os.access(p,os.W_OK|os.X_OK): raise ValueError(t('Katalog prefiksów jest niedostępny.'))
    try: m=library_mount(p)
    except (OSError,ValueError,KeyError,IndexError,subprocess.SubprocessError) as ex: raise ValueError(t('Nie można sprawdzić montowania katalogu prefiksów.')) from ex
    if m['fs'] not in {'btrfs','ext4','ext3','ext2','xfs','f2fs','zfs'}: raise ValueError(t('Prefiksy wymagają linuksowego systemu plików.'))
    if p!=DEFAULT_PREFIXES:
        record=next((r for r in app_settings()['prefix_roots'] if r['path']==str(p)),None)
        if not record or not library_mount_matches(record['mount'],m): raise ValueError(t('Dysk prefiksów odłączony lub zmieniony.'))
    return p


def known_prefix_roots():
    return list(dict.fromkeys([DEFAULT_PREFIXES]+[Path(r['path']) for r in app_settings()['prefix_roots']]))


def settings_prefix_record(path, records):
    p=Path(path).expanduser().resolve(strict=True)
    if p==DEFAULT_PREFIXES: return records
    if any(r['path']==str(p) for r in records):
        prefix_root_checked(p); return records
    m=library_mount(p)
    if p in (HOME,ROOT,Path('/'),Path(m['target'])) or p.stat().st_uid!=os.getuid() or not p.is_dir() or not os.access(p,os.W_OK|os.X_OK): raise ValueError(t('Wybierz osobny folder należący do użytkownika.'))
    if m['fs'] not in {'btrfs','ext4','ext3','ext2','xfs','f2fs','zfs'}: raise ValueError(t('Prefiksy wymagają Btrfs, ext4 lub innego linuksowego systemu plików.'))
    if p.is_relative_to(HOME):
        if any(x.startswith('.') for x in p.relative_to(HOME).parts): raise ValueError(t('Nie wybieraj ukrytych katalogów.'))
    elif m['target']=='/': raise ValueError(t('Poza katalogiem domowym wybierz osobno zamontowany dysk.'))
    for root in known_prefix_roots()+[Path(r['path']) for r in library_records()]+[STANDALONE,APPDATA,DATA]:
        if p==root or p.is_relative_to(root) or root.is_relative_to(p): raise ValueError(t('Katalog pokrywa się z inną biblioteką lub katalogiem aplikacji.'))
    if any(p.iterdir()): raise ValueError(t('Nowy katalog prefiksów musi być pusty.'))
    return records+[{'path':str(p),'mount':m}]


def library_records():
    try:
        rows=json.loads(LIBRARY_FILE.read_text(encoding='utf-8'))
        if not isinstance(rows,list): raise ValueError(t('Nieprawidłowy format bibliotek.'))
        return rows
    except FileNotFoundError: return []


def save_library_records(rows):
    APPDATA.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.libraries-',dir=APPDATA)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f: json.dump(rows,f,ensure_ascii=False,indent=2)
        os.replace(tmp,LIBRARY_FILE)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)


def library_available(row):
    try:
        p=Path(row['path'])
        return (p.is_dir() and not p.is_symlink() and p.resolve()==p and os.access(p,os.W_OK|os.X_OK) and library_mount_matches(row['mount'],library_mount(p)))
    except (OSError,ValueError,KeyError,IndexError,TypeError,subprocess.SubprocessError): return False


def library_add(path,name):
    p=Path(path).expanduser().resolve(strict=True)
    if not name.strip() or not p.is_dir() or not os.access(p,os.W_OK|os.X_OK): raise ValueError(t('Wskaż dostępny folder i podaj nazwę.'))
    m=library_mount(p)
    if m['fs'] not in LIBRARY_FS or p==Path(m['target']) or p==HOME or p==ROOT or p==Path('/') or any(p==r or p.is_relative_to(r) or r.is_relative_to(p) for r in known_prefix_roots()):
        raise ValueError(t('Wybierz osobny folder gier, nie cały dysk ani katalog prefiksów.'))
    if p.is_relative_to(HOME):
        if any(part.startswith('.') for part in p.relative_to(HOME).parts): raise ValueError(t('Nie wybieraj ukrytych katalogów systemowych.'))
    elif m['target']=='/' or m['target']==str(HOME): raise ValueError(t('Poza katalogiem domowym wybierz folder na osobno zamontowanym dysku.'))
    if p.stat().st_uid!=os.getuid(): raise ValueError(t('Folder musi należeć do użytkownika.'))
    rows=library_records()
    if any(p==Path(r['path']) or p.is_relative_to(Path(r['path'])) or Path(r['path']).is_relative_to(p) for r in rows): raise ValueError(t('Biblioteki nie mogą się pokrywać.'))
    rows.append({'name':name.strip(),'path':str(p),'mount':m}); save_library_records(rows)


def library_default():
    if LIBRARY_FILE.exists(): return
    STANDALONE.mkdir(parents=True,exist_ok=True)
    library_add(STANDALONE,'Gry lokalne')


def library_for(path):
    p=Path(path)
    return next((r for r in library_records() if p==Path(r['path']) or p.is_relative_to(Path(r['path']))),None)


def require_library_destination(dest):
    row=library_for(dest)
    if not row or Path(dest).parent!=Path(row['path']) or not library_available(row):
        raise ValueError(t('Wybierz osobny podfolder dostępnej biblioteki gier. Sprawdź montowanie dysku.'))
    return row
