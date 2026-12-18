"""Documented Windows APIs via ctypes. No shell printing or PowerShell."""
import ctypes as C
from ctypes import wintypes as W
import os
import struct
from dataclasses import dataclass
from pathlib import Path
from .security import local

MAX_PIXELS=40_000_000

class WindowsError(OSError):
    pass

class RECT(C.Structure):
    _fields_=[('left',C.c_long),('top',C.c_long),('right',C.c_long),('bottom',C.c_long)]

class BITMAPINFOHEADER(C.Structure):
    _fields_=[('size',W.DWORD),('width',C.c_long),('height',C.c_long),('planes',W.WORD),('bits',W.WORD),('compression',W.DWORD),('image_size',W.DWORD),('xppm',C.c_long),('yppm',C.c_long),('used',W.DWORD),('important',W.DWORD)]

class BITMAPINFO(C.Structure):
    _fields_=[('header',BITMAPINFOHEADER),('colors',W.DWORD*3)]

class PRINTER_INFO_4(C.Structure):
    _fields_=[('name',W.LPWSTR),('server',W.LPWSTR),('attributes',W.DWORD)]

class DOCINFO(C.Structure):
    _fields_=[('size',C.c_int),('name',W.LPCWSTR),('output',W.LPCWSTR),('datatype',W.LPCWSTR),('type',W.DWORD)]

class DEVMODE(C.Structure):
    _fields_=[('device',W.WCHAR*32),('spec',W.WORD),('driver',W.WORD),('size',W.WORD),('extra',W.WORD),('fields',W.DWORD),('orientation',C.c_short),('paper',C.c_short),('length',C.c_short),('width',C.c_short),('scale',C.c_short),('copies',C.c_short),('source',C.c_short),('quality',C.c_short),('color',C.c_short),('duplex',C.c_short),('yres',C.c_short),('tt',C.c_short),('collate',C.c_short),('form',W.WCHAR*32),('logpixels',W.WORD),('bits',W.DWORD),('pixelsx',W.DWORD),('pixelsy',W.DWORD),('flags',W.DWORD),('frequency',W.DWORD),('icm',W.DWORD),('intent',W.DWORD),('media',W.DWORD),('dither',W.DWORD),('reserved1',W.DWORD),('reserved2',W.DWORD),('panningx',W.DWORD),('panningy',W.DWORD)]

class BitmapData(C.Structure):
    _fields_=[('width',C.c_uint),('height',C.c_uint),('stride',C.c_int),('format',C.c_int),('scan',C.c_void_p),('reserved',C.c_size_t)]

@dataclass
class Pixels:
    width:int
    height:int
    bgra:bytes
    monochrome:bool=False

    def __post_init__(self):
        if not 0 < self.width*self.height <= MAX_PIXELS or self.width<=0 or self.height<=0 or len(self.bgra)!=self.width*self.height*4:
            raise ValueError('Image exceeds the 40 megapixel limit or is invalid.')

    def thermal(self):
        """Pure black/white pixels avoid gray-edge halftoning on thermal drivers."""
        out=bytearray(len(self.bgra))
        for i in range(0,len(out),4):
            b,g,r,_=self.bgra[i:i+4]
            value=255 if (299*r+587*g+114*b)>=128000 else 0
            out[i:i+4]=bytes((value,value,value,255))
        return Pixels(self.width,self.height,bytes(out),True)

    def ppm(self):
        raw=self.bgra
        rgb=bytearray(self.width*self.height*3)
        rgb[0::3]=raw[2::4];rgb[1::3]=raw[1::4];rgb[2::3]=raw[0::4]
        return f'P6\n{self.width} {self.height}\n255\n'.encode()+rgb

    def rotate(self):
        dst=bytearray(len(self.bgra));w,h=self.width,self.height
        for x in range(w):
            for channel in range(4):
                dst[x*h*4+channel:(x+1)*h*4+channel:4]=self.bgra[x*4+channel::w*4][::-1]
        return Pixels(h,w,bytes(dst))

class API:
    def __init__(self):
        if os.name!='nt':raise WindowsError('Windows is required for native rendering and printing.')
        self.libs={n:C.WinDLL(n,use_last_error=True) for n in ('kernel32','gdi32','user32','winspool.drv','gdiplus','shell32','ole32')}
        self._declare()
        class Startup(C.Structure):
            _fields_=[('version',W.UINT),('callback',C.c_void_p),('no_thread',W.BOOL),('no_codecs',W.BOOL)]
        self.token=C.c_size_t()
        self.status(self.GdiplusStartup(C.byref(self.token),C.byref(Startup(1,None,False,False)),None))

    def fn(self,lib,name,result,args):
        f=getattr(self.libs[lib],name);f.restype=result;f.argtypes=args;setattr(self,name,f)

    def _declare(self):
        P=C.c_void_p;I=C.c_int;D=W.DWORD;S=W.LPCWSTR
        declarations=[
            ('kernel32','CreateMutexW',P,[P,W.BOOL,S]),('kernel32','WaitForSingleObject',D,[P,D]),('kernel32','ReleaseMutex',W.BOOL,[P]),('kernel32','CloseHandle',W.BOOL,[P]),
            ('kernel32','CreateEventW',P,[P,W.BOOL,W.BOOL,S]),('kernel32','SetEvent',W.BOOL,[P]),('kernel32','GlobalLock',P,[P]),('kernel32','GlobalUnlock',W.BOOL,[P]),('kernel32','GlobalSize',C.c_size_t,[P]),
            ('kernel32','GetSystemDirectoryW',W.UINT,[W.LPWSTR,W.UINT]),
            ('gdi32','CreateCompatibleDC',P,[P]),('gdi32','DeleteDC',W.BOOL,[P]),('gdi32','CreateDIBSection',P,[P,C.POINTER(BITMAPINFO),W.UINT,C.POINTER(P),P,D]),('gdi32','SelectObject',P,[P,P]),('gdi32','DeleteObject',W.BOOL,[P]),
            ('gdi32','CreateFontW',P,[I,I,I,I,I,D,D,D,D,D,D,D,D,S]),('gdi32','SetTextColor',D,[P,D]),('gdi32','SetBkMode',I,[P,I]),('gdi32','CreateSolidBrush',P,[D]),
            ('user32','FillRect',I,[P,C.POINTER(RECT),P]),('user32','DrawTextW',I,[P,S,I,C.POINTER(RECT),W.UINT]),
            ('gdi32','StretchDIBits',I,[P,I,I,I,I,I,I,I,I,P,C.POINTER(BITMAPINFO),W.UINT,D]),('gdi32','SetStretchBltMode',I,[P,I]),
            ('gdi32','CreateDCW',P,[S,S,S,P]),('gdi32','GetDeviceCaps',I,[P,I]),('gdi32','StartDocW',I,[P,C.POINTER(DOCINFO)]),('gdi32','EndDoc',I,[P]),('gdi32','AbortDoc',I,[P]),('gdi32','StartPage',I,[P]),('gdi32','EndPage',I,[P]),
            ('winspool.drv','EnumPrintersW',W.BOOL,[D,S,D,P,D,C.POINTER(D),C.POINTER(D)]),('winspool.drv','OpenPrinterW',W.BOOL,[S,C.POINTER(P),P]),('winspool.drv','ClosePrinter',W.BOOL,[P]),('winspool.drv','DocumentPropertiesW',C.c_long,[P,P,S,P,P,D]),
            ('user32','OpenClipboard',W.BOOL,[P]),('user32','CloseClipboard',W.BOOL,[]),('user32','IsClipboardFormatAvailable',W.BOOL,[W.UINT]),('user32','GetClipboardData',P,[W.UINT]),
            ('gdiplus','GdiplusStartup',I,[C.POINTER(C.c_size_t),P,P]),('gdiplus','GdiplusShutdown',None,[C.c_size_t]),('gdiplus','GdipLoadImageFromFile',I,[S,C.POINTER(P)]),('gdiplus','GdipDisposeImage',I,[P]),('gdiplus','GdipGetImageWidth',I,[P,C.POINTER(W.UINT)]),('gdiplus','GdipGetImageHeight',I,[P,C.POINTER(W.UINT)]),
            ('gdiplus','GdipBitmapLockBits',I,[P,C.POINTER(RECT),W.UINT,I,C.POINTER(BitmapData)]),('gdiplus','GdipBitmapUnlockBits',I,[P,C.POINTER(BitmapData)]),
        ]
        for d in declarations:self.fn(*d)

    @staticmethod
    def status(code):
        if code:raise WindowsError('Native image operation failed.')

    @staticmethod
    def check(value):
        if not value:raise C.WinError(C.get_last_error())
        return value

    def printers(self):
        needed=W.DWORD();count=W.DWORD()
        ok=self.EnumPrintersW(6,None,4,None,0,C.byref(needed),C.byref(count))
        if not needed.value:
            self.check(ok)
            return []
        if needed.value>16*1024*1024:raise WindowsError('Printer enumeration is too large.')
        buf=C.create_string_buffer(needed.value)
        self.check(self.EnumPrintersW(6,None,4,buf,len(buf),C.byref(needed),C.byref(count)))
        rows=C.cast(buf,C.POINTER(PRINTER_INFO_4))
        return sorted({rows[i].name for i in range(count.value) if rows[i].name},key=str.casefold)

    def load_image(self,path):
        path=local(path)
        if path.suffix.lower() not in ('.png','.jpg','.jpeg','.bmp','.gif') or path.stat().st_size>25*1024*1024:
            raise ValueError('Use a PNG, JPG, BMP or GIF under 25 MB.')
        img=C.c_void_p();self.status(self.GdipLoadImageFromFile(str(path),C.byref(img)))
        try:
            w=W.UINT();h=W.UINT();self.status(self.GdipGetImageWidth(img,C.byref(w)));self.status(self.GdipGetImageHeight(img,C.byref(h)))
            if not 0<w.value*h.value<=MAX_PIXELS:raise ValueError('Image exceeds 40 megapixels.')
            rect=RECT(0,0,w.value,h.value);data=BitmapData()
            self.status(self.GdipBitmapLockBits(img,C.byref(rect),1,2498570,C.byref(data)))
            try:
                rows=[]
                for y in range(h.value):
                    row=bytearray(C.string_at(data.scan+y*data.stride,w.value*4))
                    # Composite alpha onto white, rather than exposing transparent pixels as black.
                    for x in range(0,len(row),4):
                        a=row[x+3]
                        if a!=255:
                            for k in range(3):row[x+k]=(row[x+k]*a+255*(255-a))//255
                        row[x+3]=255
                    rows.append(row)
                return Pixels(w.value,h.value,b''.join(rows))
            finally:self.GdipBitmapUnlockBits(img,C.byref(data))
        finally:self.GdipDisposeImage(img)

    def clipboard_kind(self,owner=0):
        self.check(self.OpenClipboard(owner))
        try:
            if self.IsClipboardFormatAvailable(8):return 'image'
            if self.IsClipboardFormatAvailable(13):return 'text'
            return None
        finally:self.CloseClipboard()

    def paste_text(self,owner=0,limit=4000):
        self.check(self.OpenClipboard(owner))
        try:
            if not self.IsClipboardFormatAvailable(13):raise ValueError('The clipboard does not contain plain text.')
            handle=self.check(self.GetClipboardData(13));size=self.GlobalSize(handle)
            if size<2 or size>limit*4+2 or size%2:raise ValueError('Clipboard text exceeds the text-box limit or is invalid.')
            pointer=self.check(self.GlobalLock(handle))
            try:
                raw=C.string_at(pointer,size);end=next((i for i in range(0,size,2) if raw[i:i+2]==b'\0\0'),None)
                if end is None:raise ValueError('Clipboard text is not terminated.')
                try:text=raw[:end].decode('utf-16-le')
                except UnicodeError:raise ValueError('Clipboard text is invalid.') from None
                if len(text)>limit:raise ValueError('Use up to 4,000 characters per text box.')
                return text
            finally:self.GlobalUnlock(handle)
        finally:self.CloseClipboard()

    def paste_image(self,owner=0):
        self.check(self.OpenClipboard(owner))
        try:
            if not self.IsClipboardFormatAvailable(8):raise ValueError('Capture an image with Win + Shift + S, then paste it.')
            handle=self.check(self.GetClipboardData(8));size=self.GlobalSize(handle)
            if size<40 or size>MAX_PIXELS*4+4096:raise ValueError('Clipboard image is too large.')
            pointer=self.check(self.GlobalLock(handle))
            try:
                head=C.string_at(pointer,40)
                header,w,h,planes,bits,compression,total,xp,yp,used,important=struct.unpack('<IiiHHIIiiII',head)
                if header not in (40,52,56,108,124) or header>size or w<=0 or h==0 or w*abs(h)>MAX_PIXELS or bits not in (24,32) or planes!=1 or compression not in (0,3):
                    raise ValueError('Unsupported clipboard image. Save it as a local PNG and open that file.')
                offset=header+(12 if compression==3 and header==40 else 0)
                if used:offset+=used*4
                if offset>size or compression==3 and size<52:raise ValueError('Truncated clipboard header or masks.')
                if compression==3:
                    masks=struct.unpack('<III',C.string_at(pointer+40,12))
                    if masks!=(0xFF0000,0xFF00,0xFF):raise ValueError('Unsupported clipboard color masks.')
                stride=((w*bits+31)//32)*4;height=abs(h)
                if offset+stride*height>size:raise ValueError('Truncated clipboard image.')
                raw=C.string_at(pointer+offset,stride*height)
                rows=[]
                for y in range(height):
                    sy=height-1-y if h>0 else y;r=raw[sy*stride:sy*stride+w*(bits//8)]
                    row=bytearray(w*4)
                    if bits==32:row[:]=r;row[3::4]=b'\xff'*w
                    else:row[0::4]=r[0::3];row[1::4]=r[1::3];row[2::4]=r[2::3];row[3::4]=b'\xff'*w
                    rows.append(row)
                return Pixels(w,height,b''.join(rows))
            finally:self.GlobalUnlock(handle)
        finally:self.CloseClipboard()

    def system(self,name):
        if name not in ('cmd.exe','timeout.exe'):raise ValueError('Unsupported system utility.')
        buf=C.create_unicode_buffer(32768);self.check(self.GetSystemDirectoryW(buf,len(buf)))
        return local(Path(buf.value)/name)

    def shutdown(self):
        if self.token.value:self.GdiplusShutdown(self.token);self.token.value=0

class Mutex:
    def __init__(self,api,name):
        self.api=api;self.handle=api.check(api.CreateMutexW(None,False,name));self.owned=False
    def acquire(self,timeout=0):
        result=self.api.WaitForSingleObject(self.handle,timeout)
        if result in (0,0x80):self.owned=True;return True
        if result==0x102:return False
        raise WindowsError('Cannot acquire application lock.')
    def close(self):
        if self.owned:self.api.ReleaseMutex(self.handle);self.owned=False
        if self.handle:self.api.CloseHandle(self.handle);self.handle=None
    def __enter__(self):
        if not self.acquire(15000):raise WindowsError('Another setup operation is in progress.')
        return self
    def __exit__(self,*args):self.close()

class Surface:
    def __init__(self,api,width,height):
        self.api=api;self.width=width;self.height=height
        self.info=BITMAPINFO(BITMAPINFOHEADER(40,width,-height,1,32,0,width*height*4,0,0,0,0))
        self.dc=api.check(api.CreateCompatibleDC(None));self.pointer=C.c_void_p()
        self.bitmap=api.check(api.CreateDIBSection(self.dc,C.byref(self.info),0,C.byref(self.pointer),None,0))
        self.old=api.SelectObject(self.dc,self.bitmap);C.memset(self.pointer,255,width*height*4)
        api.SetBkMode(self.dc,1);api.SetTextColor(self.dc,0)
    def rect(self,x,y,w,h):
        brush=self.api.check(self.api.CreateSolidBrush(0))
        try:self.api.FillRect(self.dc,C.byref(RECT(x,y,x+w,y+h)),brush)
        finally:self.api.DeleteObject(brush)
    def measure_text(self,text,width,pixels=28,bold=False):
        """Measure using the same font, word wrapping and literal-text flags as printing."""
        if not text or len(text)>4000 or any(ord(c)<32 and c not in '\n\t' for c in text):raise ValueError('Label text is empty or too long.')
        font=self.api.check(self.api.CreateFontW(-pixels,0,0,0,700 if bold else 400,0,0,0,1,0,0,3,0,'Arial'))
        old=self.api.SelectObject(self.dc,font)
        try:
            measured=RECT(0,0,width,0)
            if not self.api.DrawTextW(self.dc,text,-1,C.byref(measured),0x800|0x10|0x400):raise ValueError('The text could not be measured.')
            return max(1,measured.right),max(1,measured.bottom)
        finally:self.api.SelectObject(self.dc,old);self.api.DeleteObject(font)
    def text(self,text,x,y,w,h,pixels=28,bold=False,align='center',wrap=False,smooth=True,fit=True,valign='middle'):
        if not text or len(text)>4000 or any(ord(c)<32 and c not in '\n\t' for c in text):raise ValueError('Label text is empty or too long.')
        if align not in ('left','center','right') or valign not in ('top','middle','bottom'):raise ValueError('Invalid text alignment.')
        flags=0x800 | (1 if align=='center' else 2 if align=='right' else 0) | (0x10 if wrap else 0x20)
        for size in (range(pixels,11,-1) if fit else (pixels,)):
            font=self.api.check(self.api.CreateFontW(-size,0,0,0,700 if bold else 400,0,0,0,1,0,0,4 if smooth else 3,0,'Arial'))
            old=self.api.SelectObject(self.dc,font)
            try:
                measured=RECT(0,0,w,0)
                if not self.api.DrawTextW(self.dc,text,-1,C.byref(measured),flags|0x400):
                    raise WindowsError("Windows could not measure the label text.")
                if measured.right<=w and measured.bottom<=h:
                    top=y if valign=='top' else y+h-measured.bottom if valign=='bottom' else y+(h-measured.bottom)//2
                    if not self.api.DrawTextW(self.dc,text,-1,C.byref(RECT(x,top,x+w,y+h)),flags):
                        raise WindowsError("Windows could not render the label text.")
                    return
            finally:self.api.SelectObject(self.dc,old);self.api.DeleteObject(font)
        raise ValueError('Text cannot fit legibly on this label. Shorten it.')
    def ink(self,pixels,x,y,w,h):
        # SRCAND overlays black text while preserving underlying white-space content.
        draw_pixels(self.api,self.dc,pixels,x,y,w,h,0x008800C6)
    def image(self,pixels,x,y,w,h):
        draw_pixels(self.api,self.dc,pixels,x,y,w,h)
    def pixels(self):return Pixels(self.width,self.height,C.string_at(self.pointer,self.width*self.height*4))
    def close(self):
        if self.dc:self.api.SelectObject(self.dc,self.old);self.api.DeleteObject(self.bitmap);self.api.DeleteDC(self.dc);self.dc=None
    def __enter__(self):return self
    def __exit__(self,*args):self.close()

def mono_bitmap(pixels):
    """Pack top-down 1-bit rows with DWORD padding; 0=black, 1=white."""
    stride=((pixels.width+31)//32)*4
    raw=bytearray(b'\xff'*(stride*pixels.height))
    for y in range(pixels.height):
        for x in range(pixels.width):
            offset=(y*pixels.width+x)*4
            b,g,r=pixels.bgra[offset:offset+3]
            if 299*r+587*g+114*b<128000:
                raw[y*stride+x//8]&=~(0x80>>(x%8))
    return bytes(raw)

def draw_pixels(api,dc,pixels,x,y,w,h,raster_op=0x00CC0020):
    if pixels.monochrome:
        raw=mono_bitmap(pixels)
        info=BITMAPINFO(BITMAPINFOHEADER(40,pixels.width,-pixels.height,1,1,0,len(raw),0,0,2,2))
        info.colors[0]=0;info.colors[1]=0x00ffffff
        api.SetStretchBltMode(dc,3)
    else:
        raw=pixels.bgra
        info=BITMAPINFO(BITMAPINFOHEADER(40,pixels.width,-pixels.height,1,32,0,len(raw),0,0,0,0))
        api.SetStretchBltMode(dc,4)
    buf=C.create_string_buffer(raw)
    result=api.StretchDIBits(dc,x,y,w,h,0,0,pixels.width,pixels.height,buf,C.byref(info),0,raster_op)
    if result in (0,-1):raise WindowsError('Image rendering failed.')


def scaled(api,pixels,maxw,maxh,upscale=False):
    ratio=min(maxw/pixels.width,maxh/pixels.height)
    if not upscale:ratio=min(ratio,1)
    if ratio==1:return pixels
    w=max(1,int(pixels.width*ratio));h=max(1,int(pixels.height*ratio))
    with Surface(api,w,h) as canvas:canvas.image(pixels,0,0,w,h);return canvas.pixels()


def print_fit(image_width,image_height,area_width,area_height,dpi_x,dpi_y):
    if min(image_width,image_height,area_width,area_height,dpi_x,dpi_y)<=0:
        raise ValueError('Invalid printable dimensions.')
    inches_per_pixel=min((area_width/dpi_x)/image_width,(area_height/dpi_y)/image_height)
    w=max(1,round(image_width*inches_per_pixel*dpi_x));h=max(1,round(image_height*inches_per_pixel*dpi_y))
    return ((area_width-w)//2,(area_height-h)//2,w,h)


@dataclass(frozen=True)
class PrintArea:
    physical_w:int
    physical_h:int
    width:int
    height:int
    offset_x:int
    offset_y:int
    dpi_x:int
    dpi_y:int

    @classmethod
    def read(cls,api,dc):
        area=cls(*(api.GetDeviceCaps(dc,index) for index in (110,111,8,10,112,113,88,90)))
        if min(area.physical_w,area.physical_h,area.width,area.height,area.dpi_x,area.dpi_y)<=0 or min(area.offset_x,area.offset_y)<0:
            raise WindowsError('The driver returned invalid printable dimensions.')
        if area.offset_x+area.width>area.physical_w+1 or area.offset_y+area.height>area.physical_h+1:
            raise WindowsError('The driver returned inconsistent printable margins.')
        return area


class LabelAreaError(ValueError):
    pass


def ink_bounds(image):
    """Transient pixel bounds only; never persist label contents or bitmap data."""
    left=image.width;top=image.height;right=bottom=0
    for y in range(image.height):
        for x in range(image.width):
            offset=(y*image.width+x)*4;b,g,r=image.bgra[offset:offset+3]
            if (299*r+587*g+114*b<128000 if image.monochrome else min(b,g,r)<255):
                left=min(left,x);right=max(right,x+1);top=min(top,y);bottom=y+1
    return (left,top,right,bottom) if right else None


def actual_label_placement(image,paper,area):
    """Keep the physical canvas at its requested size, accounting for hard margins.

    Permit clipping of blank borders. Translate content only as far as needed
    to keep every ink pixel printable; never silently shrink or crop the ink.
    """
    import math
    target_w=round(paper[0]*area.dpi_x);target_h=round(paper[1]*area.dpi_y)
    inner_x,inner_y,w,h=print_fit(image.width,image.height,target_w,target_h,area.dpi_x,area.dpi_y)
    x=(area.physical_w-target_w)//2-area.offset_x+inner_x
    y=(area.physical_h-target_h)//2-area.offset_y+inner_y
    bounds=ink_bounds(image);shift_x=shift_y=0
    if bounds:
        left,top,right,bottom=bounds
        left=math.floor(left*w/image.width);right=math.ceil(right*w/image.width)
        top=math.floor(top*h/image.height);bottom=math.ceil(bottom*h/image.height)
        if right-left>area.width or bottom-top>area.height:
            raise LabelAreaError('The label content is larger than this printer can print at actual size.')
        shifted_x=min(max(x,-left),area.width-right);shifted_y=min(max(y,-top),area.height-bottom)
        shift_x=shifted_x-x;shift_y=shifted_y-y;x=shifted_x;y=shifted_y
    return x,y,w,h,shift_x,shift_y

PRINT_STAGES={0:'Idle',1:'Check queue',2:'Open printer',3:'Load driver settings',4:'Validate driver settings',5:'Check paper and printable area',6:'Start print job',7:'Print pages',8:'Finish print job'}
PRINT_REASONS={0:'No error recorded',1:'Printer queue is unavailable',2:'Invalid job',3:'Invalid driver settings size',4:'Driver settings could not be loaded',5:'Driver rejected settings',6:'Cannot create printer device context',7:'Driver returned invalid page dimensions',8:'Paper size does not match requested label',9:'Print submission failed or is uncertain',10:'Page printing failed or is uncertain',11:'Job completion failed or is uncertain',12:'Windows API failure',13:'The 2 x 1 label content cannot fit this printer at actual size; review Print setup, or reduce the text/image size and keep it inside the printable area',14:'The printer driver did not accept 100 percent scaling for the 2 x 1 label'}

def rotate_clockwise(image):
    data=bytearray(len(image.bgra));w=image.width;h=image.height
    for y in range(h):
        for x in range(w):
            src=(y*w+x)*4;dest=(x*h+h-1-y)*4
            data[dest:dest+4]=image.bgra[src:src+4]
    return Pixels(h,w,bytes(data),image.monochrome)

def stock_match(actual,expected,tolerance=0.15):
    if not expected:return 'direct'
    if min(actual)<=0:return None
    if all(abs(a-b)<=tolerance for a,b in zip(actual,expected)):return 'direct'
    if all(abs(a-b)<=tolerance for a,b in zip(actual,reversed(expected))):return 'rotated'
    return None

class Printer:
    def __init__(self,api):self.api=api;self.saved={};self.submission_started=False;self.debug={}
    def failure(self,code):
        self.debug['code']=code
        return WindowsError(PRINT_REASONS[code]+'.')
    def failure_text(self):
        code=self.debug.get('code',12);stage=self.debug.get('stage',0)
        text='Stage: '+PRINT_STAGES.get(stage,'Unknown')+'. '+PRINT_REASONS.get(code,'Windows API failure')+'.'
        if self.debug.get('expected_w') and self.debug.get('actual_w'):
            text+=' Expected %.2f x %.2f in; driver reports %.2f x %.2f in.' % tuple(self.debug[k]/100 for k in ('expected_w','expected_h','actual_w','actual_h'))
        if self.debug.get('actual_size') and self.debug.get('printable_w') and min(self.debug.get('dpi_x',0),self.debug.get('dpi_y',0))>0:
            text+=' Printable area %.2f x %.2f in.' % (self.debug['printable_w']/self.debug['dpi_x'],self.debug['printable_h']/self.debug['dpi_y'])
        if code==14:text+=' Driver scale: '+str(self.debug.get('scale_percent',0))+' percent.'
        if self.debug.get('os_error'):text+=' Windows error '+str(self.debug['os_error'])+'.'
        return text+' See Settings > Help & diagnostics > View print debug log.'
    def properties(self,name,owner=0):
        if name not in self.api.printers():raise ValueError('Select an installed printer.')
        handle=C.c_void_p();self.api.check(self.api.OpenPrinterW(name,C.byref(handle),None))
        try:
            size=self.api.DocumentPropertiesW(owner,handle,name,None,None,0)
            if size<=0 or size>4*1024*1024:raise WindowsError('Cannot load printer properties.')
            buf=C.create_string_buffer(size)
            old=self.saved.get(name)
            if old and len(old)==size:buf.raw=old
            else:
                if self.api.DocumentPropertiesW(owner,handle,name,buf,None,2)!=1:raise WindowsError('Cannot load printer settings.')
            if self.api.DocumentPropertiesW(owner,handle,name,buf,buf,14)==1:self.saved[name]=buf.raw
        finally:self.api.ClosePrinter(handle)
    def submit(self,name,images,copies,paper=None):
        self.submission_started=False;self.debug={'stage':1,'code':0,'custom_attempt':0,'rotated':0}
        actual_size=paper is not None and tuple(sorted(paper))==(1,2)
        dc=None;handle=C.c_void_p();opened=False;begun=False
        try:
            if name not in self.api.printers():raise self.failure(1)
            if not 1<=copies<=100 or not images:raise self.failure(2)
            self.debug.update(copies=copies,pages=len(images))
            if paper:self.debug.update(expected_w=round(paper[0]*100),expected_h=round(paper[1]*100))
            self.debug['stage']=2
            self.api.check(self.api.OpenPrinterW(name,C.byref(handle),None));opened=True
            self.debug['stage']=3
            size=self.api.DocumentPropertiesW(None,handle,name,None,None,0)
            self.debug['devmode_bytes']=size
            if size<C.sizeof(DEVMODE) or size>4*1024*1024:raise self.failure(3)
            buf=C.create_string_buffer(size)
            saved=self.saved.get(name);using_saved=bool(saved and len(saved)==size)
            self.debug['using_saved']=int(using_saved)
            if using_saved:buf.raw=saved
            elif self.api.DocumentPropertiesW(None,handle,name,buf,None,2)!=1:raise self.failure(4)
            # Keep the driver's stock ID, dimensions, orientation and private data.
            # Actual DC dimensions decide whether custom stock is needed.
            mode=C.cast(buf,C.POINTER(DEVMODE)).contents
            mode.fields |= 0x100;mode.copies=1
            # Normalize an advertised public scale field; do not add unsupported driver fields.
            if actual_size and mode.fields&0x10:mode.scale=100
            match=None
            for attempt in range(2):
                self.debug['stage']=4
                if self.api.DocumentPropertiesW(None,handle,name,buf,buf,10)!=1:raise self.failure(5)
                mode=C.cast(buf,C.POINTER(DEVMODE)).contents
                self.debug['scale_percent']=int(mode.scale) if mode.fields&0x10 else 100
                if actual_size and mode.fields&0x10 and mode.scale!=100:raise self.failure(14)
                self.debug.update(orientation=int(mode.orientation),paper_id=int(mode.paper),dm_width=int(mode.width),dm_length=int(mode.length))
                dc=self.api.CreateDCW('WINSPOOL',name,None,buf)
                if not dc:raise self.failure(6)
                self.debug['stage']=5
                dx=self.api.GetDeviceCaps(dc,88);dy=self.api.GetDeviceCaps(dc,90)
                pw=self.api.GetDeviceCaps(dc,110);ph=self.api.GetDeviceCaps(dc,111)
                self.debug.update(dpi_x=dx,dpi_y=dy)
                if min(dx,dy,pw,ph)<=0:raise self.failure(7)
                actual=(pw/dx,ph/dy)
                self.debug.update(actual_w=round(actual[0]*100),actual_h=round(actual[1]*100))
                match=stock_match(actual,paper)
                if match:break
                if using_saved or attempt==1:raise self.failure(8)
                self.api.DeleteDC(dc);dc=None
                # Only request custom stock if the current driver stock truly differs.
                self.debug['custom_attempt']=1
                w,h=paper;mode.fields=(mode.fields|1|4|8)&~(2|0x10000);mode.form=''
                mode.orientation=2 if w>h else 1;mode.paper=0
                mode.width=round(min(w,h)*254);mode.length=round(max(w,h)*254)
            self.debug['rotated']=int(match=='rotated')
            def output_pages():
                for image in images:yield rotate_clockwise(image) if match=='rotated' else image
            placements=[];area=None
            self.debug['actual_size']=int(actual_size)
            if actual_size:
                try:area=PrintArea.read(self.api,dc)
                except WindowsError:raise self.failure(7) from None
                self.debug.update(physical_px_w=area.physical_w,physical_px_h=area.physical_h,printable_w=area.width,printable_h=area.height,offset_x=area.offset_x,offset_y=area.offset_y)
                oriented_paper=tuple(reversed(paper)) if match=='rotated' else paper
                for image in output_pages():
                    self.debug.update(source_w=image.width,source_h=image.height)
                    try:placements.append(actual_label_placement(image,oriented_paper,area))
                    except LabelAreaError:raise self.failure(13) from None
                if len(placements)!=len(images):raise self.failure(2)
            self.api.ClosePrinter(handle);opened=False
            info=DOCINFO(C.sizeof(DOCINFO),'Label Suite',None,None,0)
            self.debug['stage']=6;self.submission_started=True
            if self.api.StartDocW(dc,C.byref(info))<=0:raise self.failure(9)
            begun=True;self.debug['stage']=7
            for index,image in enumerate(output_pages()):
                for _ in range(copies):
                    if self.api.StartPage(dc)<=0:raise self.failure(10)
                    width=self.api.GetDeviceCaps(dc,8);height=self.api.GetDeviceCaps(dc,10)
                    if min(width,height)<=0:raise self.failure(7)
                    if actual_size:
                        if (width,height)!=(area.width,area.height) or index>=len(placements):raise self.failure(7)
                        x,y,w,h,shift_x,shift_y=placements[index]
                        self.debug.update(shift_x=shift_x,shift_y=shift_y)
                    else:x,y,w,h=print_fit(image.width,image.height,width,height,dx,dy)
                    self.debug.update(source_w=image.width,source_h=image.height,dest_x=x,dest_y=y,dest_w=w,dest_h=h)
                    draw_pixels(self.api,dc,image,x,y,w,h)
                    if self.api.EndPage(dc)<=0:raise self.failure(10)
            self.debug['stage']=8
            if self.api.EndDoc(dc)<=0:raise self.failure(11)
            begun=False
        except Exception as exc:
            if not self.debug.get('code'):self.debug['code']=12
            self.debug['os_error']=int(getattr(exc,'winerror',None) or getattr(exc,'errno',None) or 0)
            raise
        finally:
            if begun:self.api.AbortDoc(dc)
            if dc:self.api.DeleteDC(dc)
            if opened:self.api.ClosePrinter(handle)
