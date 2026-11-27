"""Exercise archive validation and real per-user update/restore with synthetic future release."""
import hashlib
import io
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import deployment
from core import update_install as u, updates

major, minor, patch_version, _ = updates.version_key(updates.VERSION)
TAG = f'v{major}.{minor}.{patch_version + 1}'


def payload(extra=None, tag=TAG, invalid_python=False, missing=None):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w', zipfile.ZIP_DEFLATED) as z:
        paths = [ROOT / name for name in deployment.FILES]
        for name in deployment.DIRS:
            paths.extend(p for p in (ROOT/name).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
        for p in paths:
            name = str(p.relative_to(ROOT))
            if name == missing: continue
            data = p.read_bytes()
            if name == 'core/updates.py': data = data.replace(f"VERSION = '{updates.VERSION}'".encode(), f"VERSION = '{tag.lstrip('v')}'".encode(),1)
            if name == 'main.py' and invalid_python: data = b'bad syntax !'
            z.writestr(name, data)
        if extra: z.writestr(*extra)
    return b.getvalue()


class ArchiveTests(unittest.TestCase):
    def extract(self, data, digest=None, tag=TAG):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d); p = base/'release.zip'; p.write_bytes(data); out = base/'out'; out.mkdir()
            u.extract_verified(p, digest or hashlib.sha256(data).hexdigest(), tag, out)
            self.assertTrue((out/'main.py').is_file())
    def test_valid(self): self.extract(payload())
    def test_wrong_digest(self):
        with self.assertRaises(ValueError): self.extract(payload(), '0'*64)
    def test_version_mismatch(self):
        with self.assertRaises(ValueError): self.extract(payload(tag='v999.0.0'))
    def test_downgrade(self):
        with self.assertRaises(ValueError): self.extract(payload(), tag='v0.8.4.2')
    def test_traversal(self):
        for name in ('../evil','/tmp/evil','core/../../evil','core\\evil'):
            with self.subTest(name=name), self.assertRaises(ValueError): self.extract(payload((name,b'bad')))
    def test_symlink(self):
        entry = zipfile.ZipInfo('core/link'); entry.create_system = 3; entry.external_attr=(stat.S_IFLNK|0o777)<<16
        with self.assertRaises(ValueError): self.extract(payload((entry,b'/tmp')))
    def test_missing(self):
        with self.assertRaises(ValueError): self.extract(payload(missing='LICENSE'))
    def test_invalid_python(self):
        with self.assertRaises(SyntaxError): self.extract(payload(invalid_python=True))
    def test_private_package(self):
        with tempfile.TemporaryDirectory(prefix='gamebox-update-') as d:
            p=Path(d)/'release.zip'; p.write_bytes(b'x'); self.assertEqual(u.private_package(p),p); u.discard(p); self.assertFalse(p.exists())
    def test_prepare(self):
        def dl(repo,tag,path):
            self.assertEqual(repo,updates.OFFICIAL_REPOSITORY); path.write_bytes(b'ok'); return {'path':str(path),'sha256':'a'*64}
        with patch.object(updates,'download',side_effect=dl):
            info=updates.prepare(TAG); self.assertEqual(info['tag'],TAG); u.discard(info['path'])


@unittest.skipIf(os.getuid()==0,'Run as a normal user')
class DeploymentUpdateTests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        self.home=Path(d.name); self.data=self.home/'data/gamebox-installer'; self.data.mkdir(parents=True)
        (self.data/'settings.json').write_text('keep')
        self.game=self.home/'game'; self.game.write_text('game data')
        self.target=self.home/'.local/opt/gamebox-installer'
        self.env={**os.environ,'HOME':str(self.home),'XDG_DATA_HOME':str(self.data.parent),'XDG_CONFIG_HOME':str(self.home/'config'),'PATH':'/usr/bin:/bin'}
        subprocess.run([sys.executable,str(ROOT/'deployment.py'),'install'],env=self.env,check=True,capture_output=True)
    def apply(self,data, expected):
        d=tempfile.mkdtemp(prefix='gamebox-update-'); p=Path(d)/'release.zip';p.write_bytes(data)
        result=subprocess.run([sys.executable,str(self.target/'core/update_install.py'),str(p),hashlib.sha256(data).hexdigest(),TAG],env=self.env,text=True,capture_output=True)
        self.assertEqual(result.returncode,expected,result.stdout+result.stderr)
        self.assertFalse(p.exists());self.assertEqual((self.data/'settings.json').read_text(),'keep');self.assertEqual(self.game.read_text(),'game data')
        return result
    def test_install_and_restore(self):
        self.apply(payload(),0)
        self.assertIn(f"VERSION = '{TAG[1:]}'",(self.target/'core/updates.py').read_text())
        backups=list(self.target.parent.glob('.gamebox-deploy-*/previous'));self.assertEqual(len(backups),1)
        self.assertIn(str(backups[0]),(self.data/'update.log').read_text())
        subprocess.run([sys.executable,str(backups[0]/'deployment.py'),'install'],env=self.env,check=True,capture_output=True)
        self.assertIn(f"VERSION = '{updates.VERSION}'",(self.target/'core/updates.py').read_text())
        self.assertEqual((self.data/'settings.json').read_text(),'keep')
    def test_invalid_keeps_program(self):
        self.apply(payload(missing='LICENSE'),1)
        self.assertIn(f"VERSION = '{updates.VERSION}'",(self.target/'core/updates.py').read_text())
    def test_other_instance(self):
        proc=subprocess.Popen([sys.executable,'-c','import time;time.sleep(30)',str(self.target/'main.py')],env=self.env)
        try: self.apply(payload(),1)
        finally: proc.terminate();proc.wait()
        self.assertIn(f"VERSION = '{updates.VERSION}'",(self.target/'core/updates.py').read_text())
    def test_rollback_after_publish(self):
        # Inject a one-time failure writing the desktop file, after the new program
        # was already published; exercise the existing transaction's rollback.
        with tempfile.TemporaryDirectory() as d:
            stage=Path(d); raw=payload(); archive=stage/'release.zip';archive.write_bytes(raw)
            out=stage/'source';out.mkdir();u.extract_verified(archive,hashlib.sha256(raw).hexdigest(),TAG,out)
            code = """
import deployment, pathlib, sys
from unittest.mock import patch
original=deployment.write_atomic
failed=False
def fail_once(path, content):
    global failed
    if not failed and path.name == 'gamebox-installer.desktop':
        failed=True
        raise OSError('injected publication failure')
    return original(path,content)
deployment.SOURCE=pathlib.Path(sys.argv[1])
with patch.object(deployment,'write_atomic',side_effect=fail_once):
    try: deployment.run('install',keep_previous=True)
    except OSError: assert failed
    else: raise AssertionError('failure not injected')
"""
            r=subprocess.run([sys.executable,'-c',code,str(out)],cwd=self.target,env=self.env,text=True,capture_output=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
        self.assertIn(f"VERSION = '{updates.VERSION}'",(self.target/'core/updates.py').read_text())
        self.assertEqual((self.data/'settings.json').read_text(),'keep')
        self.assertEqual(self.game.read_text(),'game data')
        self.assertFalse(list(self.target.parent.glob('.gamebox-deploy-*')))
    def test_conflict_keeps_program(self):
        (self.data.parent/'applications/gamebox-installer.desktop').write_text('foreign')
        self.apply(payload(),1)
        self.assertIn(f"VERSION = '{updates.VERSION}'",(self.target/'core/updates.py').read_text())

if __name__=='__main__': unittest.main(verbosity=2)
