"""Deployment regression tests; use disposable HOME as a non-root user."""
import os, subprocess, sys, tempfile, unittest
from pathlib import Path
SOURCE=Path(__file__).resolve().parent.parent
LEGACY_SOURCE=Path(os.environ.get('GAMEBOX_LEGACY_TEST_SOURCE','/nonexistent'))

@unittest.skipIf(os.getuid()==0,'Run as an unprivileged user')
class DeploymentTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)/'home with spaces %';self.home.mkdir()
        self.data=self.home/'data';self.appdata=self.data/'gamebox-installer';self.old_data=self.data/'lutris-game-installer'
        self.target=self.home/'.local/opt/gamebox-installer';self.old_target=self.target.with_name('lutris-game-installer')
        self.launcher=self.home/'.local/bin/gamebox-installer';self.old_launcher=self.launcher.with_name('lutris-game-installer')
        self.desktop=self.data/'applications/gamebox-installer.desktop';self.old_desktop=self.desktop.with_name('lutris-game-installer.desktop')
        self.icon=self.data/'icons/hicolor/scalable/apps/gamebox-installer.svg'
        self.png_icon=self.data/'icons/hicolor/256x256/apps/gamebox-installer.png'
        self.qt=self.home/'.config/LocalTools/GameBoxInstaller.conf'
        self.env={**os.environ,'HOME':str(self.home),'XDG_DATA_HOME':str(self.data),'XDG_CONFIG_HOME':str(self.home/'.config'),'PATH':'/usr/bin:/bin'}
        self.prefix=self.home/'Games/Lutris/Prefixes/game';self.prefix.mkdir(parents=True);(self.prefix/'system.reg').write_text('keep')
    def deploy(self,action,*args,ok=True,source=SOURCE):
        r=subprocess.run([sys.executable,str(source/'deployment.py'),action,*args],env=self.env,text=True,capture_output=True)
        self.assertEqual(r.returncode==0,ok,r.stdout+r.stderr);return r
    def seed(self,folder):
        folder.mkdir(parents=True,exist_ok=True)
        (folder/'settings.json').write_text('{"language":"pl"}')
        (folder/'libraries.json').write_text('[]')
        (folder/'backups').mkdir();(folder/'backups/manifest.json').write_text('keep')
    def assert_games(self):self.assertEqual((self.prefix/'system.reg').read_text(),'keep')
    def test_install_update_default_uninstall(self):
        self.seed(self.appdata);self.deploy('install');self.assertTrue((self.target/'main.py').is_file());self.assertEqual(self.launcher.resolve(),self.target/'launch.sh');self.assertIn('Icon='+str(self.png_icon)+'\n',self.desktop.read_text());self.assertEqual(self.png_icon.read_bytes(),(self.target/'resources/gamebox-installer.png').read_bytes());self.assertIn('%%',self.desktop.read_text());self.assertFalse(self.old_launcher.exists());self.assertTrue(self.icon.exists());(self.target/'old-file').touch();self.deploy('install');self.assertFalse((self.target/'old-file').exists());self.deploy('uninstall',source=self.target);self.assertFalse(self.target.exists());self.assertFalse(self.desktop.exists());self.assertFalse(self.icon.exists());self.assertFalse(self.png_icon.exists());self.assertTrue((self.appdata/'settings.json').exists());self.assert_games()
    def test_license_and_notices_installed(self):
        self.deploy('install')
        for name in ('LICENSE', 'THIRD_PARTY_NOTICES.md', 'DEVELOPMENT.md'):
            self.assertEqual((self.target/name).read_bytes(), (SOURCE/name).read_bytes())
    def test_remove_settings_keep_shortcut(self):
        self.seed(self.appdata);self.deploy('install');self.qt.write_text('qt');self.deploy('uninstall','--remove-settings','--keep-shortcut',source=self.target);self.assertFalse(self.target.exists());self.assertTrue(self.desktop.exists());self.assertTrue(self.icon.exists());self.assertTrue(self.png_icon.exists());self.assertFalse(self.launcher.exists());self.assertFalse((self.appdata/'settings.json').exists());self.assertFalse((self.appdata/'libraries.json').exists());self.assertFalse(self.qt.exists());self.assertEqual((self.appdata/'backups/manifest.json').read_text(),'keep');self.assert_games();self.deploy('install');self.assertTrue(self.launcher.exists())
    def test_remove_settings_and_shortcut(self):
        self.seed(self.appdata);self.deploy('install');self.deploy('uninstall','--remove-settings');self.assertFalse(self.desktop.exists());self.assertFalse((self.appdata/'settings.json').exists());self.assertTrue((self.appdata/'backups').exists());self.assert_games()
    def test_keep_settings_and_shortcut(self):
        self.seed(self.appdata);self.deploy('install');self.deploy('uninstall','--keep-shortcut');self.assertTrue(self.desktop.exists());self.assertTrue((self.appdata/'settings.json').exists())
    def test_migrate_data_after_old_uninstall(self):
        self.seed(self.old_data);self.old_desktop.parent.mkdir(parents=True);dev=self.old_desktop.with_name(self.old_desktop.name+'.lgi-original');dev.write_text('[Desktop Entry]\nName=Lutris Game Installer\nExec=/usr/bin/python3 /home/test/lutris_game_installer.py\n');old_qt=self.qt.with_name('LutrisGameInstaller.conf');old_qt.parent.mkdir(parents=True);old_qt.write_text('qt');self.deploy('install');self.assertFalse(self.old_data.exists());self.assertTrue((self.appdata/'backups/manifest.json').exists());self.assertTrue((self.appdata/'libraries.json').exists());self.assertFalse(dev.exists());self.assertTrue(self.desktop.with_name(self.desktop.name+'.previous-development').exists());self.assertEqual(self.qt.read_text(),'qt');self.assertFalse(old_qt.exists());self.assert_games()
    @unittest.skipUnless((LEGACY_SOURCE/'deployment.py').exists(),'Set GAMEBOX_LEGACY_TEST_SOURCE to 0.8.3.1 source')
    def test_migrate_installed_legacy(self):
        self.seed(self.old_data);self.deploy('install',source=LEGACY_SOURCE);self.assertTrue(self.old_target.exists());self.deploy('install');self.assertFalse(self.old_target.exists());self.assertFalse(self.old_launcher.is_symlink());self.assertFalse(self.old_desktop.exists());self.assertFalse(self.icon.with_name('lutris-game-installer.svg').exists());self.assertTrue(self.target.exists());self.assertTrue((self.appdata/'settings.json').exists());self.assert_games()
    def test_foreign_png(self):
        self.png_icon.parent.mkdir(parents=True);self.png_icon.write_bytes(b'foreign');self.deploy('install',ok=False);self.assertEqual(self.png_icon.read_bytes(),b'foreign');self.assertFalse(self.target.exists())
    def test_update_from_previous(self):
        previous=Path(os.environ.get('GAMEBOX_PREVIOUS_TEST_SOURCE','/nonexistent'))
        if not (previous/'deployment.py').exists(): self.skipTest('previous source not provided')
        self.seed(self.appdata);self.deploy('install',source=previous);self.assertFalse(self.png_icon.exists());self.deploy('install');self.assertTrue(self.png_icon.exists());self.assertIn('Icon='+str(self.png_icon)+'\n',self.desktop.read_text());self.assertTrue((self.appdata/'settings.json').exists());self.deploy('uninstall');self.assertFalse(self.png_icon.exists());self.assert_games()
    def test_conflicting_data(self):
        self.seed(self.old_data);self.seed(self.appdata);self.deploy('install',ok=False);self.assertTrue(self.old_data.exists());self.assertTrue(self.appdata.exists());self.assertFalse(self.target.exists())
    def test_foreign_files(self):
        self.desktop.parent.mkdir(parents=True);self.desktop.write_text('foreign');self.deploy('install',ok=False);self.assertEqual(self.desktop.read_text(),'foreign');self.assertFalse(self.target.exists())
    def test_foreign_install(self):
        self.target.mkdir(parents=True);(self.target/'keep').touch();self.deploy('install',ok=False);self.deploy('uninstall',ok=False);self.assertTrue((self.target/'keep').exists())
    def test_foreign_launcher(self):
        self.old_launcher.parent.mkdir(parents=True);self.old_launcher.write_text('keep');self.deploy('install',ok=False);self.assertEqual(self.old_launcher.read_text(),'keep')
    def test_symlink_data(self):
        self.data.mkdir();self.old_data.symlink_to(self.prefix,target_is_directory=True);self.deploy('install',ok=False);self.assert_games()
    def test_overlap(self):
        self.env['XDG_DATA_HOME']=str(self.home/'.local/opt');self.deploy('install',ok=False)
    def test_gui_handoff(self):
        self.seed(self.appdata);self.deploy('install');env={**self.env,'PATH':''};r=subprocess.run([sys.executable,'-c',"import atexit, os, sys; from main import handoff_uninstall; assert not any(k.startswith('PySide6') for k in sys.modules); atexit.register(lambda: os._exit(97)); handoff_uninstall(remove_shortcut=False,remove_settings=True)"],cwd=self.target,env=env,text=True,capture_output=True);self.assertEqual(r.returncode,0,r.stdout+r.stderr);self.assertFalse(self.target.exists());self.assertTrue(self.desktop.exists());self.assertFalse((self.appdata/'settings.json').exists());self.assertIn('Application removed',(self.appdata/'uninstall.log').read_text());self.assert_games()
    def test_active_other_process(self):
        self.deploy('install');other=subprocess.Popen([sys.executable,'-c','import time;time.sleep(30)',str(self.target/'main.py')],env=self.env)
        try:self.deploy('uninstall',ok=False);self.assertTrue(self.target.exists())
        finally:other.terminate();other.wait()
if __name__=='__main__':unittest.main(verbosity=2)
