import json
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite import CATEGORIES
from label_suite.model import visible_categories
from label_suite.security import load_settings,save_settings

class CategoryVisibility(unittest.TestCase):
    def test_older_settings_enable_all_categories(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'settings.json';path.write_text(json.dumps({'order':list(CATEGORIES),'printers':{}}))
            self.assertEqual(visible_categories(load_settings(path)),list(CATEGORIES))
    def test_disabled_category_survives_restart_and_keeps_default(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'settings.json';settings=load_settings(path)
            settings['enabled']['Docu Cam']=False;settings['printers']['Docu Cam']='Installed queue'
            save_settings(path,settings);loaded=load_settings(path)
            self.assertNotIn('Docu Cam',visible_categories(loaded));self.assertEqual(loaded['printers']['Docu Cam'],'Installed queue')
            loaded['enabled']['Docu Cam']=True;save_settings(path,loaded)
            self.assertIn('Docu Cam',visible_categories(load_settings(path)))
    def test_first_enabled_follows_saved_order(self):
        order=list(reversed(CATEGORIES));enabled={c:True for c in CATEGORIES};enabled[order[0]]=False
        self.assertEqual(visible_categories({'order':order,'enabled':enabled}),order[1:])
    def test_all_disabled_saved_file_recovers_to_first(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'settings.json';order=list(reversed(CATEGORIES))
            path.write_text(json.dumps({'order':order,'printers':{},'enabled':{c:False for c in CATEGORIES}}))
            self.assertEqual(visible_categories(load_settings(path)),order[:1])
    def test_malformed_and_unknown_flags_do_not_hide_categories(self):
        self.assertEqual(visible_categories({'enabled':'invalid'}),list(CATEGORIES))
        self.assertEqual(visible_categories({'enabled':{'unknown':False,'Docu Cam':'false'}}),list(CATEGORIES))
