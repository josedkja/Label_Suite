import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite import silent_update as s,updates
from label_suite.update_ui import UpdateWindow

class SilentUpdateTests(unittest.TestCase):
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
            self.assertEqual(args[0],[str(root/'Runtime/pythonw.exe'),'-I','-B',str(root/'silent_update.pyw')]);self.assertNotIn('shell',kw)

    def test_install_progress_finishes_before_restart(self):
        order=[]
        class UI:
            def __init__(self,**kw):
                self.result_text=Mock();self.outcome=Mock();self.root=Mock();self.root.after.side_effect=lambda delay,fn:fn();self.finished=None;self.dismiss=Mock()
            def start(self,job,success):
                job(lambda text:order.append('log'),lambda value:order.append('progress'));self.finished()
            def run(self):pass
        with tempfile.TemporaryDirectory() as folder,patch('label_suite.installer_ui.ProgressWindow',UI),patch.object(s,'known',return_value=Path(folder)),patch.object(s,'data_path',return_value=Path(folder)),patch.object(s,'installed_components',return_value={'suite':True,'publisher':True}),patch.object(s,'install',side_effect=lambda root,notify,progress:(notify('copy'),progress(100),order.append('installed'))) as install,patch.object(s,'reopen',side_effect=lambda d:order.append('reopened')):
            destination=Path(folder)/'Programs/DKJA/Label Suite';destination.mkdir(parents=True)
            s.main(Path(folder)/'package')
            self.assertEqual(order,['log','progress','installed','reopened']);self.assertNotIn('components',install.call_args.kwargs)

    def test_failure_stays_visible_and_attempts_reopen(self):
        instances=[]
        class UI:
            def __init__(self,**kw):
                instances.append(self);self.result_text=Mock();self.outcome=Mock();self.root=Mock();self.root.after.side_effect=lambda delay,fn:fn();self.finished=None;self.dismiss=Mock()
            def start(self,job,success):
                try:job(Mock(),Mock())
                except OSError:self.outcome.configure(text='Failed')
                self.finished()
            def run(self):pass
        with tempfile.TemporaryDirectory() as folder,patch('label_suite.installer_ui.ProgressWindow',UI),patch.object(s,'known',return_value=Path(folder)),patch.object(s,'data_path',return_value=Path(folder)),patch.object(s,'installed_components',return_value={'suite':True,'publisher':False}),patch.object(s,'install',side_effect=OSError('private-path')),patch.object(s,'reopen') as reopen:
            destination=Path(folder)/'Programs/DKJA/Label Suite';destination.mkdir(parents=True)
            s.main(Path(folder)/'package');reopen.assert_called_once_with(destination)
            ui=instances[0];ui.dismiss.assert_not_called()
            self.assertNotIn('private-path',ui.result_text.configure.call_args.kwargs['text'])
            self.assertIn('failed',ui.result_text.configure.call_args.kwargs['text'])

    def test_ui_starts_helper_before_closing_and_refuses_while_printing(self):
        window=Mock();window.suite.busy=False;order=[]
        window.suite.close.side_effect=lambda:order.append('close')
        with patch.object(updates,'launch',side_effect=lambda *a,**k:order.append('launch')) as launch:
            self.assertTrue(UpdateWindow.apply_update(window,Path('package')))
            self.assertEqual(order,['launch','close']);self.assertTrue(launch.call_args.kwargs['silent'])
            window.suite.busy=True;order.clear()
            UpdateWindow.apply_update(window,Path('package'));self.assertEqual(order,[])
