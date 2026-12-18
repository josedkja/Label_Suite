import json
import os
from pathlib import Path
import tempfile
import unittest
from datetime import date
import sys
from unittest.mock import patch
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite.model import identity,parse_student,Student,InputError,address,category_order
from label_suite.security import local,LocalPathError,save_settings,load_settings,event,export_diagnostics,inventory_append
from label_suite.deployment import deploy
from label_suite.windows import Pixels,print_fit
from label_suite.render import barcode

class Models(unittest.TestCase):
    def test_combined_identity(self):
        for value in ['Student Alpha\nalpha2031@example.com','Student Alpha\r\n\r\nalpha2031@example.com','alpha2031@example.com\nStudent Alpha','Name: Student Alpha alpha2031@example.com','Student Alpha\talpha2031@example.com']:
            with self.subTest(value=value):self.assertEqual(identity(value),('Student Alpha','alpha2031@example.com'))
    def test_multiple_students_rejected(self):
        for value in ['Name: Student Alpha\nEmail: alpha2031@example.com\nName: Student Beta\nEmail: beta2031@example.com','Name: Student Alpha\nName: Student Beta\nEmail: alpha2031@example.com','Student Alpha alpha2031@example.com beta2031@example.com','Student Alpha alpha2031@example.com\nStudent Beta']:
            with self.subTest(value=value),self.assertRaises(InputError):identity(value)
    def test_identical_repeats_allowed(self):
        self.assertEqual(identity('Name: Student Alpha\nName: Student Alpha\nEmail: ALPHA2031@example.com\nEmail: alpha2031@example.com'),('Student Alpha','alpha2031@example.com'))
    def test_standalone_browser_file_placeholders_are_ignored(self):
        for marker in ('No file chosen','No file selected','  NO FILE CHOSEN  ','No\tfile\xa0chosen'):
            for value in (f'{marker}\r\nStudent Alpha\r\nalpha2033@example.com ',f'Student Alpha\n{marker}\nalpha2033@example.com',f'alpha2033@example.com\nStudent Alpha\n{marker}'):
                with self.subTest(marker=marker,value=value):self.assertEqual(identity(value),('Student Alpha','alpha2033@example.com'))
    def test_placeholder_does_not_hide_conflicting_student_information(self):
        for value in ('No file chosen\nStudent Alpha\nStudent Beta\nalpha2033@example.com','No file selected\nStudent Alpha\nalpha2033@example.com\nbeta2033@example.com','Name: Student Alpha\nNo file chosen\nName: Student Beta\nalpha2033@example.com','No file chosen Student Beta\nStudent Alpha\nalpha2033@example.com','Name: No file chosen\nStudent Alpha\nalpha2033@example.com'):
            with self.subTest(value=value),self.assertRaises(InputError):identity(value)
    def test_placeholder_in_full_record_preserves_device_identifiers(self):
        original=Student('Student Alpha','alpha2033@example.com','Missing','OLD0001','009','0000123','000007')
        self.assertEqual(parse_student('No file chosen\n'+original.text()),original)
        self.assertEqual(parse_student('No file selected\nStudent Alpha\nalpha2033@example.com ').name,'Student Alpha')
    def test_file_placeholder_alone_does_not_become_a_student_name(self):
        self.assertEqual(identity('No file chosen\nNo file selected'),('',''))
        with self.assertRaises(InputError):parse_student('No file chosen\nNo file selected').label(date(2026,12,8))
    def test_model_roundtrip_and_zeroes(self):
        original=Student('Student Alpha','alpha2031@example.com','Missing','OLD0001','009','0000123','000007')
        self.assertEqual(parse_student(original.text()),original)
        self.assertEqual(original.label(date(2026,11,30)),('Student Alpha','alpha2031@example.com','Grade 8','0000123','000007'))
    def test_old_only_cannot_print(self):
        value=parse_student('Name: Student Alpha\nEmail: alpha2031@example.com\nBroken Device:\nSN: OLD001\nTAG: 009')
        with self.assertRaises(InputError):value.label(date(2026,11,30))
    def test_conflicting_device_fields(self):
        for text in ['Name: Student Alpha\nEmail: alpha2031@example.com\nReplacement Device:\nSN: A\nSN: B\nTAG: 001','Name: Student Alpha\nEmail: alpha2031@example.com\nSN: A\nReplacement Device:\nSN: B\nTAG: 001']:
            with self.assertRaises(InputError):parse_student(text)
    def test_grade_errors_and_school_boundary(self):
        with self.assertRaises(InputError):Student('Student Alpha','alpha@example.com',serial='001',tag='001').label()
        value=Student('Student Alpha','alpha2031@example.com',serial='001',tag='001')
        self.assertEqual(value.label(date(2026,7,31))[2],'Grade 7')
        self.assertEqual(value.label(date(2026,8,1))[2],'Grade 8')
    def test_print_aspect_with_asymmetric_dpi(self):
        x,y,w,h=print_fit(1020,690,1020,1380,300,600)
        self.assertEqual((x,y,w,h),(0,0,1020,1380))
        self.assertAlmostEqual((w/300)/(h/600),1020/690)
    def test_clockwise_rotation(self):
        values=bytes(sum(([x,0,0,255] for x in (1,2,3,4)),[]));p=Pixels(2,2,values);rotated=p.rotate();self.assertEqual(list(rotated.bgra[0::4]),[3,1,4,2])
    def test_addresses(self):
        self.assertEqual(address('Name: Student Alpha\nStreet: 123 Example Lane\nCity: Sample City\nState: FL\nZip: 00000'),'Student Alpha\n123 Example Lane\nSample City, FL 00000')
        with self.assertRaises(InputError):address('Name: Student Alpha\nCountry: A\nCountry: B')
    def test_category_migration(self):
        self.assertEqual(category_order(['Visitor','Mailing Address','Student Device','Docu Cam'])[-3:],['Shipping Label','QR Generator','Label Designer'])
        self.assertEqual(category_order([{},'Visitor','Mailing Address','Docu Cam']),category_order(None))
    def test_barcode_and_pixels(self):
        bars=barcode('DC000123');self.assertTrue(bars);self.assertTrue(all(x>=0 and x+w<=406 for x,w in bars))
        for serial in ['é','x'*100,'']:
            with self.assertRaises(ValueError):barcode(serial)
        p=Pixels(2,1,bytes([0,0,255,255,0,255,0,255]));r=p.rotate()
        self.assertEqual((r.width,r.height),(1,2));self.assertEqual(r.bgra,p.bgra)
        self.assertTrue(p.ppm().endswith(bytes([255,0,0,0,255,0])))

class EditorState(unittest.TestCase):
    def editor_fixture(self):
        from label_suite.app import Suite
        class Variable:
            def __init__(self,value=''):self.value=value
            def get(self):return self.value
            def set(self,value):self.value=value
        class Text:
            def __init__(self):self.content=''
            def delete(self,*args):self.content=''
            def insert(self,index,text):self.content=text
            def edit_modified(self,*args):return False
        app=Suite.__new__(Suite);app.sync=False;app.problem='';app.identity_problem='';app.current='Student Device'
        app.student_fields={k:Variable(v) for k,v in {'name':'Student Alpha','email':'','old_serial':'OLD0001','old_tag':'009','serial':'0001','tag':'0002'}.items()}
        app.incident=Variable('Broken');app.student_text=Text();app.update_preview=lambda:None
        app.root=SimpleNamespace(clipboard_get=lambda:'Student Beta\nbeta2031@example.com')
        return app

    def test_email_keystrokes_never_erase_or_normalize_the_field(self):
        app=self.editor_fixture()
        for value in ('s','student','student@','student@e','student@example','student@example.','student@example.c','student@example.'+'co','student@example.com','student@example.com.'):
            with self.subTest(value=value):
                app.student_fields['email'].set(value);app.student_changed('email')
                self.assertEqual(app.student_fields['email'].get(),value)
                self.assertIn('Email: '+value,app.student_text.content)
                self.assertEqual(app.student_fields['name'].get(),'Student Alpha')
                self.assertEqual(app.student_fields['serial'].get(),'0001')

    def test_backspacing_email_preserves_each_intermediate_value(self):
        app=self.editor_fixture();value='student2031@example.com'
        for length in range(len(value),-1,-1):
            text=value[:length];app.student_fields['email'].set(text);app.student_changed('email')
            self.assertEqual(app.student_fields['email'].get(),text)

    def test_combined_identity_paste_still_splits_and_keeps_device_data(self):
        app=self.editor_fixture()
        self.assertEqual(app.identity_paste(None,app.student_fields['name']),'break')
        self.assertEqual(app.student_fields['name'].get(),'Student Beta')
        self.assertEqual(app.student_fields['email'].get(),'beta2031@example.com')
        self.assertEqual(app.student_fields['old_serial'].get(),'OLD0001')
        self.assertEqual(app.student_fields['serial'].get(),'0001')
        self.assertFalse(app.problem)

    def test_browser_placeholder_paste_into_either_identity_field(self):
        for key in ('name','email'):
            with self.subTest(field=key):
                app=self.editor_fixture();app.root.clipboard_get=lambda:'No file chosen\nStudent Beta\nbeta2033@example.com '
                with patch('label_suite.app.messagebox.showwarning') as warning:
                    self.assertEqual(app.identity_paste(None,app.student_fields[key]),'break')
                warning.assert_not_called();self.assertEqual(app.student_fields['name'].get(),'Student Beta');self.assertEqual(app.student_fields['email'].get(),'beta2033@example.com')
                self.assertEqual(app.student_fields['old_serial'].get(),'OLD0001');self.assertEqual(app.student_fields['serial'].get(),'0001');self.assertEqual(app.student_fields['tag'].get(),'0002')
                self.assertNotIn('No file chosen',app.student_text.content);self.assertFalse(app.problem);self.assertFalse(app.identity_problem)

    def test_ambiguous_placeholder_paste_keeps_existing_fields_and_blocks_print(self):
        app=self.editor_fixture();before={key:variable.get() for key,variable in app.student_fields.items()}
        app.root.clipboard_get=lambda:'No file chosen\nStudent Alpha\nStudent Beta\nalpha2033@example.com'
        with patch('label_suite.app.messagebox.showwarning') as warning:app.identity_paste(None,app.student_fields['name'])
        warning.assert_called_once();self.assertEqual({key:variable.get() for key,variable in app.student_fields.items()},before);self.assertTrue(app.identity_problem)

    def test_incomplete_typed_email_cannot_print(self):
        app=self.editor_fixture()
        for value in ('student@','student2031@example.'):
            app.student_fields['email'].set(value);app.student_changed('email')
            with self.assertRaises(InputError):app.student_model().label(date(2026,12,1))
            self.assertEqual(app.student_fields['email'].get(),value)

    def test_rejected_identity_stays_blocked_after_device_edit(self):
        from label_suite.app import Suite
        class Variable:
            def __init__(self,value=''):self.value=value
            def get(self):return self.value
            def set(self,value):self.value=value
        class Text:
            def delete(self,*a):pass
            def insert(self,*a):pass
            def edit_modified(self,*a):return False
        app=Suite.__new__(Suite);app.sync=False;app.problem='';app.identity_problem='';app.current='Student Device'
        app.student_fields={k:Variable(v) for k,v in {'name':'Student Alpha','email':'alpha2031@example.com','old_serial':'','old_tag':'','serial':'0001','tag':'0002'}.items()}
        app.incident=Variable('Broken');app.student_text=Text();app.update_preview=lambda:None
        app.root=SimpleNamespace(clipboard_get=lambda:'Student Alpha alpha2031@example.com beta2031@example.com')
        with patch('label_suite.app.messagebox.showwarning'):
            self.assertEqual(app.identity_paste(None,app.student_fields['name']),'break')
        self.assertTrue(app.problem)
        app.student_changed('serial');self.assertTrue(app.problem)
        app.student_changed('name');self.assertFalse(app.problem)

class Persistence(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def test_local_paths_and_symlink(self):
        for bad in ['https://example.invalid/file','file://server/share','\\\\server\\share','relative/path','C:relative']:
            with self.assertRaises((LocalPathError,OSError)):local(bad)
        if os.name!='nt':
            link=self.root/'link';link.symlink_to(self.root,target_is_directory=True)
            with self.assertRaises(LocalPathError):local(link/'secret')
    def test_legacy_settings_migrate(self):
        path=self.root/'PrinterDefaults.json';path.write_text(json.dumps({'Visitor':'Brother example','Student Device':'Zebra example','__CategoryOrder':[1,3,2,0]}))
        settings=load_settings(path);self.assertEqual(settings['order'],['Mailing Address','Docu Cam','Student Device','Visitor','Shipping Label','QR Generator','Label Designer']);self.assertEqual(settings['printers']['Visitor'],'Brother example')
        save_settings(path,settings);self.assertEqual(load_settings(path),settings);self.assertTrue(Path(str(path)+'.bak').is_file())
    def test_invalid_settings_do_not_execute(self):
        path=self.root/'settings.json';path.write_text('[]')
        with self.assertRaises(ValueError):load_settings(path)
    def test_diagnostics_exclude_exception_and_account_data(self):
        logs=self.root/'Diagnostics';error=OSError('C:\\Profiles\\PrivatePerson\\secret@example.com printer-host')
        event(logs,'print_failed',error=error);out=self.root/'support.json';export_diagnostics(logs,out)
        content=out.read_text();self.assertNotIn('PrivatePerson',content);self.assertNotIn('secret@example.com',content);self.assertNotIn('printer-host',content)
        self.assertEqual(json.loads(content)[0]['event'],'print_failed')
    def test_diagnostic_export_rejects_unexpected_string(self):
        logs=self.root/'Diagnostics';logs.mkdir();(logs/'events-test.jsonl').write_text(json.dumps({'time':'2026-11-30T00:00:00+00:00','version':'3.0.5','event':'startup','phase':0,'error_type':'PrivatePerson'})+'\n')
        out=self.root/'support.json';export_diagnostics(logs,out);self.assertEqual(json.loads(out.read_text()),[])
    def test_diagnostics_preserve_previous_version_using_redacted_fields(self):
        logs=self.root/'Diagnostics';logs.mkdir()
        sample={'time':'2026-11-30T00:00:00+00:00','version':'3.0.1','event':'print_failed','phase':2,'details':'Example private label text'}
        rows=[sample,dict(sample,version='3.0.01'),dict(sample,event=[])]
        (logs/'events-20261130.jsonl').write_text(''.join(json.dumps(row)+'\n' for row in rows))
        event(logs,'startup')
        out=self.root/'support.json';export_diagnostics(logs,out);result=json.loads(out.read_text())
        self.assertEqual([item['event'] for item in result],['print_failed','startup'])
        self.assertEqual(result[0]['version'],'3.0.1')
        self.assertNotIn('details',result[0]);self.assertNotIn('Example private',out.read_text())
    def test_inventory_is_literal_not_csv(self):
        path=self.root/'DocuCam.jsonl';inventory_append(path,'=1+1','@SUM(1,1)',2,'Example queue')
        obj=json.loads(path.read_text());self.assertEqual(obj['serial'],'=1+1');self.assertEqual(obj['location'],'@SUM(1,1)');self.assertEqual(path.suffix,'.jsonl')
    def test_deployment_rolls_back_file_and_metadata(self):
        dest=self.root/'installed';stage=self.root/'stage';dest.mkdir();stage.mkdir();(dest/'old').write_text('old');(stage/'new').write_text('new');meta={'value':'old'}
        def fail():meta['value']='new';raise OSError('simulated registration failure')
        def undo():meta['value']='old'
        with self.assertRaises(OSError):deploy(stage,dest,fail,undo)
        self.assertTrue((dest/'old').exists());self.assertFalse((dest/'new').exists());self.assertEqual(meta['value'],'old')
    def test_manifest_checks_exact_bytes_and_extra_files(self):
        import importlib.util
        builder=Path(__file__).absolute().parents[1]/'Tools'/'build_bundle.py'
        spec=importlib.util.spec_from_file_location('bundle_builder',builder);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        from label_suite.setup import verify_package
        root=self.root/'bundle';root.mkdir();source=root/'app.pyw';source.write_bytes(b'pass\r\n')
        policy=patch('label_suite.release_policy.SOURCE_FILES',frozenset({'app.pyw'}));policy.start();self.addCleanup(policy.stop)
        runtime=patch('label_suite.release_policy.trusted_runtime',return_value={});runtime.start();self.addCleanup(runtime.stop)
        module.manifest(root);verify_package(root)
        source.write_bytes(b'pass\n')
        with self.assertRaises(ValueError):verify_package(root)
        module.manifest(root);verify_package(root)
        (root/'unexpected.txt').write_text('extra')
        with self.assertRaises(ValueError):verify_package(root)
    def test_rollback_restores_folder_even_if_metadata_undo_fails(self):
        dest=self.root/'installed';stage=self.root/'stage';dest.mkdir();stage.mkdir();(dest/'old').write_text('old')
        def fail():raise OSError('metadata failed')
        with self.assertRaises(OSError):deploy(stage,dest,fail,fail)
        self.assertTrue((dest/'old').is_file())
    def test_deployment_success(self):
        dest=self.root/'installed';stage=self.root/'stage';dest.mkdir();stage.mkdir();(stage/'new').write_text('new')
        self.assertTrue(deploy(stage,dest,lambda:None,lambda:None));self.assertEqual((dest/'new').read_text(),'new');self.assertFalse(list(self.root.glob('*.previous-*')))

if __name__=='__main__':unittest.main(verbosity=2)
