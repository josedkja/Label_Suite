import ctypes as C
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite.windows import Printer,DEVMODE,Pixels,rotate_clockwise
from label_suite.security import event,export_diagnostics

class Driver:
    def __init__(self,physical=(1026,690),reject=False):
        self.physical=physical;self.reject=reject;self.modes=[];self.started=0;self.deleted=0;self.closed=0
    def printers(self):return ['Brother']
    def check(self,result):
        if not result:raise OSError(5,'test error')
        return result
    def OpenPrinterW(self,*args):return 1
    def ClosePrinter(self,*args):self.closed+=1;return 1
    def DocumentPropertiesW(self,owner,handle,name,out,source,flags):
        if flags==0:return C.sizeof(DEVMODE)+16
        mode=C.cast(out,C.POINTER(DEVMODE)).contents
        if flags==2:
            mode.size=C.sizeof(DEVMODE);mode.extra=16;mode.orientation=2;mode.paper=999;mode.width=584;mode.length=869
        if flags==10:
            self.modes.append((mode.orientation,mode.paper,mode.width,mode.length))
            if self.reject:return -1
        return 1
    def CreateDCW(self,*args):return 1
    def DeleteDC(self,*args):self.deleted+=1
    def GetDeviceCaps(self,dc,index):return {88:300,90:300,110:self.physical[0],111:self.physical[1],8:self.physical[0],10:self.physical[1]}[index]
    def StartDocW(self,*args):self.started+=1;return 1
    def StartPage(self,*args):return 1
    def EndPage(self,*args):return 1
    def EndDoc(self,*args):return 1
    def AbortDoc(self,*args):return 1

class Preflight(unittest.TestCase):
    def image(self):return Pixels(3,2,b'\xff'*24,True)
    def test_brother_landscape_preserves_stock_and_orientation(self):
        driver=Driver();printer=Printer(driver)
        with patch('label_suite.windows.draw_pixels') as draw:
            printer.submit('Brother',[self.image()],1,(3.4,2.3))
        self.assertEqual(driver.modes,[(2,999,584,869)])
        self.assertEqual(driver.started,1);self.assertEqual(printer.debug['custom_attempt'],0)
        self.assertEqual(printer.debug['actual_w'],342);self.assertEqual(printer.debug['rotated'],0)
        self.assertEqual(driver.closed,1);self.assertEqual(driver.deleted,1);draw.assert_called_once()
    def test_portrait_stock_rotates_label_without_rewriting_driver(self):
        driver=Driver((690,1026));printer=Printer(driver)
        with patch('label_suite.windows.draw_pixels') as draw:printer.submit('Brother',[self.image()],1,(3.4,2.3))
        printed=draw.call_args.args[2]
        self.assertEqual((printed.width,printed.height),(2,3));self.assertEqual(printer.debug['rotated'],1)
        self.assertEqual(driver.modes[0][1],999)
    def test_saved_mismatch_does_not_submit_or_override_stock(self):
        driver=Driver((1200,1800));printer=Printer(driver)
        buf=C.create_string_buffer(C.sizeof(DEVMODE)+16);driver.DocumentPropertiesW(None,None,'Brother',buf,None,2);printer.saved['Brother']=buf.raw
        with self.assertRaises(OSError):printer.submit('Brother',[self.image()],1,(3.4,2.3))
        self.assertEqual(driver.started,0);self.assertFalse(printer.submission_started)
        self.assertEqual(printer.debug['code'],8);self.assertIn('driver reports 4.00 x 6.00',printer.failure_text())
        self.assertEqual(driver.deleted,1)
    def test_unsaved_mismatch_tries_custom_then_blocks_wrong_paper(self):
        driver=Driver((1200,1800));printer=Printer(driver)
        with self.assertRaises(OSError):printer.submit('Brother',[self.image()],1,(3.4,2.3))
        self.assertEqual(printer.debug['custom_attempt'],1);self.assertEqual(driver.started,0)
        self.assertEqual(driver.modes[1],(2,256,584,864));self.assertEqual(driver.deleted,2)
    def test_driver_rejection_has_specific_safe_reason(self):
        driver=Driver(reject=True);printer=Printer(driver)
        with self.assertRaises(OSError):printer.submit('Brother',[self.image()],1,(3.4,2.3))
        self.assertEqual(printer.debug['code'],5);self.assertIn('Driver rejected settings',printer.failure_text());self.assertEqual(driver.started,0)
    def test_rotation_preserves_pixels_and_monochrome(self):
        image=Pixels(2,1,bytes([1,2,3,4,5,6,7,8]),True);rot=rotate_clockwise(image)
        self.assertEqual((rot.width,rot.height),(1,2));self.assertEqual(rot.bgra,image.bgra);self.assertTrue(rot.monochrome)
    def test_diagnostics_export_only_numeric_allowlisted_metrics(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);event(root/'logs','print_debug',metrics={'stage':5,'actual_w':342,'password':'SECRET','expected_w':'SECRET','printer':'SECRET'})
            export_diagnostics(root/'logs',root/'export.json')
            data=(root/'export.json').read_text();self.assertNotIn('SECRET',data)
            self.assertEqual(json.loads(data)[0]['metrics'],{'stage':5,'actual_w':342})

    def test_sized_lazy_batch_rotates_one_page_at_a_time(self):
        from label_suite.render import ImageSequence
        driver=Driver((690,1026));printer=Printer(driver);calls=[]
        pages=ImageSequence((1,2,3),lambda value:(calls.append(value) or self.image()))
        with patch('label_suite.windows.draw_pixels') as draw:printer.submit('Brother',pages,1,(3.4,2.3))
        self.assertEqual(calls,[1,2,3]);self.assertEqual(draw.call_count,3);self.assertEqual(printer.debug['pages'],3);self.assertEqual(printer.debug['rotated'],1)
