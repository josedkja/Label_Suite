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
    def test_both_components_share_runtime_and_have_separate_shortcuts(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);self.source(root);stage_components(root,{'suite':True,'publisher':True});verify_package(root)
            self.assertTrue((root/'publisher.pyw').exists());self.assertEqual(len(list(root.rglob('pythonw.exe'))),1)
            self.assertEqual(shortcut_entries(installed_components(root)),[('Label Suite.lnk','app.pyw'),('Label Suite Publisher.lnk','publisher.pyw')])
    def test_publisher_only_shortcut(self):
        self.assertEqual(shortcut_entries({'suite':False,'publisher':True}),[('Label Suite Publisher.lnk','publisher.pyw')])
    def test_removing_one_retains_the_other(self):
        self.assertEqual(remaining_components({'suite':True,'publisher':True},{'suite':False,'publisher':True}),{'suite':True,'publisher':False})
        self.assertEqual(remaining_components({'suite':True,'publisher':True},{'suite':True,'publisher':False}),{'suite':False,'publisher':True})
    def test_missing_optional_payload_cannot_enable_publisher(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);self.source(root);stage_components(root,{'suite':True,'publisher':False})
            with self.assertRaises(ValueError):stage_components(root,{'suite':True,'publisher':True})
