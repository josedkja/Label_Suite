"""Measured toolbar wrapping, compact legends and safe preview-category transitions."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
import sys,unittest
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite.app import Suite
from label_suite.ui_helpers import PreviewControls
from label_suite.qr_layout_ui import InlineQR
from test_designer_ui import Control

class Geometry(Control):
    def __init__(self,parent=None,width=688,req=(100,100)):
        super().__init__(parent);self.width=width;self.req=req;self.pack_options={};self.propagates=None
    def winfo_width(self):return self.width
    def winfo_reqwidth(self):return self.req[0]
    def winfo_reqheight(self):return self.req[1]
    def grid_propagate(self,value):self.propagates=value
    def configure(self,**kw):self.options.update(kw)
    def pack(self,**kw):
        for key in ('before','after'):
            if key in kw:
                assert kw[key].parent is self.parent,'Preview ordering must use a sibling'
                assert kw[key].packed,'Preview ordering must use a managed sibling'
        super().pack(**kw);self.pack_options=kw
    def pack_configure(self,**kw):self.pack_options.update(kw)

class PreviewGeometry(unittest.TestCase):
    def fixture(self,width=688,scale=1):
        parent=Geometry(width=width);parts=[Geometry(parent,req=(round(w*scale),round(h*scale))) for w,h in ((182,182),(190,126),(210,100))]
        row=PreviewControls(parent,*parts);return row,parent,parts
    def test_screenshot_width_keeps_all_three_groups_in_one_row(self):
        row,parent,parts=self.fixture();self.assertEqual(row.mode,'wide');self.assertEqual({part.grid_options['row'] for part in parts},{0});self.assertEqual(parent.options['height'],182);self.assertFalse(parent.propagates)
        self.assertLessEqual(sum(part.req[0] for part in parts)+24,parent.width)
    def test_small_widths_wrap_without_reserved_blank_rows_or_clipped_groups(self):
        row,parent,parts=self.fixture(420);self.assertEqual(row.mode,'wrapped');self.assertEqual([p.grid_options['row'] for p in parts],[0,0,1]);self.assertEqual(parent.options['height'],294)
        parent.width=280;row.layout();self.assertEqual(row.mode,'stacked');self.assertEqual([p.grid_options['row'] for p in parts],[0,1,2]);self.assertEqual(parent.options['height'],432)
        self.assertTrue(all(part.req[0]<=parent.width for part in parts))
    def test_widening_window_removes_extra_height_from_wrapped_state(self):
        row,parent,parts=self.fixture(420);parent.width=720;parent.bindings['<Configure>'](None)
        self.assertEqual(row.mode,'wide');self.assertEqual(parent.options['height'],182);self.assertEqual(parts[2].grid_options['row'],0);self.assertNotIn('pady',parts[2].grid_options)
    def test_dpi_sizes_and_late_font_measurements_are_rechecked(self):
        for factor in (1,1.25,1.5,2):
            row,parent,parts=self.fixture(round(688*factor),factor);self.assertEqual(row.mode,'wide');self.assertEqual(parent.options['height'],round(182*factor))
        row,parent,parts=self.fixture();parts[2].req=(320,115);parts[2].bindings['<Configure>'](None);self.assertEqual(row.mode,'wrapped');self.assertEqual(parent.options['height'],309)
        parts[2].req=(210,100);parts[2].bindings['<Configure>'](None);self.assertEqual(row.mode,'wide');self.assertEqual(parent.options['height'],182)

class PreviewCategories(unittest.TestCase):
    def fixture(self):
        card=Geometry();header=Geometry(card);host=Geometry(card);intro=Geometry(card);hint=Geometry(card);message=Geometry(card);tools=Geometry(card);label=Geometry(host);host.pack();label.pack();tools.pack()
        return SimpleNamespace(current='Label Designer',preview_header=header,preview_host=host,preview_intro=intro,stock_hint=hint,preview_message=message,preview_label=label,inline_qr=SimpleNamespace(tools=tools))
    def test_designer_legends_hide_and_other_categories_restore_them(self):
        ui=self.fixture();ui.preview_intro.pack();ui.stock_hint.pack();ui.preview_message.pack();Suite.preview_layout(ui)
        self.assertFalse(ui.preview_intro.packed);self.assertFalse(ui.stock_hint.packed);self.assertFalse(ui.preview_message.packed);self.assertEqual(ui.preview_host.pack_options['pady'],(12,0))
        ui.current='Visitor';Suite.preview_layout(ui);self.assertTrue(ui.preview_intro.packed);self.assertTrue(ui.stock_hint.packed);self.assertTrue(ui.preview_message.packed);self.assertEqual(ui.preview_host.pack_options['pady'],0)
    def test_qr_can_open_after_designer_with_no_managed_stock_hint(self):
        ui=self.fixture();Suite.preview_layout(ui);ui.current='QR Generator';ui.inline_qr.tools.pack_forget();qr=SimpleNamespace(suite=ui,canvas=Geometry(ui.preview_host),tools=ui.inline_qr.tools,draw=Mock())
        InlineQR.show(qr,True);Suite.preview_layout(ui);self.assertFalse(ui.preview_intro.packed);self.assertTrue(ui.stock_hint.packed);self.assertIs(ui.stock_hint.pack_options['after'],qr.tools);self.assertIs(qr.tools.pack_options['after'],ui.preview_host)
    def test_check_required_popup_still_explains_missing_content(self):
        ui=self.fixture();ui.busy=False;ui.root=Mock();ui.required_issues=lambda:['Add text or paste an image to print.'];Suite.preview_layout(ui)
        with patch('label_suite.app.messagebox.showwarning') as warning:Suite.check_required(ui)
        self.assertIn('Add text or paste an image',warning.call_args.args[1]);self.assertFalse(ui.preview_message.packed)

if __name__=='__main__':unittest.main()
