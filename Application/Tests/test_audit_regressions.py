import ast,ctypes as C,hashlib,io,json,os,struct,sys,tempfile,time,unittest,zipfile
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite import security as s,updates as u,mail_import as m,windows as w,maintenance as cache
from label_suite.setup import removal_command
from label_suite.mail_batch_ui import MailingBatch

class AuditRegressions(unittest.TestCase):
    def test_clipboard_masks_never_read_outside_allocation(self):
        for size in range(40,52):
            header=struct.pack('<IiiHHIIiiII',40,1,1,1,32,3,0,0,0,0,0);reads=[]
            api=SimpleNamespace(check=lambda v:v,OpenClipboard=lambda owner:1,CloseClipboard=lambda:1,IsClipboardFormatAvailable=lambda f:1,GetClipboardData=lambda f:1,GlobalSize=lambda h:size,GlobalLock=lambda h:1000,GlobalUnlock=lambda h:1)
            def read(pointer,length):
                self.assertLessEqual(pointer-1000+length,size);reads.append(length);return header
            with patch.object(C,'string_at',side_effect=read),self.assertRaises(ValueError):w.API.paste_image(api)
            self.assertEqual(reads,[40])
    def test_shell_path_is_only_in_environment_data(self):
        cmd=Path(tempfile.gettempdir()).resolve() / Path('synthetic/Windows/System32/cmd.exe')
        command=removal_command(cmd)
        self.assertTrue(command.endswith('/d /s /v:off /q /c ""%LS_HELPER_SCRIPT%""'))
        for path in ('A&B','A B','A(B)','A%USERNAME%B','A!B'):
            self.assertNotIn(path,command)
    def test_xml_complexity_depth_and_entities_are_bounded(self):
        values=[b'<s>'+b'<a/>'*200001+b'</s>',b'<s>'*50+b'</s>'*50,b' '*4092+b'<!DOCTYPE s [<!ENTITY x "a">]><s/>']
        for raw in values:
            stream=io.BytesIO()
            with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('test.xml',raw)
            book=object.__new__(m.Workbook);book.archive=zipfile.ZipFile(io.BytesIO(stream.getvalue()))
            try:
                with self.assertRaises(m.ImportError):book.xml('test.xml')
            finally:book.close()
    def test_registered_restart_event_and_unknown_event_do_not_interrupt(self):
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder);s.event(folder,'automatic_restart_failed',error=OSError('secret'))
            records=list(s.jsonl_tail(next(folder.glob('events-*'))));self.assertEqual(records[0]['event'],'automatic_restart_failed');self.assertNotIn('secret',json.dumps(records))
            self.assertFalse(s.event(folder,'unregistered',error=OSError()))
    def test_restart_error_remains_visible_even_when_logging_fails(self):
        from label_suite import silent_update as runner
        instances=[]
        class UI:
            def __init__(self,**kw):
                instances.append(self);self.result_text=Mock();self.set_result=Mock();self.outcome=Mock();self.root=Mock();self.root.after.side_effect=lambda delay,fn:fn();self.finished=None;self.dismiss=Mock()
            def start(self,job,success):job(Mock(),Mock());self.finished()
            def run(self):pass
        with tempfile.TemporaryDirectory() as folder,patch('label_suite.installer_ui.ProgressWindow',UI),patch('label_suite.setup.prepare_working_directory'),patch.object(runner,'known',return_value=Path(folder)),patch.object(runner,'data_path',return_value=Path(folder)),patch.object(runner,'installed_components',return_value={'suite':True,'publisher':False}),patch.object(runner,'install'),patch.object(runner,'reopen',side_effect=OSError()),patch.object(runner,'event',side_effect=ValueError()):
            (Path(folder)/'Programs/DKJA/Label Suite').mkdir(parents=True);runner.main(Path(folder)/'source')
            self.assertEqual(instances[0].outcome.configure.call_args.kwargs['text'],'Needs attention');instances[0].dismiss.assert_not_called()
    def test_multiple_worksheets_choose_before_data_read(self):
        fake=Mock();fake.sheets={'Empty':'a','Addresses':'b'};fake.read.side_effect=AssertionError('Must choose first')
        ui=SimpleNamespace(loading=False,suite=SimpleNamespace(busy=False,root=Mock()),import_button=Mock(),status=Mock(),changed=Mock(),results=__import__('queue').Queue())
        class Worker:
            def __init__(self,target,**kw):self.target=target
            def start(self):self.target()
        with patch('label_suite.mail_batch_ui.filedialog.askopenfilename',return_value='synthetic.xlsx'),patch('label_suite.mail_batch_ui.mail_import.Workbook',return_value=fake),patch('label_suite.mail_batch_ui.threading.Thread',Worker):
            MailingBatch.import_file(ui)
        kind,value=ui.results.get_nowait();self.assertEqual(kind,'sheets');self.assertEqual(value[1],('Empty','Addresses'));fake.read.assert_not_called();fake.close.assert_called_once()
    def test_tampered_package_never_launches(self):
        from test_updates import Updates
        with tempfile.TemporaryDirectory() as folder,patch.object(u.subprocess,'Popen') as launch:
            root=Path(folder);Updates().source(root);(root/'app.pyw').write_text('changed')
            with self.assertRaises(u.UpdateError):u.launch(root)
            launch.assert_not_called()
    def test_cache_pruning_preserves_leased_recent_unknown_and_kept(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);paths=[]
            for i in range(6):
                p=base/f'{i:032x}';p.mkdir();(p/cache.MARKER).write_text('marker');os.utime(p,(100+i,100+i));paths.append(p)
            unknown=base/'not-owned';unknown.mkdir()
            recent=base/('f'*32);recent.mkdir();(recent/cache.MARKER).write_text('marker');os.utime(recent,(9990,9990))
            @contextmanager
            def guard(p):yield p!=paths[1]
            removed=cache.prune_cache(base,[paths[0]],now=10000,retain=1,guard=guard)
            self.assertEqual(removed,4);self.assertTrue(paths[0].exists());self.assertTrue(paths[1].exists());self.assertTrue(recent.exists());self.assertTrue(unknown.exists())
    def test_corrupted_and_oversize_diagnostic_records_skipped(self):
        from label_suite import VERSION
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder);record={'time':'2026-12-07T12:00:00+00:00','version':VERSION,'event':'startup','phase':0}
            (folder/'events-test.jsonl').write_text('[]\nnull\n"secret"\n{bad\n'+('x'*20000)+'\n'+json.dumps(record)+'\n')
            s.export_diagnostics(folder,folder/'out.json');self.assertEqual(json.loads((folder/'out.json').read_text()),[record])
    def test_publisher_geometry_outside_exception(self):
        path=Path(__file__).parents[1]/'Maintainer/publisher_app/ui.py';tree=ast.parse(path.read_text(encoding='utf-8'))
        for handler in (n for n in ast.walk(tree) if isinstance(n,ast.ExceptHandler)):
            self.assertFalse(any(isinstance(n,ast.Attribute) and n.attr in ('geometry','minsize') for node in handler.body for n in ast.walk(node)))
