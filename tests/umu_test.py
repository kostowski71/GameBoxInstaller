import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.umu import find_umu

class UmuTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.data = self.home / 'data with spaces'
        self.candidate = self.data / 'lutris/runtime/umu/umu-run'
        self.candidate.parent.mkdir(parents=True)
        env = patch.dict(os.environ, {'HOME':str(self.home), 'XDG_DATA_HOME':str(self.data), 'PATH':''})
        env.start(); self.addCleanup(env.stop)
    def test_missing(self):
        self.assertIsNone(find_umu())
    def test_runtime(self):
        self.candidate.touch(); self.candidate.chmod(0o700)
        self.assertEqual(find_umu(), str(self.candidate))
    def test_not_executable(self):
        self.candidate.touch(); self.candidate.chmod(0o600)
        self.assertIsNone(find_umu())
    def test_directory(self):
        self.candidate.mkdir()
        self.assertIsNone(find_umu())
    def test_system_priority(self):
        self.candidate.touch(); self.candidate.chmod(0o700)
        system = self.home / 'bin/umu-run'; system.parent.mkdir(); system.touch(); system.chmod(0o700)
        with patch.dict(os.environ, {'PATH':str(system.parent)}):
            self.assertEqual(find_umu(), str(system))
    def test_default_data(self):
        os.environ.pop('XDG_DATA_HOME')
        p = self.home / '.local/share/lutris/runtime/umu/umu-run'; p.parent.mkdir(parents=True); p.touch(); p.chmod(0o700)
        self.assertEqual(find_umu(), str(p))

if __name__ == '__main__': unittest.main()
