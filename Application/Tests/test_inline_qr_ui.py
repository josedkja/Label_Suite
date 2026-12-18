"""Headless widget construction checks; native Windows rendering needs acceptance."""
from contextlib import ExitStack
from pathlib import Path
import sys
from types import SimpleNamespace
import tkinter as tk
import unittest
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite.qr_layout_ui import InlineQR

class Widget:
    def __init__(self,parent=None,**kw):
        self.parent=parent;self.children=[];self.packed=False;self.options=kw;self.grid_options=None;self.bindings={}
        if isinstance(parent,Widget):parent.children.append(self)
    def pack(self,**kw):
        if 'before' in kw:assert kw['before'].parent is self.parent,'Invalid pack sibling'
        self.packed=True
    def pack_forget(self):self.packed=False
    def grid(self,**kw):self.grid_options=kw
    def focus_set(self):pass
    def configure(self,**kw):self.options.update(kw)
    def state(self,*args):pass
    def bind(self,event,callback,*args):self.bindings[event]=callback
    def add(self,page,**kw):pass
    def hide(self,page):pass
    def winfo_children(self):return self.children

class TextWidget(Widget):
    def __init__(self,parent=None,**kw):super().__init__(parent,**kw);self.value='';self.modified=False;self.resets=0
    def get(self,*args):return self.value
    def delete(self,*args):self.value='';self.modified=True
    def insert(self,index,value):self.value=value;self.modified=True
    def edit_modified(self,value=None):
        if value is not None:self.modified=value
        return self.modified
    def edit_reset(self):self.resets+=1

class InlineConstruction(unittest.TestCase):
    def fixture(self):
        interp=tk.Tcl();parent=Widget();host=Widget();card=Widget()
        suite=SimpleNamespace(settings={},remember_stock=Mock(),root=interp,current='Student Device',busy=False,preview_host=host,preview_card=card,stock_hint=Widget(card),update_preview=Mock(),update_stock_hint=Mock(),text_editor=lambda parent,height:TextWidget(parent,height=height))
        stack=ExitStack();self.addCleanup(stack.close)
        for name in ('Frame','Label','Entry','Combobox','Notebook','Button','Radiobutton','Checkbutton','Spinbox'):
            stack.enter_context(patch('label_suite.qr_layout_ui.ttk.'+name,Widget))
        stack.enter_context(patch('label_suite.qr_layout_ui.tk.Canvas',Widget))
        stack.enter_context(patch('label_suite.qr_layout_ui.tk.PhotoImage'))
        stack.enter_context(patch('label_suite.qr_layout_ui.tk.Toplevel',side_effect=AssertionError('No designer windows allowed')))
        for name in ('StringVar','IntVar','BooleanVar'):
            original=getattr(tk,name)
            stack.enter_context(patch('label_suite.qr_layout_ui.tk.'+name,lambda _original=original,**kw:_original(master=interp,**kw)))
        editor=InlineQR(suite,parent)
        def cancel_jobs():
            for token in interp.tk.call('after','info'):interp.after_cancel(token)
        self.addCleanup(cancel_jobs)
        return editor,suite

    def generate_now(self,editor):
        if editor.job:editor.root.after_cancel(editor.job);editor.job=None
        class Worker:
            def __init__(self,target,**kw):self.target=target
            def start(self):self.target()
        with patch('label_suite.qr_layout_ui.threading.Thread',Worker):editor.generate()
        editor.poll()

    def test_main_window_inputs_switch_and_two_codes_autogenerate(self):
        editor,suite=self.fixture()
        def descendants(widget):
            return [widget]+[item for child in widget.children for item in descendants(child)]
        controls={w.options.get('text'):w for w in descendants(editor.tools) if w.options.get('text') in ('↑','←','●','→','↓')}
        for text,position in (('↑',(0,1)),('←',(1,0)),('●',(1,1)),('→',(1,2)),('↓',(2,1))):
            self.assertEqual((controls[text].grid_options['row'],controls[text].grid_options['column']),position)
        for index,action in enumerate(('left','center','right','top','middle','bottom')):
            button=next(w for w in descendants(editor.tools) if w.options.get('text')=='Align '+action)
            self.assertEqual((button.grid_options['row'],button.grid_options['column']),(index//3,index%3));self.assertIn('image',button.options)
        self.assertIn('<KeyPress>',editor.canvas.bindings)
        web,wifi,_,password=editor.groups[0]
        self.assertTrue(web.packed);self.assertFalse(wifi.packed)
        editor.inputs[0]['kind'].set('Wi-Fi');self.assertFalse(web.packed);self.assertTrue(wifi.packed)
        editor.inputs[0]['security'].set('Open');self.assertFalse(password.packed)
        editor.inputs[0]['kind'].set('Website');self.assertTrue(web.packed);self.assertFalse(wifi.packed)
        editor.inputs[0]['url'].set('example.com');editor.count.set(2);editor.change_count()
        editor.inputs[1]['kind'].set('Wi-Fi');editor.inputs[1]['ssid'].set('Guest');editor.inputs[1]['password'].set('secret123')
        self.generate_now(editor)
        self.assertFalse(editor.pending);self.assertFalse(editor.errors);self.assertEqual(len(editor.codes),2)
        self.assertEqual(editor.codes[0].url,'https://example.com');self.assertTrue(editor.codes[1].url.startswith('WIFI:'))

    def test_password_reveal_and_remask_do_not_change_secret(self):
        entry=Mock();shown=Mock();secret='local-only-secret'
        ui=SimpleNamespace(password_entries=[entry],password_shown=[shown],inputs=[{'password':secret}])
        shown.get.return_value=True;InlineQR.toggle_password(ui,0);entry.configure.assert_called_with(show='')
        shown.get.return_value=False;InlineQR.toggle_password(ui,0);entry.configure.assert_called_with(show='*')
        InlineQR.mask_password(ui,0);shown.set.assert_called_with(False);entry.configure.assert_called_with(show='*')
        self.assertEqual(ui.inputs[0]['password'],secret)

    def test_text_type_only_shows_its_multiline_input(self):
        editor,suite=self.fixture();text=editor.text_groups[0];web,wifi,captions,_=editor.groups[0]
        type_picker=next(widget for widget in editor.pages[0].children if widget.options.get('values'))
        self.assertEqual(type_picker.options['values'],('Website','Wi-Fi','Text'))
        self.assertFalse(text.packed)
        editor.inputs[0]['kind'].set('Text');self.assertTrue(text.packed);self.assertFalse(web.packed);self.assertFalse(wifi.packed);self.assertTrue(captions.packed)
        self.assertEqual(editor.text_inputs[0].options['height'],4)
        editor.inputs[0]['kind'].set('Wi-Fi');self.assertFalse(text.packed);self.assertTrue(wifi.packed)
        editor.inputs[0]['kind'].set('Website');self.assertFalse(text.packed);self.assertFalse(wifi.packed);self.assertTrue(web.packed)

    def test_text_edit_updates_live_generation_and_preserves_whitespace(self):
        editor,suite=self.fixture();editor.inputs[0]['kind'].set('Text');editor.inputs[0]['url'].set('bad unused URL')
        value='  Equipment note\nRoom 101\tCafé  '
        widget=editor.text_inputs[0];widget.value=value;widget.modified=True;before=editor.epoch
        editor.text_changed(0);self.assertEqual(editor.inputs[0]['text'].get(),value);self.assertGreater(editor.epoch,before);self.assertTrue(editor.pending);self.assertFalse(editor.valid)
        self.generate_now(editor);self.assertFalse(editor.pending);self.assertFalse(editor.errors);self.assertEqual(editor.entries()[0][0].url,value)
        editor.inputs[0]['text'].set('Updated\nText');self.assertEqual(widget.value,'Updated\nText');self.assertIsNone(editor.entries()[0][0])
        self.generate_now(editor);self.assertEqual(editor.entries()[0][0].url,'Updated\nText')

    def test_two_independent_text_codes_and_type_switch_preserve_content(self):
        editor,suite=self.fixture();editor.set_count(2)
        for index,value in enumerate(('First text','Second text')):
            editor.inputs[index]['kind'].set('Text');editor.inputs[index]['text'].set(value)
        self.generate_now(editor);self.assertEqual([result.url for result in editor.codes],['First text','Second text'])
        editor.inputs[0]['kind'].set('Website');editor.inputs[0]['url'].set('example.com');self.generate_now(editor)
        self.assertEqual([result.url for result in editor.codes],['https://example.com','Second text'])
        editor.inputs[0]['kind'].set('Text');self.generate_now(editor);self.assertEqual(editor.codes[0].url,'First text');self.assertEqual(editor.text_inputs[0].value,'First text')
        self.assertEqual(editor.page_buttons[0].options['text'],'QR 1 · Text')

    def test_clear_erases_text_inputs_codes_and_widget_undo_buffer(self):
        editor,suite=self.fixture();editor.set_count(2)
        for index in range(2):editor.inputs[index]['kind'].set('Text');editor.inputs[index]['text'].set('Private note '+str(index))
        self.generate_now(editor);self.assertTrue(editor.entries()[0][0]);editor.clear()
        for index in range(2):
            self.assertEqual(editor.inputs[index]['text'].get(),'');self.assertEqual(editor.text_inputs[index].value,'');self.assertGreater(editor.text_inputs[index].resets,0)
            self.assertIsNone(editor.entries()[index][0])
        self.generate_now(editor);self.assertTrue(editor.errors);self.assertEqual(editor.codes,(None,None))
