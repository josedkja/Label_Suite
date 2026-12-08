"""Content-sized bounds, resize behavior, native metrics and legacy layout fitting."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
import ctypes as C
import math,sys,unittest
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite import label_designer as d,designer_files
from label_suite.windows import Pixels,Surface,RECT

class MetricsSurface:
    """Deterministic font metrics; real GDI flags and lifetime are checked separately."""
    def __init__(self,*args):pass
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def measure_text(self,text,width,pixels,bold=False):
        char=max(1,math.ceil(pixels*(.6 if bold else .5)));lines=[]
        for line in text.split('\n'):
            row=''
            for word in line.split(' '):
                candidate=row+' '+word if row else word
                if row and len(candidate)*char>width:lines.append(row);row=word
                else:row=candidate
            lines.append(row)
        return max(1,max(map(len,lines))*char),max(1,math.ceil(pixels*1.2)*len(lines))

class AutoBounds(unittest.TestCase):
    def fit(self,item,stock='2 x 1 in'):
        with patch.object(d,'Surface',MetricsSurface):return d.fit_content(None,stock,item)
    def test_short_text_contracts_box_and_longer_text_expands_it(self):
        item=d.Item(1,'text',text='Gen9');a=self.fit(item);b=self.fit(replace(a,text='Generation 9'))
        self.assertLess(a.w,item.w);self.assertLess(a.h,item.h);self.assertGreater(b.w,a.w);self.assertEqual(a.h,b.h)
        self.assertEqual(self.fit(replace(b,text='Gen9')),a)
    def test_font_bold_multiline_and_each_stock_use_current_metrics(self):
        for stock,((w,h),dpi) in d.STOCKS.items():
            a=self.fit(d.Item(1,'text',text='Test'),stock);b=self.fit(replace(a,font=22,bold=True,text='Test\nLine'),stock)
            with MetricsSurface() as surface:bw,bh=surface.measure_text(b.text,w-6,round(b.font*dpi/72),True)
            self.assertEqual(d.rect(b,stock)[2:],(bw+6,bh+6));self.assertGreater(b.h,a.h)
    def test_wrapping_keeps_box_inside_label_without_clipping(self):
        a=self.fit(d.Item(1,'text',x=.9,y=.6,w=.1,h=.1,text='Example words '*10))
        a.validate();self.assertLessEqual(a.x+a.w,1);self.assertLessEqual(a.y+a.h,1)
        self.assertEqual(self.fit(a),a)
    def test_image_bounds_follow_aspect_after_resize_and_stock_change(self):
        image=Pixels(20,10,b'\xff'*(20*10*4),True)
        for stock,((w,h),dpi) in d.STOCKS.items():
            item=self.fit(d.Item(1,'image',x=.1,y=.1,w=.7,h=.7,image=image),stock);_,_,bw,bh=d.rect(item,stock)
            self.assertAlmostEqual(bw/bh,2,delta=.03)
            self.assertEqual(self.fit(item,stock),item)
    def test_size_changes_text_font_instead_of_adding_blank_space(self):
        item=self.fit(d.Item(1,'text',text='Gen9'))
        with patch.object(d,'Surface',MetricsSurface):
            larger=d.scale_content(None,'2 x 1 in',item,1.1);smaller=d.scale_content(None,'2 x 1 in',larger,.9)
        self.assertGreater(larger.font,item.font);self.assertGreater(larger.w,item.w);self.assertLess(smaller.font,larger.font)
    def test_empty_placeholder_small_but_selectable_and_oversize_is_rejected(self):
        item=self.fit(d.Item(1,'text'));w,h=d.rect(item,'2 x 1 in')[2:];self.assertGreaterEqual(w,24);self.assertGreater(h,6);self.assertLess(item.w,.1)
        with self.assertRaisesRegex(ValueError,'Shorten'):self.fit(replace(item,text='A'*4000))
    def test_legacy_design_is_refitted_and_saved_geometry_roundtrips(self):
        old=d.Item(1,'text',text='Gen9',w=.7,h=.6);stock,items=designer_files.load_bytes(designer_files.dump('2 x 1 in',[old]));new=self.fit(items[0],stock)
        self.assertLess(new.w,old.w);self.assertLess(new.h,old.h);self.assertEqual(designer_files.load_bytes(designer_files.dump(stock,[new]))[1],(new,))
    def test_native_measurement_matches_print_font_and_flags_and_releases_font(self):
        fonts=[];draws=[];delete=Mock();select=Mock(return_value=3)
        def draw(dc,text,count,pointer,flags):
            rect=C.cast(pointer,C.POINTER(RECT)).contents;draws.append((text,rect.right,flags));rect.right=80;rect.bottom=24;return 24
        api=SimpleNamespace(check=lambda x:x,CreateFontW=lambda *args:(fonts.append(args) or 4),SelectObject=select,DeleteObject=delete,DrawTextW=draw)
        surface=object.__new__(Surface);surface.dc=1;surface.api=api
        self.assertEqual(surface.measure_text('A&B\nLine',400,39,True),(80,24));self.assertEqual(draws,[('A&B\nLine',400,0x800|0x10|0x400)]);self.assertEqual(fonts[-1][0],-39);self.assertEqual(fonts[-1][4],700);self.assertEqual(fonts[-1][11],3);delete.assert_called_once_with(4);select.assert_any_call(1,3)
        api.DrawTextW=Mock(return_value=0)
        with self.assertRaises(ValueError):surface.measure_text('Test',400)
        self.assertEqual(delete.call_count,2)

if __name__=='__main__':unittest.main()
