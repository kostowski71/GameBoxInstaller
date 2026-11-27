"""Exercise the Bash helper using fake dpkg and sudo (no system mutations)."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = r'''
set -euo pipefail
family=${FAMILY:-apt}; ID=${DISTRO:-ubuntu}; VERSION_ID=${RELEASE:-26.04}
with_i386=${OPT:-0}; check_only=${CHECK:-0}; no_deps=${NO_DEPS:-0}; yes=${YES:-0}
dpkg() {
  case "$1" in
    --print-architecture) echo "${ARCH:-amd64}";;
    --print-foreign-architectures) if [[ -f "$STATE/enabled" ]]; then echo i386; fi;;
  esac
}
dpkg-query() {
  local pkg=${@: -1}
  if [[ -f "$STATE/all" || -f "$STATE/$pkg" ]]; then printf 'install ok installed'; else return 1; fi
}
sudo() {
  echo "$*" >> "$STATE/calls"
  case "$1 $2" in
    'dpkg --add-architecture') touch "$STATE/enabled";;
    'apt-get update') [[ ${FAIL_UPDATE:-0} == 0 ]] || return 1;;
    'apt-get install') shift 2; for p in "$@"; do touch "$STATE/$p"; done;;
    *) return 1;;
  esac
}
source "$HELPER"
check_legacy_wine
'''

class LegacyWineTests(unittest.TestCase):
    def run_case(self, *, enabled=False, installed=(), **kwargs):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            if enabled: (state / 'enabled').touch()
            for pkg in installed: (state / pkg).touch()
            env = {**os.environ, 'STATE': tmp, 'HELPER': str(ROOT / 'core/install_i386.sh'), **{k: str(v) for k, v in kwargs.items()}}
            result = subprocess.run(['bash', '-c', SCRIPT], env=env, text=True, capture_output=True, input='')
            calls = (state / 'calls').read_text().splitlines() if (state / 'calls').exists() else []
            return result, calls

    def test_opt_in_enables_and_installs(self):
        r, calls = self.run_case(OPT=1)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(calls, ['dpkg --add-architecture i386', 'apt-get update', 'apt-get install wine32:i386 libgl1:i386 libvulkan1:i386 libgnutls30t64:i386'])
        self.assertIn('libraries: OK', r.stdout)

    def test_existing_architecture_only_missing_packages(self):
        r, calls = self.run_case(enabled=True, installed=('wine32:i386','libgl1:i386','libgnutls30t64:i386'), OPT=1)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(calls, ['apt-get update', 'apt-get install libvulkan1:i386'])

    def test_already_installed(self):
        r, calls = self.run_case(enabled=True, installed=('all',), OPT=1)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(calls, [])
        self.assertIn('libraries: OK', r.stdout)

    def test_check_only(self):
        r, calls = self.run_case(CHECK=1)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(calls, [])
        self.assertIn('i386 architecture not enabled', r.stdout)

    def test_no_deps(self):
        r, calls = self.run_case(NO_DEPS=1)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(calls, [])

    def test_no_implicit_opt_in(self):
        for opts in ({}, {'YES': 1}):
            with self.subTest(opts=opts):
                r, calls = self.run_case(**opts)
                self.assertEqual(r.returncode, 0)
                self.assertEqual(calls, [])

    def test_update_failure_stops_install(self):
        r, calls = self.run_case(OPT=1, FAIL_UPDATE=1)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(calls, ['dpkg --add-architecture i386', 'apt-get update'])

    def test_other_distros_and_architectures(self):
        for opts in ({'FAMILY':'dnf'}, {'DISTRO':'debian'}, {'RELEASE':'24.04'}, {'ARCH':'arm64'}):
            with self.subTest(opts=opts):
                r, calls = self.run_case(**opts)
                self.assertEqual(r.returncode, 0)
                self.assertEqual(calls, [])
                r, calls = self.run_case(OPT=1, **opts)
                self.assertNotEqual(r.returncode, 0)
                self.assertEqual(calls, [])

if __name__ == '__main__': unittest.main(verbosity=2)
