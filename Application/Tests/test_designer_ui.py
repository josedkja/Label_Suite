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
from test_designer_autosize import MetricsSurface

class Control(Widget):
    def state(self,changes=None):
        if not hasattr(self,'_ttk_states'):self._ttk_states=set()
        for change in changes or ():
            if change.startswith('!'):self._ttk_states.discard(change[1:])
            else:self._ttk_states.add(change)
        return tuple(sorted(self._ttk_states))
    def grid_propagate(self,*args):pass
    def grid_forget(self):self.grid_options=None
    def winfo_reqwidth(self):return 100
    def winfo_reqheight(self):return 100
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
        interp=tk.Tcl();preview=Control();host=Control(preview);hint=Control(preview);text=Text();suite=SimpleNamespace(settings={},root=Mock(),current='Student Device',busy=False,preview=None,api=Mock(),package=Path('/synthetic/app'),preview_host=host,preview_header=Control(preview),preview_card=preview,stock_hint=hint,preview_label=Control(),card=lambda parent,title:Control(parent),text_editor=lambda parent,height:text,remember_stock=Mock(),apply_designer_printer=Mock(),update_stock_hint=Mock(),update_preview=Mock(),status=Mock())
        suite.root.after.return_value='timer';suite.root.winfo_id.return_value=1
        stack=ExitStack();self.addCleanup(stack.close)
        stack.enter_context(patch('label_suite.label_designer_ui.direction_icon',return_value=Mock()))
        stack.enter_context(patch('label_suite.label_designer_ui.design.Surface',MetricsSurface))
        for name in ('Frame','Label','Combobox','Treeview','Spinbox','Button','Checkbutton'):stack.enter_context(patch('label_suite.label_designer_ui.ttk.'+name,Control))
        stack.enter_context(patch('label_suite.label_designer_ui.center_icon',return_value=Mock()));stack.enter_context(patch('label_suite.label_designer_ui.AutoScrollbar',Control));stack.enter_context(patch('label_suite.label_designer_ui.tk.Canvas',Control));stack.enter_context(patch('label_suite.label_designer_ui.alignment_icon',return_value=Mock()))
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
        editor,suite,text=self.fixture();editor.add_text();text.value='Test';text.modified=True;editor.text_changed();suite.current=d.CATEGORY;editor.origin=(0,0);editor.scale=(2,2);editor.handles={};editor.draw=Mock();item=editor.doc.current();w,h=d.STOCKS[editor.doc.stock][0]
        editor.press(SimpleNamespace(x=(item.x+item.w/2)*w*2,y=(item.y+item.h/2)*h*2));editor.motion(SimpleNamespace(x=(item.x+item.w/2+.10)*w*2,y=(item.y+item.h/2+.10)*h*2));editor.release();self.assertAlmostEqual(editor.doc.current().x,item.x+.10)
        moved=editor.doc.current();editor.drag=('resize',moved,0,0,'se',False);editor.motion(SimpleNamespace(x=20,y=20));editor.release();self.assertGreater(editor.doc.current().w,moved.w)
        before=editor.doc.current();editor.keyboard(SimpleNamespace(widget=editor.canvas,keysym='Left',state=1));self.assertAlmostEqual(editor.doc.current().x,before.x-10/w)
        editor.keyboard(SimpleNamespace(widget=editor.canvas,keysym='Delete',state=0));self.assertFalse(editor.doc.items);editor.undo();self.assertEqual(len(editor.doc.items),1)
    def test_stock_switch_and_saved_layout_application_preserve_objects(self):
        editor,suite,text=self.fixture();editor.add_text();item=editor.doc.current();editor.stock.set('3.4 x 2.3 in');self.assertEqual(editor.doc.stock,'3.4 x 2.3 in');self.assertEqual((editor.doc.current().text,editor.doc.current().font,editor.doc.current().x),(item.text,item.font,item.x));self.assertNotEqual(editor.doc.current().h,item.h)
        editor.apply_layout(Path('/synthetic/Restored.json'),'4 x 6 in',[d.Item(50,'text',text='Loaded')]);self.assertEqual(editor.doc.current().text,'Loaded');self.assertEqual(editor.stock.get(),'4 x 6 in');self.assertEqual(editor.template_name,'Restored');suite.remember_stock.assert_called_with(d.CATEGORY,'4 x 6 in')
    def test_cache_does_not_accumulate_during_invalid_properties_and_drag(self):
        editor,suite,text=self.fixture();suite.current=d.CATEGORY;editor.add_text();editor.error='Invalid font'
        with patch('label_suite.label_designer_ui.design.render',return_value=Pixels(406,203,b'\xff'*(406*203*4),True)),patch('label_suite.label_designer_ui.scaled',side_effect=ValueError()):
            for i in range(10):editor.doc.update(replace(editor.doc.current(),x=.01*i));editor.draw(None)
        self.assertLessEqual(len(editor.cache),2)
    def test_save_and_load_buttons_use_the_named_layout_library(self):
        editor,suite,text=self.fixture();editor.add_text()
        with tempfile.TemporaryDirectory() as folder:
            suite.layout_root=Path(folder)
            with patch('label_suite.label_designer_ui.simpledialog.askstring',return_value='My design'):editor.save()
            path=Path(folder)/'Layouts/Designer/My design.json';self.assertTrue(path.exists());self.assertEqual(designer_files.read(path)[1][0].kind,'text')
        with patch('label_suite.designer_library_ui.choose_design') as chooser:editor.load();chooser.assert_called_once_with(suite.root,suite.layout_root,editor.apply_layout)
    def test_text_edits_format_and_size_keep_bounds_tight(self):
        editor,suite,text=self.fixture();editor.add_text();text.value='Gen9';text.modified=True;editor.text_changed();small=editor.doc.current()
        text.value='Generation 9';text.modified=True;editor.text_changed();self.assertGreater(editor.doc.current().w,small.w)
        text.value='Gen9';text.modified=True;editor.text_changed();self.assertEqual(editor.doc.current(),small)
        editor.font.set('22');larger=editor.doc.current();self.assertGreater(larger.w,small.w)
        editor.resize_factor(1.1);self.assertGreater(editor.doc.current().font,larger.font);self.assertEqual(editor.font.get(),str(editor.doc.current().font))
        editor.undo();self.assertEqual(editor.doc.current(),larger)
    def test_old_layout_load_refits_before_alignment_and_save(self):
        editor,suite,text=self.fixture();old=d.Item(20,'text',text='Gen9',w=.7,h=.6);editor.apply_layout(Path('/synthetic/Old.json'),'2 x 1 in',[old]);fitted=editor.doc.current()
        self.assertLess(fitted.w,old.w);self.assertLess(fitted.h,old.h);editor.align_object('center');self.assertAlmostEqual(editor.doc.current().x+editor.doc.current().w/2,.5)
        editor.align_object('bottom');self.assertAlmostEqual(editor.doc.current().y+editor.doc.current().h,1)
    def test_failed_stock_measurement_retains_previous_design_and_size(self):
        editor,suite,text=self.fixture();editor.add_text();before=editor.doc.state();editor.warn=Mock()
        with patch('label_suite.label_designer_ui.design.fit_content',side_effect=OSError('private system detail')):editor.stock.set('4 x 6 in')
        self.assertEqual(editor.doc.state(),before);self.assertEqual(editor.stock.get(),'2 x 1 in');editor.warn.assert_called_once();self.assertNotIn('private',str(editor.warn.call_args))
    def test_arrow_pad_positions_and_commands_and_center_button(self):
        editor,suite,text=self.fixture();editor.add_text();first=editor.doc.current();editor.add_text();second=editor.doc.current();editor.select(first.uid);editor.draw=Mock()
        def descendants(widget):return [widget]+[item for child in widget.children for item in descendants(child)]
        controls={widget.options.get('text'):widget for widget in descendants(editor.tools)}
        width,height=d.STOCKS[editor.doc.stock][0]
        for label,row,col,dx,dy in (('↑',0,1,0,-1),('←',1,0,-1,0),('●',1,1,0,0),('→',1,2,1,0),('↓',2,1,0,1)):
            button=controls[label];self.assertEqual((button.grid_options['row'],button.grid_options['column']),(row,col));self.assertIn('image',button.options)
            if label=='●':continue
            before=editor.doc.current();button.options['command']();self.assertAlmostEqual(editor.doc.current().x,before.x+dx/width);self.assertAlmostEqual(editor.doc.current().y,before.y+dy/height)
        before=editor.doc.current();controls['●'].options['command']();center=editor.doc.current();self.assertAlmostEqual(center.x+center.w/2,.5);self.assertAlmostEqual(center.y+center.h/2,.5);self.assertEqual(editor.doc.items[1],second);editor.undo();self.assertEqual(editor.doc.current(),before)
        for index,action in enumerate(('left','center','right','top','middle','bottom')):
            button=controls['Align '+action];self.assertEqual((button.grid_options['row'],button.grid_options['column']),(index//3,index%3));self.assertEqual(button.options['padding'],(6,6))
    def test_nudge_clamps_edges_and_busy_state_leaves_objects_unchanged(self):
        editor,suite,text=self.fixture();editor.add_text();editor.nudge(-99999,99999);item=editor.doc.current();self.assertEqual(item.x,0);self.assertAlmostEqual(item.y+item.h,1)
        suite.busy=True;before=editor.doc.state();editor.nudge(1,-1);editor.align_object('both');self.assertEqual(editor.doc.state(),before)
    def test_size_switch_load_and_undo_select_the_size_printer_only_when_needed(self):
        editor,suite,text=self.fixture();editor.add_text();editor.stock.set('4 x 6 in');suite.apply_designer_printer.assert_called_once();suite.apply_designer_printer.reset_mock()
        editor.undo();suite.apply_designer_printer.assert_called_once();suite.apply_designer_printer.reset_mock()
        editor.apply_layout(Path('/synthetic/Other.json'),'3.4 x 2.3 in',[d.Item(20,'text',text='Other')]);suite.apply_designer_printer.assert_called_once();suite.apply_designer_printer.reset_mock()
        editor.nudge(1,0);editor.undo();suite.apply_designer_printer.assert_not_called()
    def test_header_has_save_load_and_size_actions_stay_below_preview(self):
        editor,suite,text=self.fixture()
        def descendants(widget):return [widget]+[item for child in widget.children for item in descendants(child)]
        header=[w.options.get('text') for w in descendants(editor.layout_header) if w.options.get('text')]
        self.assertEqual(header,['Layout','Save','Load'])
        buttons={w.options.get('text'):w for w in descendants(editor.tools)}
        self.assertNotIn('Save layout…',buttons);self.assertNotIn('Load layout…',buttons)
        self.assertIs(editor.layout_header.parent,buttons['Size'].parent)
        actions=editor.control_row.groups[2];self.assertIs(buttons['Size'].parent.parent,actions)
        self.assertIs(buttons['Undo'].parent,actions);self.assertIs(buttons['Clear label'].parent,actions)
        editor.draw=Mock();editor.show(True);self.assertTrue(editor.rotate_button.packed);self.assertTrue(editor.tools.packed)
        editor.show(False);self.assertFalse(editor.rotate_button.packed);self.assertFalse(editor.tools.packed)

    def test_object_rotation_roundtrip_and_undo(self):
        editor,suite,text=self.fixture()
        editor.add_text()
        editor.add_text()
        first,second=editor.doc.items
        editor.rotate_selected(90)
        self.assertEqual(editor.doc.items[0],first)
        self.assertEqual(editor.doc.current().rotation,90)
        stock,items=designer_files.load_bytes(designer_files.dump(editor.doc.stock,editor.doc.items))
        self.assertEqual(tuple(editor.doc.items),items)
        editor.doc.undo()
        self.assertEqual(editor.doc.current(),second)

    def test_asymmetric_image_rotates_clockwise_without_changing_original(self):
        source=Pixels(2,1,bytes.fromhex('000000ffffffffff'),True)
        image=d.turned_pixels(source,90)
        self.assertEqual((image.width,image.height),(1,2))
        self.assertEqual(image.bgra,source.bgra)
        self.assertEqual(d.turned_pixels(image,270).bgra,source.bgra)

    def test_rotate_preview_changes_pointer_and_arrow_coordinates_only(self):
        editor,suite,text=self.fixture()
        editor.draw=Mock()
        editor.origin=(10,20)
        editor.scale=(2,2)
        revision=editor.doc.revision
        editor.rotate_view()
        self.assertEqual(editor.point(Mock(x=10,y=20)),(0,1))
        self.assertEqual(editor.point(Mock(x=416,y=832)),(1,0))
        self.assertEqual(editor.document_delta(1,0),(0,-1))
        editor.rotate_view()
        self.assertEqual(editor.point(Mock(x=10,y=20)),(0,0))
        self.assertEqual(editor.doc.revision,revision)

    def test_text_alignment_buttons_replace_both_dropdowns_and_keep_each_box_independent(self):
        editor,suite,text=self.fixture();editor.draw=Mock();editor.add_text();text.value='Longer line\nShort';text.modified=True;editor.text_changed();first=editor.doc.current();editor.add_text();second=editor.doc.current();editor.select(first.uid)
        def descendants(widget):return [widget]+[item for child in widget.children for item in descendants(child)]
        self.assertFalse(any(w.options.get('textvariable') is editor.align or w.options.get('textvariable') is editor.valign for w in descendants(editor.properties)))
        self.assertEqual(len(editor.text_alignment_buttons),6)
        for index,(axis,value,button) in enumerate(editor.text_alignment_buttons):
            self.assertEqual(button.options['style'],'Mode.TButton');self.assertEqual((button.grid_options['row'],button.grid_options['column']),(index//3,index%3))
            before=editor.doc.current();button.options['command']();current=editor.doc.current()
            self.assertEqual(current.align if axis=='horizontal' else current.valign,value.lower())
            self.assertEqual((current.x,current.y,current.w,current.h),(before.x,before.y,before.w,before.h));self.assertEqual(editor.doc.items[1],second)
            self.assertIn('selected',button.state());self.assertNotIn('disabled',button.state())
            self.assertEqual(sum('selected' in other.state() for other_axis,_,other in editor.text_alignment_buttons if other_axis==axis),1)
        self.assertEqual(editor.doc.current().uid,first.uid)

    def test_text_alignment_selection_undo_and_saved_layout_restore_button_states(self):
        editor,suite,text=self.fixture();editor.draw=Mock();editor.add_text();first=editor.doc.current();editor.add_text();second=editor.doc.current();editor.select(first.uid)
        editor.set_text_alignment('horizontal','Right');editor.set_text_alignment('vertical','Bottom')
        def selected():return {axis:value for axis,value,button in editor.text_alignment_buttons if 'selected' in button.state()}
        self.assertEqual(selected(),{'horizontal':'Right','vertical':'Bottom'})
        editor.undo();self.assertEqual(selected(),{'horizontal':'Left','vertical':'Middle'})
        editor.set_text_alignment('horizontal','Center');editor.set_text_alignment('vertical','Top');saved=designer_files.dump(editor.doc.stock,editor.doc.items)
        editor.select(second.uid);self.assertEqual(selected(),{'horizontal':'Left','vertical':'Middle'})
        stock,items=designer_files.load_bytes(saved);editor.apply_layout(Path('/synthetic/Saved.json'),stock,items)
        self.assertEqual(selected(),{'horizontal':'Left','vertical':'Middle'});editor.select(first.uid)
        self.assertEqual(selected(),{'horizontal':'Center','vertical':'Top'});self.assertEqual((editor.doc.current().align,editor.doc.current().valign),('center','top'))

    def test_text_alignment_rejects_invalid_drafts_and_ignores_busy_or_image_selection(self):
        editor,suite,text=self.fixture();editor.add_text();text.value='Valid';text.modified=True;editor.text_changed();before=editor.doc.current();editor.warn=Mock()
        text.value='x'*4001;text.modified=True;editor.set_text_alignment('horizontal','Right')
        self.assertEqual(editor.doc.current(),before);self.assertEqual(text.value,'Valid');editor.warn.assert_called_once()
        suite.busy=True;editor.refresh();editor.set_text_alignment('horizontal','Center');self.assertEqual(editor.doc.current(),before)
        self.assertTrue(all('disabled' in button.state() for _,_,button in editor.text_alignment_buttons))
        suite.busy=False;editor.doc.add_image(Pixels(8,4,b'\xff'*(8*4*4),True));editor.refresh(True,True);state=editor.doc.state()
        editor.set_text_alignment('vertical','Bottom');self.assertEqual(editor.doc.state(),state);self.assertTrue(all('disabled' in button.state() and 'selected' not in button.state() for _,_,button in editor.text_alignment_buttons))

    def test_text_alignment_buttons_feed_the_same_preview_and_print_renderer(self):
        from test_qr_layout import FakeSurface
        editor,suite,text=self.fixture();editor.add_text();text.value='Heading\nShort';text.modified=True;editor.text_changed()
        editor.set_text_alignment('horizontal','Right');editor.set_text_alignment('vertical','Bottom');surface=FakeSurface(None,406,203)
        with patch('label_suite.label_designer.Surface',return_value=surface):image=editor.image()
        self.assertEqual(len(surface.texts),1);self.assertEqual(surface.texts[0][0][0],'Heading\nShort');self.assertEqual(surface.texts[0][1]['align'],'right');self.assertEqual(surface.texts[0][1]['valign'],'bottom')
        self.assertEqual((image.width,image.height),(406,203));self.assertTrue(image.monochrome)

if __name__=='__main__':unittest.main()
