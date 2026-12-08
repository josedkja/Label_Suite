"""Regression cases for Windows update folder locks and safe failure reports."""
import os
from pathlib import Path
import queue
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite import deployment,setup
from label_suite.installer_ui import failure_summary,ProgressWindow


def locked(code=32):
    exc=PermissionError(13,'private-account-path');exc.winerror=code;return exc

class UpdateFileLocks(unittest.TestCase):
    def test_inherited_installed_cwd_detaches_before_setup(self):
        original=Path.cwd()
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);installed=base/'installed';source=base/'bundle';installed.mkdir();source.mkdir()
            try:
                os.chdir(installed)
                with patch.object(setup.sys,'executable',str(source/'Runtime/pythonw.exe')):
                    setup.prepare_working_directory(source,installed)
                self.assertEqual(Path.cwd(),source)
            finally:os.chdir(original)
    def test_installer_inside_target_or_using_target_runtime_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);installed=base/'installed';source=base/'bundle';installed.mkdir();source.mkdir()
            for package,runtime in ((installed,source/'pythonw.exe'),(installed/'nested',source/'pythonw.exe'),(source,installed/'Runtime/pythonw.exe')):
                with patch.object(setup.sys,'executable',str(runtime)),patch.object(setup.os,'chdir') as change,self.assertRaises(setup.SetupNeedsAttention):
                    setup.prepare_working_directory(package,installed)
                change.assert_not_called()
    def test_transient_sharing_lock_retries_then_commits(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);dest=base/'installed';stage=base/'stage';dest.mkdir();stage.mkdir();(dest/'old').write_text('old');(stage/'new').write_text('new')
            original=Path.rename;attempts=[];metadata=Mock();notify=Mock()
            def rename(path,target):
                if path==dest:
                    attempts.append(path)
                    if len(attempts)<3:raise locked()
                return original(path,target)
            with patch.object(Path,'rename',rename),patch.object(deployment.time,'sleep') as wait:
                self.assertTrue(deployment.deploy(stage,dest,metadata,Mock(),notify))
            self.assertEqual(len(attempts),3);self.assertEqual(wait.call_count,2);metadata.assert_called_once();self.assertEqual((dest/'new').read_text(),'new');self.assertFalse(list(base.glob('*.previous-*')))
    def test_persistent_lock_keeps_original_and_does_not_touch_metadata(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);dest=base/'installed';stage=base/'stage';dest.mkdir();stage.mkdir();(dest/'old').write_text('old');(stage/'new').write_text('new');apply=Mock();undo=Mock()
            with patch.object(Path,'rename',side_effect=locked()),patch.object(deployment.time,'sleep') as wait,self.assertRaises(PermissionError):deployment.deploy(stage,dest,apply,undo)
            self.assertEqual(wait.call_count,60);apply.assert_not_called();undo.assert_not_called();self.assertEqual((dest/'old').read_text(),'old');self.assertTrue((stage/'new').is_file());self.assertFalse(list(base.glob('*.previous-*')))
    def test_locked_stage_restores_old_folder_without_rewriting_metadata(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);dest=base/'installed';stage=base/'stage';dest.mkdir();stage.mkdir();(dest/'old').write_text('old');original=Path.rename;apply=Mock();undo=Mock()
            def rename(path,target):
                if path==stage:raise locked(33)
                return original(path,target)
            with patch.object(Path,'rename',rename),patch.object(deployment.time,'sleep'),self.assertRaises(PermissionError):deployment.deploy(stage,dest,apply,undo)
            self.assertEqual((dest/'old').read_text(),'old');apply.assert_not_called();undo.assert_not_called();self.assertFalse(list(base.glob('*.previous-*')))
    def test_access_denied_is_not_retried_or_bypassed(self):
        with patch.object(Path,'rename',side_effect=locked(5)),patch.object(deployment.time,'sleep') as wait,self.assertRaises(PermissionError):deployment.rename_directory(Path('/source'),Path('/target'))
        wait.assert_not_called()
    def test_failure_guidance_omits_raw_exception_and_paths(self):
        text=failure_summary(locked());self.assertIn('code 32',text);self.assertIn('Repair/Update',text);self.assertNotIn('private-account-path',text)
        self.assertNotIn('private-account-path',failure_summary(ValueError('private-account-path')))
    def test_final_report_preserves_last_stage_and_short_status(self):
        ui=SimpleNamespace(messages=queue.Queue(),busy=True,close=Mock(),bar={},percent=Mock(),warning='',outcome=Mock(),result_text=Mock(),last_activity='Activating verified files',finished=None,lines=[],log=Mock(),status=Mock(),root=Mock(),poll=Mock(),set_result=Mock())
        ui.messages.put(('failed',failure_summary(locked())))
        ProgressWindow.poll(ui)
        self.assertFalse(ui.busy);self.assertIn('Activating verified files',ui.final_report);self.assertIn('code 32',ui.final_report);ui.status.set.assert_called_once_with('Failed')

if __name__=='__main__':unittest.main()
