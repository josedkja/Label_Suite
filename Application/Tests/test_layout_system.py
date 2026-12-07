import ctypes as C
from pathlib import Path
import sys,json
from dataclasses import replace
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite import qr,qr_layout as m
from label_suite.qr_layout_ui import InlineQR
from label_suite.windows import Pixels,scaled

class LayoutSystem(unittest.TestCase):
    def test_fitted_code_fills_box_and_preserves_quiet_zone(self):
        code=qr.generate('example.com');side=len(code.modules)+8
        for size in (2*side,2*side+1,4*side+11):
            image=m.fitted_code(code,size);self.assertEqual((image.width,image.height),(size,size))
            source=list(qr.rows_with_quiet(code))
            for y in range(side):
                for x in range(side):
                    for py in range(y*size//side,(y+1)*size//side):
                        self.assertEqual(image.bgra[(py*size+(x*size//side))*4],source[y][x])

    def test_fitted_codes_decode_at_nonmultiple_sizes(self):
        from test_qr import IndependentDecode
        IndependentDecode.setUpClass();lib=IndependentDecode.lib
        for value in ('https://example.com/layout',qr.wifi_payload('Guest','secret123')):
            result=qr.generate_payload(value);side=len(result.modules)+8
            for size in (side*3+7,side*6+3):
                image=m.fitted_code(result,size);scanner=lib.zbar_image_scanner_create();native=lib.zbar_image_create();raw=C.create_string_buffer(image.bgra[0::4])
                try:
                    lib.zbar_image_scanner_set_config(scanner,0,0,0);lib.zbar_image_scanner_set_config(scanner,64,0,1)
                    lib.zbar_image_set_format(native,int.from_bytes(b'Y800','little'));lib.zbar_image_set_size(native,size,size);lib.zbar_image_set_data(native,raw,size*size,None)
                    self.assertGreater(lib.zbar_scan_image(scanner,native),0);symbol=lib.zbar_image_first_symbol(native)
                    self.assertEqual(C.string_at(lib.zbar_symbol_get_data(symbol),lib.zbar_symbol_get_data_length(symbol)).decode(),value)
                finally:lib.zbar_image_destroy(native);lib.zbar_image_scanner_destroy(scanner)

    def test_fonts_persist_and_old_layout_loads(self):
        boxes=list(m.defaults('2 x 1 in',2));boxes[1]=replace(boxes[1],font=12)
        raw=m.dump_template('2 x 1 in',2,boxes);self.assertEqual(m.load_template(raw)[2][1].font,12)
        self.assertEqual(m.moved(boxes[1],.1,.1).font,12);self.assertEqual(m.resized(boxes[1],.9,'2 x 1 in').font,12)
        obj=json.loads(raw);obj['version']=1
        for item in obj['items']:item.pop('font')
        self.assertTrue(all(b.font==0 for b in m.load_template(json.dumps(obj).encode())[2]))
        obj['items'][1]['font']=999
        with self.assertRaises(ValueError):m.load_template(json.dumps(obj).encode())

    def test_group_move_preserves_relative_geometry_and_other_group(self):
        boxes=m.defaults('2 x 1 in',2);moved=m.group_move(boxes,'0:qr',99,-99,True)
        dx=moved[0].x-boxes[0].x;dy=moved[0].y-boxes[0].y
        for i in range(3):self.assertAlmostEqual(moved[i].x-boxes[i].x,dx);self.assertAlmostEqual(moved[i].y-boxes[i].y,dy)
        self.assertEqual(tuple(moved[3:]),boxes[3:]);self.assertTrue(all(0<=b.x<=1-b.w+.000001 and 0<=b.y<=1-b.h+.000001 for b in moved))

    def test_preview_expands_with_its_guides(self):
        image=Pixels(406,203,b'\xff'*(406*203*4),True);surface=Mock();surface.__enter__=Mock(return_value=surface);surface.__exit__=Mock()
        with patch('label_suite.windows.Surface',return_value=surface) as factory:
            scaled(None,image,812,406,upscale=True);factory.assert_called_once_with(None,812,406);surface.image.assert_called_once_with(image,0,0,812,406)
        self.assertIs(scaled(None,image,812,406),image)

    def test_undo_restores_geometry_and_typography(self):
        boxes=m.defaults('2 x 1 in');stock=Mock();stock.get.return_value='2 x 1 in';count=Mock();count.get.return_value=1
        ui=SimpleNamespace(stock=stock,count=count,layout_stock='2 x 1 in',boxes=list(boxes),history=[],suite=SimpleNamespace(busy=False,update_stock_hint=Mock()),change_count=Mock())
        InlineQR.remember(ui);ui.boxes[1]=replace(ui.boxes[1],font=14,x=0)
        InlineQR.undo(ui);self.assertEqual(tuple(ui.boxes),boxes);ui.change_count.assert_called_once_with(reset=False)
