"""Offline QR generation and PNG export; never opens or fetches a URL."""
from dataclasses import dataclass
import re
import struct
import unicodedata
from urllib.parse import urlsplit
import zlib
from .vendor.qrencoder import QRCode,QR8bitByte,QRECI,QRErrorCorrectLevel,QRRSBlock
from .windows import Pixels, Surface

MAX_PAYLOAD_BYTES=2048
MAX_URL_BYTES=MAX_PAYLOAD_BYTES
QUIET=4
STOCKS={'2 x 1 in':((2,1),(406,203)),'3.4 x 2.3 in':((3.4,2.3),(1020,690)),'4 x 6 in':((4,6),(812,1218)),'Printer default':(None,(600,600))}

@dataclass(frozen=True)
class QRResult:
    url:str
    modules:tuple


def normalize_url(value):
    if not isinstance(value,str):raise ValueError('Enter a website URL.')
    value=value.strip()
    if not value:raise ValueError('Enter a website URL.')
    if len(value)>MAX_URL_BYTES:raise ValueError('URL exceeds the 2,048-byte limit.')
    if any(c.isspace() or c=='\\' or unicodedata.category(c) in ('Cc','Cf','Cs') for c in value):raise ValueError('The URL cannot contain whitespace, controls or backslashes.')
    if '://' not in value:value='https://'+value
    try:
        parts=urlsplit(value)
        if parts.scheme.lower() not in ('http','https') or not parts.hostname or parts.username is not None or parts.password is not None:raise ValueError()
        _=parts.port
        host=parts.hostname
        if ':' not in host:
            labels=host.rstrip('.').encode('idna').decode('ascii').split('.')
            if any(not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?',label) for label in labels):raise ValueError()
        if len(value.encode('utf-8'))>MAX_URL_BYTES:raise OverflowError()
    except OverflowError:raise ValueError('URL exceeds the 2,048-byte limit.') from None
    except (UnicodeError,ValueError):raise ValueError('Enter a valid HTTP or HTTPS URL without login credentials.') from None
    return value


def text_payload(value):
    """Literal UTF-8 text: validate without URL detection or whitespace rewriting."""
    if not isinstance(value,str) or not value.strip():raise ValueError('Enter text for the QR code.')
    if len(value)>MAX_PAYLOAD_BYTES:raise ValueError('Text exceeds the 2,048-byte UTF-8 limit.')
    if any(unicodedata.category(c) in ('Cc','Cs') and c not in '\r\n\t' for c in value):
        raise ValueError('Use printable text, tabs and line breaks.')
    if len(value.encode('utf-8'))>MAX_PAYLOAD_BYTES:raise ValueError('Text exceeds the 2,048-byte UTF-8 limit.')
    return value


def generate_text(value):
    return generate_payload(text_payload(value))


def generate(value):
    return generate_payload(normalize_url(value))

def generate_payload(url):
    if not isinstance(url,str) or not url or len(url)>MAX_PAYLOAD_BYTES:raise ValueError('QR data is empty or too long.')
    try:payload=url.encode('utf-8')
    except UnicodeError:raise ValueError('QR data must contain valid Unicode text.') from None
    if len(payload)>MAX_PAYLOAD_BYTES:raise ValueError('QR data is empty or too long.')
    selected=None
    # Count ECI bits explicitly: the inherited auto-selector omits its payload.
    for candidate in range(1,41):
        capacity=sum(block.dataCount for block in QRRSBlock.getRSBlocks(candidate,QRErrorCorrectLevel.M))*8
        needed=12+4+(8 if candidate<10 else 16)+len(payload)*8
        if needed<=capacity:selected=candidate;break
    if selected is None:raise ValueError('This data is too long for a QR code.')
    code=QRCode(selected,QRErrorCorrectLevel.M)
    code.addData(QRECI(26))  # Explicit UTF-8; preserve international paths.
    code.addData(QR8bitByte(url.encode('utf-8')))
    try:code.make()
    except Exception:raise ValueError('This data could not fit in a QR code. Shorten it and retry.') from None
    modules=tuple(tuple(bool(c) for c in row) for row in code.modules)
    return QRResult(url,modules)


def rows_with_quiet(result):
    modules=result.modules;n=len(modules);size=n+QUIET*2
    for y in range(size):
        yield bytes(0 if QUIET<=y<n+QUIET and QUIET<=x<n+QUIET and modules[y-QUIET][x-QUIET] else 255 for x in range(size))


def pixels(result,scale=8):
    if type(scale) is not int or not 1<=scale<=16:raise ValueError('Invalid QR image scale.')
    rows=[]
    for row in rows_with_quiet(result):
        expanded=b''.join(bytes((p,p,p,255))*scale for p in row)
        rows.extend([expanded]*scale)
    size=(len(result.modules)+8)*scale
    return Pixels(size,size,b''.join(rows),True)


def png(result,scale=12):
    if type(scale) is not int or not 1<=scale<=16:raise ValueError('Invalid QR image scale.')
    data=[]
    for row in rows_with_quiet(result):
        scan=b'\0'+b''.join(bytes((p,))*scale for p in row)
        data.extend([scan]*scale)
    size=(len(result.modules)+8)*scale
    def chunk(kind,data):return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',size,size,8,0,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(data)))+chunk(b'IEND',b'')


def caption_fields(title='',stamp=''):
    for value,limit,name in ((title,80,'Label'),(stamp,80,'Date')):
        if not isinstance(value,str) or len(value)>limit or any(unicodedata.category(c) in ('Cc','Cf','Cs') for c in value):
            raise ValueError(f'{name} contains invalid characters or is too long.')
    title=title.strip();stamp=stamp.strip()
    return title,stamp


def label(result,stock,title='',stamp='',api=None):
    if stock not in STOCKS:raise ValueError('Choose a supported QR label size.')
    title,stamp=caption_fields(title,stamp)
    _,(width,height)=STOCKS[stock];side=len(result.modules)+8
    area_w,area_h=width,height
    caption=bool(title or stamp)
    if caption:
        if width>height:area_w=width//2
        else:area_h=height*2//3
    scale=min(16,(min(area_w,area_h)-16)//side)
    if scale<2:raise ValueError('This QR is too dense for the selected label. Choose a larger label or save PNG.')
    code=pixels(result,scale);background=bytearray(b'\xff'*(width*height*4));x=(area_w-code.width)//2;y=(area_h-code.height)//2
    stride=code.width*4
    for row in range(code.height):
        start=((y+row)*width+x)*4;background[start:start+stride]=code.bgra[row*stride:(row+1)*stride]
    image=Pixels(width,height,bytes(background),True)
    if not caption:return image
    if api is None:raise ValueError('Native text rendering is required for a captioned QR label.')
    if width>height:tx,ty,tw,th=area_w+8,8,width-area_w-16,height-16
    else:tx,ty,tw,th=16,area_h+8,width-32,height-area_h-24
    with Surface(api,width,height) as surface:
        surface.image(image,0,0,width,height)
        title_h=th*2//3 if stamp else th
        if title:surface.text(title,tx,ty,tw,title_h,min(54,max(18,height//10)),True,wrap=True,smooth=False)
        if stamp:surface.text(stamp,tx,ty+title_h if title else ty,tw,th-title_h if title else th,min(36,max(16,height//12)),smooth=False)
        return surface.pixels().thermal()


def wifi_payload(ssid,password='',security='WPA/WPA2',hidden=False):
    if not isinstance(ssid,str) or not ssid or len(ssid.encode('utf-8'))>32:
        raise ValueError('Enter a network name (SSID) of 1 to 32 UTF-8 bytes.')
    if not isinstance(password,str):raise ValueError('Enter a valid password.')
    if any(unicodedata.category(c) in ('Cc','Cs') for c in ssid+password):
        raise ValueError('Network name and password cannot contain control characters.')
    auth={'WPA/WPA2':'WPA','WPA2/WPA3':'WPA','WPA3 (SAE)':'SAE','WEP':'WEP','Open':'nopass'}.get(security)
    if auth is None:raise ValueError('Choose WPA/WPA2, WPA2/WPA3, WPA3 (SAE), WEP or Open.')
    if auth!='nopass' and not password:raise ValueError('Enter the Wi-Fi password.')
    if len(password.encode('utf-8'))>256:raise ValueError('Password is too long.')
    def escape(value):
        return ''.join(('\\'+c) if c in '\\;,":' else c for c in value)
    value='WIFI:T:'+auth+';S:'+escape(ssid)+';'
    if auth!='nopass':value+='P:'+escape(password)+';'
    return value+'H:'+('true' if hidden else 'false')+';;'
