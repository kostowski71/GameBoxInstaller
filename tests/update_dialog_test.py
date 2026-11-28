"""Exercise release-check cancellation/timeout paths without a Qt installation."""
import ast
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core import updates
from core.i18n import tf

class FakeDialog:
    def reject(self): self.rejected = True
    def closeEvent(self, event): event.accept()

proc_type = SimpleNamespace(ProcessState=SimpleNamespace(NotRunning=0),
                            ProcessError=SimpleNamespace(FailedToStart=0, Crashed=1))
ns = dict(QDialog=FakeDialog, QProcess=proc_type, t=lambda s: s, tf=tf,
          Path=Path, __file__=str(ROOT/'ui/updates.py'), sys=sys, json=json)
nodes = ast.parse((ROOT/'ui/updates.py').read_text()).body
exec(compile(ast.Module(body=[n for n in nodes if isinstance(n,(ast.Assign,ast.ClassDef))],type_ignores=[]),'<updates dialog>','exec'),ns)

class DialogTests(unittest.TestCase):
    def setUp(self):
        self.d = ns['UpdatesDialog'].__new__(ns['UpdatesDialog'])
        d=self.d; d.action=None; d.check_stop=None; d.info=None; d.can_install=True; d.rejected=False
        for name in ('repo','check_button','close_button','page_button','download_button','install_button','proc','check_timer','notes','status'):
            setattr(d,name,Mock())
        d.proc.state.return_value=1
        d.proc.readAllStandardOutput.return_value=b''
        d.start('check',updates.OFFICIAL_REPOSITORY)
    def test_deadline_and_close_available(self):
        self.d.check_timer.start.assert_called_once_with(15000)
        self.d.close_button.setEnabled.assert_called_with(True)
        self.d.check_button.setEnabled.assert_called_with(False)
    def test_timeout_and_retry(self):
        d=self.d; d.check_timeout(); d.proc.kill.assert_called_once(); self.assertEqual(d.action,'check')
        d.process_error(proc_type.ProcessError.Crashed); self.assertEqual(d.action,'check')
        d.worker_finished(9); self.assertIsNone(d.action); self.assertIsNone(d.check_stop)
        d.check_button.setEnabled.assert_called_with(True)
        self.assertIn('15 s',d.status.setText.call_args.args[0]); self.assertFalse(d.rejected)
        d.start('check',updates.OFFICIAL_REPOSITORY); self.assertEqual(d.action,'check')
    def test_close_button_escape(self):
        d=self.d; d.reject(); d.proc.kill.assert_called_once(); self.assertFalse(d.rejected)
        d.worker_finished(9); self.assertTrue(d.rejected)
    def test_window_close(self):
        d=self.d; event=Mock(); d.closeEvent(event); event.ignore.assert_called_once()
        d.proc.kill.assert_called_once(); d.worker_finished(9); self.assertTrue(d.rejected)
    def test_failed_start(self):
        d=self.d; d.process_error(proc_type.ProcessError.FailedToStart)
        self.assertIsNone(d.action); d.check_timer.stop.assert_called(); d.check_button.setEnabled.assert_called_with(True)
    def test_success(self):
        d=self.d; d.proc.readAllStandardOutput.return_value=json.dumps({'ok':True,'result':{'notes':'notes','newer':False,'tag':'v0.8.6','asset':None}}).encode()
        d.worker_finished(0); self.assertIsNone(d.action); d.check_timer.stop.assert_called(); d.notes.setPlainText.assert_called_with('notes'); self.assertFalse(d.rejected)
    def test_private_repo(self):
        d=self.d; d.proc.readAllStandardOutput.return_value=b'{"ok":false,"error":"HTTP Error 404: Not Found"}'
        d.worker_finished(1); self.assertIn('HTTP 404',d.status.setText.call_args.args[0]); self.assertIsNone(d.action)
    def test_close_during_timeout(self):
        d=self.d; d.check_timeout(); d.reject(); d.worker_finished(9); self.assertTrue(d.rejected)
    def test_download_cancel_and_deadline(self):
        d=self.d; d.worker_finished(1); d.check_timer.start.reset_mock(); d.proc.kill.reset_mock(); d.start('download','example/repo','v0.8.7','/tmp/test.zip')
        d.check_timer.start.assert_called_once_with(900000)
        d.reject(); d.proc.terminate.assert_called_once(); d.proc.kill.assert_not_called()
        d.check_timeout(); d.proc.kill.assert_called_once(); d.worker_finished(9); self.assertTrue(d.rejected)
    def test_network_timeout(self):
        with patch.object(updates,'request',return_value=Mock(__enter__=Mock(return_value=Mock(read=Mock(return_value=b'{"tag_name":"v0.8.6"}'))),__exit__=Mock(return_value=False))) as request:
            updates.check(updates.OFFICIAL_REPOSITORY)
            self.assertEqual(request.call_args.kwargs['timeout'],10)

if __name__=='__main__': unittest.main(verbosity=2)
