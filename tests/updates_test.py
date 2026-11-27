import hashlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import updates as u

REPO='example/GameBoxInstaller'
PAYLOAD=b'test package'
major, minor, patch_version, _ = u.version_key(u.VERSION)
TAG=f'v{major}.{minor}.{patch_version + 1}'
NAME='gamebox_installer_'+TAG.replace('.', '_')+'.zip'
URL=f'https://github.com/{REPO}/releases/download/{TAG}/{NAME}'

def release(**overrides):
    asset={'name':NAME,'state':'uploaded','browser_download_url':URL,'size':len(PAYLOAD),'digest':'sha256:'+hashlib.sha256(PAYLOAD).hexdigest()}
    asset.update(overrides)
    return {'tag_name':TAG,'draft':False,'prerelease':False,'assets':[asset],'body':'Notes'}

class UpdatesTests(unittest.TestCase):
    def test_official_repository(self):
        self.assertEqual(u.repository(u.OFFICIAL_REPOSITORY), "kostowski71/GameBoxInstaller")
    def test_version(self):
        self.assertGreater(u.version_key('v0.8.10'),u.version_key('0.8.4'))
        self.assertLess(u.version_key('0.8.3.4'),u.version_key('0.8.4'))
        self.assertEqual(u.version_key('0.8.4.0'),u.version_key('0.8.4'))
        with self.assertRaises(ValueError):u.version_key('v0.9.0-beta')
    def test_repo(self):
        self.assertEqual(u.repository('https://github.com/'+REPO+'/'),REPO)
        for bad in ('https://evil.example/a/b','https://github.com/a/b/releases','a/..','a/b?foo','a/b#c'):
            with self.assertRaises(ValueError):u.repository(bad)
    def test_parse(self):
        data=u.parse_release(REPO,release());self.assertTrue(data['newer']);self.assertEqual(data['asset']['url'],URL)
    def test_old(self):
        r=release();r['tag_name']='v0.8.3.4';self.assertFalse(u.parse_release(REPO,r)['newer'])
    def test_missing_digest(self):
        self.assertIsNone(u.parse_release(REPO,release(digest=None))['asset'])
    def test_untrusted_url(self):
        self.assertIsNone(u.parse_release(REPO,release(browser_download_url='https://evil.example/file.zip'))['asset'])
    def test_size_limit(self):
        self.assertIsNone(u.parse_release(REPO,release(size=u.MAX_PACKAGE+1))['asset'])
    def test_prerelease(self):
        r=release();r['prerelease']=True
        with self.assertRaises(ValueError):u.parse_release(REPO,r)
    def test_download(self):
        with tempfile.TemporaryDirectory() as d,patch.object(u,'check',return_value=u.parse_release(REPO,release())),patch.object(u,'request',return_value=io.BytesIO(PAYLOAD)):
            p=Path(d)/NAME;u.download(REPO,TAG,p);self.assertEqual(p.read_bytes(),PAYLOAD);self.assertEqual(list(Path(d).iterdir()),[p])
    def test_bad_download(self):
        for bad in (b'x'*len(PAYLOAD),b'oversized'*10,b'tiny'):
            with tempfile.TemporaryDirectory() as d,patch.object(u,'check',return_value=u.parse_release(REPO,release())),patch.object(u,'request',return_value=io.BytesIO(bad)):
                p=Path(d)/NAME
                with self.assertRaises(ValueError):u.download(REPO,TAG,p)
                self.assertEqual(list(Path(d).iterdir()),[])
    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d,patch.object(u,'check',return_value=u.parse_release(REPO,release())):
            p=Path(d)/NAME;p.write_bytes(b'keep')
            with self.assertRaises(FileExistsError):u.download(REPO,TAG,p)
            self.assertEqual(p.read_bytes(),b'keep')
    def test_changed_release(self):
        with tempfile.TemporaryDirectory() as d,patch.object(u,'check',return_value=u.parse_release(REPO,release())):
            with self.assertRaises(ValueError):u.download(REPO,'v999.0.0',Path(d)/NAME)
    def test_redirect(self):
        with self.assertRaises(ValueError):u.GitHubRedirect().redirect_request(None,None,302,'',{},'http://github.com/a')
        with self.assertRaises(ValueError):u.GitHubRedirect().redirect_request(None,None,302,'',{},'https://evil.example/a')

if __name__=='__main__':unittest.main(verbosity=2)
