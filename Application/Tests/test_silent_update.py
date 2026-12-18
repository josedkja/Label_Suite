import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite import silent_update as s,updates
from label_suite.update_ui import UpdatePanel

class SilentUpdateTests(unittest.TestCase):
    def setUp(self):
        cwd=patch("label_suite.setup.prepare_working_directory");cwd.start();self.addCleanup(cwd.stop)
    def test_headless_launcher_requires_helper_and_no_shell(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(updates.subprocess,'CREATE_NO_WINDOW',0,create=True),patch.object(updates.subprocess,'Popen') as launch:
            root=Path(folder)
            with self.assertRaises(ValueError):updates.launch(root,silent=True)
            launch.assert_not_called()
            from test_updates import Updates
            import hashlib,json
            Updates().source(root)
            (root/'silent_update.pyw').write_text('')
            manifest=json.loads((root/'MANIFEST.json').read_text());manifest['files']['silent_update.pyw']=hashlib.sha256(b'').hexdigest();(root/'MANIFEST.json').write_text(json.dumps(manifest))
            updates.launch(root,silent=True)
            args,kw=launch.call_args
            self.assertEqual(args[0],[str(root/'Runtime/pythonw.exe'),'-I','-B',str(root/'silent_update.pyw')]);self.assertNotIn('shell',kw);self.assertEqual(kw['cwd'],str(root))

    def test_install_progress_finishes_before_restart(self):
        order=[]
        class UI:
            def __init__(self,**kw):
                self.result_text=Mock();self.set_result=Mock();self.outcome=Mock();self.root=Mock();self.root.after.side_effect=lambda delay,fn:fn();self.finished=None;self.dismiss=Mock()
            def start(self,job,success):
                job(lambda text:order.append('log'),lambda value:order.append('progress'));self.finished()
            def run(self):pass
        with tempfile.TemporaryDirectory() as folder,patch('label_suite.installer_ui.ProgressWindow',UI),patch.object(s,'known',return_value=Path(folder)),patch.object(s,'data_path',return_value=Path(folder)),patch.object(s,'installed_components',return_value={'suite':True,'publisher':True}),patch.object(s,'install',side_effect=lambda root,notify,progress:(notify('copy'),progress(100),order.append('installed'))) as install,patch.object(s,'reopen',side_effect=lambda d:order.append('reopened')):
            destination=Path(folder)/'Programs/DKJA/Label Suite';destination.mkdir(parents=True)
            (Path(folder)/'package').mkdir();s.main(Path(folder)/'package')
            self.assertEqual(order,['log','progress','installed','reopened']);self.assertNotIn('components',install.call_args.kwargs)

    def test_failure_stays_visible_and_attempts_reopen(self):
        instances=[]
        class UI:
            def __init__(self,**kw):
                instances.append(self);self.result_text=Mock();self.set_result=Mock();self.outcome=Mock();self.root=Mock();self.root.after.side_effect=lambda delay,fn:fn();self.finished=None;self.dismiss=Mock()
            def start(self,job,success):
                try:job(Mock(),Mock())
                except OSError:self.outcome.configure(text='Failed')
                self.finished()
            def run(self):pass
        with tempfile.TemporaryDirectory() as folder,patch('label_suite.installer_ui.ProgressWindow',UI),patch.object(s,'known',return_value=Path(folder)),patch.object(s,'data_path',return_value=Path(folder)),patch.object(s,'installed_components',return_value={'suite':True,'publisher':False}),patch.object(s,'install',side_effect=OSError('private-path')),patch.object(s,'reopen') as reopen:
            destination=Path(folder)/'Programs/DKJA/Label Suite';destination.mkdir(parents=True)
            (Path(folder)/'package').mkdir();s.main(Path(folder)/'package');reopen.assert_called_once_with(destination)
            ui=instances[0];ui.dismiss.assert_not_called()
            self.assertNotIn('private-path',ui.set_result.call_args.args[0])
            self.assertIn('failed',ui.set_result.call_args.args[0])

    def test_failed_restart_does_not_erase_the_original_failure(self):
        instances=[]
        class UI:
            def __init__(self,**kw):
                instances.append(self);self.set_result=Mock();self.outcome=Mock();self.root=Mock();self.root.after.side_effect=lambda delay,fn:fn();self.finished=None;self.dismiss=Mock();self.final_report=''
            def start(self,job,success):
                try:job(Mock(),Mock())
                except OSError:self.final_report='Windows code 32. Last activity: Releasing installation folder.'
                self.finished()
            def run(self):pass
        with tempfile.TemporaryDirectory() as folder,patch('label_suite.installer_ui.ProgressWindow',UI),patch.object(s,'known',return_value=Path(folder)),patch.object(s,'data_path',return_value=Path(folder)),patch.object(s,'installed_components',return_value={'suite':True,'publisher':False}),patch.object(s,'install',side_effect=OSError('private-path')),patch.object(s,'reopen',side_effect=OSError('private-path')),patch.object(s,'event'):
            (Path(folder)/'Programs/DKJA/Label Suite').mkdir(parents=True);(Path(folder)/'package').mkdir();s.main(Path(folder)/'package')
            ui=instances[0];text=ui.set_result.call_args.args[0]
            self.assertIn('Windows code 32',text);self.assertIn('Releasing installation folder',text);self.assertNotIn('private-path',text)
            self.assertEqual(ui.outcome.configure.call_args.kwargs['text'],'Failed');ui.dismiss.assert_not_called()

    def test_handoff_waits_for_printing_before_preparation(self):
        window=Mock();window.closed=False;window.busy=False;window.cancel.is_set.return_value=False;window.suite.busy=True
        UpdatePanel.handoff(window);window.worker.assert_not_called()
        window.suite.busy=False;window.package=Path('package');window.release.number='9.0.0'
        UpdatePanel.handoff(window)
        with patch.object(updates,'prepare_launch') as prepare:
            self.assertIs(window.worker.call_args.args[0](),prepare.return_value)
            prepare.assert_called_once_with(Path('package'),silent=True,number='9.0.0')
            prepare.return_value.assert_not_called()
        window.suite.close.assert_not_called()


    def test_restart_waits_for_exact_verified_installation(self):
        import json
        with tempfile.TemporaryDirectory() as t:
            marker=Path(t)/'VerifiedInstall.json'
            process=Mock();process.poll.return_value=None
            with patch.object(s,'data_path',return_value=marker),patch.object(s.time,'monotonic',return_value=10):
                self.assertEqual(s.startup_state(process,'a'*32,20),'waiting')
                marker.write_text(json.dumps({'version':s.VERSION,'install_id':'b'*32}))
                self.assertEqual(s.startup_state(process,'a'*32,20),'waiting')
                self.assertEqual(s.startup_state(process,'a'*32,5),'timeout')
                marker.write_text(json.dumps({'version':s.VERSION,'install_id':'a'*32}))
                self.assertEqual(s.startup_state(process,'a'*32,20),'ready')
                process.poll.return_value=1
                self.assertEqual(s.startup_state(process,'a'*32,20),'failed')
