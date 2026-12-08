"""Pixel-accurate, bounded free-text movement independent of preview scale."""
from pathlib import Path
import sys,unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite.text_label import CATEGORY,TextLabel,WIDTH,HEIGHT,ink_bounds,clamp_offset,move_bitmap
from label_suite.text_label_ui import TextLabelEditor
from label_suite.windows import Pixels
from label_suite.app import Suite


def sample():
    raw=bytearray(b'\xff'*(WIDTH*HEIGHT*4))
    for x,y,w,h in ((100,60,20,10),(140,90,10,7)):
        for row in range(y,y+h):
            start=(row*WIDTH+x)*4;raw[start:start+w*4]=b'\0\0\0\xff'*w
    return Pixels(WIDTH,HEIGHT,bytes(raw),True)

class TextMovement(unittest.TestCase):
    def test_bounds_include_all_lines_and_empty_labels_have_no_drag_target(self):
        self.assertEqual(ink_bounds(sample()),(100,60,50,37))
        self.assertIsNone(ink_bounds(Pixels(WIDTH,HEIGHT,b'\xff'*(WIDTH*HEIGHT*4),True)))
        for image in (Pixels(1,1,b'\xff'*4,True),Pixels(WIDTH,HEIGHT,b'\xff'*(WIDTH*HEIGHT*4))):
            with self.assertRaises(ValueError):ink_bounds(image)
    def test_translation_preserves_pixels_and_leaves_original_unchanged(self):
        original=sample();before=original.bgra;result=move_bitmap(original,13,-7)
        self.assertEqual(ink_bounds(result),(113,53,50,37));self.assertEqual(original.bgra,before);self.assertTrue(result.monochrome)
        self.assertEqual(result.bgra[0::4].count(0),original.bgra[0::4].count(0))
        for y in range(60,97):
            for x in range(100,150):
                self.assertEqual(result.bgra[((y-7)*WIDTH+x+13)*4:((y-7)*WIDTH+x+13)*4+4],original.bgra[(y*WIDTH+x)*4:(y*WIDTH+x)*4+4])
    def test_extreme_drag_clamps_to_label_margins_without_losing_text(self):
        image=sample()
        for dx,dy,x,y in ((99999,-99999,344,12),(-99999,99999,12,154)):
            moved=move_bitmap(image,dx,dy);self.assertEqual(ink_bounds(moved),(x,y,50,37));self.assertEqual(len(moved.bgra),len(image.bgra));self.assertEqual(moved.bgra[0::4].count(0),image.bgra[0::4].count(0))
        full=Pixels(WIDTH,HEIGHT,b'\0\0\0\xff'*(WIDTH*HEIGHT),True)
        self.assertIs(move_bitmap(full,99999,99999),full)
    def test_invalid_offsets_and_bounds_are_rejected(self):
        for dx,dy in ((True,0),(0,.2),('1',0)):
            with self.assertRaises(ValueError):move_bitmap(sample(),dx,dy)
        for bounds in ((-1,0,5,5),(1,1,WIDTH,HEIGHT),(0,0,0,2)):
            with self.assertRaises(ValueError):clamp_offset(bounds,0,0)
        with self.assertRaises(ValueError):TextLabel('Notes',dx=False).normalized()
    def test_model_applies_the_requested_text_position_after_rendering(self):
        image=sample()
        class Surface:
            def __init__(self,*args):pass
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def text(self,*args,**kwargs):pass
            def pixels(self):return image
        with patch('label_suite.windows.Surface',Surface):result=TextLabel('Notes',dx=10,dy=15).image(None)
        self.assertEqual(ink_bounds(result),(110,75,50,37))
    def test_drag_accounts_for_preview_zoom_and_uses_initial_anchor(self):
        ui=SimpleNamespace(drag=(10,15,20,30),scale=(2,3),suite=SimpleNamespace(busy=False),set_position=Mock())
        TextLabelEditor.motion(ui,SimpleNamespace(x=24,y=24));ui.set_position.assert_called_once_with(27,33)
        TextLabelEditor.motion(ui,SimpleNamespace(x=28,y=30));ui.set_position.assert_called_with(29,35)
    def test_click_selects_the_text_only_and_resets_a_stale_drag(self):
        ui=SimpleNamespace(suite=SimpleNamespace(busy=False),hit=(20,30,100,90),drag=None,offset=(5,7),canvas=Mock())
        TextLabelEditor.press(ui,SimpleNamespace(x=40,y=50));self.assertEqual(ui.drag,(40,50,5,7));ui.canvas.focus_set.assert_called_once()
        TextLabelEditor.press(ui,SimpleNamespace(x=5,y=5));self.assertIsNone(ui.drag)
    def test_keyboard_moves_only_the_focused_preview_and_supports_shift(self):
        canvas=Mock();ui=SimpleNamespace(canvas=canvas,suite=SimpleNamespace(busy=False,current=CATEGORY),offset=(10,20),set_position=Mock())
        for key,state,position in [('Left',0,(9,20)),('Right',1,(20,20)),('Up',0,(10,19)),('Down',1,(10,30))]:
            self.assertEqual(TextLabelEditor.keyboard_move(ui,SimpleNamespace(widget=canvas,keysym=key,state=state)),'break');ui.set_position.assert_called_with(*position)
        ui.set_position.reset_mock()
        for widget,key,state in ((Mock(),'Left',0),(canvas,'Left',4),(canvas,'Right',8),(canvas,'Return',0)):
            self.assertIsNone(TextLabelEditor.keyboard_move(ui,SimpleNamespace(widget=widget,keysym=key,state=state)))
        ui.set_position.assert_not_called()
    def fixture(self):
        ui=object.__new__(TextLabelEditor);ui.suite=SimpleNamespace(api=Mock(),current=CATEGORY,busy=False,update_preview=Mock());ui.font=Mock();ui.font.get.return_value='14';ui.bold=Mock();ui.bold.get.return_value=False;ui.auto_fit=Mock();ui.auto_fit.get.return_value=True;ui.align=Mock();ui.align.get.return_value='center';ui.valign=Mock();ui.valign.get.return_value='middle';ui.text=Mock();ui.text.get.return_value='Notes';ui.offset=(0,0);ui.base_model=None;ui.base_image=None;ui.base_bounds=None
        return ui
    def test_movement_reuses_glyph_render_and_prints_the_same_position(self):
        ui=self.fixture();image=sample()
        with patch('label_suite.text_label_ui.TextLabel.image',autospec=True,return_value=image) as renderer:
            self.assertEqual(ink_bounds(ui.image()),(100,60,50,37));ui.offset=(20,10);preview=ui.image();self.assertEqual(ink_bounds(preview),(120,70,50,37))
            printing=Suite.make_images(SimpleNamespace(current=CATEGORY,text_label_editor=ui))[0]
            self.assertEqual(printing.bgra,preview.bgra);self.assertEqual(renderer.call_count,1)
            ui.text.get.return_value='New text';ui.image();self.assertEqual(renderer.call_count,2)
    def test_position_updates_are_clamped_before_preview_and_reset_centers(self):
        ui=self.fixture();ui.image=Mock(return_value=sample());ui.base_bounds=(100,60,50,37)
        ui.set_position(9999,-9999);self.assertEqual(ui.offset,(244,-48));ui.suite.update_preview.assert_called_once()
        ui.drag=(1,2,3,4);ui.changed=Mock();ui.reset_position();self.assertEqual(ui.offset,(0,0));self.assertIsNone(ui.drag);ui.align.set.assert_called_with('center');ui.valign.set.assert_called_with('middle')
        ui.offset=(10,10);ui.set_alignment(ui.align,'left');self.assertEqual(ui.offset,(0,0));ui.align.set.assert_called_with('left')
    def test_preview_guide_uses_rendered_scale_and_never_changes_print_pixels(self):
        ui=self.fixture();ui.canvas=Mock();ui.canvas.winfo_width.return_value=836;ui.canvas.winfo_height.return_value=430;image=sample();before=image.bgra
        rendered=Pixels(812,406,b'\xff'*(812*406*4),True)
        with patch('label_suite.text_label_ui.scaled',return_value=rendered),patch('label_suite.text_label_ui.tk.PhotoImage'):
            ui.draw(image)
        self.assertEqual(ui.scale,(2,2));self.assertEqual(ui.hit,(208,128,316,210));self.assertEqual(image.bgra,before)
        ui.drag=(1,2,3,4);ui.draw(None);self.assertIsNone(ui.hit);self.assertIsNone(ui.drag)

if __name__=='__main__':unittest.main()
