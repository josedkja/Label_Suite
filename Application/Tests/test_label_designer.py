"""Designer documents, native rendering contract and hostile saved data."""
from dataclasses import replace
from pathlib import Path
import base64,hashlib,json,queue,struct,sys,tempfile,unittest,zlib
import ctypes as C
from types import SimpleNamespace
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite import label_designer as d,designer_files as f,saved_layouts,updates
from label_suite.security import load_settings,save_settings
from label_suite.app import Suite
from label_suite.windows import Pixels,API,Surface,RECT
import test_updates


def picture(w=16,h=8):return Pixels(w,h,(b'\0\0\0\xff'+b'\xff'*4)*(w*h//2),True)

class Documents(unittest.TestCase):
    def test_multiple_texts_have_independent_formatting_and_geometry(self):
        doc=d.Document();first=doc.add_text('Heading');second=doc.add_text('Details')
        doc.update(replace(first,font=24,bold=True,x=.02));doc.update(replace(second,font=8,align='right',y=.6))
        self.assertEqual((doc.items[0].text,doc.items[0].font,doc.items[0].bold),('Heading',24,True));self.assertEqual((doc.items[1].text,doc.items[1].font,doc.items[1].align),('Details',8,'right'))
    def test_text_is_plain_and_bounds_are_enforced(self):
        self.assertEqual(d.plain_text('A&B\r\n=1+1\tX'),'A&B\n=1+1    X')
        for value in ('x'*4001,'x\0y','\ud800','\t'*1100):
            with self.assertRaises(ValueError):d.plain_text(value)
        for item in (d.Item(1,'script'),d.Item(True,'text'),d.Item(1,'text',font=73),d.Item(1,'text',x=float('nan')),d.Item(1,'text',x=10**400),d.Item(1,'text',text='\r')):
            with self.assertRaises(ValueError):item.validate()
    def test_limits_do_not_partially_add_objects(self):
        doc=d.Document()
        for _ in range(d.MAX_ITEMS):doc.add_text()
        before=doc.state()
        with self.assertRaises(ValueError):doc.add_text()
        self.assertEqual(doc.state(),before)
        with self.assertRaises(ValueError):d.validate('2 x 1 in',[d.Item(i+1,'text',text='x'*4000) for i in range(5)])
    def test_move_resize_and_alignment_stay_inside_each_label_format(self):
        for stock in d.STOCKS:
            item=d.Item(1,'text',x=.2,y=.2,w=.4,h=.3)
            for handle in ('n','ne','e','se','s','sw','w','nw'):
                for delta in (-100,100):
                    result=d.resized(item,handle,delta,delta,stock);d.validate(stock,[result]);self.assertGreater(result.w,0);self.assertGreater(result.h,0)
            self.assertEqual((d.moved(item,-99,99).x,d.moved(item,-99,99).y),(0,.7))
            for action in ('left','center','right','top','middle','bottom'):d.aligned(item,action).validate()
    def test_images_keep_aspect_when_added_and_formats_preserve_positions(self):
        doc=d.Document();item=doc.add_image(picture());w,h=d.STOCKS[doc.stock][0]
        self.assertAlmostEqual(item.w*w/(item.h*h),2);doc.change_stock('4 x 6 in');self.assertEqual(doc.items[0],item);self.assertEqual(doc.stock,'4 x 6 in')
    def test_undo_restores_text_geometry_layers_deleted_items_and_size(self):
        doc=d.Document();a=doc.add_text('One');b=doc.add_text('Two');doc.select(a.uid);doc.layer(True);self.assertEqual(doc.items[-1].uid,a.uid);doc.undo();self.assertEqual(doc.items[-1].uid,b.uid)
        doc.select(a.uid);doc.delete();self.assertEqual(len(doc.items),1);doc.undo();self.assertEqual(len(doc.items),2)
        doc.change_stock('4 x 6 in');doc.undo();self.assertEqual(doc.stock,'2 x 1 in')
        doc.select(a.uid);doc.update(replace(a,text='Edited'),token=(a.uid,'text'));doc.update(replace(a,text='More'),token=(a.uid,'text'));doc.undo();self.assertEqual(doc.items[0].text,'One')
    def test_history_is_bounded_and_restore_ids_do_not_collide(self):
        doc=d.Document();doc.restore('2 x 1 in',[d.Item(100,'text')]);self.assertEqual(doc.add_text().uid,101)
        for i in range(30):doc.update(replace(doc.current(),font=6+i%20))
        self.assertLessEqual(len(doc.history),20)
    def test_empty_placeholder_boxes_are_saved_but_do_not_print(self):
        doc=d.Document();doc.add_text();self.assertEqual(f.load_bytes(f.dump(doc.stock,doc.items))[1][0].text,'')

class SavedDocuments(unittest.TestCase):
    def sample(self):
        doc=d.Document('3.4 x 2.3 in');text=doc.add_text('Example label\nSecond line');doc.update(replace(text,font=20,bold=True,align='right'));doc.add_image(picture());return doc
    def test_complete_layout_roundtrip_includes_text_images_style_and_stock(self):
        doc=self.sample();stock,items=f.load_bytes(f.dump(doc.stock,doc.items));self.assertEqual(stock,doc.stock);self.assertEqual(items,tuple(doc.items))
    def test_saved_catalog_named_files_and_update_removal_retention(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)/'app';retained=Path(folder)/'retained';new=Path(folder)/'new';doc=self.sample();path=f.save(root,'Example design',doc.stock,doc.items)
            self.assertEqual(path,root/'Layouts/Designer/Example design.json');self.assertEqual(f.catalog(root),((path,doc.stock,2),));saved_layouts.preserve(root,retained);saved_layouts.preserve(retained,new)
            self.assertEqual(f.read(new/'Layouts/Designer/Example design.json'),(doc.stock,tuple(doc.items)))
    def test_designer_data_is_allowed_only_for_installed_verification(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);test_updates.Updates().source(root);doc=self.sample();f.save(root,'Saved',doc.stock,doc.items)
            with self.assertRaises(ValueError):updates.verify_application(root,'3.0.16')
            updates.verify_application(root,'3.0.16',allow_layouts=True);(root/'app.pyw').write_text('changed')
            with self.assertRaises(ValueError):updates.verify_application(root,'3.0.16',allow_layouts=True)
    def test_hostile_structure_unknown_objects_and_external_image_refs_are_rejected(self):
        raw=json.loads(f.dump('2 x 1 in',[d.Item(1,'text',text='Notes')]))
        variants=[]
        for key,value in (('stock',[]),('stock','unknown'),('objects',[{'kind':'script'}]),('images',{'https://example.com/image':'x'})):
            bad=dict(raw);bad[key]=value;variants.append(bad)
        bad=dict(raw);bad['shell']='execute';variants.append(bad)
        for obj in variants:
            with self.subTest(obj=str(obj)[:100]),self.assertRaises(ValueError):f.load_bytes(json.dumps(obj).encode())
        with self.assertRaises(ValueError):f.load_bytes(b' '* (f.MAX_FILE+1))
    def test_saved_images_validate_hash_crc_and_dimensions(self):
        doc=self.sample();raw=json.loads(f.dump(doc.stock,doc.items));key=next(iter(raw['images']));raw['images'][key]=base64.b64encode(b'not png').decode()
        with self.assertRaises(ValueError):f.load_bytes(json.dumps(raw).encode())
        data=bytearray(f.png(picture()));data[-5]^=1
        with self.assertRaises(ValueError):f.decode_png(bytes(data))
    def test_png_bomb_is_bounded_before_pixel_allocation(self):
        def chunk(kind,data):return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
        raw=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',1,1,8,0,0,0,0))+chunk(b'IDAT',zlib.compress(b'x'*2_000_000))+chunk(b'IEND',b'')
        with self.assertRaises(ValueError):f.decode_png(raw)
    def test_network_linked_and_unsafe_layout_paths_are_blocked(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);doc=self.sample()
            for name in ('../escape','CON','a/b','x:stream'):
                with self.assertRaises(ValueError):f.save(root,name,doc.stock,doc.items)
            link=root/'linked';test_updates.directory_link(link)
            with self.assertRaises(ValueError):f.save(link,'Bad',doc.stock,doc.items)
        with self.assertRaises(ValueError):f.read('https://example.com/design.json')
    def test_old_editor_settings_migrate_to_designer_without_losing_preferences(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'settings.json';old=['Visitor','Docu Cam','Student Device','Shipping Label','Mailing Address','QR Generator',d.LEGACY_CATEGORY]
            save_settings(path,{'order':old,'enabled':{d.LEGACY_CATEGORY:False},'printers':{d.LEGACY_CATEGORY:'Existing queue'},'stocks':{d.LEGACY_CATEGORY:'2 x 1 in'}});loaded=load_settings(path)
            self.assertEqual(loaded['order'],old[:-1]+[d.CATEGORY]);self.assertFalse(loaded['enabled'][d.CATEGORY]);self.assertEqual(loaded['printers'][d.CATEGORY],'Existing queue');self.assertEqual(loaded['stocks'][d.CATEGORY],'2 x 1 in')

class RenderingAndClipboard(unittest.TestCase):
    def test_render_size_layers_aspect_and_monochrome_without_guides(self):
        scenes=[]
        class Surface:
            def __init__(self,api,w,h):self.w=w;self.h=h;self.calls=[];scenes.append(self)
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def text(self,*args,**kw):self.calls.append(('text',args,kw))
            def image(self,*args):self.calls.append(('image',args))
            def pixels(self):return Pixels(self.w,self.h,b'\xff'*(self.w*self.h*4))
        for stock,((w,h),_) in d.STOCKS.items():
            with patch.object(d,'Surface',Surface):image=d.render(None,stock,[d.Item(1,'text',text='Text'),d.Item(2,'image',image=picture())])
            self.assertEqual((image.width,image.height),(w,h));self.assertTrue(image.monochrome);self.assertEqual([call[0] for call in scenes[-1].calls],['text','image']);self.assertFalse(scenes[-1].calls[0][2]['smooth']);_,x,y,iw,ih=scenes[-1].calls[1][1];self.assertAlmostEqual(iw/ih,2,delta=.03)
    def test_empty_or_overflow_print_is_blocked_but_partial_preview_is_available(self):
        surface=Mock();surface.__enter__=Mock(return_value=surface);surface.__exit__=Mock(return_value=False);surface.text.side_effect=ValueError();surface.pixels.return_value=Pixels(406,203,b'\xff'*(406*203*4))
        with patch.object(d,'Surface',return_value=surface):
            with self.assertRaisesRegex(ValueError,'Add text'):d.render(None,'2 x 1 in',[])
            with self.assertRaisesRegex(ValueError,'Text 1'):d.render(None,'2 x 1 in',[d.Item(1,'text',text='Long',auto_fit=False)])
            self.assertTrue(d.render(None,'2 x 1 in',[d.Item(1,'text',text='Long')],partial=True).monochrome)
    def test_native_alignment_and_literal_text_flags_remain_correct(self):
        draws=[];fonts=[]
        def draw(dc,text,length,pointer,flags):
            rect=C.cast(pointer,C.POINTER(RECT)).contents
            if flags&0x400:rect.right=60;rect.bottom=20
            else:draws.append((text,rect.top,flags))
            return 20
        api=SimpleNamespace(check=lambda value:value,CreateFontW=lambda *args:(fonts.append(args) or 1),SelectObject=lambda *args:1,DeleteObject=lambda *args:None,DrawTextW=draw)
        surface=object.__new__(Surface);surface.api=api;surface.dc=1
        for align,valign,top,flags in [('left','top',20,0),('center','middle',50,1),('right','bottom',80,2)]:
            Surface.text(surface,'A&B',10,20,100,80,20,align=align,valign=valign,wrap=True,smooth=False,fit=False)
            self.assertEqual(draws[-1][:2],('A&B',top));self.assertEqual(draws[-1][2]&3,flags);self.assertTrue(draws[-1][2]&0x800);self.assertEqual(fonts[-1][11],3)
    def test_windows_text_readiness_stops_on_measure_or_draw_failure(self):
        for results,message,count in (([0],'measure',1),([20,0],'render',2)):
            with self.subTest(message=message):
                api=Mock();api.DrawTextW.side_effect=results
                surface=object.__new__(Surface);surface.api=api;surface.dc=1
                with self.assertRaisesRegex(OSError,message):
                    surface.text('Sample',0,0,100,100,fit=False)
                self.assertEqual(api.DrawTextW.call_count,count)
                api.DeleteObject.assert_called_once()
                self.assertEqual(api.SelectObject.call_count,2)

    def test_clipboard_text_size_is_checked_before_lock_or_read(self):
        api=SimpleNamespace(check=lambda value:value,OpenClipboard=lambda owner:1,CloseClipboard=Mock(),IsClipboardFormatAvailable=lambda fmt:1,GetClipboardData=lambda fmt:1,GlobalSize=lambda h:1_000_000,GlobalLock=Mock())
        with patch('ctypes.string_at') as read,self.assertRaises(ValueError):API.paste_text(api)
        api.GlobalLock.assert_not_called();read.assert_not_called();api.CloseClipboard.assert_called_once()
    def test_clipboard_unicode_is_bounded_terminated_and_literal(self):
        raw='A&B\nText'.encode('utf-16-le')+b'\0\0';unlocks=[]
        api=SimpleNamespace(check=lambda value:value,OpenClipboard=lambda owner:1,CloseClipboard=lambda:1,IsClipboardFormatAvailable=lambda fmt:1,GetClipboardData=lambda fmt:1,GlobalSize=lambda h:len(raw),GlobalLock=lambda h:100,GlobalUnlock=lambda h:unlocks.append(h))
        with patch('ctypes.string_at',return_value=raw) as read:self.assertEqual(API.paste_text(api),'A&B\nText');read.assert_called_once_with(100,len(raw))
        self.assertEqual(unlocks,[1])
        with patch('ctypes.string_at',return_value=b'A\0B\0'),self.assertRaises(ValueError):API.paste_text(api)
    def test_designer_print_uses_the_selected_format_and_same_rendered_frame(self):
        image=Pixels(812,1218,b'\xff'*(812*1218*4),True);jobs=[];api=Mock();api.printers.return_value=['Queue'];printer=Mock();printer.submit.side_effect=lambda name,images,copies,paper:jobs.append((name,images,copies,paper))
        class Worker:
            def __init__(self,target,**kw):self.target=target
            def start(self):self.target()
        designer=Mock();designer.image.return_value=image;designer.stock.get.return_value='4 x 6 in'
        ui=SimpleNamespace(current=d.CATEGORY,busy=False,installed=['Queue'],settings={'stocks':{d.CATEGORY:'2 x 1 in'}},label_designer=designer,api=api,queue_name=Mock(),copies=Mock(),required_issues=lambda:[],mailing_batch=Mock(),printer=printer,root=Mock(),logs=Path('/synthetic/logs'),print_button=Mock(),status=Mock(),results=queue.Queue())
        ui.queue_name.get.return_value='Queue';ui.copies.get.return_value=2;ui.make_images=lambda all_visitors=False:Suite.make_images(ui,all_visitors)
        with patch('label_suite.app.threading.Thread',Worker),patch('label_suite.app.event'):Suite.print_labels(ui)
        self.assertEqual(jobs,[('Queue',[image],2,(4,6))]);self.assertEqual(ui.results.get_nowait(),('printed',False))

if __name__=='__main__':unittest.main()
