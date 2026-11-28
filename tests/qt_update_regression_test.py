"""Exercise real QDialog signals and QProcess completion without network access."""
import ast
import json
import os
from pathlib import Path
import sys
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:
    from PySide6 import QtWidgets
    from PySide6.QtCore import QEventLoop, QTimer, QProcess
    from PySide6.QtTest import QSignalSpy
    from PySide6.QtWidgets import QApplication, QWidget, QDialog
except ImportError:
    if os.environ.get('GAMEBOX_REQUIRE_QT_TEST') == '1':
        raise
    QApplication = None


@unittest.skipIf(QApplication is None, 'Real PySide6 not installed')
class QtUpdateRegressionTests(unittest.TestCase):
    def test_qt_widget_names_do_not_shadow_inherited_members(self):
        root = Path(__file__).resolve().parent.parent
        allowed = {
            ('RunnerDialog', 'reject'),
            ('RunnerDialog', 'closeEvent'),
            ('UpdatesDialog', 'reject'),
            ('UpdatesDialog', 'closeEvent'),
            ('Window', 'closeEvent'),
        }
        collisions = []
        checked = set()
        for path in sorted((root / 'ui').rglob('*.py')):
            for cls in ast.parse(path.read_text(encoding='utf-8')).body:
                if not isinstance(cls, ast.ClassDef):
                    continue
                for base in cls.bases:
                    qt = getattr(QtWidgets, ast.unparse(base).split('.')[-1], None)
                    if not isinstance(qt, type) or not issubclass(qt, QWidget):
                        continue
                    checked.add(cls.name)
                    inherited = set(dir(qt))
                    methods = {n.name for n in cls.body
                               if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
                    attrs = {n.attr for n in ast.walk(cls)
                             if isinstance(n, ast.Attribute)
                             and isinstance(n.value, ast.Name) and n.value.id == 'self'
                             and isinstance(n.ctx, ast.Store)}
                    for name in sorted(methods & inherited):
                        if name != '__init__' and (cls.name, name) not in allowed:
                            collisions.append(f'{path.name}:{cls.name}: method {name}')
                    for name in sorted(attrs & inherited):
                        collisions.append(f'{path.name}:{cls.name}: attribute {name}')
        self.assertTrue({'GamesPage', 'Window', 'UpdatesDialog', 'RunnerDialog',
                         'AppSettingsDialog', 'StorageDialog', 'CompatibilityDialog'} <= checked)
        self.assertEqual(collisions, [], '\n'.join(collisions))

    def test_games_page_preserves_native_widget_methods(self):
        from ui.games import GamesPage
        for name in ('size', 'render'):
            self.assertNotIn(name, GamesPage.__dict__)
            self.assertTrue(callable(getattr(GamesPage, name)))
        self.assertTrue(callable(GamesPage.measure_game_size))
        self.assertTrue(callable(GamesPage.render_game_list))

    def test_worker_and_dialog_finished_are_distinct(self):
        from ui.updates import UpdatesDialog
        app = QApplication.instance() or QApplication([])
        owner = QWidget()
        owner.settings = {}
        parent = QWidget(owner)
        dialog = UpdatesDialog(parent)
        # The inherited Qt signal must remain available for QDialog users.
        spy = QSignalSpy(dialog.finished)
        payload = {'ok': True, 'result': {'notes': 'regression fixture',
                   'newer': True, 'tag': 'v99.0.0', 'asset': {'name': 'test.zip'}}}
        loop = QEventLoop()
        watchdog = QTimer()
        watchdog.setSingleShot(True)
        watchdog.timeout.connect(loop.quit)
        dialog.proc.finished.connect(loop.quit)
        dialog.action = 'check'
        dialog.busy(True)
        dialog.check_timer.start(15000)
        watchdog.start(5000)
        dialog.proc.start(sys.executable, ['-c', 'print(' + repr(json.dumps(payload)) + ')'])
        try:
            loop.exec()
            self.assertIsNone(dialog.action, dialog.status.text())
            self.assertEqual(dialog.info, payload['result'])
            self.assertEqual(dialog.notes.toPlainText(), 'regression fixture')
            self.assertTrue(dialog.download_button.isEnabled())
            self.assertFalse(dialog.check_timer.isActive())
            self.assertEqual(spy.count(), 0)
            dialog.reject()
            self.assertEqual(spy.count(), 1)
            self.assertEqual(spy.at(0)[0], int(QDialog.DialogCode.Rejected))
        finally:
            watchdog.stop()
            if dialog.proc.state() != QProcess.ProcessState.NotRunning:
                dialog.proc.kill()
                dialog.proc.waitForFinished(3000)
            dialog.deleteLater()
            owner.deleteLater()
            from PySide6.QtCore import QCoreApplication, QEvent
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            app.processEvents()


if __name__ == '__main__':
    unittest.main(verbosity=2)
