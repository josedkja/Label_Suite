"""Headless designer construction and object/clipboard interaction regressions."""
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
import sys,tempfile,unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
import tkinter as tk
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite import label_designer as d,designer_files
from label_suite.label_designer_ui import LabelDesigner
from label_suite.windows import Pixels
from test_inline_qr_ui import Widget

class Control(Widget):
    def columnconfigure(self,*args,**kw):pass
    def column(self,*args,**kw):pass
    def yview(self,*args):pass
    def set(self,*args):pass
    def get_children(self):return list(getattr(self,'rows',{}))
    def insert(self,parent,index,iid,**kw):
        if not hasattr(self,'rows'):self.rows={}
        self.rows[iid]=kw
    def selection_set(self,uid):self.selected=[uid]
    def selection_remove(self,uid):self.selected=[]
    def selection(self):return getattr(self,'selected',[])
    def see(self,*args):pass
    def winfo_width(self):return 500
    def winfo_height(self):return 340
    def create_rectangle(self,*args,**kw):pass
    def create_image(self,*args,**kw):pass
    def create_text(self,*args,**kw):pass
    def delete(self,uid):
        if hasattr(self,'rows'):self.rows.pop(uid,None)

class Text:
    def __init__(self):self.value='';self.caret=0;self.modified=False;self.focus=False
    def bind(self,*args):pass
    def offset(self,index):
        if index=='1.0':return 0
        if index in ('end','end-1c'):return len(self.value)
        if index=='insert':return self.caret
        return int(index)
    def get(self,start,end):return self.value[self.offset(start):self.offset(end)]
    def delete(self,start,end):
        a,b=self.offset(start),self.offset(end);self.value=self.value[:a]+self.value[b:];self.caret=a;self.modified=True
    def insert(self,index,value):
        a=self.offset(index);self.value=self.value[:a]+value+self.value[a:];self.caret=a+len(value);self.modified=True
    def edit_modified(self,value=None):
        if value is not None:self.modified=value
        return self.modified
    def edit_reset(self):pass
    def focus_set(self):self.focus=True
    def tag_ranges(self,*args):return ()

class DesignerUI(unittest.TestCase):
    def fixture(self):
        interp=tk.Tcl();host=Control();preview=Control();hint=Control(preview);text=Text();suite=SimpleNamespace(settings={},root=Mock(),current='Student Device',busy=False,preview=None,api=Mock(),package=Path('/synthetic/app'),preview_host=host,preview_card=preview,stock_hint=hint,preview_label=Control(),card=lambda parent,title:Control(parent),text_editor=lambda parent,height:text,remember_stock=Mock(),update_stock_hint=Mock(),update_preview=Mock(),status=Mock())
        suite.root.after.return_value='timer';suite.root.winfo_id.return_value=1
        stack=ExitStack();self.addCleanup(stack.close)
        for name in ('Frame','Label','Combobox','Treeview','Spinbox','Button','Checkbutton'):stack.enter_context(patch('label_suite.label_designer_ui.ttk.'+name,Control))
        stack.enter_context(patch('label_suite.label_designer_ui.AutoScrollbar',Control));stack.enter_context(patch('label_suite.label_designer_ui.tk.Canvas',Control));stack.enter_context(patch('label_suite.label_designer_ui.alignment_icon',return_value=Mock()))
        for name in ('StringVar','BooleanVar'):
            original=getattr(tk,name);stack.enter_context(patch('label_suite.label_designer_ui.tk.'+name,lambda _original=original,**kw:_original(master=interp,**kw)))
        editor=LabelDesigner(suite,Control());return editor,suite,text
    def test_add_and_edit_independent_boxes_and_selected_properties(self):
        editor,suite,text=self.fixture();editor.add_text();first=editor.doc.selected;text.value='First';text.modified=True;editor.text_changed();editor.font.set('22');editor.bold.set(True)
        editor.add_text();second=editor.doc.selected;text.value='Second';text.modified=True;editor.text_changed();editor.font.set('9')
        self.assertEqual([(item.text,item.font,item.bold) for item in editor.doc.items],[('First',22,True),('Second',9,False)])
        # New text defaults must not inherit another box's formatting.
        self.assertNotEqual(first,second)
    def test_toolbar_paste_creates_text_but_text_editor_paste_inserts(self):
        editor,suite,text=self.fixture();suite.api.clipboard_kind.return_value='text';suite.api.paste_text.return_value='Pasted';editor.paste();self.assertEqual(len(editor.doc.items),1)
        suite.api.paste_text.return_value=' extra';self.assertEqual(editor.paste_into_text(),'break');self.assertEqual(editor.doc.current().text,'Pasted extra');self.assertEqual(len(editor.doc.items),1)
        editor.paste();self.assertEqual(len(editor.doc.items),2)
    def test_clipboard_image_is_bounded_and_added_as_an_image_object(self):
        editor,suite,text=self.fixture();suite.api.clipboard_kind.return_value='image';source=Pixels(20,10,b'\xff'*(20*10*4));suite.api.paste_image.return_value=source
        with patch('label_suite.label_designer_ui.scaled',return_value=source):editor.paste()
        self.assertEqual(editor.doc.current().kind,'image');self.assertTrue(editor.doc.current().image.monochrome);self.assertFalse(editor.properties.packed)
    def test_drag_resize_keyboard_delete_and_undo(self):
        editor,suite,text=self.fixture();editor.add_text();suite.current=d.CATEGORY;editor.origin=(0,0);editor.scale=(2,2);editor.handles={};editor.draw=Mock();item=editor.doc.current();w,h=d.STOCKS[editor.doc.stock][0]
        editor.press(SimpleNamespace(x=(item.x+.05)*w*2,y=(item.y+.05)*h*2));editor.motion(SimpleNamespace(x=(item.x+.15)*w*2,y=(item.y+.15)*h*2));editor.release();self.assertAlmostEqual(editor.doc.current().x,item.x+.10)
        moved=editor.doc.current();editor.drag=('resize',moved,0,0,'se',False);editor.motion(SimpleNamespace(x=20,y=20));editor.release();self.assertGreater(editor.doc.current().w,moved.w)
        before=editor.doc.current();editor.keyboard(SimpleNamespace(widget=editor.canvas,keysym='Left',state=1));self.assertAlmostEqual(editor.doc.current().x,before.x-10/w)
        editor.keyboard(SimpleNamespace(widget=editor.canvas,keysym='Delete',state=0));self.assertFalse(editor.doc.items);editor.undo();self.assertEqual(len(editor.doc.items),1)
    def test_stock_switch_and_saved_layout_application_preserve_objects(self):
        editor,suite,text=self.fixture();editor.add_text();item=editor.doc.current();editor.stock.set('3.4 x 2.3 in');self.assertEqual(editor.doc.stock,'3.4 x 2.3 in');self.assertEqual(editor.doc.items[0],item)
        editor.apply_layout(Path('/synthetic/Restored.json'),'4 x 6 in',[d.Item(50,'text',text='Loaded')]);self.assertEqual(editor.doc.current().text,'Loaded');self.assertEqual(editor.stock.get(),'4 x 6 in');self.assertEqual(editor.template_name,'Restored');suite.remember_stock.assert_called_with(d.CATEGORY,'4 x 6 in')
    def test_cache_does_not_accumulate_during_invalid_properties_and_drag(self):
        editor,suite,text=self.fixture();suite.current=d.CATEGORY;editor.add_text();editor.error='Invalid font'
        with patch('label_suite.label_designer_ui.design.render',return_value=Pixels(406,203,b'\xff'*(406*203*4),True)),patch('label_suite.label_designer_ui.scaled',side_effect=ValueError()):
            for i in range(10):editor.doc.update(replace(editor.doc.current(),x=.01*i));editor.draw(None)
        self.assertLessEqual(len(editor.cache),2)
    def test_save_and_load_buttons_use_the_named_layout_library(self):
        editor,suite,text=self.fixture();editor.add_text()
        with tempfile.TemporaryDirectory() as folder:
            suite.package=Path(folder)
            with patch('label_suite.label_designer_ui.simpledialog.askstring',return_value='My design'):editor.save()
            path=Path(folder)/'Layouts/Designer/My design.json';self.assertTrue(path.exists());self.assertEqual(designer_files.read(path)[1][0].kind,'text')
        with patch('label_suite.designer_library_ui.choose_design') as chooser:editor.load();chooser.assert_called_once_with(suite.root,suite.package,editor.apply_layout)

if __name__=='__main__':unittest.main()
