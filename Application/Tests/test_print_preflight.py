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
        self.assertEqual(driver.modes[1],(2,0,584,864));self.assertEqual(driver.deleted,2)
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

class LabelDriver(Driver):
    """Replacement printer: physical page, hard margins and DPI are independent."""
    def __init__(self,dpi=(203,203),portrait=False,margins=(0,0,0,0),initial=None,force_scale=None):
        self.dpi=dpi;self.portrait=portrait;self.margins=margins;self.initial=initial;self.force_scale=force_scale;self.custom=[];self.scales=[];self.calls=[]
        paper=(1,2) if portrait else (2,1)
        super().__init__(tuple(round(inches*resolution) for inches,resolution in zip(paper,dpi)))
    def GetDeviceCaps(self,dc,index):
        left,top,right,bottom=self.margins
        return {88:self.dpi[0],90:self.dpi[1],110:self.physical[0],111:self.physical[1],8:self.physical[0]-left-right,10:self.physical[1]-top-bottom,112:left,113:top}[index]
    def DocumentPropertiesW(self,owner,handle,name,out,source,flags):
        result=super().DocumentPropertiesW(owner,handle,name,out,source,flags)
        if flags:
            mode=C.cast(out,C.POINTER(DEVMODE)).contents
            if flags==2:
                mode.fields|=0x10|0x10000;mode.scale=50;mode.form='Old stock'
                if self.initial:self.physical=self.initial
            if flags==10:
                self.scales.append(mode.scale);self.custom.append((mode.fields,mode.paper,mode.width,mode.length,mode.form))
                if self.force_scale is not None:mode.scale=self.force_scale
                if mode.paper==0 and mode.fields&12==12:
                    w,h=mode.width/254,mode.length/254
                    if mode.orientation==2:w,h=h,w
                    self.physical=(round(w*self.dpi[0]),round(h*self.dpi[1]))
        return result

class TwoByOnePrinting(unittest.TestCase):
    def image(self,box=(50,25,356,178),mono=True,color=0):
        from label_suite.windows import Pixels
        raw=bytearray(b'\xff'*(406*203*4));left,top,right,bottom=box
        for y in range(top,bottom):raw[(y*406+left)*4:(y*406+right)*4]=bytes((color,color,color,255))*(right-left)
        return Pixels(406,203,bytes(raw),mono)
    def test_margins_do_not_shrink_or_off_center_the_requested_label(self):
        from label_suite.windows import PrintArea,actual_label_placement,print_fit
        area=PrintArea(406,203,378,189,20,7,203,203)
        self.assertEqual(print_fit(406,203,378,189,203,203)[2:],(378,189))
        result=actual_label_placement(self.image(),(2,1),area)
        self.assertEqual(result,(-20,-7,406,203,0,0));self.assertEqual(area.offset_x+result[0]+result[2]/2,area.physical_w/2)
    def test_actual_size_supports_203_300_600_and_asymmetric_dpi(self):
        for dx,dy in ((203,203),(300,300),(600,600),(300,600)):
            with self.subTest(dpi=(dx,dy)):
                driver=LabelDriver((dx,dy));printer=Printer(driver)
                with patch('label_suite.windows.draw_pixels') as draw:printer.submit('Brother',[self.image()],2,(2,1))
                self.assertEqual(draw.call_args.args[3:],(0,0,dx*2,dy));self.assertEqual(draw.call_count,2);self.assertEqual(driver.started,1)
                self.assertEqual(printer.debug['actual_size'],1);self.assertEqual(printer.debug['scale_percent'],100);self.assertTrue(all(scale==100 for scale in driver.scales))
    def test_asymmetric_hard_margins_are_compensated_in_native_coordinates(self):
        driver=LabelDriver((300,300),margins=(30,12,10,8));printer=Printer(driver)
        with patch('label_suite.windows.draw_pixels') as draw:printer.submit('Brother',[self.image()],1,(2,1))
        self.assertEqual(draw.call_args.args[3:],(-30,-12,600,300));self.assertEqual(printer.debug['offset_x'],30);self.assertEqual(printer.debug['printable_w'],560)
    def test_edge_content_moves_only_as_far_as_needed_without_resizing(self):
        from label_suite.windows import PrintArea,actual_label_placement
        area=PrintArea(406,203,378,189,20,7,203,203)
        self.assertEqual(actual_label_placement(self.image((4,4,100,30)),(2,1),area),(-4,-4,406,203,16,3))
    def test_nonwhite_color_content_is_not_silently_cropped(self):
        from label_suite.windows import PrintArea,actual_label_placement,LabelAreaError
        area=PrintArea(406,203,378,189,20,7,203,203)
        with self.assertRaises(LabelAreaError):actual_label_placement(self.image((0,0,406,203),False,240),(2,1),area)
    def test_content_larger_than_printable_area_is_blocked_before_start_doc(self):
        driver=LabelDriver(margins=(20,7,8,7));printer=Printer(driver)
        with patch('label_suite.windows.draw_pixels') as draw,self.assertRaises(OSError):printer.submit('Brother',[self.image((0,0,406,203))],1,(2,1))
        self.assertEqual(driver.started,0);self.assertFalse(printer.submission_started);self.assertEqual(printer.debug['code'],13);draw.assert_not_called()
        self.assertIn('actual size',printer.failure_text())
    def test_portrait_driver_rotates_then_places_the_label_at_true_size(self):
        driver=LabelDriver((300,300),portrait=True,margins=(10,20,10,10));printer=Printer(driver)
        with patch('label_suite.windows.draw_pixels') as draw:printer.submit('Brother',[self.image()],1,(2,1))
        image=draw.call_args.args[2];self.assertEqual((image.width,image.height),(203,406));self.assertEqual(draw.call_args.args[3:],(-10,-20,300,600));self.assertEqual(printer.debug['rotated'],1)
    def test_custom_stock_clears_conflicting_stock_id_and_form_name(self):
        driver=LabelDriver((300,300),initial=(1200,1800));printer=Printer(driver)
        with patch('label_suite.windows.draw_pixels') as draw:printer.submit('Brother',[self.image()],1,(2,1))
        fields,paper,width,length,form=driver.custom[-1]
        self.assertEqual((paper,width,length,form),(0,254,508,''));self.assertEqual(fields&2,0);self.assertEqual(fields&0x10000,0);self.assertEqual(fields&12,12)
        self.assertEqual(draw.call_args.args[3:],(0,0,600,300));self.assertEqual(printer.debug['custom_attempt'],1)
    def test_driver_that_rejects_100_percent_scale_cannot_print_wrong_size(self):
        driver=LabelDriver(force_scale=50);printer=Printer(driver)
        with self.assertRaises(OSError):printer.submit('Brother',[self.image()],1,(2,1))
        self.assertEqual(driver.started,0);self.assertFalse(printer.submission_started);self.assertEqual(printer.debug['code'],14)
    def test_all_pages_are_checked_before_printing_a_batch(self):
        from label_suite.render import ImageSequence
        driver=LabelDriver(margins=(20,7,8,7));printer=Printer(driver)
        images=ImageSequence((0,1),lambda index:self.image() if index==0 else self.image((0,0,406,203)))
        with self.assertRaises(OSError):printer.submit('Brother',images,1,(2,1))
        self.assertEqual(driver.started,0);self.assertEqual(printer.debug['code'],13)
    def test_invalid_driver_margins_are_not_guessed(self):
        driver=LabelDriver(margins=(-5,0,0,0));printer=Printer(driver)
        with self.assertRaises(OSError):printer.submit('Brother',[self.image()],1,(2,1))
        self.assertEqual(driver.started,0);self.assertEqual(printer.debug['code'],7)
    def test_no_job_changes_when_using_printer_default_or_another_label_size(self):
        for paper in (None,(3.4,2.3)):
            with self.subTest(paper=paper):
                driver=Driver();printer=Printer(driver)
                with patch('label_suite.windows.draw_pixels') as draw:printer.submit('Brother',[self.image()],1,paper)
                self.assertEqual(printer.debug['actual_size'],0);self.assertEqual(driver.modes,[(2,999,584,869)]);draw.assert_called_once()
    def test_extended_diagnostics_keep_only_numeric_geometry_not_label_contents(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);metrics={'actual_size':1,'source_w':406,'dest_w':600,'offset_x':12,'dest_x':-12,'scale_percent':100,'label_text':'private text','printer':'private printer'}
            event(root/'logs','print_debug',metrics=metrics);export_diagnostics(root/'logs',root/'report.json');raw=(root/'report.json').read_text()
            self.assertNotIn('private',raw);self.assertEqual(json.loads(raw)[0]['metrics'],{key:value for key,value in metrics.items() if isinstance(value,int)})
    def test_student_docucam_and_designer_share_actual_size_output(self):
        from label_suite import render,label_designer
        from test_qr_layout import FakeSurface
        class LabelSurface(FakeSurface):
            def rect(self,x,y,w,h):
                for row in range(y,y+h):self.raw[(row*self.width+x)*4:(row*self.width+x+w)*4]=b'\0\0\0\xff'*w
            def text(self,text,x,y,w,h,*args,**kw):self.rect(x+4,y+4,max(1,w-8),max(1,min(3,h-8)))
        with patch.object(render,'Surface',LabelSurface),patch.object(label_designer,'Surface',LabelSurface):
            frames=(render.device(None,'Student Device',('Sample Student','sample2033@example.com','Grade 6','123456','012')),render.device(None,'Docu Cam',('123456','Room 101')),label_designer.render(None,'2 x 1 in',[label_designer.Item(1,'text',text='Sample')]))
        for category,frame in zip(('Student Device','Docu Cam','Label Designer'),frames):
            with self.subTest(category=category):
                self.assertEqual((frame.width,frame.height),(406,203));self.assertTrue(frame.monochrome);self.assertIn(0,frame.bgra)
                driver=LabelDriver((300,300));printer=Printer(driver)
                with patch('label_suite.windows.draw_pixels') as draw:printer.submit('Brother',[frame],1,(2,1))
                self.assertEqual(draw.call_args.args[3:],(0,0,600,300));self.assertEqual(printer.debug['actual_size'],1)
    def test_driver_without_public_scale_support_does_not_receive_a_new_scale_field(self):
        class NoScale(LabelDriver):
            def __init__(self):super().__init__();self.fields_seen=[]
            def DocumentPropertiesW(self,*args):
                result=super().DocumentPropertiesW(*args)
                if args[-1]:
                    mode=C.cast(args[3],C.POINTER(DEVMODE)).contents
                    if args[-1]==2:mode.fields&=~0x10;mode.scale=0
                    if args[-1]==10:self.fields_seen.append(mode.fields)
                return result
        driver=NoScale();printer=Printer(driver)
        with patch('label_suite.windows.draw_pixels'):printer.submit('Brother',[self.image()],1,(2,1))
        self.assertTrue(driver.fields_seen);self.assertTrue(all(not fields&0x10 for fields in driver.fields_seen));self.assertEqual(driver.started,1)


class SuiteBatchExperience(unittest.TestCase):
    def test_visitor_batch_requires_total_and_cancel_does_not_start_worker(self):
        from unittest.mock import MagicMock,patch
        from label_suite import app
        s=MagicMock()
        s.busy=False;s.current='Visitor';s.installed=['Demo queue']
        s.queue_name.get.return_value='Demo queue'
        s.copies.get.return_value=3;s.required_issues.return_value=[];s.settings={}
        names=[MagicMock(),MagicMock()]
        names[0].get.return_value='Casey Example';names[1].get.return_value='Jordan Example'
        s.visitor_rows=[(None,v,None) for v in names]
        with patch.object(app.messagebox,'askyesno',return_value=False) as confirm,patch.object(app.threading,'Thread') as worker:
            app.Suite.print_labels(s)
        self.assertIn('6 labels',confirm.call_args.args[1]);self.assertIn('Demo queue',confirm.call_args.args[1])
        worker.assert_not_called()

    def test_discovery_failure_leaves_cached_defaults_and_editor_running(self):
        import queue
        from unittest.mock import MagicMock,patch
        from label_suite import app
        s=MagicMock()
        s.installed=[];s.printer_scan_callbacks=[];s.printer_scan_results=queue.Queue()
        original={'printers':{'Visitor':'queue-v1:dummy:digest'}}
        s.settings=original
        s.printer_scan_results.put((None,OSError('Offline spooler')))
        with patch.object(app,'event'):
            app.Suite.poll_printers(s)
        self.assertIs(s.settings,original)
        self.assertIn('QR export still work',s.status.configure.call_args.kwargs['text'])
