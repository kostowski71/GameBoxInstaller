"""Exercise real QDialog signals and QProcess completion without network access."""
import json
import os
from pathlib import Path
import sys
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:
    from PySide6.QtCore import QEventLoop, QTimer, QProcess
    from PySide6.QtTest import QSignalSpy
    from PySide6.QtWidgets import QApplication, QWidget, QDialog
except ImportError:
    if os.environ.get('GAMEBOX_REQUIRE_QT_TEST') == '1':
        raise
    QApplication = None


@unittest.skipIf(QApplication is None, 'Real PySide6 not installed')
class QtUpdateRegressionTests(unittest.TestCase):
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
