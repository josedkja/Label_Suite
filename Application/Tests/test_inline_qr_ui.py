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
    def configure(self,**kw):pass
    def state(self,*args):pass
    def bind(self,event,callback,*args):self.bindings[event]=callback
    def add(self,page,**kw):pass
    def hide(self,page):pass
    def winfo_children(self):return self.children

class InlineConstruction(unittest.TestCase):
    def test_main_window_inputs_switch_and_two_codes_autogenerate(self):
        interp=tk.Tcl();parent=Widget();host=Widget();card=Widget()
        suite=SimpleNamespace(settings={},remember_stock=Mock(),root=interp,current='Student Device',busy=False,preview_host=host,preview_card=card,stock_hint=Widget(card),update_preview=Mock(),update_stock_hint=Mock())
        with ExitStack() as stack:
            for name in ('Frame','Label','Entry','Combobox','Notebook','Button','Radiobutton','Checkbutton','Spinbox'):
                stack.enter_context(patch('label_suite.qr_layout_ui.ttk.'+name,Widget))
            stack.enter_context(patch('label_suite.qr_layout_ui.tk.Canvas',Widget))
            stack.enter_context(patch('label_suite.qr_layout_ui.tk.PhotoImage'))
            stack.enter_context(patch('label_suite.qr_layout_ui.tk.Toplevel',side_effect=AssertionError('No designer windows allowed')))
            for name in ('StringVar','IntVar','BooleanVar'):
                original=getattr(tk,name)
                stack.enter_context(patch('label_suite.qr_layout_ui.tk.'+name,lambda _original=original,**kw:_original(master=interp,**kw)))
            editor=InlineQR(suite,parent)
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
            class Worker:
                def __init__(self,target,**kw):self.target=target
                def start(self):self.target()
            with patch('label_suite.qr_layout_ui.threading.Thread',Worker):editor.generate()
            editor.poll();self.assertFalse(editor.pending);self.assertFalse(editor.errors);self.assertEqual(len(editor.codes),2)
            self.assertEqual(editor.codes[0].url,'https://example.com');self.assertTrue(editor.codes[1].url.startswith('WIFI:'))
            if editor.job:interp.after_cancel(editor.job)

    def test_password_reveal_and_remask_do_not_change_secret(self):
        entry=Mock();shown=Mock();secret='local-only-secret'
        ui=SimpleNamespace(password_entries=[entry],password_shown=[shown],inputs=[{'password':secret}])
        shown.get.return_value=True;InlineQR.toggle_password(ui,0);entry.configure.assert_called_with(show='')
        shown.get.return_value=False;InlineQR.toggle_password(ui,0);entry.configure.assert_called_with(show='*')
        InlineQR.mask_password(ui,0);shown.set.assert_called_with(False);entry.configure.assert_called_with(show='*')
        self.assertEqual(ui.inputs[0]['password'],secret)
