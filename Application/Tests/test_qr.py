import ctypes as C
import ctypes.util
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zlib
sys.path.insert(0,str(Path(__file__).absolute().parents[1]))
from label_suite import qr,CATEGORIES
from label_suite.model import category_order,visible_categories
from label_suite.security import load_settings,save_settings,atomic_bytes,LocalPathError
from label_suite.app import Suite
from types import SimpleNamespace
from unittest.mock import Mock
import queue

class QRTests(unittest.TestCase):
    def test_wifi_payload_and_special_characters(self):
        self.assertEqual(qr.wifi_payload('Guest','password123'),'WIFI:T:WPA;S:Guest;P:password123;H:false;;')
        self.assertEqual(qr.wifi_payload(' Guest ','secret','WEP',True),'WIFI:T:WEP;S: Guest ;P:secret;H:true;;')
        self.assertEqual(qr.wifi_payload('Cafe','ignored','Open'),'WIFI:T:nopass;S:Cafe;H:false;;')
        value=qr.wifi_payload('Cafe;East','a:b,c"d\\e')
        self.assertEqual(value,'WIFI:T:WPA;S:Cafe\\;East;P:a\\:b\\,c\\"d\\\\e;H:false;;')
        self.assertEqual(qr.generate_payload(value).url,value)
    def test_wpa2_wpa3_transition_and_sae_only(self):
        self.assertEqual(qr.wifi_payload('Guest','password','WPA2/WPA3'),qr.wifi_payload('Guest','password','WPA/WPA2'))
        self.assertEqual(qr.wifi_payload('Guest','password','WPA3 (SAE)'),'WIFI:T:SAE;S:Guest;P:password;H:false;;')
        for security in ('WPA2/WPA3','WPA3 (SAE)'):
            with self.assertRaises(ValueError):qr.wifi_payload('Guest','',security)
    def test_wifi_invalid_inputs_and_utf8_limit(self):
        for args in [('', 'pass'),('x'*33,'pass'),('é'*17,'pass'),('Guest',''),('Guest','a\npass'),('Guest','pass','Enterprise')]:
            with self.subTest(args=args),self.assertRaises(ValueError):qr.wifi_payload(*args)
        self.assertIn('S:é',qr.wifi_payload('é'*16,'pass'))
    def test_wifi_credentials_not_in_settings_or_diagnostic_export(self):
        from label_suite.security import event,export_diagnostics
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory);sentinel='wifi-secret-sentinel-9382'
            value=qr.wifi_payload('Guest',sentinel)
            event(folder/'logs','print_failed',error=ValueError(value))
            export_diagnostics(folder/'logs',folder/'support.json')
            self.assertNotIn(sentinel,(folder/'support.json').read_text())
            settings={'order':list(CATEGORIES),'printers':{},'enabled':{c:True for c in CATEGORIES}}
            save_settings(folder/'settings.json',settings)
            self.assertNotIn(sentinel,(folder/'settings.json').read_text())
    def test_default_scheme_and_complete_url(self):
        self.assertEqual(qr.normalize_url(' example.com/path?q=1 '),'https://example.com/path?q=1')
        self.assertEqual(qr.normalize_url('http://example.com:8080/a#b'),'http://example.com:8080/a#b')
    def test_reject_unsafe_schemes_credentials_controls_and_bad_ports(self):
        for value in ('','file:///C:/private','javascript:alert(1)','https://user:pass@example.com','https://example.com:99999','https://example.com/a\x00b','https://example.com/a b','https://example.com\\a','https://-bad.example.com','https://example.com/\u202etest'):
            with self.subTest(value=value),self.assertRaises(ValueError):qr.normalize_url(value)
    def test_bounded_input_including_utf8(self):
        for value in ('https://example.com/'+'x'*2049,'https://example.com/'+'é'*1100):
            with self.assertRaises(ValueError):qr.generate(value)
    def test_quiet_zone_and_integer_pixel_modules(self):
        result=qr.generate('example.com');image=qr.pixels(result,3);side=len(result.modules)+8
        self.assertEqual((image.width,image.height),(side*3,side*3));self.assertTrue(image.monochrome)
        self.assertEqual(image.bgra[:image.width*12*4],b'\xff'*(image.width*12*4))
        self.assertEqual(set(image.bgra),{0,255})
    def test_lossless_png_has_valid_chunks_and_no_url_metadata(self):
        result=qr.generate('example.com');data=qr.png(result,4);self.assertTrue(data.startswith(b'\x89PNG\r\n\x1a\n'))
        offset=8;kinds=[];compressed=b''
        while offset<len(data):
            length=struct.unpack('>I',data[offset:offset+4])[0];kind=data[offset+4:offset+8];payload=data[offset+8:offset+8+length]
            crc=struct.unpack('>I',data[offset+8+length:offset+12+length])[0];self.assertEqual(crc,zlib.crc32(kind+payload)&0xffffffff)
            kinds.append(kind)
            if kind==b'IDAT':compressed+=payload
            offset+=length+12
        self.assertEqual(kinds,[b'IHDR',b'IDAT',b'IEND']);size=(len(result.modules)+8)*4
        raw=zlib.decompress(compressed);self.assertEqual(len(raw),size*(size+1));self.assertEqual(raw[:size+1],b'\0'+b'\xff'*size)
        self.assertNotIn(b'example.com',data)
    def test_thermal_label_centers_qr_on_white(self):
        image=qr.label(qr.generate('example.com'),'2 x 1 in')
        self.assertEqual((image.width,image.height),(406,203));self.assertTrue(image.monochrome)
        self.assertEqual(image.bgra[:406*4],b'\xff'*(406*4))
    def test_dense_label_blocked_but_png_export_supported(self):
        result=qr.generate('https://example.com/'+'x'*500)
        with self.assertRaises(ValueError):qr.label(result,'2 x 1 in')
        self.assertTrue(qr.png(result));self.assertTrue(qr.label(result,'4 x 6 in').monochrome)
    def test_old_order_and_disabled_state_are_preserved_with_qr_appended(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'settings.json';old=['Visitor','Mailing Address','Student Device','Docu Cam','Shipping Label']
            path.write_text(json.dumps({'order':old,'printers':{'Visitor':'Example queue'},'enabled':{'Docu Cam':False}}))
            loaded=load_settings(path);self.assertEqual(loaded['order'],old+['QR Generator','2×1 Label Editor']);self.assertEqual(loaded['printers']['Visitor'],'Example queue');self.assertFalse(loaded['enabled']['Docu Cam'])
            loaded['enabled']['QR Generator']=False;loaded['printers']['QR Generator']='QR example queue';save_settings(path,loaded)
            loaded=load_settings(path);self.assertNotIn('QR Generator',visible_categories(loaded));self.assertEqual(loaded['printers']['QR Generator'],'QR example queue')
    def test_export_remains_under_local_path_guard(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);outside=base/'real';outside.mkdir();linked=base/'linked'
            try:linked.symlink_to(outside,target_is_directory=True)
            except (OSError,NotImplementedError):self.skipTest('Symlink creation unavailable')
            with self.assertRaises(LocalPathError):atomic_bytes(linked/'qr.png',qr.png(qr.generate('example.com')))
            self.assertFalse((outside/'qr.png').exists())

    def test_capacity_boundaries_accept_valid_bounded_urls(self):
        for length in (17,18,19,30,31,32,50,51,70,71,120,250,500,1000,1500,2020):
            with self.subTest(length=length):
                result=qr.generate('https://example.com/'+('a'*length))
                self.assertTrue(result.modules)
                self.assertTrue(21<=len(result.modules)<=177)


class InlineQRController(unittest.TestCase):
    def test_independent_auto_generation_does_not_require_second_input(self):
        from label_suite.qr_layout_ui import generate_entries
        codes,errors=generate_entries([{'kind':'Website','url':'example.com'},{'kind':'Website','url':''}])
        self.assertIsNotNone(codes[0]);self.assertIsNone(codes[1]);self.assertEqual(len(errors),1);self.assertTrue(errors[0].startswith('QR 2:'))
    def test_wifi_ignores_website_and_website_ignores_wifi(self):
        from label_suite.qr_layout_ui import generate_entries
        codes,errors=generate_entries([{'kind':'Wi-Fi','url':'bad url','ssid':'Guest','password':'secret123','security':'WPA/WPA2','hidden':True},{'kind':'Website','url':'example.com','ssid':'','password':''}])
        self.assertFalse(errors);self.assertEqual(codes[0].url,qr.wifi_payload('Guest','secret123',hidden=True));self.assertEqual(codes[1].url,'https://example.com')
    def test_type_switch_hides_irrelevant_fields(self):
        from label_suite.qr_layout_ui import InlineQR
        web,wifi,captions,password=Mock(),Mock(),Mock(),Mock();kind=Mock();kind.get.return_value='Wi-Fi'
        ui=SimpleNamespace(groups=[(web,wifi,captions,password)],inputs=[{'kind':kind}],switch_security=Mock(),mask_password=Mock())
        InlineQR.switch_type(ui,0);web.pack_forget.assert_called_once();wifi.pack.assert_called_once_with(fill='x',before=captions);web.pack.assert_not_called()
        kind.get.return_value='Website';web.reset_mock();wifi.reset_mock();InlineQR.switch_type(ui,0);wifi.pack_forget.assert_called_once();web.pack.assert_called_once_with(fill='x',before=captions);wifi.pack.assert_not_called()
    def test_open_wifi_hides_password(self):
        from label_suite.qr_layout_ui import InlineQR
        password=Mock();security=Mock();security.get.return_value='Open'
        ui=SimpleNamespace(groups=[(Mock(),Mock(),Mock(),password)],inputs=[{'security':security}],mask_password=Mock())
        InlineQR.switch_security(ui,0);password.pack_forget.assert_called_once();password.pack.assert_not_called()
    def test_stale_async_result_cannot_replace_newer_input(self):
        from label_suite.qr_layout_ui import InlineQR
        results=queue.Queue();results.put((4,[],(),()))
        ui=SimpleNamespace(results=results,busy=True,epoch=5,notify=Mock(),pending=True,codes=('current',))
        InlineQR.poll(ui);self.assertEqual(ui.codes,('current',));self.assertTrue(ui.pending);ui.notify.assert_not_called()
    def test_edit_invalidates_print_immediately_and_debounces(self):
        from label_suite.qr_layout_ui import InlineQR
        ui=SimpleNamespace(epoch=1,pending=False,valid=True,export=Mock(),job='previous',root=Mock(),generate=Mock(),notify=Mock(),page_buttons=[],inputs=[])
        InlineQR.changed(ui);self.assertTrue(ui.pending);self.assertFalse(ui.valid);ui.root.after_cancel.assert_called_once_with('previous');ui.root.after.assert_called_once_with(350,ui.generate);ui.notify.assert_called_once()

class IndependentDecode(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        name=ctypes.util.find_library('zbar')
        if not name:raise unittest.SkipTest('Optional system libzbar not available; it is not bundled or required by the app.')
        cls.lib=C.CDLL(name);P=C.c_void_p;U=C.c_uint;I=C.c_int
        for name,result,args in [('zbar_image_scanner_create',P,[]),('zbar_image_scanner_destroy',None,[P]),('zbar_image_scanner_set_config',I,[P,I,I,I]),('zbar_image_create',P,[]),('zbar_image_destroy',None,[P]),('zbar_image_set_format',None,[P,C.c_ulong]),('zbar_image_set_size',None,[P,U,U]),('zbar_image_set_data',None,[P,P,C.c_ulong,P]),('zbar_scan_image',I,[P,P]),('zbar_image_first_symbol',P,[P]),('zbar_symbol_get_data',P,[P]),('zbar_symbol_get_data_length',U,[P])]:
            fn=getattr(cls.lib,name);fn.restype=result;fn.argtypes=args
    def test_generated_ascii_unicode_and_thermal_qr_decode(self):
        lib=self.lib
        for value in ('https://example.com/path?x=1','https://example.com/école?name=José','https://example.com/'+('a'*200),qr.wifi_payload('Guest;East','p:a,ss\\word'),qr.wifi_payload('Café','sécret123',hidden=True),qr.wifi_payload('Open Guest',security='Open'),qr.wifi_payload('Transition','password123','WPA2/WPA3'),qr.wifi_payload('Personal','password123','WPA3 (SAE)')):
            result=qr.generate_payload(value)
            for image in (qr.pixels(result,5),qr.label(result,'3.4 x 2.3 in')):
                with self.subTest(value=value,dimensions=(image.width,image.height)):
                    scanner=lib.zbar_image_scanner_create();native=lib.zbar_image_create();raw=C.create_string_buffer(image.bgra[0::4])
                    try:
                        lib.zbar_image_scanner_set_config(scanner,0,0,0);lib.zbar_image_scanner_set_config(scanner,64,0,1)
                        lib.zbar_image_set_format(native,int.from_bytes(b'Y800','little'));lib.zbar_image_set_size(native,image.width,image.height);lib.zbar_image_set_data(native,raw,len(image.bgra)//4,None)
                        self.assertGreater(lib.zbar_scan_image(scanner,native),0);symbol=lib.zbar_image_first_symbol(native);self.assertTrue(symbol)
                        data=C.string_at(lib.zbar_symbol_get_data(symbol),lib.zbar_symbol_get_data_length(symbol)).decode('utf-8');self.assertEqual(data,result.url)
                    finally:lib.zbar_image_destroy(native);lib.zbar_image_scanner_destroy(scanner)
