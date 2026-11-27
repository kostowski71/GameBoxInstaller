"""core.runners — GameBox Installer."""
from core.i18n import t, tf
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from core.games import manager_inventory, move_rename
from core.install_session import prefix_has_mounts
from core.lutris import lutris_running
from core.paths import natural
from core.runner_discovery import runners
from core.settings import DATA, HOME, app_settings

RUNNER_REPOS = {'proton': 'GloriousEggroll/proton-ge-custom', 'wine': 'GloriousEggroll/wine-ge-custom', 'vanilla':'Kron4ek/Wine-Builds', 'staging':'Kron4ek/Wine-Builds'}


def runner_event(**data):
    print('GAMEBOX_RUNNER:' + json.dumps(data, ensure_ascii=True), flush=True)


def runner_http(url):
    from urllib.request import Request, build_opener
    from core.updates import GitHubRedirect, VERSION
    from urllib.parse import urlsplit
    p = urlsplit(url)
    if p.scheme != 'https' or p.hostname not in ('api.github.com','github.com'):
        raise ValueError(t('Nieoczekiwany adres źródła runnera.'))
    return build_opener(GitHubRedirect()).open(Request(url, headers={'User-Agent':'GameBoxInstaller/'+VERSION,'Accept':'application/vnd.github+json' if p.hostname=='api.github.com' else '*/*'}), timeout=35)


def runner_asset_url(asset, repo):
    from urllib.parse import urlsplit, unquote
    url=asset.get('browser_download_url',''); p=urlsplit(url)
    if p.scheme != 'https' or p.netloc != 'github.com' or not p.path.startswith('/'+repo+'/releases/download/') or unquote(p.path.rsplit('/',1)[-1]) != asset.get('name'):
        raise ValueError(t('Nieprawidłowy adres pliku wydania.'))
    return url


def runner_catalog(kind, tag=''):
    from urllib.parse import quote
    repo=RUNNER_REPOS[kind]
    pattern=r'[0-9]+\.[0-9]+(?:\.[0-9]+)?' if kind in ('vanilla','staging') else r'GE-Proton[0-9]+-[0-9]+'
    if tag and not re.fullmatch(pattern,tag):
        raise ValueError(t('Podaj pełny tag wydania, np. 11.20 dla Wine lub GE-Proton10-34 dla GE.'))
    suffix='/tags/'+quote(tag,safe='') if tag else '?per_page=50'
    with runner_http('https://api.github.com/repos/'+repo+'/releases'+suffix) as response:
        data=response.read(8*1024*1024+1)
        if len(data)>8*1024*1024: raise ValueError(t('Odpowiedź GitHub jest za duża.'))
        result=json.loads(data)
    releases=[result] if tag else result
    entries=[]
    for release in releases:
        version=release.get('tag_name','')
        if release.get('draft') or release.get('prerelease') or not re.fullmatch(pattern,version): continue
        assets={a['name']:a for a in release.get('assets',[]) if a.get('state')=='uploaded'}
        if kind in ('vanilla','staging'):
            names=['wine-'+version+('-staging' if kind=='staging' else '')+'-amd64.tar.xz']
        else: names=([version+'-x86_64.tar.gz',version+'.tar.gz'] if kind=='proton' else ['wine-lutris-'+version+'-x86_64.tar.xz'])
        asset=next((assets[n] for n in names if n in assets),None)
        if not asset: continue
        filename=asset['name']; stem=filename.rsplit('.tar.',1)[0]
        check=next((assets[n] for n in (stem+'.sha512sum',filename+'.sha512sum') if n in assets),None)
        digest=asset.get('digest') or ''
        if not check and not re.fullmatch(r'sha256:[a-fA-F0-9]{64}',digest): continue
        entries.append({'kind':kind,'tag':version,'file':filename,'size':int(asset.get('size',0)),
                        'url':runner_asset_url(asset,repo),'checksum':runner_asset_url(check,repo) if check else '', 'digest':digest,
                        'date':(release.get('published_at') or '')[:10]})
    return sorted(entries,key=lambda x:natural(x['tag']),reverse=True)


def extract_runner_archive(archive, unpack):
    """Bound extraction and apply Python's safe tar filter to every member."""
    import tarfile
    if not hasattr(tarfile,'data_filter'): raise ValueError(t('Python nie obsługuje bezpiecznego rozpakowywania tar (wymagany filtr data).'))
    limit=min(16*1024**3, max(0,shutil.disk_usage(unpack).free-64*1024**2))
    total=0
    with tarfile.open(archive,'r:*') as tar:
        def bounded_members():
            nonlocal total
            for count,member in enumerate(tar,1):
                total+=max(0,member.size)
                if count>200000 or total>limit:
                    raise ValueError(t('Archiwum runnera przekracza bezpieczny limit rozpakowania.'))
                yield member
        tar.extractall(unpack,members=bounded_members(),filter='data')


def runner_install(kind, tag):
    import hashlib, tarfile, tempfile, platform
    if platform.machine() not in ('x86_64','AMD64'): raise ValueError(t('Ta wersja obsługuje tylko runnery x86_64.'))
    entries=runner_catalog(kind,tag)
    if len(entries)!=1: raise ValueError(t('Nie znaleziono oficjalnego archiwum z sumą kontrolną.'))
    entry=entries[0]
    root=DATA/('Steam/compatibilitytools.d' if kind=='proton' else 'lutris/runners/wine')
    root.mkdir(parents=True,exist_ok=True)
    total=entry['size']; expected512=''; expected256=entry['digest'].split(':',1)[1].lower() if entry['digest'].startswith('sha256:') else ''
    if entry['checksum']:
        with runner_http(entry['checksum']) as response:
            checksum=response.read(65536).decode('ascii')
        matches=re.findall(r'(?im)^([0-9a-f]{128})[ \t]+\*?(.+?)\s*$',checksum)
        expected512=next((h.lower() for h,n in matches if n.removeprefix('./')==entry['file']), '')
        if not expected512:
            raise ValueError(t('Nie znaleziono sumy SHA-512 dla wybranego pliku.'))
    if not expected512 and not expected256: raise ValueError(t('Brak sumy kontrolnej.'))
    if not 0<total<=4*1024**3: raise ValueError(t('Nieprawidłowy rozmiar archiwum runnera.'))
    if shutil.disk_usage(root).free < total*3:
        raise ValueError(t('Za mało wolnego miejsca na archiwum i rozpakowanie (minimum 3 × rozmiar archiwum).'))
    with tempfile.TemporaryDirectory(prefix='.lgi-runner-',dir=root) as tmp:
        temp=Path(tmp); archive=temp/entry['file']; unpack=temp/'unpack'; unpack.mkdir()
        sha512=hashlib.sha512(); sha256=hashlib.sha256(); received=0; last=0
        runner_event(status=t('Pobieranie ')+entry['file'],percent=0)
        with runner_http(entry['url']) as response, archive.open('wb') as out:
            while True:
                chunk=response.read(1024*1024)
                if not chunk: break
                out.write(chunk); sha512.update(chunk); sha256.update(chunk); received+=len(chunk)
                if total and received>total: raise ValueError(t('Rozmiar pobranego pliku przekracza rozmiar wydania.'))
                if time.monotonic()-last>.25:
                    runner_event(status=tf('Pobieranie: {1} / {3} MiB', {1: f'{received / 1048576:.0f}', 3: f'{total / 1048576:.0f}'}),percent=int(received*100/total) if total else -1); last=time.monotonic()
        if total and received!=total: raise ValueError(t('Niepełne archiwum.'))
        if (expected512 and sha512.hexdigest()!=expected512) or (expected256 and sha256.hexdigest()!=expected256): raise ValueError(t('Błędna suma kontrolna — plik nie został zainstalowany.'))
        runner_event(status=t('Suma kontrolna poprawna. Rozpakowywanie…'),percent=-1)
        extract_runner_archive(archive,unpack)
        children=list(unpack.iterdir())
        if len(children)!=1 or children[0].is_symlink() or not children[0].is_dir(): raise ValueError(t('Nieoczekiwana struktura archiwum.'))
        source=children[0]
        marker=source/('proton' if kind=='proton' else 'bin/wine')
        if not marker.is_file() or not os.access(marker,os.X_OK) or not marker.resolve().is_relative_to(source.resolve()): raise ValueError(t('Nie znaleziono prawidłowego pliku runnera.'))
        dest=root/source.name
        if dest.exists() or dest.is_symlink() or any(r['name']==source.name for r in runners()): raise ValueError(t('Ta wersja jest już zainstalowana. Nie nadpisujemy runnerów.'))
        move_rename(source,dest)
        runner_event(installed=source.name,status=t('Zainstalowano: ')+source.name,percent=100)


def removable_runner(name):
    import stat
    if name=='system' or not name or Path(name).name!=name or name.startswith('.'):
        raise ValueError(t('Wine systemowe jest zarządzane przez dystrybucję.'))
    roots=[DATA/'Steam/compatibilitytools.d', HOME/'.steam/root/compatibilitytools.d',DATA/'lutris/runners/proton', DATA/'lutris/runners/wine']
    found={}
    for root in roots:
        p=root/name
        if p.is_symlink(): raise ValueError(t('Runner jest dowiązaniem — usuń je ręcznie po sprawdzeniu.'))
        if p.is_dir():
            p=p.resolve(); found[str(p)]=p
    if len(found)!=1: raise ValueError(t('Nie można jednoznacznie ustalić katalogu runnera.'))
    p=next(iter(found.values())); st=p.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.getuid() or not ((p/'proton').is_file() or (p/'bin/wine').is_file()) or prefix_has_mounts(p):
        raise ValueError(t('Nieprawidłowy, obcy lub zamontowany katalog runnera.'))
    return p,(st.st_dev,st.st_ino)


def runner_remove_guard(name):
    p,identity=removable_runner(name)
    cfg=app_settings()
    if name in (cfg['game_runner'],cfg['setup_runner']): raise ValueError(t('Runner jest domyślnie wybrany w ustawieniach aplikacji. Najpierw zmień ustawienia.'))
    if lutris_running(): raise ValueError(t('Zamknij Lutris (także zasobnik).'))
    def references(value):
        v=str(value or ''); alias=lambda x:x.removesuffix('-x86_64')
        return alias(v)==alias(name) or str(p) in v or name in Path(v).parts
    for e in manager_inventory()['games']:
        if e['runner_type']!='wine': continue
        if e['error'] or (e['installed'] and str(e['version']).lower() in ('','auto','default','wine','ge-proton','ge-proton-latest')): raise ValueError(t('Nie można sprawdzić wersji Wine gry: ')+e['name'])
        if references(e['version']): raise ValueError(t('Runner jest używany przez: ')+e['name'])
    # Obejmuje także ustawienia globalne i konfiguracje niestandardowego Wine.
    import yaml
    def walk(x):
        if isinstance(x,dict): return any(walk(v) for v in x.values())
        if isinstance(x,list): return any(walk(v) for v in x)
        return isinstance(x,str) and references(x)
    config=Path(os.environ.get('XDG_CONFIG_HOME',HOME/'.config'))/'lutris'
    for base in (config,DATA/'lutris'):
        paths=[base/'system.yml',base/'runners/wine.yml']+list((base/'games').glob('*.yml'))
        for path in paths:
            if path.is_file() and walk(yaml.safe_load(path.read_text(encoding='utf-8'))): raise ValueError(t('Runner wskazany w konfiguracji: ')+str(path))
    for proc in Path('/proc').glob('[0-9]*'):
        try:
            if proc.stat().st_uid!=os.getuid() or proc.name==str(os.getpid()): continue
            args=(proc/'cmdline').read_bytes().split(b'\0'); comm=(proc/'comm').read_text().strip().lower()
            if comm in ('steam','steamwebhelper','heroic','faugus-launcher','umu-run','wine','wine64','wineserver','wine-preloader','wine64-preloader') or any(Path(os.fsdecode(a)).name.lower() in ('steam','heroic','umu-run','wine','wine64','wineserver','proton','faugus-launcher') for a in args[:2] if a):
                raise ValueError(t('Zamknij Steam, Heroic, Faugus i procesy Wine/Proton przed usuwaniem.'))
            if str(p).encode() in (proc/'cmdline').read_bytes() or str(p).encode() in (proc/'environ').read_bytes() or str(p).encode() in (proc/'maps').read_bytes(): raise ValueError(t('Runner jest używany przez proces ')+proc.name)
        except (OSError,ProcessLookupError): continue
    return p,identity


def runner_remove(name):
    p,identity=runner_remove_guard(name)
    if removable_runner(name)!=(p,identity) or lutris_running(): raise ValueError(t('Stan runnera zmienił się.'))
    r=subprocess.run(['gio','trash','--',str(p)],capture_output=True,text=True,timeout=120)
    if r.returncode or p.exists() or p.is_symlink(): raise ValueError(t('Nie udało się przenieść runnera do kosza: ')+r.stderr.strip())
    runner_event(removed=name,status=t('Przeniesiono do kosza: ')+name,percent=100)
