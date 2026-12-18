import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite import VERSION
from label_suite.components import checked_selection,installed_components,stage_components,shortcut_entries,remaining_components
from label_suite.setup import verify_package

class Components(unittest.TestCase):
    def source(self,root):
        files={'app.pyw':b'core','publisher.pyw':b'publisher','Maintainer/publisher_app/ui.py':b'publisher UI','Runtime/pythonw.exe':b'shared runtime'}
        for name,data in files.items():p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
        (root/'MANIFEST.json').write_text(json.dumps({'version':VERSION,'files':{n:hashlib.sha256(d).hexdigest() for n,d in files.items()}}))
    def test_fresh_and_legacy_component_defaults(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)/'app';self.assertEqual(installed_components(root),{'suite':False,'publisher':False})
            root.mkdir();(root/'INSTALL-ID').write_text('old');self.assertEqual(installed_components(root),{'suite':True,'publisher':False})
    def test_empty_or_nonboolean_selection_rejected(self):
        for value in ({'suite':False,'publisher':False},{'suite':True},{'suite':'true','publisher':False}):
            with self.assertRaises(ValueError):checked_selection(value)
    def test_suite_only_excludes_publisher_and_has_exact_manifest(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);self.source(root);stage_components(root,{'suite':True,'publisher':False})
            self.assertFalse((root/'Maintainer').exists());self.assertFalse((root/'publisher.pyw').exists());self.assertTrue((root/'Runtime/pythonw.exe').exists());verify_package(root)
            self.assertEqual(shortcut_entries(installed_components(root)),[('Label Suite.lnk','app.pyw')])
    def test_integrated_components_have_one_shortcut(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);self.source(root);stage_components(root,{'suite':True,'publisher':True});verify_package(root)
            self.assertTrue((root/'publisher.pyw').exists());self.assertEqual(len(list(root.rglob('pythonw.exe'))),1)
            self.assertEqual(shortcut_entries(installed_components(root)),[('Label Suite.lnk','app.pyw')])
    def test_integrated_install_defaults(self):
        from label_suite.components import integrated_selection
        self.assertEqual(integrated_selection(),dict(suite=True,publisher=True))
    def test_publisher_only_shortcut(self):
        self.assertEqual(shortcut_entries({'suite':False,'publisher':True}),[('Label Suite Publisher.lnk','publisher.pyw')])
    def test_removing_one_retains_the_other(self):
        self.assertEqual(remaining_components({'suite':True,'publisher':True},{'suite':False,'publisher':True}),{'suite':True,'publisher':False})
        self.assertEqual(remaining_components({'suite':True,'publisher':True},{'suite':True,'publisher':False}),{'suite':False,'publisher':True})
    def test_missing_optional_payload_cannot_enable_publisher(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);self.source(root);stage_components(root,{'suite':True,'publisher':False})
            with self.assertRaises(ValueError):stage_components(root,{'suite':True,'publisher':True})

class SettingsPublisherVisibility(unittest.TestCase):
    def test_tab_requires_installed_components_and_files(self):
        from label_suite.components import publisher_in_settings
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            Components().source(root)
            self.assertFalse(publisher_in_settings(root))
            for suite,publisher in [(True,False),(False,True),(True,True)]:
                (root/'COMPONENTS.json').write_text(json.dumps(dict(suite=suite,publisher=publisher)))
                self.assertEqual(publisher_in_settings(root),suite and publisher)
            (root/'publisher.pyw').unlink()
            self.assertFalse(publisher_in_settings(root))

    def test_update_waits_for_publisher(self):
        from label_suite.update_ui import UpdatePanel
        from unittest.mock import MagicMock
        panel=MagicMock();panel.closed=False;panel.busy=False;panel.cancel.is_set.return_value=False
        panel.suite.publisher_panel.busy=True
        UpdatePanel.handoff(panel)
        panel.worker.assert_not_called()
        panel.apply.configure.assert_called_with(state='normal')

class PrivacyBoundaries(unittest.TestCase):
    def test_queue_references_do_not_store_device_names(self):
        from label_suite.security import private_defaults,restore_defaults
        queue='Example device'
        settings={'printers':{'Visitor':queue},'designer_printers':{'Letter':queue}}
        protected=private_defaults(settings)
        self.assertNotIn(queue,json.dumps(protected))
        self.assertEqual(restore_defaults(protected,[queue]),settings)
        self.assertEqual(restore_defaults(protected,[])['printers']['Visitor'],'')

    def test_sensitive_source_is_rejected(self):
        from label_suite.release_policy import screen_source
        for sample in (b'person'+b'@private.invalid',b'.'.join([b'192',b'168',b'1',b'10']),
                       b'DESKTOP-'+b'ABC123',b'C:'+bytes([92])+b'Users'+bytes([92])+b'test'+bytes([92])):
            with self.assertRaises(ValueError):screen_source(sample)

    def test_inventory_record_contains_only_local_fields(self):
        from label_suite.security import inventory_append
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'inventory.jsonl'
            inventory_append(path,'EXAMPLE','',2,'')
            self.assertEqual(set(json.loads(path.read_text())),{'time','serial','copies'})

    def test_layout_migration_never_replaces_newer_user_copy(self):
        from label_suite import saved_layouts as layouts,qr_layout
        with tempfile.TemporaryDirectory() as folder:
            previous=Path(folder)/'previous';user=Path(folder)/'user'
            layouts.save(previous,'Example','2 x 1 in',1,qr_layout.defaults('2 x 1 in'))
            self.assertEqual(layouts.preserve(previous,user,replace=False),1)
            layouts.save(user,'Example','2 x 1 in',2,qr_layout.defaults('2 x 1 in',2))
            self.assertEqual(layouts.preserve(previous,user,replace=False),0)
            self.assertEqual(layouts.catalog(user)[0][2],2)
