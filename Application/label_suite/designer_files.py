"""Strict local designer layouts, embedding only our bounded monochrome PNGs."""
import base64
import hashlib,json,re,struct,zlib
from . import label_designer as design
from .qr_layout import png
from .security import local,atomic_bytes
from .saved_layouts import filename,designer_files
from .windows import Pixels

RELATIVE='Layouts/Designer'
MAX_FILE=8*1024*1024
FORMAT='label-suite-designer'


def decode_png(raw):
    if not isinstance(raw,bytes) or len(raw)>2*1024*1024 or raw[:8]!=b'\x89PNG\r\n\x1a\n':raise ValueError('Invalid saved image.')
    offset=8;chunks=[]
    while offset<len(raw):
        if offset+12>len(raw):raise ValueError('Truncated saved image.')
        length=struct.unpack('>I',raw[offset:offset+4])[0];kind=raw[offset+4:offset+8];end=offset+12+length
        if end>len(raw) or len(chunks)>=3:raise ValueError('Invalid saved image chunks.')
        value=raw[offset+8:offset+8+length];crc=struct.unpack('>I',raw[offset+8+length:end])[0]
        if zlib.crc32(kind+value)&0xffffffff!=crc:raise ValueError('Saved image checksum mismatch.')
        chunks.append((kind,value));offset=end
    if [kind for kind,_ in chunks]!=[b'IHDR',b'IDAT',b'IEND'] or len(chunks[0][1])!=13 or chunks[2][1]:raise ValueError('Unsupported saved image format.')
    w,h,bits,color,compression,filters,interlace=struct.unpack('>IIBBBBB',chunks[0][1])
    if not 0<w<=design.MAX_IMAGE_SIDE or not 0<h<=design.MAX_IMAGE_SIDE or w*h>design.MAX_IMAGE_PIXELS or (bits,color,compression,filters,interlace)!=(8,0,0,0,0):raise ValueError('Saved image dimensions or format exceed limits.')
    expected=(w+1)*h;decoder=zlib.decompressobj();data=decoder.decompress(chunks[1][1],expected+1)
    if len(data)!=expected or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:raise ValueError('Invalid or excessive saved image data.')
    rows=[]
    for y in range(h):
        row=data[y*(w+1):(y+1)*(w+1)]
        if row[0]!=0:raise ValueError('Unsupported saved image filter.')
        rows.append(row[1:])
    gray=b''.join(rows)
    if any(value not in (0,255) for value in gray):raise ValueError('Saved images must be monochrome.')
    bgra=bytearray(w*h*4);bgra[0::4]=gray;bgra[1::4]=gray;bgra[2::4]=gray;bgra[3::4]=b'\xff'*(w*h)
    return Pixels(w,h,bytes(bgra),True)


def dump(stock,items):
    items=design.validate(stock,items);objects=[];images={}
    for item in items:
        obj={key:getattr(item,key) for key in ('uid','kind','x','y','w','h')}
        if item.rotation:obj['rotation']=item.rotation
        if item.kind=='text':obj.update({key:getattr(item,key) for key in ('text','font','bold','align','valign','auto_fit')})
        else:
            data=png(item.image);key=hashlib.sha256(data).hexdigest();images[key]=base64.b64encode(data).decode('ascii');obj['image']=key
        objects.append(obj)
    raw=(json.dumps({'format':FORMAT,'version':1,'stock':stock,'objects':objects,'images':images},ensure_ascii=False,separators=(',',':'))+'\n').encode()
    if len(raw)>MAX_FILE:raise ValueError('The design exceeds the 8 MB layout limit.')
    return raw


def envelope(raw):
    if not isinstance(raw,bytes) or len(raw)>MAX_FILE:raise ValueError('Choose a designer layout under 8 MB.')
    try:obj=json.loads(raw)
    except (ValueError,UnicodeError,RecursionError):raise ValueError('Invalid designer layout.') from None
    if not isinstance(obj,dict) or set(obj)!={'format','version','stock','objects','images'} or obj['format']!=FORMAT or type(obj['version']) is not int or obj['version']!=1 or not isinstance(obj['stock'],str) or obj['stock'] not in design.STOCKS or not isinstance(obj['objects'],list) or len(obj['objects'])>design.MAX_ITEMS or not isinstance(obj['images'],dict) or len(obj['images'])>design.MAX_ITEMS:raise ValueError('Invalid designer layout structure.')
    return obj


def load_bytes(raw):
    obj=envelope(raw);images={};total=0
    try:
        for key,value in obj['images'].items():
            if not isinstance(key,str) or not re.fullmatch('[a-f0-9]{64}',key) or not isinstance(value,str) or len(value)>3*1024*1024:raise ValueError('Invalid saved image reference.')
            data=base64.b64decode(value,validate=True)
            if hashlib.sha256(data).hexdigest()!=key:raise ValueError('Saved image checksum mismatch.')
            image=decode_png(data);total+=image.width*image.height
            if total>design.MAX_TOTAL_IMAGE_PIXELS:raise ValueError('Saved images exceed the memory limit.')
            images[key]=image
        items=[];used=set()
        for value in obj['objects']:
            if not isinstance(value,dict):raise ValueError('Invalid design object.')
            common={'uid','kind','x','y','w','h'}
            if 'rotation' in value:common.add('rotation')
            if value.get('kind')=='text':
                if set(value)!=common|{'text','font','bold','align','valign','auto_fit'}:raise ValueError('Invalid text fields.')
                item=design.Item(**value)
            elif value.get('kind')=='image':
                if set(value)!=common|{'image'} or not isinstance(value['image'],str) or value['image'] not in images:raise ValueError('Invalid image object.')
                fields=dict(value);used.add(fields['image']);fields['image']=images[fields['image']];item=design.Item(**fields)
            else:raise ValueError('Unsupported design object.')
            items.append(item)
        if used!=set(images):raise ValueError('Unexpected unused saved image data.')
        return obj['stock'],design.validate(obj['stock'],items)
    except (ValueError,TypeError,KeyError,OverflowError,zlib.error,RecursionError):raise ValueError('This is not a valid Label Suite designer layout.') from None


def read(path):
    with local(path).open('rb') as stream:return load_bytes(stream.read(MAX_FILE+1))


def save(package,name,stock,items):
    package=local(package);path=local(package/RELATIVE/filename(name));files=designer_files(package);raw=dump(stock,items)
    if not path.exists() and len(files)>=50:raise ValueError('Save up to 50 designer layouts.')
    total=sum(file.stat().st_size for file in files if file!=path)+len(raw)
    if total>100*1024*1024:raise ValueError('Saved designer layouts exceed 100 MB.')
    atomic_bytes(path,raw);return path


def catalog(package):
    entries=[]
    for path in designer_files(package):
        try:
            with path.open('rb') as stream:obj=envelope(stream.read(MAX_FILE+1))
        except (OSError,ValueError,TypeError):continue
        entries.append((path,obj['stock'],len(obj['objects'])))
    return tuple(entries)
