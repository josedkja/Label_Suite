"""Per-category size persistence and the preview/batch-print rendering contract."""
from pathlib import Path
import queue,sys,tempfile,unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite import CATEGORIES,render
from label_suite.app import Suite
from label_suite.category_ui import CategoryDraft,CategoryList
from label_suite.label_stock import DEFAULT_STOCKS,LABEL_STOCKS,stock_name
from label_suite.security import load_settings,save_settings
from label_suite.windows import Pixels

class DefaultLabelSizes(unittest.TestCase):
    def test_legacy_settings_keep_every_original_template_size(self):
        for category in CATEGORIES:self.assertEqual(stock_name({'stocks':{}},category),DEFAULT_STOCKS[category])
        with tempfile.TemporaryDirectory() as folder:
            settings=load_settings(Path(folder)/'settings.json')
            for category in CATEGORIES:self.assertEqual(stock_name(settings,category),DEFAULT_STOCKS[category])
    def test_all_category_size_choices_roundtrip_without_changing_other_preferences(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'settings.json';settings=load_settings(path);settings['enabled']['Docu Cam']=False;settings['printers']['Visitor']='Example queue'
            for category in CATEGORIES:
                for value in LABEL_STOCKS[category]:
                    settings['stocks'][category]=value;save_settings(path,settings);loaded=load_settings(path)
                    self.assertEqual(stock_name(loaded,category),value);self.assertFalse(loaded['enabled']['Docu Cam']);self.assertEqual(loaded['printers']['Visitor'],'Example queue')
    def test_invalid_size_values_use_safe_category_defaults(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'settings.json';path.write_text('{"stocks":{"Mailing Address":"Letter","Student Device":["bad"]}}')
            loaded=load_settings(path)
            self.assertEqual(stock_name(loaded,'Mailing Address'),'3.4 x 2.3 in');self.assertEqual(stock_name(loaded,'Student Device'),'2 x 1 in')
    def test_category_size_draft_is_independent_and_saves_with_status_and_printer(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'settings.json';settings=load_settings(path)
            ui=object.__new__(CategoryList);ui.designer_printers={};ui.draft=CategoryDraft(settings);ui.stocks={c:stock_name(settings,c) for c in CATEGORIES};ui.printers=dict(settings['printers']);ui.stock_value=Mock();ui.view=Mock();ui.selected='Mailing Address';ui.stock_value.get.return_value='2 x 1 in'
            ui.stock_changed();self.assertNotIn('Mailing Address',settings['stocks']);self.assertEqual(ui.row_values('Mailing Address')[0],'✓ Enabled')
            ui.draft.toggle('Visitor');ui.printers['Mailing Address']='Example queue';save_settings(path,{**settings,**ui.snapshot()});loaded=load_settings(path)
            self.assertEqual(stock_name(loaded,'Mailing Address'),'2 x 1 in');self.assertEqual(loaded['printers']['Mailing Address'],'Example queue');self.assertFalse(loaded['enabled']['Visitor']);self.assertEqual(ui.row_values('Visitor')[0],'Disabled')
    def test_default_or_driver_default_keeps_original_bitmap_unchanged(self):
        image=Pixels(2,1,b'\xff'*8,True)
        with patch.object(render,'Surface') as surface:
            for category in ('Student Device','Docu Cam','Visitor','Mailing Address'):
                self.assertIs(render.stock_label(None,image,category,DEFAULT_STOCKS[category]),image)
                self.assertIs(render.stock_label(None,image,category,'Printer default'),image)
            surface.assert_not_called()
    def test_fitted_bitmap_has_correct_size_aspect_padding_and_monochrome_mode(self):
        class Canvas:
            def __init__(self,api,w,h):self.w=w;self.h=h;self.calls=[];canvases.append(self)
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def image(self,*args):self.calls.append(args)
            def pixels(self):return Pixels(self.w,self.h,b'\xff'*(self.w*self.h*4))
        canvases=[]
        with patch.object(render,'Surface',Canvas):
            mono=Pixels(406,203,b'\xff'*(406*203*4),True);result=render.stock_label(None,mono,'Student Device','3.4 x 2.3 in')
            self.assertEqual((result.width,result.height),(690,467));self.assertTrue(result.monochrome)
            _,x,y,w,h=canvases[-1].calls[0];self.assertAlmostEqual(w/h,2,delta=.01);self.assertGreater(y,0);self.assertGreaterEqual(x,0);self.assertLessEqual(w+x,result.width);self.assertLessEqual(h+y,result.height)
            color=Pixels(1020,690,b'\xff'*(1020*690*4));result=render.stock_label(None,color,'Mailing Address','2 x 1 in')
            self.assertEqual((result.width,result.height),(600,300));self.assertFalse(result.monochrome)
    def test_mailing_preview_and_lazy_batch_use_the_same_selected_size(self):
        image=object();fitted=object();submitted=[];texts=('The Example Family\n1 Example Way\nTown, NY 01234',)
        class Worker:
            def __init__(self,target,**kwargs):self.target=target
            def start(self):self.target()
        api=Mock();api.printers.return_value=['Example queue'];printer=Mock();printer.submit.side_effect=lambda name,pages,count,paper:submitted.append((name,list(pages),count,paper))
        batch=Mock();batch.active.return_value=True;batch.texts.return_value=texts;batch.preview_text.return_value=texts[0];batch.records=[SimpleNamespace(row=2,include=True)]
        ui=SimpleNamespace(current='Mailing Address',settings={'stocks':{'Mailing Address':'2 x 1 in'}},api=api,installed=['Example queue'],mailing_batch=batch,busy=False,queue_name=Mock(),copies=Mock(),required_issues=lambda:[],printer=printer,root=Mock(),logs=Path('/synthetic/logs'),print_button=Mock(),status=Mock(),results=queue.Queue())
        ui.queue_name.get.return_value='Example queue';ui.copies.get.return_value=1
        with patch('label_suite.app.messagebox.askyesno',return_value=True),patch('label_suite.app.threading.Thread',Worker),patch('label_suite.app.event'),patch.object(render,'family',return_value=image),patch.object(render,'stock_label',return_value=fitted) as fit:
            self.assertEqual(Suite.make_images(ui),[fitted]);Suite.print_labels(ui)
            self.assertEqual(len(submitted),1);self.assertEqual(submitted[0],('Example queue',[fitted],1,(2,1)))
            self.assertEqual(fit.call_count,3)
            for call in fit.call_args_list:self.assertEqual(call.args[2:],('Mailing Address','2 x 1 in'))
    def test_stock_hint_reflects_the_saved_category_size(self):
        ui=SimpleNamespace(current='Mailing Address',settings={'stocks':{'Mailing Address':'2 x 1 in'}},paper=Mock(),stock_hint=Mock())
        Suite.update_stock_hint(ui);self.assertIn('2 × 1 in',ui.stock_hint.configure.call_args.kwargs['text'])

if __name__=='__main__':unittest.main()
