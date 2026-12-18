import json,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite import CATEGORIES
from label_suite.category_ui import CategoryDraft
from label_suite.app import Suite
from label_suite.model import InputError,visible_categories
from label_suite.security import restore_defaults,load_settings,save_settings

class CombinedSettings(unittest.TestCase):
    def test_reorder_hidden_category_preserves_visibility_and_printer(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'settings.json';settings=load_settings(path);settings['printers']['Docu Cam']='Zebra'
            draft=CategoryDraft(settings);draft.toggle('Docu Cam');draft.move('Docu Cam',0)
            save_settings(path,{**settings,**draft.snapshot()});restored=load_settings(path)
            self.assertEqual(restored['order'][0],'Docu Cam');self.assertFalse(restored['enabled']['Docu Cam']);self.assertEqual(restored['printers']['Docu Cam'],'Zebra')
            draft=CategoryDraft(restored);draft.toggle('Docu Cam');self.assertEqual(visible_categories(draft.snapshot())[0],'Docu Cam')
    def test_last_category_cannot_be_disabled(self):
        draft=CategoryDraft({'enabled':{c:c==CATEGORIES[0] for c in CATEGORIES}})
        with self.assertRaises(InputError):draft.toggle(CATEGORIES[0])
        self.assertTrue(draft.enabled[CATEGORIES[0]])
    def test_draft_changes_do_not_mutate_original_settings(self):
        settings={'order':list(CATEGORIES),'enabled':{c:True for c in CATEGORIES}};original=json.dumps(settings)
        draft=CategoryDraft(settings);draft.move(CATEGORIES[-1],0);draft.toggle('Docu Cam')
        self.assertEqual(json.dumps(settings),original)
    def test_stock_roundtrip_keeps_category_and_printer_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'settings.json';settings=load_settings(path);settings['enabled']['Visitor']=False;settings['printers']['QR Generator']='Brother'
            ui=SimpleNamespace(settings=settings,settings_file=path,logs=Path(folder)/'logs',root=Mock())
            Suite.remember_stock(ui,'QR Generator','3.4 x 2.3 in');Suite.remember_stock(ui,'Shipping Label','A4')
            loaded=restore_defaults(load_settings(path),['Brother']);self.assertEqual(loaded['stocks'],{'QR Generator':'3.4 x 2.3 in','Shipping Label':'A4'});self.assertFalse(loaded['enabled']['Visitor']);self.assertEqual(loaded['printers']['QR Generator'],'Brother')
            draft=CategoryDraft(loaded);draft.move('QR Generator',0);save_settings(path,{**loaded,**draft.snapshot()})
            self.assertEqual(load_settings(path)['stocks'],loaded['stocks'])
    def test_invalid_stock_defaults_and_legacy_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'settings.json';path.write_text(json.dumps({'printers':{},'stocks':{'QR Generator':'invalid','Shipping Label':['bad']}}))
            self.assertEqual(load_settings(path)['stocks'],{'QR Generator':'2 x 1 in','Shipping Label':'4 x 6 in'})
    def test_failed_stock_save_does_not_claim_persistence(self):
        with tempfile.TemporaryDirectory() as folder:
            ui=SimpleNamespace(settings=load_settings(Path(folder)/'s.json'),settings_file=Path(folder)/'s.json',logs=Path(folder)/'logs',root=Mock())
            with patch('label_suite.app.save_settings',side_effect=OSError()),patch('label_suite.app.messagebox.showwarning') as warning:
                Suite.remember_stock(ui,'QR Generator','4 x 6 in');warning.assert_called_once()
            self.assertEqual(ui.settings['stocks']['QR Generator'],'2 x 1 in')
