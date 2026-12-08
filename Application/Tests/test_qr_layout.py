import sys,json,struct,zlib
from pathlib import Path
from dataclasses import replace
import unittest
from unittest.mock import patch,Mock
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite import qr,qr_layout as m,mail_import
from label_suite.windows import Pixels
from label_suite.mail_batch_ui import MailingBatch
from label_suite.app import Suite

class FakeSurface:
    def __init__(self,api,w,h):self.width=w;self.height=h;self.raw=bytearray(b'\xff'*(w*h*4));self.texts=[]
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def image(self,p,x,y,w,h):
        assert (w,h)==(p.width,p.height)
        for row in range(h):self.raw[((y+row)*self.width+x)*4:((y+row)*self.width+x+w)*4]=p.bgra[row*w*4:(row+1)*w*4]
    def text(self,*args,**kwargs):self.texts.append((args,kwargs))
    def pixels(self):return Pixels(self.width,self.height,bytes(self.raw),True)

class LayoutTests(unittest.TestCase):
    def test_templates_roundtrip_geometry_only(self):
        for stock in qr.STOCKS:
            for count in (1,2):
                boxes=m.defaults(stock,count);raw=m.dump_template(stock,count,boxes)
                self.assertEqual(m.load_template(raw),(stock,count,boxes))
                self.assertEqual(set(json.loads(raw)),{'format','version','stock','count','items'})
                self.assertNotIn(b'password',raw);self.assertNotIn(b'https',raw)

    def test_untrusted_templates_rejected(self):
        obj=json.loads(m.dump_template('2 x 1 in',2,m.defaults('2 x 1 in',2)))
        for field,value in [('count',True),('stock','bad'),('items',[]) ,('url','https://example.com')]:
            bad=dict(obj);bad[field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):m.load_template(json.dumps(bad).encode())
        for value in (float('nan'),float('inf'),10**500,-.5,True):
            bad=json.loads(json.dumps(obj));bad['items'][0]['x']=value
            with self.subTest(value=str(value)[:30]),self.assertRaises(ValueError):m.load_template(json.dumps(bad).encode())
        with self.assertRaises(ValueError):m.load_template(b' '*17000)

    def test_bounds_move_resize_align(self):
        b=m.defaults('2 x 1 in',2)[0]
        for dx,dy in [(100,100),(-100,-100)]:
            moved=m.moved(b,dx,dy);self.assertGreaterEqual(min(moved.x,moved.y),0);self.assertLessEqual(moved.x+moved.w,1);self.assertLessEqual(moved.y+moved.h,1)
        centered=m.aligned(b,'center');self.assertAlmostEqual(centered.x+centered.w/2,.5)
        larger=m.resized(b,1.1,'2 x 1 in');self.assertAlmostEqual(larger.w*406,larger.h*203)
        with self.assertRaises(ValueError):m.resized(b,100,'2 x 1 in')

    def test_two_independent_codes_preserve_exact_modules(self):
        entries=((qr.generate('https://example.com/one'),'First','2026-12-07'),(qr.generate_payload(qr.wifi_payload('Guest','secret123')),'Second','2026-12-08'))
        stock='3.4 x 2.3 in';boxes=m.defaults(stock,2)
        with patch.object(m,'Surface',FakeSurface):image=m.render(None,stock,entries,boxes)
        for i,(result,_,_) in enumerate(entries):
            b=next(b for b in boxes if b.key==f'{i}:qr');x,y,w,h=m.item_rect(b,image.width,image.height);side=len(result.modules)+8;scale=min(16,min(w,h)//side);code=m.fitted_code(result,min(w,h));x+=(w-code.width)//2;y+=(h-code.height)//2
            for row in range(code.height):self.assertEqual(image.bgra[((y+row)*image.width+x)*4:((y+row)*image.width+x+code.width)*4],code.bgra[row*code.width*4:(row+1)*code.width*4])
        self.assertNotEqual(entries[0][0].url,entries[1][0].url)
        raw=m.png(image);self.assertEqual(struct.unpack('>II',raw[16:24]),(1020,690))

    def test_overlap_and_dense_code_block_print(self):
        entries=((qr.generate('example.com'),'Purpose','2026-12-07'),);boxes=list(m.defaults('2 x 1 in'))
        boxes[1]=replace(boxes[1],x=0,y=boxes[0].y)
        with self.assertRaisesRegex(ValueError,'overlap'):m.render(None,'2 x 1 in',entries,boxes)
        entries=((qr.generate('https://example.com/'+'a'*1000),'',''),)
        with self.assertRaisesRegex(ValueError,'dense'):m.render(None,'2 x 1 in',entries,m.defaults('2 x 1 in'))

    def test_automatic_mailing_import_skips_matching_dialog(self):
        table=mail_import.Table(('Candidate summary','Home address'),(('Student Example','123 Example Rd\nExampletown, FL 33333 United States'),),(2,))
        ui=SimpleNamespace(records=[],accept_records=Mock(),status=Mock(),mapping_button=Mock());ui.status.get.return_value='1 label'
        MailingBatch.mapping_dialog(ui,'local.csv',(),table)
        self.assertIs(ui.source[2],table);self.assertEqual(ui.mapping,mail_import.guess_mapping(table.headers))
        records=ui.accept_records.call_args.args[0];self.assertEqual(records[0].last_name,'Example');self.assertEqual(records[0].first_name,'Student');self.assertFalse(records[0].issues())

    def test_missing_printer_offers_picker_and_does_not_submit(self):
        ui=SimpleNamespace(installed=[],queue_name=Mock(),required_issues=lambda:['Select an installed Windows printer.'],print_button=Mock(),preview_message=Mock(),status=Mock(),busy=False,choose_printer=Mock())
        ui.queue_name.get.return_value='';Suite.offer_printer_selection(ui)
        ui.print_button.configure.assert_called_with(text='Select printer…',state='normal')
        Suite.print_labels(ui);ui.choose_printer.assert_called_once()

class PartialPreviewTests(unittest.TestCase):
    def test_partial_preview_shows_valid_code_and_still_blocks_print(self):
        entries=((qr.generate('example.com'),'First','2026-12-07'),(None,'Second','2026-12-07'))
        boxes=m.defaults('3.4 x 2.3 in',2)
        with patch.object(m,'Surface',FakeSurface):
            image=m.render(None,'3.4 x 2.3 in',entries,boxes,partial=True)
            self.assertIn(0,image.bgra)
            with self.assertRaises(ValueError):m.render(None,'3.4 x 2.3 in',entries,boxes)
    def test_partial_preview_allows_editing_overlaps_but_print_does_not(self):
        entries=((qr.generate('example.com'),'Purpose','2026-12-07'),);boxes=list(m.defaults('2 x 1 in'));boxes[1]=replace(boxes[1],x=0,y=boxes[0].y)
        with patch.object(m,'Surface',FakeSurface):
            self.assertTrue(m.render(None,'2 x 1 in',entries,boxes,partial=True))
            with self.assertRaisesRegex(ValueError,'overlap'):m.render(None,'2 x 1 in',entries,boxes)

class FreeDatePreviewTests(unittest.TestCase):
    def test_custom_date_and_purpose_both_render(self):
        surface=FakeSurface(None,406,203)
        with patch.object(m,'Surface',return_value=surface):
            m.render(None,'2 x 1 in',((qr.generate('example.com'),'Purpose','1010'),),m.defaults('2 x 1 in'))
        self.assertEqual([args[0] for args,kwargs in surface.texts],['Purpose','1010'])
    def test_invalid_caption_does_not_hide_other_caption_in_partial_preview(self):
        surface=FakeSurface(None,406,203)
        with patch.object(m,'Surface',return_value=surface):
            m.render(None,'2 x 1 in',((qr.generate('example.com'),'Purpose','bad\ndate'),),m.defaults('2 x 1 in'),partial=True)
        self.assertEqual([args[0] for args,kwargs in surface.texts],['Purpose'])
