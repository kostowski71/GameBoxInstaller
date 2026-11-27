"""GitHub Releases checker, verified ZIP download and update preparation."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import shutil
import tempfile
from urllib.parse import urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener
from urllib.error import HTTPError

VERSION = '0.8.8'
OFFICIAL_REPOSITORY = 'kostowski71/GameBoxInstaller'
MAX_PACKAGE = 64 * 1024 * 1024
MAX_JSON = 2 * 1024 * 1024
CHECK_SOCKET_TIMEOUT = 10
REPO = re.compile(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}\Z')
TAG = re.compile(r'v?([0-9]{1,6}(?:\.[0-9]{1,6}){2,3})\Z')


def repository(value):
    value = value.strip().rstrip('/')
    if value.startswith('https://github.com/'):
        value = value[len('https://github.com/'):]
    if not REPO.fullmatch(value) or value.split('/')[1] in ('.', '..'):
        raise ValueError('Expected owner/repository or https://github.com/owner/repository.')
    return value


def version_key(tag):
    match = TAG.fullmatch(tag)
    if not match:
        raise ValueError('Unsupported release tag: ' + str(tag))
    parts = tuple(map(int, match.group(1).split('.')))
    return parts + (0,) * (4 - len(parts))


class GitHubRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        dest = urlsplit(newurl)
        if (dest.scheme != 'https' or dest.hostname not in
                ('api.github.com', 'github.com', 'release-assets.githubusercontent.com', 'objects.githubusercontent.com')
                or dest.username or dest.password or dest.port not in (None, 443)):
            raise ValueError('Unexpected GitHub redirect.')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def request(url, timeout=20):
    return build_opener(GitHubRedirect()).open(Request(url, headers={
        'User-Agent': 'GameBoxInstaller/' + VERSION,
        'Accept': 'application/vnd.github+json' if url.startswith('https://api.github.com/') else 'application/octet-stream',
    }), timeout=timeout)


def parse_release(repo, release):
    repo = repository(repo)
    if release.get('draft') or release.get('prerelease'):
        raise ValueError('Expected a published non-prerelease release.')
    tag = release['tag_name']
    current = version_key(VERSION)
    latest = version_key(tag)
    name = 'gamebox_installer_v' + tag.lstrip('v').replace('.', '_') + '.zip'
    result = {'repository': repo, 'tag': tag, 'newer': latest > current,
              'page': 'https://github.com/' + repo + '/releases/tag/' + tag,
              'notes': str(release.get('body') or '')[:20000], 'asset': None}
    for asset in release.get('assets', []):
        if asset.get('name') != name or asset.get('state') != 'uploaded':
            continue
        digest = asset.get('digest') or ''
        size = asset.get('size')
        url = 'https://github.com/' + repo + '/releases/download/' + tag + '/' + name
        if (asset.get('browser_download_url', '').lower() == url.lower()
                and re.fullmatch(r'sha256:[0-9a-fA-F]{64}', digest)
                and type(size) is int and 0 < size <= MAX_PACKAGE):
            result['asset'] = {'name': name, 'url': url, 'size': size, 'sha256': digest[7:].lower()}
            break
    return result


def check(repo):
    repo = repository(repo)
    with request('https://api.github.com/repos/' + repo + '/releases/latest', timeout=CHECK_SOCKET_TIMEOUT) as response:
        data = response.read(MAX_JSON + 1)
    if len(data) > MAX_JSON:
        raise ValueError('Release response is too large.')
    return parse_release(repo, json.loads(data))


def download(repo, tag, destination):
    # Fetch fresh metadata instead of trusting arbitrary URLs from the UI.
    info = check(repo)
    if info['tag'] != tag or not info['newer'] or not info['asset']:
        raise ValueError('Release changed or a verified ZIP is not available. Check again.')
    asset = info['asset']
    destination = Path(destination)
    if not destination.is_absolute() or destination.suffix.lower() != '.zip':
        raise ValueError('Choose an absolute ZIP file path.')
    if os.path.lexists(destination):
        raise FileExistsError('Destination already exists; choose a new filename.')
    fd, temp = tempfile.mkstemp(prefix='.gamebox-download-', dir=destination.parent)
    try:
        sha = hashlib.sha256(); count = 0
        with os.fdopen(fd, 'wb') as f, request(asset['url']) as response:
            while chunk := response.read(128 * 1024):
                count += len(chunk)
                if count > asset['size']:
                    raise ValueError('Download exceeds the expected size.')
                sha.update(chunk); f.write(chunk)
            f.flush(); os.fsync(f.fileno())
        if count != asset['size'] or sha.hexdigest() != asset['sha256']:
            raise ValueError('SHA-256 or size verification failed.')
        # No clobber, including an existing symlink. Publish only verified bytes.
        os.link(temp, destination)
        return {'path': str(destination), 'sha256': sha.hexdigest()}
    finally:
        os.unlink(temp)


def prepare(tag):
    directory = Path(tempfile.mkdtemp(prefix='gamebox-update-'))
    try:
        result = download(OFFICIAL_REPOSITORY, tag, directory / 'release.zip')
        return {**result, 'tag': tag}
    except BaseException:
        shutil.rmtree(directory)
        raise


def main():
    try:
        action, repo, *args = sys.argv[1:]
        if action == 'check' and not args:
            result = check(repo)
        elif action == 'download' and len(args) == 2:
            from core.worker_limits import install_worker_limits
            with install_worker_limits(900): result = download(repo, *args)
        elif action == 'prepare' and repo == OFFICIAL_REPOSITORY and len(args) == 1:
            from core.worker_limits import install_worker_limits
            with install_worker_limits(900): result = prepare(args[0])
        else:
            raise ValueError('Invalid update worker arguments.')
        print(json.dumps({'ok': True, 'result': result}, ensure_ascii=True))
    except Exception as exc:
        print(json.dumps({'ok': False, 'error': str(exc)}, ensure_ascii=True))
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
