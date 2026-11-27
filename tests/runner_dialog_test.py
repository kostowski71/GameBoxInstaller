"""Test cancellation state machine with a stand-in Qt process."""
import ast
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import Mock
ROOT=Path(__file__).resolve().parent.parent
class Dialog:
    def reject(self): self.closed=True
    def closeEvent(self,event): event.accept()
process=SimpleNamespace(ProcessState=SimpleNamespace(NotRunning=0),ProcessError=SimpleNamespace(FailedToStart=0),ExitStatus=SimpleNamespace(NormalExit=0))
ns=dict(QDialog=Dialog,QProcess=process,t=lambda s:s,sys=sys,ENTRYPOINT=ROOT/'main.py')
node=next(n for n in ast.parse((ROOT/'ui/dialogs.py').read_text()).body if isinstance(n,ast.ClassDef) and n.name=='RunnerDialog')
exec(compile(ast.Module(body=[node],type_ignores=[]),'runner_dialog','exec'),ns)
class RunnerDialogTests(unittest.TestCase):
    def setUp(self):
        self.d=ns['RunnerDialog'].__new__(ns['RunnerDialog']); d=self.d
        for key in ('worker','deadline','cancel_timer','status','progress','sync','read','show_entries','show_local'):
            setattr(d,key,Mock())
        d.action=None; d.stop_reason=None; d.closed=False; d.worker.state.return_value=1; d.progress.maximum.return_value=0
    def test_list_timeout(self):
        d=self.d; d.start('list','proton',''); d.deadline.start.assert_called_once_with(30000)
        d.stop_worker('timeout'); d.worker.terminate.assert_called_once(); d.cancel_timer.start.assert_called_once_with(10000)
        d.force_stop(); d.worker.kill.assert_called_once(); d.finish(1,1); self.assertIsNone(d.action); self.assertIn('limit',d.status.setText.call_args.args[0])
    def test_install_cancel(self):
        d=self.d; d.start('install','proton','GE-Proton10-34'); d.deadline.start.assert_called_once_with(7200000)
        d.reject(); d.worker.terminate.assert_called_once(); d.finish(1,1); self.assertIsNone(d.action); self.assertTrue(d.changed); d.show_local.assert_called_once()
        d.worker.state.return_value=0; d.reject(); self.assertTrue(d.closed)
    def test_remove_not_interruptible(self):
        d=self.d; d.start('remove','local','Wine'); d.deadline.start.assert_not_called(); d.reject(); d.worker.terminate.assert_not_called()
    def test_failed_start(self):
        d=self.d; d.start('list','proton',''); d.worker_error(process.ProcessError.FailedToStart); self.assertIsNone(d.action); d.deadline.stop.assert_called_once()
if __name__=='__main__': unittest.main(verbosity=2)
