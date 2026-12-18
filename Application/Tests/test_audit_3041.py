"""Regression coverage for the independent 3.0.40 audit findings (F01–F05)."""
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
import hashlib,importlib.util,json,sys,tempfile,unittest,zipfile
from unittest.mock import Mock,patch

ROOT=Path(__file__).absolute().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'Maintainer'));sys.path.insert(0,str(ROOT/'Maintainer/Tests'))
from label_suite import security as s,maintenance as m,release_policy as policy,VERSION
from label_suite import label_designer as d
from label_suite.deployment import deploy,RollbackUncertain
import test_designer_ui as designer_test
import test_publisher as fixtures
from publisher_app import publish,source_sync


def builder():
    spec=importlib.util.spec_from_file_location('audit_builder',ROOT/'Tools/build_bundle.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

class ReleasePolicy(fixtures.RuntimeFixture,unittest.TestCase):
    def mutation(self,package,name,raw):
        with zipfile.ZipFile(package.path) as z:files={n:z.read(n) for n in z.namelist()}
        prefix='Label-Suite/Application/';manifest=json.loads(files[prefix+'MANIFEST.json'])
        files[prefix+name]=raw;manifest['files'][name]=hashlib.sha256(raw).hexdigest()
        files[prefix+'MANIFEST.json']=json.dumps(manifest).encode()
        with zipfile.ZipFile(package.path,'w',zipfile.ZIP_DEFLATED) as z:
            for name,value in files.items():z.writestr(name,value)
    def test_private_files_cannot_be_published_even_when_manifest_hashes_match(self):
        for name in ('PrintLogs/DocuCam.jsonl','Exports/address-book.csv','notes.txt','.env','label_suite/.env','Runtime/notes.txt','Layouts/Designer/Saved.json'):
            with self.subTest(path=name),tempfile.TemporaryDirectory() as folder:
                package=fixtures.PublisherTests().package(Path(folder));self.mutation(package,name,b'synthetic private data')
                with self.assertRaises(publish.PublishError):publish.inspect_package(package.path)
                # Constructing a Package by hand cannot bypass export validation.
                digest=hashlib.sha256(package.path.read_bytes()).hexdigest()
                forged=replace(package,size=package.path.stat().st_size,digest=digest)
                with self.assertRaises(publish.PublishError):source_sync.source_files(forged)
    def test_builder_rejects_unknown_source_instead_of_hashing_it(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'PrintLogs').mkdir();(root/'PrintLogs/DocuCam.jsonl').write_text('synthetic')
            with self.assertRaises(ValueError):builder().manifest(root)
            self.assertFalse((root/'MANIFEST.json').exists())
    def test_builder_also_rejects_unknown_runtime_file(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'Runtime').mkdir();(root/'Runtime/notes.txt').write_text('synthetic')
            with self.assertRaises(ValueError):builder().manifest(root)
    def test_rehashed_runtime_substitution_is_not_trusted(self):
        with tempfile.TemporaryDirectory() as folder:
            package=fixtures.PublisherTests().package(Path(folder));self.mutation(package,'Runtime/python.exe',b'changed runtime')
            with self.assertRaisesRegex(publish.PublishError,'runtime provenance'):publish.inspect_package(package.path)
    def test_outer_launcher_must_match_reviewed_source_launcher(self):
        with tempfile.TemporaryDirectory() as folder:
            package=fixtures.PublisherTests().package(Path(folder))
            with zipfile.ZipFile(package.path) as z:files={n:z.read(n) for n in z.namelist()}
            files['Label-Suite/Label_Suite_Installer.cmd']=b'changed launcher'
            with zipfile.ZipFile(package.path,'w') as z:
                for name,value in files.items():z.writestr(name,value)
            with self.assertRaisesRegex(publish.PublishError,'launcher'):publish.inspect_package(package.path)
    def test_reviewed_source_has_no_missing_or_extra_files(self):
        actual={p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*') if p.is_file() and not p.relative_to(ROOT).as_posix().startswith(('Runtime/','Layouts/')) and p.name!='MANIFEST.json' and '__pycache__' not in p.parts and p.suffix!='.pyc'}
        self.assertEqual(actual,policy.SOURCE_FILES)
    def test_ci_and_desktop_publishing_share_package_validation(self):
        source=(ROOT/'Tools/github_publish.py').read_text()
        self.assertIn('from publisher_app.publish import inspect_package',source)
        self.assertIn('inspect_package(asset)',source)
    def test_runtime_build_verifier_and_policy_pin_same_official_release(self):
        build=builder();self.assertEqual(build.REQUIRED_RUNTIME,(3,14,11))
        for file in ('Tools/github_build.py','Tools/verify_python_installer.py'):
            self.assertIn(policy.RUNTIME_SHA,(ROOT/file).read_text());self.assertIn('3.14.11',(ROOT/file).read_text())

class RuntimeProvenance(unittest.TestCase):
    def test_historical_runtime_provenance_cannot_close_the_dependency_finding(self):
        record={'source_installer':'python-3.14.10-amd64.exe','source_installer_sha256':'old','runtime_files':[],'materialized_tcl_tk_library_entries':[]}
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'Docs').mkdir();(root/'Docs/RUNTIME-PROVENANCE.json').write_text(json.dumps(record))
            with patch.object(policy,'ROOT',root),self.assertRaisesRegex(ValueError,'3.14.11'):policy.trusted_runtime()
    def test_profile_paths_and_hashes_are_bounded_and_verified(self):
        values=({'Runtime/python.exe':'a'*64},{'Runtime/../escape':'a'*64},{'PrintLogs/log.jsonl':'a'*64},{'Runtime/python.exe':'wrong'})
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'Docs').mkdir();path=root/'Docs/RUNTIME-PROVENANCE.json'
            for index,files in enumerate(values):
                path.write_text(json.dumps({'format':2,'source_installer':policy.RUNTIME_INSTALLER,'source_installer_sha256':policy.RUNTIME_SHA,'files':files}))
                with patch.object(policy,'ROOT',root):
                    if index==0:self.assertEqual(policy.trusted_runtime(),files)
                    else:
                        with self.assertRaises(ValueError):policy.trusted_runtime()
    def test_runtime_inventory_cannot_be_relabelled_without_the_official_installer(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'Docs').mkdir();runtime=root/'Runtime';runtime.mkdir();installer=root/'python.exe';installer.write_bytes(b'not the official installer')
            tool=builder()
            with patch.object(tool,'ROOT',root),self.assertRaisesRegex(ValueError,'checksum'):tool.record_official_runtime(runtime,installer)
            self.assertFalse((root/'Docs/RUNTIME-PROVENANCE.json').exists())

class SettingsRecovery(unittest.TestCase):
    def test_depth_is_bounded_before_recursive_decoder(self):
        raw=b'['*20000+b'0'+b']'*20000
        with patch.object(s.json,'loads') as decoder,self.assertRaises(ValueError):s.bounded_json(raw)
        decoder.assert_not_called()
    def test_escaped_string_braces_do_not_count_as_nesting(self):
        obj={'text':('[{\\"'*2000)};self.assertEqual(s.bounded_json(json.dumps(obj).encode()),obj)
    def test_parser_recursion_error_is_normalized(self):
        with patch.object(s.json,'loads',side_effect=RecursionError),self.assertRaises(ValueError):s.bounded_json(b'{}')
    def test_corrupt_settings_recover_valid_backup_keep_original_and_notify(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'Settings.json';raw=b'['*20000+b'0'+b']'*20000;path.write_bytes(raw)
            backup=Path(str(path)+'.bak');backup.write_text(json.dumps({'printers':{'Visitor':'Queue'},'enabled':{'Docu Cam':False}}))
            notices=[];settings=s.load_settings(path,recover=True,notice=notices.append)
            self.assertEqual(settings['printers']['Visitor'],'Queue');self.assertFalse(settings['enabled']['Docu Cam']);self.assertEqual(path.read_bytes(),raw);self.assertEqual(len(notices),1)
            old=backup.read_bytes();s.save_settings(path,settings);self.assertEqual(backup.read_bytes(),old)
    def test_corrupt_primary_and_backup_recover_defaults(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'Settings.json';path.write_text('[]');backup=Path(str(path)+'.bak');backup.write_text('{bad')
            notices=[];self.assertTrue(s.load_settings(path,recover=True,notice=notices.append)['enabled']['Student Device'])
            self.assertEqual(path.read_text(),'[]');self.assertEqual(backup.read_text(),'{bad');self.assertEqual(len(notices),1)
    def test_strict_loading_and_invalid_metadata_cannot_crash_cleanup(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'Settings.json';path.write_text('['*1000+'0'+']'*1000)
            with self.assertRaises(ValueError):s.load_settings(path)
            root=Path(folder);(root/'INSTALL-ID').write_text('a'*32);(root/'VerifiedInstall.json').write_bytes(path.read_bytes())
            with patch.object(m,'installed_root',return_value=root),patch.object(m,'data_path',side_effect=lambda n='':root/n):self.assertFalse(m.healthy_install())

class Lifecycle(unittest.TestCase):
    def environment(self,folder):
        base=Path(folder);package=base/'Application';package.mkdir();(package/'INSTALL-ID').write_text('a'*32);(package/'MANIFEST.json').write_text(json.dumps({'version':'3.0.40'}))
        stack=ExitStack();self.addCleanup(stack.close);stack.enter_context(patch.object(m,'data_path',side_effect=lambda n='':base/n))
        stack.enter_context(patch('label_suite.updates.verify_application'))
        pending={'version':VERSION,'token':'b'*32,'initial_id':'a'*32,'state':'installing'}
        return base,package,pending
    def test_pre_copy_failure_clears_only_its_verified_unchanged_transaction(self):
        with tempfile.TemporaryDirectory() as folder:
            base,package,pending=self.environment(folder)
            with self.assertRaises(OSError),m.install_transaction(package,pending):raise OSError('copy failed')
            self.assertFalse((base/'PendingInstall.json').exists())
    def test_upgrade_and_repair_rollback_reconcile_after_full_restore(self):
        for old_version in ('3.0.40',VERSION):
            with self.subTest(old=old_version),tempfile.TemporaryDirectory() as folder:
                base,package,pending=self.environment(folder);(package/'MANIFEST.json').write_text(json.dumps({'version':old_version}));stage=base/'stage';stage.mkdir();(stage/'new').write_text('new')
                metadata={'state':'old'}
                def fail():metadata['state']='new';raise OSError('registration failed')
                def rollback():metadata['state']='old'
                with self.assertRaises(OSError),m.install_transaction(package,pending):deploy(stage,package,fail,rollback)
                self.assertEqual((package/'INSTALL-ID').read_text(),'a'*32);self.assertEqual(metadata['state'],'old');self.assertFalse((base/'PendingInstall.json').exists())
    def test_uncertain_metadata_rollback_preserves_marker_and_recovery(self):
        with tempfile.TemporaryDirectory() as folder:
            base,package,pending=self.environment(folder);stage=base/'stage';stage.mkdir()
            def fail():raise OSError('metadata failure')
            with self.assertRaises(RollbackUncertain),m.install_transaction(package,pending):deploy(stage,package,fail,fail)
            self.assertEqual(json.loads((base/'PendingInstall.json').read_text())['state'],'failed_uncertain');self.assertTrue((package/'INSTALL-ID').exists())
    def test_changed_transaction_marker_is_never_cleared(self):
        with tempfile.TemporaryDirectory() as folder:
            base,package,pending=self.environment(folder);path=base/'PendingInstall.json';path.write_text(json.dumps(dict(pending,token='c'*32)))
            self.assertFalse(m.reconcile_failed_install(package,pending));self.assertEqual(json.loads(path.read_text())['token'],'c'*32)
    def test_committed_install_with_final_marker_write_failure_can_be_acknowledged(self):
        with tempfile.TemporaryDirectory() as folder:
            base,package,pending=self.environment(folder)
            with self.assertRaises(OSError),m.install_transaction(package,pending):
                (package/'INSTALL-ID').write_text('d'*32);(package/'MANIFEST.json').write_text(json.dumps({'version':VERSION}));raise OSError('final status write failed')
            record=json.loads((base/'PendingInstall.json').read_text());self.assertEqual(record['state'],'committed');self.assertEqual(record['committed_id'],'d'*32)
            lock=Mock();lock.acquire.return_value=True
            with patch.object(m,'installed_root',return_value=package),patch.object(m,'API'),patch.object(m,'Mutex',return_value=lock):self.assertTrue(m.confirm_install(package))
            self.assertFalse((base/'PendingInstall.json').exists());self.assertTrue((base/'VerifiedInstall.json').is_file())
    def test_missing_first_install_and_unverified_old_install_are_distinguished(self):
        with tempfile.TemporaryDirectory() as folder:
            base,package,pending=self.environment(folder);pending['initial_id']=None
            import shutil;shutil.rmtree(package)
            with self.assertRaises(OSError),m.install_transaction(package,pending):raise OSError()
            self.assertFalse((base/'PendingInstall.json').exists())
        with tempfile.TemporaryDirectory() as folder:
            base,package,pending=self.environment(folder)
            with patch('label_suite.updates.verify_application',side_effect=ValueError()),self.assertRaises(OSError),m.install_transaction(package,pending):raise OSError()
            self.assertEqual(json.loads((base/'PendingInstall.json').read_text())['state'],'failed_uncertain')
    def test_uncertain_marker_cannot_be_cleared_by_normal_startup(self):
        with tempfile.TemporaryDirectory() as folder:
            base,package,pending=self.environment(folder);(package/'MANIFEST.json').write_text(json.dumps({'version':VERSION}));(package/'INSTALL-ID').write_text('d'*32)
            path=base/'PendingInstall.json';path.write_text(json.dumps(dict(pending,state='failed_uncertain',committed_id='d'*32)))
            lock=Mock();lock.acquire.return_value=True
            with patch.object(m,'installed_root',return_value=package),patch.object(m,'API'),patch.object(m,'Mutex',return_value=lock):self.assertTrue(m.confirm_install(package));self.assertFalse(m.healthy_install())
            self.assertTrue(path.exists())
    def test_standalone_publisher_runs_post_start_verification_and_maintenance(self):
        from publisher_app.ui import Publisher
        ui=Publisher.__new__(Publisher);ui.root=Mock()
        class Worker:
            def __init__(self,target,**kw):self.target=target
            def start(self):self.target()
        with patch('publisher_app.ui.threading.Thread',Worker),patch.object(m,'confirm_install',return_value=True) as confirm,patch.object(m,'maintain') as maintain:
            ui.confirm_startup();confirm.assert_called_once_with(ROOT);maintain.assert_called_once();ui.root.after.assert_called_once()
    def test_uncertain_rollback_has_an_actionable_installer_result(self):
        from label_suite.installer_ui import failure_summary
        text=failure_summary(RollbackUncertain('private internal detail'))
        self.assertIn('Recovery could not finish',text);self.assertIn('retained',text);self.assertNotIn('private',text)
    def test_shortcut_warning_is_yellow_not_success_green(self):
        from label_suite.installer_ui import outcome_state
        self.assertEqual(outcome_state('done','Installed.\nNeeds attention: a shortcut location is unavailable.')[0],'Needs attention')

class DesignerTransactions(unittest.TestCase):
    def fixture(self):
        self.doCleanups()  # Release each isolated Tk fixture before creating another.
        ui,suite,text=designer_test.DesignerUI.fixture(self);ui.warn=Mock();ui.add_text();text.value='Valid';text.modified=True;ui.text_changed();return ui,suite,text
    def test_invalid_edits_are_visibly_restored_and_do_not_silently_print_old_text(self):
        for value in ('x'*4001,'bad\0text','\ud800','A'*4000):
            with self.subTest(kind=repr(value[:12])):
                ui,suite,text=self.fixture();before=ui.doc.current();text.value=value;text.modified=True;ui.text_changed()
                self.assertEqual(text.value,before.text);self.assertEqual(ui.doc.current(),before);ui.warn.assert_called_once();self.assertFalse(ui.error)
    def test_formatting_validates_the_current_buffer_before_a_queued_modified_event(self):
        ui,suite,text=self.fixture();text.value='x'*4001;text.modified=True;ui.bold.set(True)
        self.assertEqual(text.value,'Valid');self.assertFalse(ui.doc.current().bold);self.assertFalse(ui.bold.get());ui.warn.assert_called_once()
    def test_pending_invalid_edit_cannot_be_hidden_by_selection_save_load_resize_or_print(self):
        actions=('select','save','load','resize','print','undo','align','stock','load_document')
        for action in actions:
            with self.subTest(action=action):
                ui,suite,text=self.fixture();first=ui.doc.current();ui.add_text();second=ui.doc.current();ui.select(first.uid);ui.draw=Mock();text.value='x'*4001;text.modified=True
                with patch('label_suite.label_designer_ui.simpledialog.askstring') as prompt,patch('label_suite.designer_library_ui.choose_design') as picker,patch('label_suite.label_designer_ui.design.render') as render:
                    if action=='select':ui.select(second.uid)
                    elif action=='save':ui.save();prompt.assert_not_called()
                    elif action=='load':ui.load();picker.assert_not_called()
                    elif action=='resize':ui.resize_factor(1.1)
                    elif action=='undo':ui.undo()
                    elif action=='align':ui.align_object('center')
                    elif action=='stock':ui.stock.set('4 x 6 in')
                    elif action=='load_document':ui.apply_layout(Path('/synthetic/Loaded.json'),'4 x 6 in',[d.Item(90,'text',text='Loaded')])
                    else:
                        with self.assertRaises(ValueError):ui.image()
                        render.assert_not_called()
                self.assertEqual(ui.doc.current(),first);self.assertEqual(text.value,first.text);ui.warn.assert_called_once()
    def test_valid_pending_text_is_committed_with_formatting_and_selection(self):
        ui,suite,text=self.fixture();first=ui.doc.current();ui.add_text();second=ui.doc.current();ui.select(first.uid);ui.draw=Mock()
        text.value='New valid text';ui.bold.set(True);self.assertEqual(ui.doc.current().text,'New valid text');self.assertTrue(ui.doc.current().bold)
        text.value='Final valid text';ui.select(second.uid);self.assertEqual(ui.doc.items[0].text,'Final valid text');ui.warn.assert_not_called()
    def test_normalized_editor_text_matches_the_print_document(self):
        ui,suite,text=self.fixture();text.value='A\tB';text.modified=True;ui.text_changed()
        self.assertEqual(text.value,'A   B');self.assertEqual(text.value,ui.doc.current().text);ui.warn.assert_not_called()
    def test_invalid_font_reverts_visible_properties_and_preserves_undo(self):
        ui,suite,text=self.fixture();before=ui.doc.current();ui.font.set('900');self.assertEqual(ui.doc.current(),before);self.assertEqual(ui.font.get(),str(before.font));ui.warn.assert_called_once()
        ui.font.set('22');self.assertEqual(ui.doc.current().font,22);ui.undo();self.assertEqual(ui.doc.current(),before)

if __name__=='__main__':unittest.main()
