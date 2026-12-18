"""Local slide-style label document. Only text, geometry and monochrome images."""
from dataclasses import dataclass,replace
from contextlib import nullcontext
import math
import unicodedata
from .windows import Pixels,Surface,print_fit

CATEGORY='Label Designer'
LEGACY_CATEGORY='2×1 Label Editor'
STOCKS={'2 x 1 in':((406,203),203),'3.4 x 2.3 in':((1020,690),300),'4 x 6 in':((812,1218),203)}
MAX_ITEMS=32
MAX_TEXT=4000
MAX_TOTAL_TEXT=16000
MAX_IMAGE_SIDE=1218
MAX_IMAGE_PIXELS=1_500_000
MAX_TOTAL_IMAGE_PIXELS=6_000_000
HISTORY_BYTES=64*1024*1024


def plain_text(value):
    if not isinstance(value,str) or len(value)>MAX_TEXT:raise ValueError('Use up to 4,000 characters per text box.')
    value=value.replace('\r\n','\n').replace('\r','\n').expandtabs(4)
    if len(value)>MAX_TEXT or any(unicodedata.category(c) in ('Cc','Cs') and c!='\n' for c in value):raise ValueError('Use printable text and line breaks.')
    return value

@dataclass(frozen=True)
class Item:
    uid:int
    kind:str
    x:float=.1
    y:float=.1
    w:float=.7
    h:float=.3
    text:str=''
    font:int=14
    bold:bool=False
    align:str='left'
    valign:str='middle'
    auto_fit:bool=True
    image:Pixels|None=None
    rotation:int=0

    @property
    def name(self):return ('Text ' if self.kind=='text' else 'Image ')+str(self.uid)

    def validate(self):
        if type(self.rotation) is not int or self.rotation not in (0,90,180,270):
            raise ValueError('Choose a quarter-turn rotation.')
        if type(self.uid) is not int or not 1<=self.uid<=1_000_000_000 or self.kind not in ('text','image'):raise ValueError('Invalid design object.')
        if any(type(v) not in (int,float) or not 0<=v<=1 or not math.isfinite(v) for v in (self.x,self.y,self.w,self.h)) or min(self.w,self.h)<=0 or self.x+self.w>1.000001 or self.y+self.h>1.000001:raise ValueError('Keep every object inside the label.')
        if self.kind=='text':
            if self.image is not None or plain_text(self.text)!=self.text:raise ValueError('Invalid text object.')
            if type(self.font) is not int or not 6<=self.font<=72 or type(self.bold) is not bool or type(self.auto_fit) is not bool or self.align not in ('left','center','right') or self.valign not in ('top','middle','bottom'):raise ValueError('Choose a font from 6 to 72 pt and valid text formatting.')
        else:
            image=self.image
            if not isinstance(image,Pixels) or not image.monochrome or max(image.width,image.height)>MAX_IMAGE_SIDE or image.width*image.height>MAX_IMAGE_PIXELS:raise ValueError('The image exceeds the designer image limits.')
        return self


def validate(stock,items):
    if not isinstance(stock,str) or stock not in STOCKS or not isinstance(items,(list,tuple)) or len(items)>MAX_ITEMS:raise ValueError('Choose a supported label format and up to 32 objects.')
    seen=set();text=0;images=0
    for item in items:
        if not isinstance(item,Item):raise ValueError('Invalid design object.')
        item.validate()
        if item.uid in seen:raise ValueError('Duplicate object IDs.')
        seen.add(item.uid)
        if item.kind=='text':text+=len(item.text)
        else:images+=item.image.width*item.image.height
    if text>MAX_TOTAL_TEXT or images>MAX_TOTAL_IMAGE_PIXELS:raise ValueError('This design exceeds its text or image memory limit.')
    return tuple(items)


def rect(item,stock):
    width,height=STOCKS[stock][0];x=min(width-1,round(item.x*width));y=min(height-1,round(item.y*height))
    return x,y,max(1,min(width-x,round(item.w*width))),max(1,min(height-y,round(item.h*height)))


def moved(item,dx,dy):
    return replace(item,x=min(1-item.w,max(0,item.x+dx)),y=min(1-item.h,max(0,item.y+dy)))


def resized(item,handle,dx,dy,stock):
    if handle not in ('n','ne','e','se','s','sw','w','nw'):raise ValueError('Select a resize handle.')
    width,height=STOCKS[stock][0];mw=min(item.w,12/width);mh=min(item.h,12/height)
    left,top,right,bottom=item.x,item.y,item.x+item.w,item.y+item.h
    if 'w' in handle:left=max(0,min(right-mw,left+dx))
    if 'e' in handle:right=min(1,max(left+mw,right+dx))
    if 'n' in handle:top=max(0,min(bottom-mh,top+dy))
    if 's' in handle:bottom=min(1,max(top+mh,bottom+dy))
    return replace(item,x=left,y=top,w=right-left,h=bottom-top)


def aligned(item,action):
    if action=='both':return replace(item,x=(1-item.w)/2,y=(1-item.h)/2)
    if action=='left':return replace(item,x=0)
    if action=='center':return replace(item,x=(1-item.w)/2)
    if action=='right':return replace(item,x=1-item.w)
    if action=='top':return replace(item,y=0)
    if action=='middle':return replace(item,y=(1-item.h)/2)
    if action=='bottom':return replace(item,y=1-item.h)
    raise ValueError('Choose an object alignment.')


def fit_content(api,stock,item):
    """Keep object bounds tight to printable content, with three pixels of text padding."""
    validate(stock,[item]);(width,height),dpi=STOCKS[stock]
    if item.kind=='image':
        _,_,w,h=rect(item,stock)
        iw,ih=item.image.width,item.image.height
        if item.rotation%180:iw,ih=ih,iw
        _,_,w,h=print_fit(iw,ih,w,h,1,1)
        result=replace(item,w=w/width,h=h/height)
    else:
        # Measure on a tiny surface: the font metrics do not depend on bitmap size.
        limit_w,limit_h=(height,width) if item.rotation%180 else (width,height)
        with Surface(api,1,1) as surface:
            for font in range(item.font,5,-1):
                w,h=surface.measure_text(item.text if item.text.strip() else ' ',limit_w-6,round(font*dpi/72),item.bold)
                w=max(w,18) if not item.text.strip() else w
                if w+6<=limit_w and h+6<=limit_h:break
            else:raise ValueError(item.name+' is too large for this label. Shorten its text or choose a larger label size.')
        if item.rotation%180:w,h=h,w
        result=replace(item,w=(w+6)/width,h=(h+6)/height,font=font)
    return replace(result,x=min(result.x,1-result.w),y=min(result.y,1-result.h)).validate()


def rotate_item(api,stock,item,degrees):
    if degrees not in (-90,90):raise ValueError('Choose a quarter turn.')
    width,height=STOCKS[stock][0]
    w=item.h*height/width
    h=item.w*width/height
    scale=min(1,1/w,1/h)
    turned=replace(item,x=0,y=0,w=min(1,w*scale),h=min(1,h*scale),
                   rotation=(item.rotation+degrees)%360)
    turned=fit_content(api,stock,turned)
    return moved(turned,item.x+(item.w-turned.w)/2,item.y+(item.h-turned.h)/2)


def turned_pixels(image,degrees):
    for _ in range(degrees//90):
        image=image.rotate()
    return image


def scale_content(api,stock,item,factor):
    if item.kind=='text':
        font=min(72,max(6,round(item.font*factor)))
        if font==item.font and factor!=1:font=min(72,max(6,font+(1 if factor>1 else -1)))
        return fit_content(api,stock,replace(item,font=font))
    w=min(1,max(.01,item.w*factor));h=min(1,max(.01,item.h*factor))
    return fit_content(api,stock,replace(item,x=min(item.x,1-w),y=min(item.y,1-h),w=w,h=h))


class Document:
    def __init__(self,stock='2 x 1 in'):
        validate(stock,());self.stock=stock;self.items=[];self.selected=None;self.revision=0;self.next_id=1;self.history=[];self.coalesce=None
    def state(self):return (self.stock,tuple(self.items),self.selected)
    def remember(self,token=None):
        if token is None or token!=self.coalesce:
            self.history.append(self.state());self.history=self.history[-20:]
        self.coalesce=token
    def prune(self):
        while self.history:
            images={id(item.image.bgra):len(item.image.bgra) for state in self.history+[(self.stock,tuple(self.items),self.selected)] for item in state[1] if item.kind=='image'}
            if sum(images.values())<=HISTORY_BYTES:break
            self.history.pop(0)
    def commit(self,items,selected=None,token=None,record=True):
        items=list(validate(self.stock,items))
        if items==self.items:return
        if record:self.remember(token)
        self.items=items;self.selected=selected if selected is not None else self.selected
        if self.selected not in {item.uid for item in items}:self.selected=None
        self.revision+=1;self.prune()
    def current(self):return next((item for item in self.items if item.uid==self.selected),None)
    def select(self,uid):
        self.selected=uid if any(item.uid==uid for item in self.items) else None;self.coalesce=None
    def add_text(self,text=''):
        text=plain_text(text);shift=(len(self.items)%5)*.04
        item=Item(self.next_id,'text',.08+shift,.08+shift,.72,.30,text=text)
        self.commit(self.items+[item],item.uid);self.next_id+=1;return item
    def add_image(self,image):
        width,height=STOCKS[self.stock][0];scale=min(width*.65/image.width,height*.65/image.height)
        w=image.width*scale/width;h=image.height*scale/height
        item=Item(self.next_id,'image',(1-w)/2,(1-h)/2,w,h,image=image)
        self.commit(self.items+[item],item.uid);self.next_id+=1;return item
    def update(self,item,token=None,record=True):
        if not any(old.uid==item.uid for old in self.items):return
        self.commit([item if old.uid==item.uid else old for old in self.items],item.uid,token,record)
    def delete(self):self.commit([item for item in self.items if item.uid!=self.selected])
    def layer(self,front):
        item=self.current()
        if item:self.commit([old for old in self.items if old.uid!=item.uid]+[item] if front else [item]+[old for old in self.items if old.uid!=item.uid],item.uid)
    def clear(self):self.commit([],None)
    def change_stock(self,stock):
        validate(stock,self.items)
        if stock!=self.stock:self.remember();self.stock=stock;self.revision+=1
    def restore(self,stock,items):
        items=validate(stock,items);self.remember();self.stock=stock;self.items=list(items);self.selected=items[-1].uid if items else None;self.next_id=max([self.next_id]+[item.uid+1 for item in items]);self.revision+=1;self.prune()
    def undo(self):
        if not self.history:return
        self.stock,items,self.selected=self.history.pop();self.items=list(items);self.coalesce=None;self.revision+=1


def render(api,stock,items,partial=False):
    items=validate(stock,items);(width,height),dpi=STOCKS[stock];drawn=0
    with Surface(api,width,height) as surface:
        for item in items:
            x,y,w,h=rect(item,stock)
            if item.kind=='image':
                source=turned_pixels(item.image,item.rotation)
                ox,oy,iw,ih=print_fit(source.width,source.height,w,h,1,1);surface.image(source,x+ox,y+oy,iw,ih);drawn+=1;continue
            if not item.text.strip():continue
            tw,th=(h,w) if item.rotation%180 else (w,h)
            tx,ty=(0,0) if item.rotation else (x,y)
            with Surface(api,tw,th) if item.rotation else nullcontext(surface) as target:
                pixels=round(item.font*dpi/72);minimum=round(6*dpi/72);fits=False
                for size in (range(pixels,minimum-1,-1) if item.auto_fit else (pixels,)):
                    try:target.text(item.text,tx+3,ty+3,max(1,tw-6),max(1,th-6),size,item.bold,align=item.align,valign=item.valign,wrap=True,smooth=False,fit=False)
                    except ValueError:continue
                    fits=True;drawn+=1;break
                if fits and item.rotation:
                    surface.ink(turned_pixels(target.pixels(),item.rotation),x,y,w,h)
            if not fits and not partial:raise ValueError(item.name+' does not fit. Enlarge its box, reduce the font or enable Auto fit.')
        if not drawn and not partial:raise ValueError('Add text or paste an image to print.')
        image=surface.pixels()
        return Pixels(width,height,image.bgra,True)
