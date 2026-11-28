"""core.games — GameBox Installer."""
from core.i18n import t, tf
from core.lutris_api import prepare_lutris_api
import json
import os
import re
import shutil
import sqlite3
import subprocess
import uuid
import tempfile
from datetime import datetime
from pathlib import Path
from core import settings as app_state
from core.install_session import active_prefix, owned_prefix_identity, prefix_has_mounts
from core.libraries import known_prefix_roots, library_available, library_for, library_records, new_prefix, prefix_root_checked
from core.lutris import PROTECTED_ENV, get_game_config, lutris_running
from core.media import prefix_ready
from core.paths import exe_path, path_from, slugify
from core.settings import APPDATA, HOME, ROOT, STANDALONE

def managed_path(value, base=None):
    if not isinstance(value, str) or not value.strip(): return ''
    value = value.replace('$GAMEDIR', base or '') if base else value
    if '$' in value or '\x00' in value or '\n' in value: return ''
    p = Path(value).expanduser()
    if not p.is_absolute():
        if not base: return ''
        p = Path(base) / p
    try: return str(p.resolve())
    except (OSError, RuntimeError): return ''


def manager_inventory():
    prepare_lutris_api()
    from lutris import settings
    from lutris.game import Game
    db = Path(settings.DB_PATH)
    with sqlite3.connect(db.as_uri()+'?mode=ro', uri=True) as conn:
        rows = conn.execute('SELECT id,name,runner,installed,directory FROM games ORDER BY name COLLATE NOCASE').fetchall()
    out=[]
    for gid,name,runner,installed,directory in rows:
        e={'id':gid,'name':name or t('(bez nazwy)'),'runner_type':runner or '', 'installed':bool(installed),
           'directory':managed_path(directory),'prefix':'','exe':'','work':'','version':'','config':'','config_digest':'','identity':None,'error':'','prefix_known':runner!='wine'}
        if runner=='wine' or installed:
            try:
                g=Game(gid); cfg=g.config
                if cfg:
                    raw=cfg.game_config
                    e['prefix']=managed_path(raw.get('prefix'),e['directory'])
                    e['prefix_known']=runner!='wine' or bool(e['prefix'])
                    e['exe']=managed_path(raw.get('exe'),e['directory'])
                    e['work']=managed_path(raw.get('working_dir'),e['directory'])
                    e['version']=str(cfg.runner_config.get('version') or '')
                    c=Path(cfg.game_config_path) if cfg.game_config_path else None
                    if c and c.is_file() and not c.is_symlink():
                        import hashlib
                        e['config']=str(c); e['config_digest']=hashlib.sha256(c.read_bytes()).hexdigest()
                elif runner=='wine': e['error']=t('Brak konfiguracji Wine.')
            except Exception as ex: e['error']=str(ex)
        out.append(e)
    for e in out:
        p=e['prefix']
        if p:
            try: e['identity']=list(manager_prefix_identity(Path(p)))
            except (OSError,ValueError): pass
        e['shared']=[x['name'] for x in out if p and x['id']!=e['id'] and x['prefix']==p]
        e['exe_state']='nieustalony' if not e['exe'] else ('OK' if Path(e['exe']).is_file() else 'brak / niedostępny dysk')
        e['prefix_state']='nieustalony' if not p else ('OK' if (Path(p)/'system.reg').is_file() and (Path(p)/'drive_c').is_dir() else 'brak / niepełny')
    unknown=[e['name'] for e in out if e['runner_type']=='wine' and e['installed'] and not e['prefix_known']]
    refs=[Path(e[k]) for e in out for k in ('prefix','directory','exe','work') if e[k]]
    protected_old={m['source'] for _,m in prefix_move_records() if 'source' in m and any(e['id']==m['id'] and e['prefix']==m.get('destination') for e in out)}
    orphans=[]
    for root in known_prefix_roots():
        try: prefix_root_checked(root)
        except (OSError,ValueError,subprocess.SubprocessError): continue
        for p in sorted(root.iterdir()):
            if p.is_symlink() or not p.is_dir(): continue
            real=p.resolve()
            if str(real) in protected_old: continue
            if any(r==real or r.is_relative_to(real) for r in refs): continue
            try: identity=list(manager_prefix_identity(real))
            except (OSError,ValueError): identity=None
            orphans.append({'path':str(real),'identity':identity,'state':t('Niepowiązany katalog – do ręcznej weryfikacji') if not unknown else t('Niepewny – część konfiguracji nieodczytana')})
    return {'games':out,'orphans':orphans,'unknown':unknown}


def manager_entry(gid):
    entries=manager_inventory()['games']
    e=next((g for g in entries if g['id']==int(gid)),None)
    if not e: raise ValueError(t('Nie znaleziono gry. Odśwież bibliotekę.'))
    return e


def manager_size(path):
    p=Path(path)
    # Nie skanujemy całego dysku, katalogu domowego ani katalogów systemowych.
    if not p.is_absolute() or not p.is_dir() or p in (HOME,Path('/'),Path('/mnt'),Path('/run/media'),ROOT,app_state.PREFIXES,STANDALONE) or p.is_mount() or p in [Path(r['path']) for r in library_records()]:
        raise ValueError(t('Nie można bezpiecznie określić katalogu gry.'))
    if not (p.is_relative_to(HOME) or p.is_relative_to(Path('/mnt')) or p.is_relative_to(Path('/run/media')) or (library_for(p) and library_available(library_for(p)))):
        raise ValueError(t('Katalog poza obsługiwanymi lokalizacjami.'))
    r=subprocess.run(['du','-s','-B1','-x','--',str(p)],capture_output=True,text=True,check=True)
    return int(r.stdout.split()[0])


def manager_sizes(e):
    result={}
    p=Path(e['prefix']) if e['prefix'] else None
    # Katalog EXE jest tylko przybliżeniem; nie zakładamy, że obejmuje całą grę.
    exe=Path(e['exe']) if e['exe'] else None
    for key,path in [('prefix',p),('exe_folder',exe.parent if exe else None)]:
        if not path: continue
        if key=='exe_folder' and p and path.is_relative_to(p):
            result[key]={'included':True}; continue
        try: result[key]={'bytes':manager_size(path),'path':str(path)}
        except Exception as ex: result[key]={'error':str(ex)}
    return result


def manager_check_linux_dir(p):
    if not p.is_dir() or p.is_symlink(): raise ValueError(t('Wskaż istniejący zwykły folder.'))
    r=subprocess.run(['findmnt','-n','-o','FSTYPE','-T',str(p)],capture_output=True,text=True,check=True)
    if r.stdout.strip() not in ('btrfs','ext4','ext3','xfs','f2fs','zfs','ext2'):
        raise ValueError(t('Kopie prefiksu wymagają linuksowego systemu plików (np. Btrfs, ext4). NTFS nie jest obsługiwany.'))


def manager_safe_prefix(e):
    if lutris_running(): raise ValueError(t('Zamknij Lutris, również ikonę w zasobniku.'))
    if not e['installed'] or e['runner_type']!='wine' or not e['prefix']: raise ValueError(t('Brak zainstalowanego prefiksu Wine.'))
    p=Path(e['prefix'])
    manager_prefix_identity(p) # ograniczenie do własnego, osobnego katalogu aplikacji
    if not (p/'system.reg').is_file() or not (p/'drive_c').is_dir(): raise ValueError(t('Niepełny prefiks.'))
    if prefix_has_mounts(p) or active_prefix(p): raise ValueError(t('Prefiks jest zajęty lub zawiera zamontowany nośnik.'))
    return p


def cleanup_stage(stage, identity):
    if not stage.exists() or stage.is_symlink(): return False
    if manager_folder_identity(stage)!=list(identity) or prefix_has_mounts(stage) or not shutil.rmtree.avoids_symlink_attacks:
        return False
    shutil.rmtree(stage)
    return True


def manager_backup(e, folder):
    p=manager_safe_prefix(e); identity=manager_prefix_identity(p)
    dest=Path(folder).expanduser().resolve(); manager_check_linux_dir(dest)
    if dest==p or dest.is_relative_to(p): raise ValueError(t('Kopia nie może znajdować się wewnątrz prefiksu.'))
    config=Path(e['config']) if e['config'] else None
    if not config or not config.is_file() or config.is_symlink(): raise ValueError(t('Brak konfiguracji Lutris.'))
    stage=Path(tempfile.mkdtemp(prefix='.gamebox-backup-',dir=dest)); stage_id=manager_folder_identity(stage)
    final=dest/('GameBox-'+(slugify(e['name']) or 'gra')+'-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:8])
    try:
        subprocess.run(['cp','-a','--reflink=auto','--',str(p),str(stage/'prefix')],check=True)
        if manager_prefix_identity(p)!=identity or active_prefix(p) or lutris_running(): raise ValueError(t('Prefiks zmienił się lub został uruchomiony podczas kopiowania.'))
        shutil.copy2(config,stage/'config.yml')
        (stage/'manifest.json').write_text(json.dumps({'format':'GameBox-prefix-backup-1','name':e['name'],'id':e['id'],'original_prefix':str(p),'exe':e['exe'],'shared':e['shared'],'external_files_included':False},ensure_ascii=False,indent=2),encoding='utf-8')
        if final.exists(): raise ValueError(t('Folder docelowy już istnieje.'))
        move_rename(stage,final)
    except Exception:
        cleanup_stage(stage,stage_id); raise
    return {'path':str(final)}


def manager_restore(folder,name):
    if lutris_running(): raise ValueError(t('Zamknij Lutris.'))
    source=Path(folder).expanduser().resolve(); manifest=source/'manifest.json'; src=source/'prefix'
    if manifest.is_symlink() or not manifest.is_file() or manifest.stat().st_size>1024*1024: raise ValueError(t('Brak manifestu kopii GameBox.'))
    if json.loads(manifest.read_text(encoding='utf-8')).get('format') not in ('LGI-prefix-backup-1','GameBox-prefix-backup-1'): raise ValueError(t('Nieobsługiwany format kopii.'))
    if src.is_symlink() or not src.is_dir() or not (src/'system.reg').is_file() or not (src/'drive_c').is_dir() or prefix_has_mounts(src): raise ValueError(t('Niekompletna kopia lub zamontowane dane.'))
    if active_prefix(src): raise ValueError(t('Kopia jest używana.'))
    if not slugify(name): raise ValueError(t('Podaj nazwę odzyskanego środowiska.'))
    prefix_root_checked(app_state.PREFIXES,create=True); manager_check_linux_dir(app_state.PREFIXES)
    dest=new_prefix(app_state.PREFIXES.resolve()/slugify(name))
    stage=Path(tempfile.mkdtemp(prefix='.gamebox-restore-',dir=app_state.PREFIXES)); stage_id=manager_folder_identity(stage)
    try:
        subprocess.run(['cp','-a','--reflink=auto','--',str(src),str(stage/'prefix')],check=True)
        if lutris_running() or active_prefix(src): raise ValueError(t('Przywracanie przerwane – uruchomiono Wine lub Lutris.'))
        if dest.exists() or dest.is_symlink(): raise ValueError(t('Prefiks docelowy już istnieje.'))
        # Linux renameat2 RENAME_NOREPLACE: nie nadpisuj nawet pustego katalogu w wyścigu.
        import ctypes
        libc=ctypes.CDLL(None,use_errno=True)
        if libc.renameat2(-100,os.fsencode(stage/'prefix'),-100,os.fsencode(dest),1)!=0:
            raise OSError(ctypes.get_errno(),t('Nie udało się bezpiecznie opublikować kopii.'))
    finally: cleanup_stage(stage,stage_id)
    return {'path':str(dest)}


def manager_export(e,filename):
    source=Path(e['config']) if e['config'] else None
    if not source or not source.is_file() or source.is_symlink(): raise ValueError(t('Brak zwykłego pliku konfiguracji.'))
    with os.fdopen(os.open(filename,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as f: f.write(source.read_bytes())
    return {'path':filename}


def manager_overlap(a,b):
    a,b=Path(a),Path(b)
    return a==b or a.is_relative_to(b) or b.is_relative_to(a)


def manager_prefix_guard(path, identity, inventory, exclude=None):
    """Fail closed: only a direct, owned Wine prefix; no overlapping library references."""
    if lutris_running(): raise ValueError(t('Zamknij Lutris, także ikonę w zasobniku.'))
    p=Path(path)
    if not identity or list(manager_prefix_identity(p))!=list(identity):
        raise ValueError(t('Katalog został zmieniony od odczytu. Odśwież listę.'))
    if not (p/'system.reg').is_file() or (p/'system.reg').is_symlink() or not (p/'drive_c').is_dir() or (p/'drive_c').is_symlink():
        raise ValueError(t('Nie rozpoznano kompletnego środowiska Wine. Nie ruszamy tego katalogu.'))
    if prefix_has_mounts(p) or active_prefix(p):
        raise ValueError(t('Środowisko jest używane lub zawiera zamontowane dane.'))
    for e in inventory['games']:
        if e['id']==exclude: continue
        if e['installed'] and e['runner_type']=='wine' and (not e['prefix_known'] or e['error']):
            raise ValueError(t('Nie można sprawdzić wszystkich środowisk Wine: ')+e['name'])
        for k in ('prefix','directory','exe','work'):
            if e.get(k) and manager_overlap(p,e[k]):
                raise ValueError(t('Katalog jest powiązany z inną pozycją Lutris: ')+e['name'])
    return p


def manager_trash_prefix(path, identity, exclude=None):
    if not shutil.which('gio'): raise ValueError(t('Brak gio – nie przenosimy plików do kosza.'))
    p=manager_prefix_guard(path,identity,manager_inventory(),exclude)
    # No force, no fallback to permanent deletion. Re-check immediately before moving.
    if list(manager_prefix_identity(p))!=list(identity) or active_prefix(p) or lutris_running() or prefix_has_mounts(p):
        raise ValueError(t('Stan katalogu zmienił się. Nie przenosimy plików.'))
    r=subprocess.run(['gio','trash','--',str(p)],capture_output=True,text=True,timeout=120)
    if r.returncode or p.exists() or p.is_symlink():
        raise RuntimeError(t('Nie udało się przenieść do kosza: ')+(r.stderr.strip() or str(p)))
    return str(p)


def manager_game_folder(e):
    """Conservative candidate: one game directory under an explicit library root.
    Never infer a whole library from the EXE's working directory."""
    if not e.get('exe') or not e.get('prefix'): return None
    exe=Path(e['exe']); prefix=Path(e['prefix'])
    if not exe.is_file(): return None
    roots=manager_move_roots()+[prefix/'drive_c/Games']
    for root in roots:
        if not root.is_dir() or root.resolve()!=root: continue
        if not exe.is_relative_to(root): continue
        parts=exe.relative_to(root).parts
        if len(parts)<2: continue
        folder=root/parts[0]
        if folder.is_relative_to(prefix) and root!=prefix/'drive_c/Games': continue
        if not folder.is_dir() or folder.is_symlink() or folder.resolve()!=folder: continue
        return folder
    return None


def manager_folder_identity(path):
    import stat
    p=Path(path); st=p.lstat()
    if not p.is_absolute() or p.resolve()!=p or not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.getuid():
        raise ValueError(t('Folder gry nie jest zwykłym katalogiem należącym do użytkownika.'))
    return [st.st_dev,st.st_ino]


def manager_game_folder_guard(e, path, identity, inventory):
    if lutris_running(): raise ValueError(t('Zamknij Lutris.'))
    p=Path(path)
    if manager_game_folder(e)!=p or not identity or manager_folder_identity(p)!=list(identity):
        raise ValueError(t('Folder gry zmienił się lub nie jest osobnym katalogiem w obsługiwanej bibliotece.'))
    if prefix_has_mounts(p) or active_prefix(e['prefix']):
        raise ValueError(t('Gra jest używana lub folder zawiera punkt montowania.'))
    if manager_overlap(p,e['prefix']) and not p.is_relative_to(Path(e['prefix'])/'drive_c/Games'):
        raise ValueError(t('Folder gry pokrywa się ze środowiskiem Wine.'))
    for other in inventory['games']:
        if other['id']==e['id']: continue
        if other['installed'] and (other['error'] or (other['runner_type']=='wine' and (not other['prefix_known'] or not other['exe']))):
            raise ValueError(t('Nie można sprawdzić wszystkich gier: ')+other['name'])
        for k in ('prefix','directory','exe','work'):
            if other.get(k) and manager_overlap(p,other[k]):
                raise ValueError(t('Folder jest powiązany z inną pozycją Lutris: ')+other['name'])
    # Detect current user's processes using the folder, without scanning its contents.
    for proc in Path('/proc').glob('[0-9]*'):
        try:
            if proc.stat().st_uid!=os.getuid() or proc.name==str(os.getpid()): continue
            for link in [proc/'cwd',proc/'exe',*(proc/'fd').iterdir()]:
                try: target=Path(os.readlink(link))
                except OSError: continue
                if target.is_absolute() and target.is_relative_to(p):
                    raise ValueError(t('Folder gry jest używany przez proces ')+proc.name+'.')
        except OSError: continue
    return p


def manager_trash_game_folder(e,path,identity):
    p=manager_game_folder_guard(e,path,identity,manager_inventory())
    if not shutil.which('gio'): raise ValueError(t('Brak gio. Nie usuwamy plików trwale.'))
    manager_game_folder_guard(e,path,identity,manager_inventory())
    if manager_folder_identity(p)!=list(identity) or lutris_running() or active_prefix(e['prefix']) or prefix_has_mounts(p):
        raise ValueError(t('Stan gry zmienił się przed przeniesieniem do kosza.'))
    r=subprocess.run(['gio','trash','--',str(p)],capture_output=True,text=True,timeout=120)
    if r.returncode or p.exists() or p.is_symlink():
        raise RuntimeError(t('Nie udało się przenieść do kosza: ')+(r.stderr.strip() or str(p)))
    return str(p)


def manager_uninstall(payload):
    prepare_lutris_api()
    from lutris import settings
    from lutris.game import Game
    import hashlib
    expected=payload['expected']
    remove=payload.get('remove_tile') is True
    trash_prefix=payload.get('trash_prefix') is True
    trash_game=payload.get('trash_game') is True
    mark=payload.get('mark_uninstalled') is True
    if not any((remove,trash_prefix,trash_game,mark)) or (remove and mark):
        raise ValueError(t('Wybierz prawidłową operację.'))
    if lutris_running(): raise ValueError(t('Zamknij Lutris, również ikonę w zasobniku.'))
    inv=manager_inventory()
    e=next((x for x in inv['games'] if x['id']==int(payload['id'])),None)
    keys=('id','name','runner_type','installed','directory','prefix','exe','work','version','config','config_digest','identity')
    if not e or any(e.get(k)!=expected.get(k) for k in keys): raise ValueError(t('Wpis zmienił się. Odśwież bibliotekę.'))
    if not e['installed'] or e['runner_type']!='wine' or not e['prefix'] or not e['config'] or e['error']:
        raise ValueError(t('Bezpośrednie odinstalowanie obsługuje tylko rozpoznane zainstalowane gry Wine. Inne usuń przez Lutris.'))
    if active_prefix(e['prefix']): raise ValueError(t('Najpierw zamknij wszystkie procesy tego środowiska.'))
    if any(x['id']!=e['id'] and x.get('config')==e['config'] for x in inv['games']):
        raise ValueError(t('Inny wpis korzysta z tego samego pliku konfiguracji. Użyj Lutris.'))
    if trash_prefix or trash_game:
        if not shutil.which('gio'): raise ValueError(t('Brak gio. Nie można przenieść plików do kosza.'))
    if trash_prefix: manager_prefix_guard(e['prefix'],e['identity'],inv,e['id'])
    folder=None
    if trash_game:
        folder=manager_game_folder_guard(e,payload.get('game_folder',''),payload.get('game_identity'),inv)
        if trash_prefix and folder.is_relative_to(Path(e['prefix'])):
            raise ValueError(t('Pliki gry są już objęte usunięciem środowiska. Nie wybieraj ich dwukrotnie.'))
    db=Path(settings.DB_PATH)
    backup=APPDATA/'backups'/('remove-'+str(e['id'])+'-'+uuid.uuid4().hex[:12])
    backup.mkdir(parents=True,mode=0o700)
    with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True) as src, sqlite3.connect(backup/'pga.db') as dst: src.backup(dst)
    config=Path(e['config'])
    if config.is_symlink() or not config.is_file(): raise ValueError(t('Konfiguracja zmieniła się.'))
    content=config.read_bytes()
    if hashlib.sha256(content).hexdigest()!=e['config_digest']: raise ValueError(t('Konfiguracja zmieniła się.'))
    (backup/'config.yml').write_bytes(content)
    (backup/'manifest.json').write_text(json.dumps({'remove_tile':remove,'trash_prefix':trash_prefix,'trash_game':trash_game,'game_folder':str(folder) if folder else None,'entry':e},ensure_ascii=False,indent=2),encoding='utf-8')
    if lutris_running() or active_prefix(e['prefix']): raise ValueError(t('Lutris lub Wine został ponownie uruchomiony.'))
    g=Game(e['id'])
    if not callable(getattr(g,'uninstall',None)) or (remove and not callable(getattr(g,'delete',None))):
        raise ValueError(t('Ta wersja API Lutris nie obsługuje bezpiecznej operacji.'))
    try:
        g.uninstall(delete_files=False)
        if remove: g.delete()
        with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True) as conn:
            row=conn.execute('SELECT installed FROM games WHERE id=?',(e['id'],)).fetchone()
        if (remove and row is not None) or (not remove and (not row or row[0])):
            raise RuntimeError(t('Nie udało się zweryfikować zmiany w bibliotece.'))
    except Exception as ex:
        return {'path':str(backup),'message':t('Nie udało się potwierdzić operacji Lutris. Pliki pozostawiono. Sprawdź bibliotekę. Kopia: ')+str(backup)+'\n'+str(ex),'partial':True}
    lines=[t('Usunięto wpis z biblioteki Lutris.') if remove else t('Wpis oznaczono jako niezainstalowany.')]
    partial=False
    # External files first, while the original prefix/EXE context remains available.
    if trash_game:
        try:
            manager_trash_game_folder(e,str(folder),payload['game_identity']); lines.append(t('Folder gry przeniesiono do kosza: ')+str(folder))
        except Exception as ex:
            partial=True; lines.append(t('Nie potwierdzono przeniesienia folderu gry. Sprawdź katalog i kosz: ')+str(ex))
    if trash_prefix:
        # If game folder failed, retain the environment so recovery is easier.
        if partial: lines.append(t('Zachowano środowisko Wine po błędzie przenoszenia folderu gry.'))
        else:
            try: manager_trash_prefix(e['prefix'],e['identity'],exclude=e['id']); lines.append(t('Środowisko przeniesiono do kosza: ')+e['prefix'])
            except Exception as ex:
                partial=True; lines.append(t('Nie potwierdzono przeniesienia środowiska. Sprawdź katalog i kosz: ')+str(ex))
    else: lines.append(t('Środowisko Wine pozostawiono.'))
    if not trash_game: lines.append(t('Nie usuwano osobnego folderu gry. Pliki wewnątrz prefiksu podlegają wyborowi środowiska.'))
    lines.append(t('Kopia bazy i konfiguracji: ')+str(backup))
    return {'path':str(backup),'message':'\n'.join(lines),'partial':partial}


def manager_orphan_trash(payload):
    inv=manager_inventory(); path=payload['path']
    entry=next((x for x in inv['orphans'] if x['path']==path),None)
    if not entry or entry['identity']!=payload.get('identity'): raise ValueError(t('Katalog nie jest już niepowiązany lub został zmieniony. Odśwież listę.'))
    p=manager_trash_prefix(path,entry['identity'])
    return {'path':p,'message':t('Przeniesiono do systemowego kosza: ')+p+t('\nMiejsce odzyskasz po opróżnieniu kosza.')}


def manager_move_roots():
    return [Path(r['path']) for r in library_records() if library_available(r)]


def move_rename(source,dest):
    import ctypes
    libc=ctypes.CDLL(None,use_errno=True)
    if libc.renameat2(-100,os.fsencode(source),-100,os.fsencode(dest),1)!=0:
        raise OSError(ctypes.get_errno(),t('Nie udało się przenieść bez nadpisania: ')+str(dest))


def move_manifest(root):
    import stat
    root=Path(root); result={}
    identity=manager_folder_identity(root) if root.is_dir() and not root.is_symlink() else None
    if identity is None: raise ValueError(t('Wskaż istniejący zwykły folder.'))
    def fail(ex): raise ex
    for base,dirs,files in os.walk(root,followlinks=False,onerror=fail):
        for name in sorted(dirs+files):
            p=Path(base)/name; s=p.lstat(); key=str(p.relative_to(root))
            if stat.S_ISDIR(s.st_mode): result[key]=('d',0,s.st_mtime_ns,s.st_ino,s.st_dev,s.st_ctime_ns)
            elif stat.S_ISREG(s.st_mode): result[key]=('f',s.st_size,s.st_mtime_ns,s.st_ino,s.st_dev,s.st_ctime_ns)
            else: raise ValueError(t('Nieobsługiwane dowiązanie lub specjalny plik: ')+str(p))
    if manager_folder_identity(root)!=identity: raise ValueError(t('Katalog został zmieniony od odczytu. Odśwież listę.'))
    return result


def move_digest(p):
    import hashlib
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(4*1024*1024),b''): h.update(block)
    return h.digest()


def move_copy_tree(source,stage,manifest):
    source_id=manager_folder_identity(source); stage_id=manager_folder_identity(stage)
    if move_manifest(source)!=manifest: raise RuntimeError(t('Pliki źródłowe zmieniły się w trakcie kopiowania.'))
    for key,info in manifest.items():
        s=source/key; d=stage/key
        if info[0]=='d': d.mkdir()
        else:
            with s.open('rb') as a,d.open('xb') as b: shutil.copyfileobj(a,b,4*1024*1024)
            shutil.copystat(s,d,follow_symlinks=False)
    copied=move_manifest(stage)
    if set(copied)!=set(manifest) or any(copied[k][:2]!=v[:2] for k,v in manifest.items()):
        raise RuntimeError(t('Kopia różni się strukturą lub rozmiarem.'))
    for k,v in manifest.items():
        if v[0]=='f' and move_digest(source/k)!=move_digest(stage/k):
            raise RuntimeError(t('Niezgodna suma SHA-256: ')+k)
    if move_manifest(source)!=manifest or move_manifest(stage)!=copied or manager_folder_identity(source)!=source_id or manager_folder_identity(stage)!=stage_id:
        raise RuntimeError(t('Nie potwierdzono spójności danych.'))


def cleanup_move_stage(stage,stage_id,parent,parent_id):
    # An unmounted/replaced disk can expose a different directory at the same path.
    # Cleanup is best-effort and must not mask the original copy failure.
    try:
        if parent not in manager_move_roots() or manager_folder_identity(parent)!=parent_id:
            return False
        return cleanup_stage(stage,stage_id)
    except (OSError,ValueError,RuntimeError):
        return False


def manager_move_game(payload):
    prepare_lutris_api()
    from lutris import settings
    from lutris.game import Game
    import hashlib
    inv=manager_inventory(); e=next((x for x in inv['games'] if x['id']==int(payload['id'])),None)
    if not e or e!=payload['expected'] or not e['installed'] or e['runner_type']!='wine' or e['error'] or not e['config']:
        raise ValueError(t('Wpis gry zmienił się lub nie jest obsługiwany. Odśwież bibliotekę.'))
    source=manager_game_folder_guard(e,payload['source'],payload['identity'],inv)
    if e['shared'] or not e['identity'] or e['prefix_state']!='OK': raise ValueError(t('Wymagane osobne, rozpoznane środowisko Wine.'))
    if any(x['id']!=e['id'] and x.get('config')==e['config'] for x in inv['games']): raise ValueError(t('Współdzielona konfiguracja gry.'))
    parent=Path(payload['parent']); dest=parent/source.name
    if parent not in manager_move_roots() or manager_overlap(source,dest) or manager_overlap(e['prefix'],dest):
        raise ValueError(t('Wybierz inną, dostępną bibliotekę gier.'))
    parent_id=manager_folder_identity(parent)
    def check_dest():
        if parent not in manager_move_roots() or manager_folder_identity(parent)!=parent_id or dest.exists() or dest.is_symlink():
            raise ValueError(t('Dysk docelowy zmienił się, odłączono go lub katalog już istnieje.'))
        if any(x.get(k) and manager_overlap(dest,x[k]) for x in manager_inventory()['games'] for k in ('prefix','directory','exe','work')):
            raise ValueError(t('Miejsce docelowe jest powiązane z inną konfiguracją.'))
    check_dest()
    inside=source.is_relative_to(Path(e['prefix']))
    # External installed games can keep Windows registry paths to the old directory;
    # retain original files until the user verifies the new location.
    if not inside and e['work'] and not Path(e['work']).is_relative_to(source):
        raise ValueError(t('Katalog roboczy jest poza folderem gry. Nie przenosimy niejednoznacznej instalacji.'))
    if e['directory'] and Path(e['directory']).is_relative_to(source):
        raise ValueError(t('Lutris używa folderu gry jako głównego katalogu instalacji. Ta migracja nie jest jeszcze obsługiwana.'))
    manifest=move_manifest(source)
    required=sum(v[1] for v in manifest.values())
    if shutil.disk_usage(parent).free<required+64*1024**2: raise ValueError(t('Za mało wolnego miejsca na dysku docelowym.'))
    config=Path(e['config']); content=config.read_bytes()
    if config.is_symlink() or hashlib.sha256(content).hexdigest()!=e['config_digest']: raise ValueError(t('Konfiguracja zmieniła się.'))
    backup=APPDATA/'backups'/('move-'+str(e['id'])+'-'+uuid.uuid4().hex[:12]); backup.mkdir(parents=True,mode=0o700)
    (backup/'config.yml').write_bytes(content)
    db=Path(settings.DB_PATH)
    with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True) as a,sqlite3.connect(backup/'pga.db') as b: a.backup(b)
    old=source.with_name(source.name+'.gamebox-original-'+uuid.uuid4().hex[:8]) if inside else source
    (backup/'manifest.json').write_text(json.dumps({'source':str(source),'destination':str(dest),'original':str(old),'entry':e,'original_identity':payload['identity']},ensure_ascii=False,indent=2),encoding='utf-8')
    stage=Path(tempfile.mkdtemp(prefix='.gamebox-move-',dir=parent)); stage_id=manager_folder_identity(stage)
    published=False
    try:
        move_copy_tree(source,stage,manifest)
        latest=manager_inventory(); current=next((x for x in latest['games'] if x['id']==e['id']),None)
        if current!=e: raise ValueError(t('Konfiguracja zmieniła się podczas kopiowania.'))
        manager_game_folder_guard(e,str(source),payload['identity'],latest); check_dest()
        if manager_folder_identity(stage)!=stage_id or prefix_has_mounts(stage):
            raise ValueError(t('Stan katalogu zmienił się. Nie przenosimy plików.'))
        move_rename(stage,dest); published=True
        if inside:
            # Preserve C:\\Games paths, registry entries and shortcuts in Wine.
            move_rename(source,old)
            try: source.symlink_to(dest,target_is_directory=True)
            except Exception:
                move_rename(old,source); raise
            try:
                check=manager_entry(e['id'])
                if Path(check['exe'])!=dest/Path(e['exe']).relative_to(source) or not Path(check['exe']).is_file(): raise RuntimeError(t('Nie potwierdzono nowej ścieżki EXE.'))
            except Exception:
                if source.is_symlink() and source.resolve()==dest: source.unlink(); move_rename(old,source)
                raise
        else:
            g=Game(e['id']); cfg=g.config
            if config.read_bytes()!=content or lutris_running() or active_prefix(e['prefix']): raise ValueError(t('Konfiguracja lub sesja Wine zmieniła się.'))
            exe=dest/Path(e['exe']).relative_to(source)
            work=dest/Path(e['work']).relative_to(source) if e['work'] else exe.parent
            try:
                cfg.raw_game_config.update(exe=str(exe),working_dir=str(work)); cfg.update_cascaded_config(); cfg.save()
                check=manager_entry(e['id'])
                if check['exe']!=str(exe) or check['work']!=str(work) or check['prefix']!=e['prefix'] or not exe.is_file(): raise RuntimeError(t('Nie potwierdzono nowej konfiguracji.'))
            except Exception:
                # Restore only this configuration, never the whole live database.
                if not lutris_running():
                    fd,tmp=tempfile.mkstemp(prefix='.gamebox-rollback-',dir=config.parent)
                    with os.fdopen(fd,'wb') as f: f.write(content)
                    os.replace(tmp,config)
                raise
    except Exception as ex:
        if published:
            return {'path':str(backup),'partial':True,'message':t('Nie potwierdzono przełączenia gry: ')+str(ex)+t('\nKopia docelowa została zachowana: ')+str(dest)+t('\nOryginał: ')+str(old)+t(' (jeżeli przywrócono, ')+str(source)+t(')\nKopia konfiguracji: ')+str(backup)}
        raise
    finally:
        if not published:
            cleanup_move_stage(stage,stage_id,parent,parent_id)
    return {'path':str(dest),'message':t('Skopiowano i zweryfikowano pliki (SHA-256). Gra wskazuje nowe miejsce: ')+str(dest)+t('\nOryginał pozostawiono: ')+str(old)+t('\nPrzetestuj grę i zapisy. Następnie użyj przycisku „Usuń starą kopię…” w Moje gry. Zapisane ścieżki Windows zewnętrznych instalacji mogą nadal wskazywać oryginał.\nKopia konfiguracji: ')+str(backup)}


def move_copy_record(gid, record):
    """Only read our migration records, never an arbitrary user-selected path."""
    if not re.fullmatch(r'move-'+str(int(gid))+r'-[0-9a-f]{12}',record):
        raise ValueError(t('Nieprawidłowy identyfikator przeniesienia.'))
    base=APPDATA/'backups'; folder=base/record; path=folder/'manifest.json'
    if folder.resolve()!=folder or folder.stat().st_uid!=os.getuid() or path.is_symlink() or not path.is_file() or path.stat().st_size>1024*1024:
        raise ValueError(t('Nieprawidłowy zapis przeniesienia.'))
    if (folder/'copy-trashed.json').exists(): raise ValueError(t('Ta kopia została już usunięta.'))
    m=json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(m,dict) or not isinstance(m.get('entry'),dict) or m['entry'].get('id')!=int(gid):
        raise ValueError(t('Zapis nie odpowiada tej grze.'))
    for k in ('source','destination','original'):
        if not isinstance(m.get(k),str) or not Path(m[k]).is_absolute(): raise ValueError(t('Nieprawidłowa ścieżka w zapisie.'))
    return folder,m


def manager_old_copies(e):
    out=[]
    for folder in sorted((APPDATA/'backups').glob('move-'+str(int(e['id']))+'-*')):
        try:
            _,m=move_copy_record(e['id'],folder.name)
            old=Path(m['original']); dest=Path(m['destination'])
            if not e.get('exe') or not Path(e['exe']).is_relative_to(dest) or not old.is_dir() or old.is_symlink(): continue
            out.append({'record':folder.name,'original':str(old),'destination':str(dest),'identity':manager_folder_identity(old)})
        except (OSError,ValueError,TypeError,KeyError,RuntimeError): continue
    return out


def old_copy_guard(e, m, identity, inventory):
    if lutris_running(): raise ValueError(t('Zamknij Lutris i wszystkie gry.'))
    before=m['entry']; source=Path(m['source']); old=Path(m['original']); dest=Path(m['destination']); prefix=Path(e['prefix'])
    if not e['installed'] or e['runner_type']!='wine' or e['error'] or e['shared'] or e['prefix_state']!='OK' or not e['identity']:
        raise ValueError(t('Wymagane osobne, poprawne środowisko Wine.'))
    if any(before.get(k)!=e.get(k) for k in ('id','prefix','config','identity')):
        raise ValueError(t('Nie można powiązać kopii z obecnym środowiskiem gry.'))
    if active_prefix(prefix): raise ValueError(t('Gra nadal korzysta z Wine.'))
    if dest.parent not in manager_move_roots() or dest.name!=source.name or manager_overlap(old,dest):
        raise ValueError(t('Nieprawidłowa lub niedostępna lokalizacja przeniesionej gry.'))
    inside=source.is_relative_to(prefix)
    if inside:
        if source.parent!=prefix/'drive_c/Games' or old.parent!=source.parent or not re.fullmatch(re.escape(source.name)+r'\.(?:lgi|gamebox)-original-[0-9a-f]{8}',old.name):
            raise ValueError(t('Nie rozpoznano starej kopii wewnątrz środowiska.'))
        if not source.is_symlink() or source.resolve()!=dest: raise ValueError(t('Dowiązanie do nowej gry nie jest prawidłowe.'))
    elif old!=source or source.parent not in manager_move_roots():
        raise ValueError(t('Nie rozpoznano starej biblioteki lub dysk jest odłączony.'))
    if not before.get('exe') or not Path(before['exe']).is_relative_to(source): raise ValueError(t('Nieprawidłowy zapis pliku gry.'))
    expected=dest/Path(before['exe']).relative_to(source)
    if Path(e['exe'])!=expected or not expected.is_file() or manager_game_folder(e)!=dest:
        raise ValueError(t('Lutris nie wskazuje zweryfikowanej nowej kopii gry.'))
    if not e.get('work') or not Path(e['work']).is_relative_to(dest):
        raise ValueError(t('Katalog roboczy nie wskazuje nowej kopii.'))
    if manager_folder_identity(old)!=list(identity) or (m.get('original_identity') is not None and manager_folder_identity(old)!=m['original_identity']):
        raise ValueError(t('Stary katalog został podmieniony.'))
    manager_folder_identity(dest)
    if prefix_has_mounts(old) or prefix_has_mounts(dest): raise ValueError(t('Kopia zawiera zamontowane dane.'))
    for other in inventory['games']:
        if other['installed'] and (other['error'] or (other['runner_type']=='wine' and (not other['prefix_known'] or not other['exe']))):
            raise ValueError(t('Nie można sprawdzić konfiguracji: ')+other['name'])
        for k in ('prefix','directory','exe','work'):
            if not other.get(k): continue
            if other['id']==e['id'] and inside and k in ('prefix','directory') and Path(other[k])==prefix: continue
            if manager_overlap(old,other[k]): raise ValueError(t('Stara kopia jest powiązana z wpisem Lutris: ')+other['name'])
    for proc in Path('/proc').glob('[0-9]*'):
        try:
            if proc.stat().st_uid!=os.getuid() or proc.name==str(os.getpid()): continue
            for link in [proc/'cwd',proc/'exe',*(proc/'fd').iterdir()]:
                try: target=Path(os.readlink(link))
                except OSError: continue
                if target.is_absolute() and any(target.is_relative_to(p) for p in (old,dest)):
                    raise ValueError(t('Pliki gry są używane przez proces ')+proc.name+'.')
        except OSError: continue
    return old,dest


def old_copy_snapshot(root):
    # Use the same root and entry validation as the copy operation.
    return move_manifest(root)


def verify_old_copy(old,dest):
    old_id=manager_folder_identity(old); dest_id=manager_folder_identity(dest)
    a=old_copy_snapshot(old); b=old_copy_snapshot(dest)
    if not a: raise ValueError(t('Stara kopia jest pusta; sprawdź ją ręcznie.'))
    for key,info in a.items():
        if key not in b or info[:2]!=b[key][:2] or (info[0]=='f' and move_digest(old/key)!=move_digest(dest/key)):
            raise ValueError(t('Kopie różnią się (np. zapis lub ustawienia gry): ')+key+t('\nZachowano starą kopię. Sprawdź różnice ręcznie.'))
    if old_copy_snapshot(old)!=a or old_copy_snapshot(dest)!=b or manager_folder_identity(old)!=old_id or manager_folder_identity(dest)!=dest_id:
        raise ValueError(t('Pliki zmieniły się podczas weryfikacji. Spróbuj ponownie po zamknięciu gry.'))
    return a,b


def manager_trash_old_copy(payload):
    if not shutil.which('gio'): raise ValueError(t('Brak gio. Nie usuwamy trwale.'))
    gid=int(payload['id']); folder,m=move_copy_record(gid,payload['record'])
    inv=manager_inventory(); e=next((x for x in inv['games'] if x['id']==gid),None)
    if not e or e!=payload['expected']: raise ValueError(t('Wpis gry zmienił się. Odśwież bibliotekę.'))
    old,dest=old_copy_guard(e,m,payload['identity'],inv); dest_id=manager_folder_identity(dest)
    a,b=verify_old_copy(old,dest)
    latest=manager_inventory(); current=next((x for x in latest['games'] if x['id']==gid),None)
    if current!=e: raise ValueError(t('Konfiguracja zmieniła się podczas sprawdzania.'))
    old_copy_guard(e,m,payload['identity'],latest)
    if manager_folder_identity(dest)!=dest_id or old_copy_snapshot(old)!=a or old_copy_snapshot(dest)!=b:
        raise ValueError(t('Katalogi zmieniły się. Nie przenosimy kopii do kosza.'))
    r=subprocess.run(['gio','trash','--',str(old)],capture_output=True,text=True,timeout=120)
    if r.returncode or old.exists() or old.is_symlink(): raise RuntimeError(t('Nie potwierdzono przeniesienia do kosza: ')+(r.stderr.strip() or str(old)))
    note=''
    try: (folder/'copy-trashed.json').write_text(json.dumps({'original':str(old),'date':datetime.now().isoformat()}),encoding='utf-8')
    except OSError: note=t('\nNie zapisano znacznika zakończenia w historii.')
    return {'path':str(old),'message':t('Starą kopię przeniesiono do kosza:\n')+str(old)+t('\n\nAktywna gra pozostaje tutaj:\n')+str(dest)+t('\n\nMiejsce odzyskasz po opróżnieniu kosza.')+note}


def prefix_move_records(gid=None):
    base=APPDATA/'backups'
    pattern='prefix-move-'+(str(int(gid)) if gid is not None else '*')+'-*'
    for folder in sorted(base.glob(pattern)):
        try:
            if folder.is_symlink() or not folder.is_dir(): continue
            p=folder/'prefix-move.json'
            if p.is_symlink() or not p.is_file() or p.stat().st_size>1024*1024: continue
            m=json.loads(p.read_text(encoding='utf-8'))
            if m.get('format') not in ('LGI-prefix-move-1','GameBox-prefix-move-1') or not m.get('committed'): continue
            if folder.name.split('-')[2]!=str(m['id']): continue
            if gid is not None and m['id']!=int(gid): continue
            yield folder,m
        except (OSError,ValueError,TypeError,KeyError,AttributeError): continue


def manager_prefix_identity(path):
    # Do not broaden owned_prefix_identity: installer cleanup must remain restricted.
    p=Path(path)
    try: return owned_prefix_identity(p)
    except (OSError,ValueError): pass
    ident=manager_folder_identity(p)
    for _,m in prefix_move_records():
        if m.get('destination')==str(p) and m.get('destination_identity')==ident:
            return tuple(ident)
    raise ValueError(t('Nie rozpoznano własnego środowiska ani historii jego przeniesienia.'))


def prefix_tree(root, hashes=False):
    """Walk without following symlinks; record regular files, directories, links and hardlinks."""
    import stat
    root=Path(root)
    if not root.is_dir() or root.is_symlink(): raise ValueError(t('Wskaż istniejący zwykły folder.'))
    result={}; groups={}
    def fail(ex): raise ex
    for base,dirs,files in os.walk(root,followlinks=False,onerror=fail):
        for name in sorted(dirs+files):
            p=Path(base)/name; st=p.lstat(); key=str(p.relative_to(root)); mode=stat.S_IMODE(st.st_mode)
            if stat.S_ISLNK(st.st_mode): result[key]=['l',os.readlink(p)]
            elif stat.S_ISDIR(st.st_mode): result[key]=['d',mode]
            elif stat.S_ISREG(st.st_mode):
                ident=(st.st_dev,st.st_ino)
                # A stable representative of each in-tree hardlink group.
                group=groups.setdefault(ident,key)
                result[key]=['f',mode,st.st_size,st.st_mtime_ns,group,move_digest(p).hex() if hashes else '']
            else: raise ValueError(t('Nieobsługiwany plik specjalny: ')+str(p))
        dirs.sort()
    return result


def prefix_tree_fingerprint(tree):
    import hashlib
    return hashlib.sha256(json.dumps(tree,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode()).hexdigest()


def prefix_relocated_tree(tree,source,dest):
    out={k:list(v) for k,v in tree.items()}
    for key,v in out.items():
        if v[0]!='l': continue
        target=Path(v[1])
        if target.is_absolute() and target.is_relative_to(source):
            v[1]=str(dest/target.relative_to(source))
        elif not target.is_absolute():
            # Relative links crossing the prefix boundary need to preserve their old target.
            lexical=Path(os.path.abspath(source/key/ '..'/target))
            if not lexical.is_relative_to(source): v[1]=str(lexical)
    return out


def prefix_move_idle(path):
    if lutris_running() or active_prefix(path) or prefix_has_mounts(path):
        raise ValueError(t('Zamknij Lutris i wszystkie procesy Wine. Prefiks nie może zawierać punktów montowania.'))
    for proc in Path('/proc').glob('[0-9]*'):
        try:
            if proc.stat().st_uid!=os.getuid() or proc.name==str(os.getpid()): continue
            for link in [proc/'cwd',proc/'exe',*(proc/'fd').iterdir()]:
                try: target=Path(os.readlink(link))
                except OSError: continue
                if target.is_absolute() and target.is_relative_to(path):
                    raise ValueError(t('Środowisko jest używane przez proces ')+proc.name+'.')
        except OSError: continue


def prefix_move_guard(e,inv):
    if not e['installed'] or e['runner_type']!='wine' or e['error'] or not e['config'] or not e['identity'] or e['prefix_state']!='OK' or e['shared']:
        raise ValueError(t('Wymagane osobne, rozpoznane środowisko Wine.'))
    p=Path(e['prefix'])
    if list(manager_prefix_identity(p))!=e['identity']: raise ValueError(t('Środowisko zostało podmienione.'))
    if not prefix_ready(p) or any((p/n).is_symlink() for n in ('drive_c','dosdevices','system.reg','user.reg','userdef.reg')):
        raise ValueError(t('Niepełny lub nietypowy prefiks Wine.'))
    prefix_move_idle(p)
    for other in inv['games']:
        if other['id']==e['id']: continue
        if other['installed'] and (other['error'] or (other['runner_type']=='wine' and not other['prefix_known'])):
            raise ValueError(t('Nie można sprawdzić konfiguracji: ')+other['name'])
        if other.get('config')==e['config'] or any(other.get(k) and manager_overlap(p,other[k]) for k in ('prefix','directory','exe','work')):
            raise ValueError(t('Środowisko jest powiązane z inną grą: ')+other['name'])
    return p


def relocated_path(value,source,dest):
    if not value: return value
    p=Path(value)
    return str(dest/p.relative_to(source)) if p.is_relative_to(source) else value


def prefix_config_values(raw,e,source,dest,new_directory):
    # Preserve lexical paths through symlinks and expand $GAMEDIR against the old directory.
    result={'prefix':str(dest)}
    for k,field in [('exe','exe'),('working_dir','work')]:
        value=raw.get(k)
        if not value:
            if e[field]: result[k]=relocated_path(e[field],source,dest)
            continue
        if not isinstance(value,str): raise ValueError(t('Nietypowa ścieżka ')+k)
        value=value.replace('$GAMEDIR',e['directory'])
        if '$' in value: raise ValueError(t('Nierozpoznana zmienna w ')+k)
        path=Path(value).expanduser()
        if not path.is_absolute():
            if not e['directory']: raise ValueError(t('Nie można rozpoznać ścieżki względnej.'))
            path=Path(e['directory'])/path
        path=Path(os.path.abspath(path))
        result[k]=relocated_path(str(path),source,dest)
    return result


def write_prefix_record(path,m):
    fd,tmp=tempfile.mkstemp(prefix='.record-',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(m,f,ensure_ascii=False,indent=2); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)


def manager_move_prefix(payload):
    prepare_lutris_api()
    from lutris import settings
    from lutris.game import Game
    import hashlib
    inv=manager_inventory(); e=next((x for x in inv['games'] if x['id']==int(payload['id'])),None)
    if not e or e!=payload['expected']: raise ValueError(t('Wpis zmienił się. Odśwież bibliotekę.'))
    source=prefix_move_guard(e,inv)
    if manager_old_prefix_copies(e) or manager_old_copies(e):
        raise ValueError(t('Najpierw zakończ poprzednie przenoszenie i usuń starą kopię lub zachowaj ją ręcznie poza historią operacji. Nie łączymy niedokończonych migracji.'))
    parent=Path(payload['parent']); manager_check_linux_dir(parent); parent_id=manager_folder_identity(parent)
    dest=parent/source.name
    if (parent in (HOME,Path('/'),Path('/mnt'),Path('/run/media'),ROOT,STANDALONE) or parent.is_relative_to(APPDATA) or not any(parent.is_relative_to(base) for base in (HOME,Path('/mnt'),Path('/run/media'),Path('/media'))) or '$' in str(dest) or '\n' in str(dest)):
        raise ValueError(t('Wybierz osobny folder przeznaczony na środowiska Wine.'))
    if any(manager_overlap(dest,r['path']) for r in library_records()): raise ValueError(t('Prefiksy muszą znajdować się poza biblioteką plików gier.'))
    if manager_overlap(source,dest) or manager_overlap(source,parent) and parent.is_relative_to(source): raise ValueError(t('Wybierz inną lokalizację.'))
    def check_target(latest):
        manager_check_linux_dir(parent)
        if manager_folder_identity(parent)!=parent_id or dest.exists() or dest.is_symlink(): raise ValueError(t('Katalog docelowy istnieje lub dysk się zmienił.'))
        if any(x.get(k) and manager_overlap(dest,x[k]) for x in latest['games'] for k in ('prefix','directory','exe','work')): raise ValueError(t('Cel jest powiązany z biblioteką Lutris.'))
    check_target(inv)
    g=Game(e['id']); cfg=g.config; config=Path(e['config']); content=config.read_bytes()
    if config.is_symlink() or hashlib.sha256(content).hexdigest()!=e['config_digest']: raise ValueError(t('Konfiguracja zmieniła się.'))
    directory=relocated_path(e['directory'],source,dest)
    values=prefix_config_values(cfg.raw_game_config,e,source,dest,directory)
    db=Path(settings.DB_PATH)
    with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True) as conn:
        row=conn.execute('SELECT directory FROM games WHERE id=?',(e['id'],)).fetchone()
    if row is None or managed_path(row[0])!=e['directory']: raise ValueError(t('Nie można ustalić katalogu Lutris.'))
    raw_directory=row[0]; new_db_directory=directory if directory!=e['directory'] else raw_directory
    tree=prefix_tree(source,True); wanted=prefix_relocated_tree(tree,source,dest)
    if shutil.disk_usage(parent).free<sum(v[2] for v in tree.values() if v[0]=='f')+64*1024**2: raise ValueError(t('Za mało wolnego miejsca.'))
    backup=APPDATA/'backups'/('prefix-move-'+str(e['id'])+'-'+uuid.uuid4().hex[:12]); backup.mkdir(parents=True,mode=0o700)
    (backup/'config.yml').write_bytes(content)
    with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True) as a,sqlite3.connect(backup/'pga.db') as b: a.backup(b)
    record=backup/'prefix-move.json'
    m={'format':'GameBox-prefix-move-1','id':e['id'],'source':str(source),'destination':str(dest),'source_identity':e['identity'],'source_fingerprint':prefix_tree_fingerprint(tree),'config':str(config),'committed':False}
    write_prefix_record(record,m)
    stage=Path(tempfile.mkdtemp(prefix='.gamebox-prefix-move-',dir=parent)); stage_id=manager_folder_identity(stage); copied=stage/'prefix'
    published=False; changed_config=False; changed_db=False; saved=None
    try:
        subprocess.run(['cp','-a','--reflink=auto','--',str(source),str(copied)],check=True)
        if prefix_tree(copied,True)!=tree: raise RuntimeError(t('Kopia nie odpowiada oryginałowi (SHA-256, tryby lub dowiązania).'))
        for key,v in wanted.items():
            if v[0]=='l' and v!=tree[key]:
                link=copied/key; link.unlink(); link.symlink_to(v[1])
        if prefix_tree(copied,True)!=wanted or prefix_tree(source,True)!=tree: raise RuntimeError(t('Nie potwierdzono spójności danych.'))
        latest=manager_inventory(); current=next((x for x in latest['games'] if x['id']==e['id']),None)
        if current!=e: raise ValueError(t('Konfiguracja zmieniła się podczas kopiowania.'))
        prefix_move_guard(e,latest); check_target(latest)
        move_rename(copied,dest); published=True
        m['destination_identity']=manager_folder_identity(dest); write_prefix_record(record,m)
        if not prefix_ready(dest) or config.read_bytes()!=content: raise RuntimeError(t('Kopia lub konfiguracja nie jest gotowa.'))
        # Validate paths after publication (absolute internal links now resolve correctly).
        expected_exe=relocated_path(e['exe'],source,dest); expected_work=relocated_path(e['work'],source,dest)
        if not expected_exe or not Path(expected_exe).is_file() or managed_path(values.get('exe'))!=expected_exe: raise ValueError(t('Nie potwierdzono pliku EXE w nowej lokalizacji.'))
        if e['work'] and managed_path(values.get('working_dir'))!=expected_work: raise ValueError(t('Nie potwierdzono katalogu roboczego.'))
        prefix_move_idle(source); prefix_move_idle(dest)
        changed_config=True; cfg.raw_game_config.update(values); cfg.update_cascaded_config(); cfg.save(); saved=config.read_bytes()
        if new_db_directory!=raw_directory:
            with sqlite3.connect(db) as conn:
                cur=conn.execute('UPDATE games SET directory=? WHERE id=? AND directory IS ?',(new_db_directory,e['id'],raw_directory))
                if cur.rowcount!=1: raise RuntimeError(t('Wpis bazy został zmieniony.'))
            changed_db=True
        check=manager_entry(e['id'])
        if check['prefix']!=str(dest) or check['exe']!=expected_exe or check['work']!=expected_work or check['directory']!=directory: raise RuntimeError(t('Nie potwierdzono nowych ścieżek Lutris.'))
        m['committed']=True; write_prefix_record(record,m)
    except Exception as ex:
        rollback=[]
        if not lutris_running() and not active_prefix(source) and not active_prefix(dest):
            if changed_db:
                try:
                    with sqlite3.connect(db) as conn:
                        cur=conn.execute('UPDATE games SET directory=? WHERE id=? AND directory IS ?',(raw_directory,e['id'],new_db_directory))
                        if cur.rowcount!=1: raise RuntimeError(t('Zmieniono wpis.'))
                except Exception as err: rollback.append(str(err))
            if changed_config:
                try:
                    if saved is None or config.read_bytes()!=saved: raise RuntimeError(t('Niepewny stan konfiguracji, użyj kopii config.yml.'))
                    fd,tmp=tempfile.mkstemp(prefix='.gamebox-rollback-',dir=config.parent)
                    with os.fdopen(fd,'wb') as f: f.write(content)
                    os.replace(tmp,config)
                except Exception as err: rollback.append(str(err))
        elif changed_db or changed_config: rollback.append(t('Lutris/Wine uruchomiono, nie cofamy aktywnej konfiguracji.'))
        if published:
            return {'path':str(backup),'partial':True,'message':t('Nie potwierdzono przeniesienia: ')+str(ex)+t('\nObie kopie zachowano. Sprawdź konfigurację Lutris.\n')+str(source)+'\n'+str(dest)+t('\nKopia ustawień: ')+str(backup)+('\n'+ '\n'.join(rollback) if rollback else '')}
        raise
    finally:
        try:
            if stage.is_dir() and not stage.is_symlink() and manager_folder_identity(parent)==parent_id and manager_folder_identity(stage)==stage_id:
                cleanup_stage(stage,stage_id)
        except (OSError,ValueError): pass # dysk mógł zostać odłączony; nie ruszamy niepewnych danych
    return {'path':str(dest),'message':t('Środowisko przeniesiono i zweryfikowano.\nNowe: ')+str(dest)+t('\nStara kopia: ')+str(source)+t('\nPrzetestuj grę i zapisy. Zewnętrzne pliki gry pozostały w swoim miejscu. Starą kopię usuń przyciskiem „Usuń starą kopię prefiksu…”.')}


def manager_old_prefix_copies(e):
    out=[]
    for folder,m in prefix_move_records(e['id']):
        try:
            p=Path(m['source']); dest=Path(m['destination'])
            if e['prefix']!=str(dest) or e['config']!=m['config'] or e['identity']!=m['destination_identity'] or (folder/'prefix-trashed.json').exists(): continue
            if p==dest or manager_overlap(p,dest) or manager_folder_identity(p)!=m['source_identity']: continue
            out.append({'record':folder.name,'original':str(p),'destination':str(dest)})
        except (OSError,ValueError,KeyError,TypeError): continue
    return out


def manager_trash_old_prefix(payload):
    if not shutil.which('gio'): raise ValueError(t('Brak gio. Nie usuwamy trwale.'))
    inv=manager_inventory(); e=next((x for x in inv['games'] if x['id']==int(payload['id'])),None)
    if not e or e!=payload['expected']: raise ValueError(t('Wpis się zmienił.'))
    dest=prefix_move_guard(e,inv)
    copies=manager_old_prefix_copies(e)
    if not any(c['record']==payload['record'] for c in copies): raise ValueError(t('Nie znaleziono zweryfikowanej starej kopii.'))
    folder,m=next((f,m) for f,m in prefix_move_records(e['id']) if f.name==payload['record'])
    source=Path(m['source']); prefix_move_idle(source)
    def guard(latest):
        if manager_folder_identity(source)!=m['source_identity'] or manager_folder_identity(dest)!=m['destination_identity']: raise ValueError(t('Katalog został podmieniony.'))
        for other in latest['games']:
            if other['installed'] and (other['error'] or (other['runner_type']=='wine' and not other['prefix_known'])): raise ValueError(t('Niepełna konfiguracja: ')+other['name'])
            if any(other.get(k) and manager_overlap(source,other[k]) for k in ('prefix','directory','exe','work')): raise ValueError(t('Stara kopia jest nadal powiązana z Lutris: ')+other['name'])
        for key,v in prefix_tree(dest).items():
            if v[0]=='l':
                target=Path(os.path.abspath(dest/key/'..'/v[1])) if not Path(v[1]).is_absolute() else Path(v[1])
                if target.is_relative_to(source) or target.resolve().is_relative_to(source): raise ValueError(t('Nowy prefiks nadal odwołuje się do starego: ')+key)
        # Obvious Windows Z: references in registry and plain config; no promise to find all references.
        needles=[str(source),str(source).replace('/','\\'),str(source).replace('/','\\\\')]
        for p in [Path(e['config']),*(dest/n for n in ('system.reg','user.reg','userdef.reg'))]:
            data=p.read_text(errors='replace')
            if any(n in data for n in needles): raise ValueError(t('Wykryto odwołanie do starej lokalizacji w ')+p.name+'.')
    guard(inv)
    tree=prefix_tree(source,True)
    if prefix_tree_fingerprint(tree)!=m['source_fingerprint']: raise ValueError(t('Stara kopia zmieniła się od przeniesienia. Zachowano ją, aby nie utracić danych.'))
    latest=manager_inventory()
    if next((x for x in latest['games'] if x['id']==e['id']),None)!=e: raise ValueError(t('Konfiguracja się zmieniła.'))
    prefix_move_guard(e,latest); prefix_move_idle(source); guard(latest)
    if prefix_tree(source,True)!=tree: raise ValueError(t('Stara kopia zmieniła się podczas sprawdzania.'))
    r=subprocess.run(['gio','trash','--',str(source)],capture_output=True,text=True,timeout=120)
    if r.returncode or source.exists() or source.is_symlink(): raise RuntimeError(t('Nie potwierdzono przeniesienia do kosza: ')+r.stderr.strip())
    try: write_prefix_record(folder/'prefix-trashed.json',{'date':datetime.now().isoformat(),'source':str(source)})
    except OSError: pass
    return {'path':str(source),'message':t('Starą kopię środowiska przeniesiono do kosza.\nAktywne środowisko: ')+str(dest)+t('\nMiejsce odzyskasz po opróżnieniu kosza.')}


SHARED_RUNNER_KEYS = ('version','dxvk','dxvk_version','vkd3d','vkd3d_version','esync','fsync',
                      'Graphics','overrides','dgvoodoo2','dgvoodoo2_version','d3d_extras',
                      'd3d_extras_version','nvapi','dxvk_nvapi','dxvk_nvapi_version')


SHARED_SYSTEM_KEYS = ('mangohud','gamemode','disable_runtime','prefer_system_libs',
                      'use_discrete_gpu','gpu','enable_fsync','enable_esync')


SHARED_ENV_SKIP = PROTECTED_ENV | {'UMU_ID','STEAM_COMPAT_APP_ID','SteamAppId','SteamGameId',
                                    'STEAM_APP_ID','STEAM_COMPAT_INSTALL_PATH','SteamOverlayGameId'}


def shared_tile_settings(source, prefix, exe, work, args):
    import copy
    game={'prefix':str(prefix),'exe':str(exe),'working_dir':str(work)}
    arch=source.game_config.get('arch')
    if arch in ('win32','win64','auto'): game['arch']=arch
    if args: game['args']=args
    wine={k:copy.deepcopy(source.raw_runner_config[k]) for k in SHARED_RUNNER_KEYS if k in source.raw_runner_config}
    if source.runner_config.get('version'): wine['version']=source.runner_config['version']
    system={k:copy.deepcopy(source.raw_system_config[k]) for k in SHARED_SYSTEM_KEYS if k in source.raw_system_config}
    env=source.raw_system_config.get('env') or {}
    if isinstance(env,dict):
        # Explicit local compatibility variables only; no identity, paths with
        # installer placeholders, shell hooks or executable arguments.
        env={k:v for k,v in env.items() if isinstance(k,str) and k not in SHARED_ENV_SKIP
             and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',k) and isinstance(v,(str,int,float,bool))
             and '$' not in str(v) and '\x00' not in str(v)}
        if env: system['env']=env
    return game,wine,system


def manager_add_shared_tile(payload):
    prepare_lutris_api()
    from lutris import settings
    from lutris.game import Game
    from lutris.config import LutrisConfig
    if lutris_running(): raise ValueError(t('Zamknij Lutris, także ikonę w zasobniku.'))
    expected=payload['expected']
    e=manager_entry(payload['id'])
    keys=('id','name','runner_type','installed','prefix','config','config_digest','directory','identity','version')
    if any(e.get(k)!=expected.get(k) for k in keys): raise ValueError(t('Wpis zmienił się. Odśwież bibliotekę.'))
    if not e['installed'] or e['runner_type']!='wine' or e['error'] or not e['config'] or e['prefix_state']!='OK':
        raise ValueError(t('Wybierz zainstalowaną grę Wine z prawidłowym środowiskiem.'))
    prefix=path_from(e['prefix']); exe=exe_path(payload['exe']); work=path_from(payload['work'])
    if not work.is_dir(): raise ValueError(t('Katalog roboczy nie istnieje.'))
    if any('$' in str(p) for p in (prefix,exe,work)): raise ValueError(t('Ścieżka nie może zawierać znaku $.'))
    if active_prefix(prefix): raise ValueError(t('Zakończ wszystkie gry korzystające z tego środowiska.'))
    name=payload['name'].strip(); args=payload.get('args','').strip(); slug=slugify(name)
    if not name or len(name)>160 or not slug or any(ord(c)<32 for c in name+args) or len(args)>4096:
        raise ValueError(t('Podaj prawidłową nazwę i opcjonalne parametry startowe.'))
    g,source,path,digest=get_game_config(e['id'])
    if str(path)!=e['config'] or digest!=e['config_digest']: raise ValueError(t('Konfiguracja źródłowa zmieniła się.'))
    if managed_path(source.game_config.get('prefix'),e['directory'])!=str(prefix):
        raise ValueError(t('Nie można potwierdzić wspólnego środowiska.'))
    game_data,wine,system=shared_tile_settings(source,prefix,exe,work,args)
    db=Path(settings.DB_PATH); backup_dir=APPDATA/'backups'/('shared-tile-'+uuid.uuid4().hex[:12]); backup_dir.mkdir(parents=True,mode=0o700)
    with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True) as conn:
        if conn.execute('SELECT id FROM games WHERE slug=? OR name=? COLLATE NOCASE',(slug,name)).fetchone():
            raise ValueError(t('W bibliotece jest już wpis o tej nazwie lub identyfikatorze. Wybierz inną nazwę.'))
        with sqlite3.connect(backup_dir/'pga.db') as dst: conn.backup(dst)
    shutil.copy2(path,backup_dir/'source.yml')
    if lutris_running() or active_prefix(prefix): raise ValueError(t('Lutris lub Wine został ponownie uruchomiony.'))
    _,_,_,current_digest=get_game_config(e['id'])
    if current_digest!=digest: raise ValueError(t('Konfiguracja źródłowa zmieniła się.'))
    cfg=LutrisConfig(runner_slug='wine',game_config_id=slug+'-lgi-shared-'+uuid.uuid4().hex[:12])
    cfg.raw_game_config.update(game_data); cfg.raw_runner_config.update(wine); cfg.raw_system_config.update(system); cfg.update_cascaded_config()
    new=Game(); new.name=name; new.slug=slug; new.runner_name='wine'; new.directory=str(prefix); new.is_installed=True; new.config=cfg
    try:
        new.save()
        saved=Game(new.id); actual=saved.config
        if (not saved.is_installed or not actual or actual.game_config.get('exe')!=str(exe)
                or actual.game_config.get('prefix')!=str(prefix)
                or (wine.get('version') and actual.runner_config.get('version')!=wine['version'])
                or Path(actual.game_config_path)==path):
            raise RuntimeError(t('Nie potwierdzono niezależnej konfiguracji nowego kafelka.'))
    except Exception as ex:
        return {'partial':True,'message':t('Nie udało się potwierdzić zapisu. Sprawdź bibliotekę przed ponowieniem. Nie usuwano żadnych plików gry.\nKopia: ')+str(backup_dir)+'\n'+str(ex)}
    return {'id':int(new.id),'message':t('Dodano kafelek: ')+name+t('\nWspólne środowisko: ')+str(prefix)+t('\nNie kopiowano ani nie zmieniano plików gry.\nKopia konfiguracji i bazy: ')+str(backup_dir)}
