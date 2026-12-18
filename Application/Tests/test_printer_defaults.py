import sys
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite.app import Suite
from label_suite.security import restore_defaults,load_settings

class FirstSelection(unittest.TestCase):
    def ui(self,folder,default=''):
        return SimpleNamespace(current='Visitor',busy=False,queue_name=Mock(),installed=['Brother','Other'],settings={'order':['Visitor'],'printers':{'Visitor':default,'Docu Cam':'Zebra'},'enabled':{'Visitor':True}},settings_file=Path(folder)/'settings.json',logs=Path(folder)/'logs',update_preview=Mock(),status=Mock(),root=Mock())
    def test_first_selection_persists_and_later_selection_does_not_replace(self):
        with tempfile.TemporaryDirectory() as folder:
            ui=self.ui(folder);ui.queue_name.get.return_value='Brother'
            Suite.printer_selected(ui)
            self.assertEqual(restore_defaults(load_settings(ui.settings_file),ui.installed)['printers']['Visitor'],'Brother')
            self.assertEqual(ui.settings['printers']['Docu Cam'],'Zebra')
            ui.queue_name.get.return_value='Other';Suite.printer_selected(ui)
            self.assertEqual(restore_defaults(load_settings(ui.settings_file),ui.installed)['printers']['Visitor'],'Brother')
    def test_missing_saved_queue_is_not_replaced(self):
        with tempfile.TemporaryDirectory() as folder:
            ui=self.ui(folder,'Offline queue');ui.queue_name.get.return_value='Brother'
            Suite.printer_selected(ui)
            self.assertFalse(ui.settings_file.exists());self.assertEqual(ui.settings['printers']['Visitor'],'Offline queue')
    def test_failure_keeps_default_unset_and_warns(self):
        with tempfile.TemporaryDirectory() as folder:
            ui=self.ui(folder);ui.queue_name.get.return_value='Brother'
            with patch('label_suite.app.save_settings',side_effect=OSError()),patch('label_suite.app.messagebox.showwarning') as warning:
                Suite.printer_selected(ui)
                self.assertEqual(ui.settings['printers']['Visitor'],'');warning.assert_called_once()
    def test_uninstalled_selection_is_not_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            ui=self.ui(folder);ui.queue_name.get.return_value='Unknown'
            Suite.printer_selected(ui);self.assertFalse(ui.settings_file.exists())


class DeferredQueueReferences(unittest.TestCase):
    def test_queue_hash_survives_startup_without_the_windows_printer_list(self):
        from label_suite.security import private_defaults,restore_defaults
        raw=private_defaults({'printers':{'Visitor':'Demo Printer'}})
        deferred=restore_defaults(raw,[],keep_missing=True)
        self.assertEqual(deferred['printers'],raw['printers'])
        self.assertEqual(restore_defaults(deferred,['Demo Printer'],keep_missing=True)['printers']['Visitor'],'Demo Printer')


    def test_unavailable_default_caption_does_not_expose_internal_reference(self):
        from label_suite.category_ui import printer_caption
        self.assertEqual(printer_caption('queue-v1:demo:demo'),'Saved printer unavailable')
        self.assertEqual(printer_caption('Demo Printer'),'Demo Printer')
