"""core.runner_discovery — GameBox Installer."""
import shutil
from core.paths import natural
from core.settings import DATA, HOME

def runners():
    roots = [DATA / 'Steam/compatibilitytools.d', HOME / '.steam/root/compatibilitytools.d',
             DATA / 'lutris/runners/proton', DATA / 'lutris/runners/wine']
    found = {}
    for root in roots:
        if not root.is_dir():
            continue
        for p in root.iterdir():
            if p.name.startswith('.') or not p.is_dir() or p.name in found:
                continue
            if (p / 'proton').is_file():
                found[p.name] = {'name': p.name, 'kind': 'proton', 'path': str(p.resolve())}
            elif (p / 'bin/wine').is_file():
                found[p.name] = {'name': p.name, 'kind': 'wine', 'path': str((p / 'bin/wine').resolve())}
    result = [found[n] for n in sorted(found, key=natural, reverse=True)]
    if shutil.which('wine'):
        result.append({'name':'system', 'kind':'wine', 'path':shutil.which('wine')})
    return result
