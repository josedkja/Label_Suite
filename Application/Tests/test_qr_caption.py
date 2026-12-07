import sys
from pathlib import Path
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite import qr

class CaptionTests(unittest.TestCase):
    def test_validation(self):
        self.assertEqual(qr.caption_fields(' Device return ','2026-12-07'),('Device return','2026-12-07'))
        self.assertEqual(qr.caption_fields(),('',''))
        for text in ('1010','12/07/2026','Fall semester','2026-02-30'):
            self.assertEqual(qr.caption_fields('',text),('',text))
        for title,stamp in [('x'*81,''),('line\nline',''),('a\u202eb',''),('','x'*81),('','date\nnext'),('','date\u202e')]:
            with self.subTest(title=title,stamp=stamp),self.assertRaises(ValueError):qr.caption_fields(title,stamp)

    def test_caption_does_not_change_payload_or_quiet_zone(self):
        result=qr.generate('example.com');original=result.modules
        for stock in qr.STOCKS:
            with self.subTest(stock=stock),patch.object(qr,'Surface') as surface:
                canvas=surface.return_value.__enter__.return_value
                canvas.pixels.return_value.thermal.return_value='rendered'
                self.assertEqual(qr.label(result,stock,'Device return','2026-12-07',object()),'rendered')
                canvas.text.assert_any_call('Device return',unittest.mock.ANY,unittest.mock.ANY,unittest.mock.ANY,unittest.mock.ANY,unittest.mock.ANY,True,wrap=True,smooth=False)
                image=canvas.image.call_args.args[0]
                width,height=qr.STOCKS[stock][1]
                area_w,area_h=(width//2,height) if width>height else (width,height*2//3)
                side=len(result.modules)+8;scale=min(16,(min(area_w,area_h)-16)//side)
                x=(area_w-side*scale)//2;y=(area_h-side*scale)//2
                for row in range(side*scale):
                    for col in range(side*scale):
                        expected=0 if 4*scale<=row<(side-4)*scale and 4*scale<=col<(side-4)*scale and original[row//scale-4][col//scale-4] else 255
                        self.assertEqual(image.bgra[((y+row)*width+x+col)*4],expected)
        self.assertEqual(result.modules,original)
        self.assertEqual(result.url,'https://example.com')

    def test_dense_caption_refuses_small_stock(self):
        result=qr.generate('https://example.com/'+'a'*1000)
        with self.assertRaisesRegex(ValueError,'too dense'):qr.label(result,'2 x 1 in','Purpose','2026-12-07',object())
