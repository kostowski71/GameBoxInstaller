"""Regression tests for file safety, runner extraction and cancellable workers."""
import io
import os
from pathlib import Path
import signal
import subprocess
import sys
import tarfile
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch, Mock

ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
from core import games, runners
from core.worker_limits import install_worker_limits

class SafetyTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name); self.unpack=self.root/'unpack'; self.unpack.mkdir()
        self.archive=self.root/'runner.tar.gz'

    def make_tar(self, members):
        with tarfile.open(self.archive,'w:gz') as tar:
            for name,data,kind,link in members:
                member=tarfile.TarInfo(name); member.type=kind; member.linkname=link
                member.size=len(data); member.mode=0o755
                tar.addfile(member,io.BytesIO(data) if data else None)

    def test_normal_tar(self):
        self.make_tar([('runner/bin/wine',b'abc',tarfile.REGTYPE,''),('runner/bin/wine64',b'',tarfile.SYMTYPE,'wine')])
        runners.extract_runner_archive(self.archive,self.unpack)
        self.assertEqual((self.unpack/'runner/bin/wine64').read_bytes(),b'abc')

    def test_traversal(self):
        self.make_tar([('../escape',b'bad',tarfile.REGTYPE,'')])
        with self.assertRaises(tarfile.FilterError): runners.extract_runner_archive(self.archive,self.unpack)
        self.assertFalse((self.root/'escape').exists())

    def test_external_symlink(self):
        self.make_tar([('runner/link',b'',tarfile.SYMTYPE,'../../outside')])
        with self.assertRaises(tarfile.FilterError): runners.extract_runner_archive(self.archive,self.unpack)

    def test_limit(self):
        self.make_tar([('runner/file',b'abc',tarfile.REGTYPE,'')])
        with patch.object(runners.shutil,'disk_usage',return_value=SimpleNamespace(free=64*1024**2+2)):
            with self.assertRaises(ValueError): runners.extract_runner_archive(self.archive,self.unpack)
        self.assertFalse((self.unpack/'runner/file').exists())

    def test_move_refuses_unreadable(self):
        def bad_walk(*args,**kwargs):
            kwargs['onerror'](PermissionError('unreadable'))
        with patch.object(games.os,'walk',side_effect=bad_walk):
            with self.assertRaises(PermissionError): games.move_manifest(self.unpack)

    def test_move_refuses_missing_root(self):
        with self.assertRaises(ValueError): games.move_manifest(self.root/'missing')

    def test_cleanup_mount(self):
        (self.unpack/'keep').touch(); identity=games.manager_folder_identity(self.unpack)
        with patch.object(games,'prefix_has_mounts',return_value=True):
            self.assertFalse(games.cleanup_stage(self.unpack,identity))
        self.assertTrue((self.unpack/'keep').exists())

    def test_cleanup_replaced(self):
        (self.unpack/'keep').touch(); identity=games.manager_folder_identity(self.unpack)
        self.unpack.rename(self.root/'original'); self.unpack.mkdir(); (self.unpack/'foreign').touch()
        self.assertFalse(games.cleanup_stage(self.unpack,identity)); self.assertTrue((self.unpack/'foreign').exists())

    def test_cleanup_own_stage(self):
        (self.unpack/'link').symlink_to(self.root/'outside'); (self.root/'outside').write_text('keep')
        identity=games.manager_folder_identity(self.unpack)
        self.assertTrue(games.cleanup_stage(self.unpack,identity)); self.assertEqual((self.root/'outside').read_text(),'keep')

    def test_noreplace(self):
        other=self.root/'other'; other.mkdir()
        with self.assertRaises(OSError): games.move_rename(self.unpack,other)
        self.assertTrue(other.is_dir()); self.assertTrue(self.unpack.is_dir())

    def test_signal_unwinds_cleanup(self):
        script='''import os, signal, tempfile, sys
from pathlib import Path
from core.worker_limits import install_worker_limits
try:
    with install_worker_limits(30):
        with tempfile.TemporaryDirectory(dir=sys.argv[1]) as tmp:
            Path(tmp,'data').touch()
            os.kill(os.getpid(), signal.SIGTERM)
except RuntimeError:
    pass
else:
    raise AssertionError('not cancelled')
assert not list(Path(sys.argv[1]).iterdir())
'''
        subprocess.run([sys.executable,'-c',script,str(self.unpack)],cwd=ROOT,check=True,timeout=10)

    def test_alarm(self):
        import time
        old=signal.getsignal(signal.SIGALRM)
        with self.assertRaises(RuntimeError):
            with install_worker_limits(1): time.sleep(5)
        self.assertEqual(signal.getsignal(signal.SIGALRM),old)

if __name__=='__main__': unittest.main(verbosity=2)
