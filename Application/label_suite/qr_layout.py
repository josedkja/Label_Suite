"""Offline QR label layouts. Templates contain geometry only, never QR contents."""
from dataclasses import dataclass
import json
import math
import struct
import zlib
from . import qr
from .windows import Pixels,Surface

FORMAT='label-suite-qr-layout'
MAX_TEMPLATE=16384
KINDS=('qr','title','date')

@dataclass(frozen=True)
class Box:
    key:str
    x:float
    y:float
    w:float
    h:float
    font:int=0


def defaults(stock,count=1):
    if stock not in qr.STOCKS or type(count) is not int or count not in (1,2):raise ValueError('Choose a label size and one or two QR codes.')
    width,height=qr.STOCKS[stock][1];boxes=[]
    # Stack groups on portrait stock; put them side by side on landscape stock.
    for i in range(count):
        if width>height:
            gx,gy,gw,gh=i/count,0,1/count,1
        else:
            gx,gy,gw,gh=0,i/count,1,1/count
        side=min(width*gw*.60,height*gh*.62)
        qw,qh=side/width,side/height
        boxes.extend((Box(f'{i}:qr',gx+(gw-qw)/2,gy+gh*.04,qw,qh),
                      Box(f'{i}:title',gx+gw*.04,gy+gh*.69,gw*.92,gh*.16),
                      Box(f'{i}:date',gx+gw*.04,gy+gh*.86,gw*.92,gh*.10)))
    return tuple(boxes)


def validate(stock,count,boxes):
    if stock not in qr.STOCKS or type(count) is not int or count not in (1,2):raise ValueError('Invalid label layout.')
    expected={f'{i}:{kind}' for i in range(count) for kind in KINDS}
    if not isinstance(boxes,(list,tuple)) or len(boxes)!=count*3 or any(not isinstance(b,Box) for b in boxes) or {b.key for b in boxes}!=expected:raise ValueError('Layout items are missing or duplicated.')
    width,height=qr.STOCKS[stock][1]
    for b in boxes:
        if type(b.font) is not int or b.font!=0 and not 6<=b.font<=48 or b.key.endswith(':qr') and b.font!=0:raise ValueError('Invalid font size.')
        if any(type(v) not in (int,float) or abs(v)>2 or not math.isfinite(v) for v in (b.x,b.y,b.w,b.h)):raise ValueError('Invalid item coordinates.')
        if min(b.x,b.y)<0 or min(b.w,b.h)<=0 or b.x+b.w>1.000001 or b.y+b.h>1.000001:raise ValueError('Keep every item inside the label.')
        if b.key.endswith(':qr') and abs(b.w*width-b.h*height)>1.5:raise ValueError('QR boxes must stay square.')
    return tuple(boxes)


def dump_template(stock,count,boxes):
    boxes=validate(stock,count,boxes)
    return (json.dumps({'format':FORMAT,'version':2,'stock':stock,'count':count,'items':[{'key':b.key,'x':b.x,'y':b.y,'w':b.w,'h':b.h,'font':b.font} for b in boxes]},indent=2)+'\n').encode('utf-8')


def load_template(raw):
    if not isinstance(raw,bytes) or len(raw)>MAX_TEMPLATE:raise ValueError('Choose a QR layout JSON file under 16 KB.')
    try:
        obj=json.loads(raw)
        if not isinstance(obj,dict) or set(obj)!={'format','version','stock','count','items'} or obj['format']!=FORMAT or type(obj['version']) is not int or obj['version'] not in (1,2):raise ValueError()
        if not isinstance(obj['items'],list) or len(obj['items'])>6:raise ValueError()
        boxes=[]
        for item in obj['items']:
            if not isinstance(item,dict) or set(item) not in ({'key','x','y','w','h'},{'key','x','y','w','h','font'}) or not isinstance(item['key'],str):raise ValueError()
            boxes.append(Box(**item))
        return obj['stock'],obj['count'],validate(obj['stock'],obj['count'],boxes)
    except (ValueError,TypeError,KeyError,UnicodeError,RecursionError):raise ValueError('This file is not a valid Label Suite QR layout.') from None


def moved(box,dx,dy):
    return Box(box.key,min(1-box.w,max(0,box.x+dx)),min(1-box.h,max(0,box.y+dy)),box.w,box.h,box.font)


def resized(box,factor,stock):
    width,height=qr.STOCKS[stock][1]
    w,h=box.w*factor,box.h*factor
    if box.key.endswith(':qr'):
        if min(w*width,h*height)<40:raise ValueError('QR box is too small. Use larger stock.')
    elif min(w*width,h*height)<12:raise ValueError('Text box is too small.')
    if w>1 or h>1:raise ValueError('Item is larger than the label.')
    return Box(box.key,min(box.x,1-w),min(box.y,1-h),w,h,box.font)


def aligned(box,action):
    if action=='left':return Box(box.key,.02,box.y,box.w,box.h,box.font) if box.w<=.98 else moved(box,-box.x,0)
    if action=='center':return Box(box.key,(1-box.w)/2,box.y,box.w,box.h,box.font)
    if action=='right':return Box(box.key,max(0,.98-box.w),box.y,box.w,box.h,box.font)
    if action=='middle':return Box(box.key,box.x,(1-box.h)/2,box.w,box.h,box.font)
    if action=='top':return Box(box.key,box.x,min(.02,1-box.h),box.w,box.h,box.font)
    if action=='bottom':return Box(box.key,box.x,max(0,.98-box.h),box.w,box.h,box.font)
    raise ValueError('Unknown alignment.')


def item_rect(box,width,height):
    x=round(box.x*width);y=round(box.y*height)
    return x,y,max(1,min(width-x,round(box.w*width))),max(1,min(height-y,round(box.h*height)))


def fitted_code(result,size):
    side=len(result.modules)+8
    if size<2*side:raise ValueError('QR is too dense for its box. Enlarge the box or use larger label stock.')
    rows=list(qr.rows_with_quiet(result));out=[]
    for y,row in enumerate(rows):
        line=b''.join(bytes((p,p,p,255))*(((x+1)*size//side)-(x*size//side)) for x,p in enumerate(row))
        out.extend([line]*(((y+1)*size//side)-(y*size//side)))
    return Pixels(size,size,b''.join(out),True)


def font_points(box,stock):
    dpi=300 if stock=='3.4 x 2.3 in' else 203
    h=round(box.h*qr.STOCKS[stock][1][1])
    return box.font or max(6,round(min(64,max(16,h-2))*72/dpi))


def group_move(boxes,key,dx,dy,group=False):
    prefix=key.split(':')[0]+':'
    chosen=[b for b in boxes if b.key==key or group and b.key.startswith(prefix)]
    dx=min(min(1-b.x-b.w for b in chosen),max(max(-b.x for b in chosen),dx))
    dy=min(min(1-b.y-b.h for b in chosen),max(max(-b.y for b in chosen),dy))
    return [moved(b,dx,dy) if b in chosen else b for b in boxes]

def align_selection(boxes,key,action,stock,count,group=False):
    """Translate the selected bounding box, preserving group spacing and its lane."""
    validate(stock,count,boxes)
    if action not in ('left','center','right','top','middle','bottom','both'):raise ValueError('Unknown alignment.')
    prefix=key.split(':')[0]+':'
    chosen=[b for b in boxes if b.key==key or group and b.key.startswith(prefix)]
    if not chosen:raise ValueError('Select a QR layout item.')
    x=min(b.x for b in chosen);y=min(b.y for b in chosen)
    w=max(b.x+b.w for b in chosen)-x;h=max(b.y+b.h for b in chosen)-y
    width,height=qr.STOCKS[stock][1];index=int(key.split(':')[0])
    gx,gy,gw,gh=(index/count,0,1/count,1) if width>height else (0,index/count,1,1/count)
    dx=dy=0
    if action in ('left','center','right','both'):
        if w>gw+.000001:raise ValueError('Reduce the selected box or group width before aligning it in its QR area.')
        margin=min(gw*.02,max(0,gw-w))
        target=gx+(margin if action=='left' else gw-w-margin if action=='right' else (gw-w)/2)
        dx=target-x
    if action in ('top','middle','bottom','both'):
        if h>gh+.000001:raise ValueError('Reduce the selected box or group height before aligning it in its QR area.')
        margin=min(gh*.02,max(0,gh-h))
        target=gy+(margin if action=='top' else gh-h-margin if action=='bottom' else (gh-h)/2)
        dy=target-y
    return group_move(boxes,key,dx,dy,group)


def render(api,stock,entries,boxes,partial=False):
    count=len(entries);boxes=validate(stock,count,boxes);width,height=qr.STOCKS[stock][1]
    values={};rects={};codes={}
    for i,(result,title,stamp) in enumerate(entries):
        if result is None and not partial:raise ValueError(f'Generate QR {i+1} first.')
        try:title,stamp=qr.caption_fields(title,stamp)
        except ValueError:
            if not partial:raise
            try:title=qr.caption_fields(title,'')[0]
            except ValueError:title=''
            try:stamp=qr.caption_fields('',stamp)[1]
            except ValueError:stamp=''
        values.update({f'{i}:qr':result,f'{i}:title':title,f'{i}:date':stamp})
    # Include quiet zones in collision checks; text must never cover a QR.
    for b in boxes:
        if not values[b.key]:continue
        rects[b.key]=item_rect(b,width,height)
    for key,(x,y,w,h) in rects.items():
        for other,(ox,oy,ow,oh) in rects.items():
            if key>=other:continue
            if not partial and x<ox+ow and ox<x+w and y<oy+oh and oy<y+h:raise ValueError('Items overlap. Move or resize the outlined boxes before printing.')
    for b in boxes:
        if not b.key.endswith(':qr') or b.key not in rects:continue
        x,y,w,h=rects[b.key];side=len(values[b.key].modules)+8;scale=min(w,h)//side
        if scale<2:
            if partial:continue
            raise ValueError('A QR is too dense for its box. Enlarge it or use larger label stock.')
        codes[b.key]=fitted_code(values[b.key],min(w,h))
    with Surface(api,width,height) as surface:
        for b in boxes:
            if b.key not in rects:continue
            x,y,w,h=rects[b.key]
            if b.key.endswith(':qr'):
                if b.key not in codes:continue
                code=codes[b.key];surface.image(code,x+(w-code.width)//2,y+(h-code.height)//2,code.width,code.height)
            else:
                dpi=300 if stock=='3.4 x 2.3 in' else 203
                size=round(b.font*dpi/72) if b.font else min(64,max(16,h-2))
                try:surface.text(values[b.key],x,y,w,h,size,b.key.endswith(':title'),wrap=True,smooth=False,fit=not bool(b.font))
                except ValueError:
                    if not partial:raise ValueError('Text does not fit. Reduce Font, enlarge Box, or shorten the text.') from None
        # Every source is already pure black/white: integer-sized QR pixels and
        # NONANTIALIASED_QUALITY text on a white surface. Avoid a Python pixel
        # threshold loop on every pointer movement; preserve monochrome output.
        return Pixels(width,height,surface.pixels().bgra,True)


def png(image):
    """Export the complete monochrome layout, not a screen capture."""
    data=[]
    for y in range(image.height):
        row=image.bgra[y*image.width*4:(y+1)*image.width*4]
        data.append(b'\0'+bytes(0 if row[x]<128 else 255 for x in range(0,len(row),4)))
    def chunk(kind,raw):return struct.pack('>I',len(raw))+kind+raw+struct.pack('>I',zlib.crc32(kind+raw)&0xffffffff)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',image.width,image.height,8,0,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(data)))+chunk(b'IEND',b'')
