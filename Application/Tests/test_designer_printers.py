"""Size-specific printer routes, safe persistence and independent Settings drafts."""
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
import json,sys,tempfile,unittest
import tkinter as tk
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite.app import Suite
from label_suite.category_ui import CategoryList
from label_suite.label_stock import printer_for,LABEL_STOCKS
from label_suite.security import restore_defaults,load_settings,save_settings
from test_designer_ui import Control

class SettingsControl(Control):
    def bind(self,event,callback,**kw):self.bindings[event]=callback
    def heading(self,*args,**kw):pass
    def tag_configure(self,*args,**kw):pass
    def focus(self,*args):pass
    def configure(self,**kw):self.options.update(kw)
    def item(self,uid,**kw):
        self.rows[uid].update(kw);return self.rows[uid]

class DesignerPrinters(unittest.TestCase):
    def test_size_routes_are_independent_and_legacy_default_is_fallback(self):
        settings={'printers':{'Label Designer':'Legacy queue','Visitor':'Visitor queue'},'designer_printers':{'2 x 1 in':'Small queue','3.4 x 2.3 in':'Address queue'}}
        self.assertEqual(printer_for(settings,'Label Designer','2 x 1 in'),'Small queue');self.assertEqual(printer_for(settings,'Label Designer','3.4 x 2.3 in'),'Address queue');self.assertEqual(printer_for(settings,'Label Designer','4 x 6 in'),'Legacy queue');self.assertEqual(printer_for(settings,'Visitor'),'Visitor queue')
        settings['designer_printers']['4 x 6 in']='';self.assertEqual(printer_for(settings,'Label Designer','4 x 6 in'),'')
    def test_routes_roundtrip_and_malformed_queues_are_ignored(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'settings.json';choices={'2 x 1 in':'Installed network queue','3.4 x 2.3 in':'','4 x 6 in':'Shipping queue'};save_settings(path,{'designer_printers':choices});self.assertEqual(load_settings(path)['designer_printers'],choices)
            for value in ([],None,{'2 x 1 in':['bad'],'3.4 x 2.3 in':'q\ncmd','4 x 6 in':'x'*1025,'unknown':'q'}):
                path.write_text(json.dumps({'designer_printers':value}));self.assertEqual(load_settings(path)['designer_printers'],{})
    def test_first_selection_saves_per_size_without_replacing_other_routes(self):
        with tempfile.TemporaryDirectory() as folder:
            designer=Mock();designer.stock.get.return_value='2 x 1 in'
            ui=SimpleNamespace(current='Label Designer',busy=False,installed=['Small queue','Big queue','Other'],queue_name=Mock(),label_designer=designer,settings={'printers':{'Label Designer':'Legacy'},'designer_printers':{'4 x 6 in':'Big queue'}},settings_file=Path(folder)/'settings.json',logs=Path(folder)/'logs',update_preview=Mock(),status=Mock(),root=Mock())
            ui.queue_name.get.return_value='Small queue';Suite.printer_selected(ui);self.assertEqual(restore_defaults(load_settings(ui.settings_file),ui.installed)['designer_printers'],{'2 x 1 in':'Small queue','4 x 6 in':'Big queue'});self.assertEqual(ui.settings['printers']['Label Designer'],'Legacy')
            ui.queue_name.get.return_value='Other';Suite.printer_selected(ui);self.assertEqual(ui.settings['designer_printers']['2 x 1 in'],'Small queue')
    def test_failed_route_save_does_not_claim_saved_default(self):
        designer=Mock();designer.stock.get.return_value='2 x 1 in';ui=SimpleNamespace(current='Label Designer',busy=False,installed=['Queue'],queue_name=Mock(),label_designer=designer,settings={'printers':{},'designer_printers':{}},settings_file=Path('/synthetic/settings.json'),logs=Path('/synthetic/logs'),update_preview=Mock(),root=Mock())
        ui.queue_name.get.return_value='Queue'
        with patch('label_suite.app.save_settings',side_effect=OSError()),patch('label_suite.app.event'),patch('label_suite.app.messagebox.showwarning') as warning:Suite.printer_selected(ui)
        self.assertEqual(ui.settings['designer_printers'],{});warning.assert_called_once()
    def test_switch_selects_installed_route_and_never_silently_uses_another_printer(self):
        designer=Mock();ui=SimpleNamespace(current='Label Designer',label_designer=designer,settings={'printers':{'Label Designer':'Fallback'},'designer_printers':{'2 x 1 in':'Small','4 x 6 in':'Offline'}},installed=['Small','Fallback'],queue_name=Mock())
        for stock,expected in (('2 x 1 in','Small'),('3.4 x 2.3 in','Fallback'),('4 x 6 in','')):
            designer.stock.get.return_value=stock;Suite.apply_designer_printer(ui);ui.queue_name.set.assert_called_with(expected)
        ui.current='Visitor';ui.queue_name.reset_mock();Suite.apply_designer_printer(ui);ui.queue_name.set.assert_not_called()
    def test_settings_widgets_offer_per_size_choices_and_keep_cancel_draft_private(self):
        interp=tk.Tcl();settings={'printers':{'Label Designer':'Fallback'},'designer_printers':{'2 x 1 in':'Small'}}
        with ExitStack() as stack:
            for name in ('Frame','LabelFrame','Label','Combobox','Treeview','Button'):stack.enter_context(patch('label_suite.category_ui.ttk.'+name,SettingsControl))
            stack.enter_context(patch('label_suite.category_ui.ttk.Style',return_value=Mock()));original=tk.StringVar;stack.enter_context(patch('label_suite.category_ui.tk.StringVar',lambda **kw:original(master=interp,**kw)))
            ui=CategoryList(SettingsControl(),settings,Mock(),printers=['Small','Large','Fallback'])
            self.assertFalse(ui.designer_section.packed);ui.view.selection_set('Label Designer');ui.selection();self.assertTrue(ui.designer_section.packed)
            for stock,(variable,box) in ui.designer_choices.items():self.assertIn('Large',box.options['values']);self.assertIn('Use category default',box.options['values'])
            variable=ui.designer_choices['4 x 6 in'][0];variable.set('Large');ui.designer_printer_changed('4 x 6 in');self.assertNotIn('4 x 6 in',settings['designer_printers'])
            ui.stock_value.set('4 x 6 in');ui.stock_changed();self.assertEqual(ui.row_values('Label Designer')[1],'Large')
            draft=ui.snapshot();self.assertEqual(draft['designer_printers']['4 x 6 in'],'Large');draft['designer_printers']['4 x 6 in']='Changed';self.assertEqual(ui.designer_printers['4 x 6 in'],'Large')
            variable.set('Choose manually');ui.designer_printer_changed('4 x 6 in');self.assertEqual(ui.row_values('Label Designer')[1],'Choose manually')
            variable.set('Use category default');ui.designer_printer_changed('4 x 6 in');self.assertEqual(ui.row_values('Label Designer')[1],'Fallback')
            ui.view.selection_set('Visitor');ui.selection();self.assertFalse(ui.designer_section.packed)

if __name__=='__main__':unittest.main()
