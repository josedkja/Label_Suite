"""Plain-text rendering, readable fitting, settings migration and fixed-paper printing."""
from contextlib import ExitStack
import ctypes as C
from pathlib import Path
import queue,sys,tempfile,unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
import tkinter as tk
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite import CATEGORIES
from label_suite.text_label import CATEGORY,TextLabel,WIDTH,HEIGHT
from label_suite.text_label_ui import TextLabelEditor
from label_suite.windows import Pixels,Surface,RECT
from label_suite.app import Suite
from label_suite.label_stock import LABEL_STOCKS,stock_name
from label_suite.security import load_settings,save_settings

class Canvas:
    def __init__(self,api,w,h):self.w=w;self.h=h;self.calls=[];self.threshold=api.threshold;api.canvases.append(self)
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def text(self,*args,**kw):
        self.calls.append((args,kw))
        if args[5]>self.threshold:raise ValueError('does not fit')
    def pixels(self):return Pixels(self.w,self.h,b'\xff'*(self.w*self.h*4))

class TextLabels(unittest.TestCase):
    def test_free_text_is_literal_and_preserves_multiline_and_unicode(self):
        value=' Room A & B\r\n=1+1\rhttps://example.com\nCafe café\tDoor'
        self.assertEqual(TextLabel(value).normalized().text,' Room A & B\n=1+1\nhttps://example.com\nCafe café   Door')
    def test_empty_oversized_and_nonprinting_input_is_rejected(self):
        for value in ('',' \n\t','x'*4001,'abc\x00def','abc\x7fdef','abc\ud800def','\t'*1100):
            with self.subTest(value=repr(value)[:50]),self.assertRaises(ValueError):TextLabel(value).normalized()
    def test_font_and_formatting_options_are_bounded(self):
        for font in (0,5,49,True,'14',14.1):
            with self.subTest(font=font),self.assertRaises(ValueError):TextLabel('Text',font=font).normalized()
        for kw in ({'align':'execute'},{'valign':'random'},{'bold':1},{'auto_fit':'yes'}):
            with self.assertRaises(ValueError):TextLabel('Text',**kw).normalized()
        self.assertEqual(TextLabel('Text',font=6).normalized().font,6);self.assertEqual(TextLabel('Text',font=48).normalized().font,48)
    def test_preview_is_fixed_two_by_one_and_pure_monochrome(self):
        api=SimpleNamespace(threshold=1000,canvases=[])
        with patch('label_suite.windows.Surface',Canvas):image=TextLabel('Storage\nRoom 101',bold=True,align='right',valign='bottom').image(api)
        self.assertEqual((image.width,image.height),(406,203));self.assertTrue(image.monochrome)
        args,kw=api.canvases[0].calls[0];self.assertEqual(args[:5],('Storage\nRoom 101',12,12,382,179));self.assertTrue(args[6]);self.assertEqual(kw,{'align':'right','wrap':True,'smooth':False,'fit':False,'valign':'bottom'})
    def test_auto_fit_shrinks_to_a_readable_size_and_manual_font_is_respected(self):
        api=SimpleNamespace(threshold=20,canvases=[])
        with patch('label_suite.windows.Surface',Canvas):TextLabel('Example',font=14).image(api)
        sizes=[args[5] for args,_ in api.canvases[0].calls];self.assertGreater(sizes[0],20);self.assertEqual(sizes[-1],20);self.assertGreaterEqual(min(sizes),17)
        api.canvases=[]
        with patch('label_suite.windows.Surface',Canvas),self.assertRaisesRegex(ValueError,'does not fit'):TextLabel('Example',font=14,auto_fit=False).image(api)
        self.assertEqual(len(api.canvases[0].calls),1)
    def test_content_that_cannot_fit_at_six_points_is_blocked(self):
        api=SimpleNamespace(threshold=0,canvases=[])
        with patch('label_suite.windows.Surface',Canvas),self.assertRaisesRegex(ValueError,'2 × 1'):TextLabel('Too much text').image(api)
        self.assertEqual(api.canvases[0].calls[-1][0][5],17)
    def test_native_text_flags_and_vertical_placement(self):
        draws=[];fonts=[]
        def draw(dc,text,length,pointer,flags):
            rect=C.cast(pointer,C.POINTER(RECT)).contents
            if flags & 0x400:rect.right=60;rect.bottom=20
            else:draws.append((text,rect.top,rect.bottom,flags))
            return 20
        api=SimpleNamespace(check=lambda value:value,CreateFontW=lambda *args:(fonts.append(args) or 1),SelectObject=lambda *args:1,DeleteObject=lambda *args:None,DrawTextW=draw)
        surface=object.__new__(Surface);surface.api=api;surface.dc=1
        for align,valign,top,flags in (('left','top',20,0),('center','middle',50,1),('right','bottom',80,2)):
            Surface.text(surface,'A&B',10,20,100,80,20,align=align,valign=valign,wrap=True,smooth=False,fit=False)
            self.assertEqual(draws[-1][:3],('A&B',top,100));self.assertEqual(draws[-1][3]&3,flags);self.assertTrue(draws[-1][3]&0x800);self.assertEqual(fonts[-1][11],3)
    def test_previous_category_order_and_defaults_survive_editor_migration(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'settings.json';old_order=list(CATEGORIES[:-1]);old_order.reverse()
            save_settings(path,{'order':old_order,'printers':{'Visitor':'Example queue'},'enabled':{'Docu Cam':False},'stocks':{CATEGORY:'4 x 6 in'}})
            loaded=load_settings(path);self.assertEqual(loaded['order'],old_order+[CATEGORY]);self.assertEqual(loaded['printers']['Visitor'],'Example queue');self.assertFalse(loaded['enabled']['Docu Cam']);self.assertTrue(loaded['enabled'][CATEGORY]);self.assertEqual(stock_name(loaded,CATEGORY),'2 x 1 in');self.assertEqual(LABEL_STOCKS[CATEGORY],('2 x 1 in',))
    def test_free_label_print_uses_its_own_queue_and_exact_two_by_one_stock(self):
        image=Pixels(WIDTH,HEIGHT,b'\xff'*(WIDTH*HEIGHT*4),True);jobs=[];api=Mock();api.printers.return_value=['Editor queue'];printer=Mock();printer.submit.side_effect=lambda queue,images,copies,paper:jobs.append((queue,images,copies,paper))
        class Worker:
            def __init__(self,target,**kw):self.target=target
            def start(self):self.target()
        ui=SimpleNamespace(current=CATEGORY,busy=False,installed=['Editor queue'],settings={'stocks':{CATEGORY:'4 x 6 in'}},text_label_editor=Mock(),api=api,queue_name=Mock(),copies=Mock(),required_issues=lambda:[],mailing_batch=Mock(),printer=printer,root=Mock(),logs=Path('/synthetic/logs'),print_button=Mock(),status=Mock(),results=queue.Queue())
        ui.queue_name.get.return_value='Editor queue';ui.copies.get.return_value=3;ui.text_label_editor.image.return_value=image;ui.make_images=lambda all_visitors=False:Suite.make_images(ui,all_visitors)
        with patch('label_suite.app.threading.Thread',Worker),patch('label_suite.app.event'):Suite.print_labels(ui)
        self.assertEqual(jobs,[('Editor queue',[image],3,(2,1))]);self.assertEqual(ui.results.get_nowait(),('printed',False))
    def test_editor_controls_feed_live_preview_without_changing_typed_text(self):
        from test_inline_qr_ui import Widget
        interp=tk.Tcl();holder=Widget();text=Mock();text.get.return_value='Free text & notes';text.edit_modified.return_value=True
        suite=SimpleNamespace(root=interp,current=CATEGORY,busy=False,api=Mock(),preview_host=Widget(),card=Mock(return_value=holder),text_editor=Mock(return_value=text),update_preview=Mock())
        with ExitStack() as stack:
            for name in ('Frame','Label','Spinbox','Button','Checkbutton'):stack.enter_context(patch('label_suite.text_label_ui.ttk.'+name,Widget))
            for name in ('StringVar','BooleanVar'):
                original=getattr(tk,name);stack.enter_context(patch('label_suite.text_label_ui.tk.'+name,lambda _original=original,**kw:_original(master=interp,**kw)))
            stack.enter_context(patch('label_suite.text_label_ui.tk.Canvas',Widget))
            editor=TextLabelEditor(suite,Widget());editor.font.set('24');editor.align.set('right');editor.valign.set('top');editor.bold.set(True);editor.text_changed()
            bitmap=Pixels(WIDTH,HEIGHT,b'\xff'*(WIDTH*HEIGHT*4),True)
            with patch('label_suite.text_label_ui.TextLabel.image',autospec=True,return_value=bitmap) as render:
                self.assertIs(editor.image(),bitmap);model=render.call_args.args[0];self.assertEqual((model.text,model.font,model.bold,model.align,model.valign),('Free text & notes',24,True,'right','top'))
            interp.after_cancel(editor.job);editor.refresh();suite.update_preview.assert_called_once()

if __name__=='__main__':unittest.main()
