"""Free-form 2x1 text labels. No interpretation, execution or content logging."""
from dataclasses import dataclass,replace
import unicodedata

CATEGORY='2×1 Label Editor'
WIDTH,HEIGHT,DPI=406,203,203
MARGIN=12

def ink_bounds(image):
    """Bounds of printed black pixels, independent of preview zoom and guides."""
    if (image.width,image.height)!=(WIDTH,HEIGHT) or not image.monochrome:raise ValueError('Use a monochrome 2 × 1 text label.')
    left=WIDTH;top=HEIGHT;right=bottom=0
    for y in range(HEIGHT):
        row=image.bgra[y*WIDTH*4:(y+1)*WIDTH*4:4];start=row.find(b'\0')
        if start<0:continue
        left=min(left,start);right=max(right,row.rfind(b'\0')+1);top=min(top,y);bottom=y+1
    return None if top==HEIGHT else (left,top,right-left,bottom-top)

def clamp_offset(bounds,dx,dy):
    if type(dx) is not int or type(dy) is not int:raise ValueError('Text movement must use whole label pixels.')
    if bounds is None:return (0,0)
    x,y,w,h=bounds
    if any(type(value) is not int for value in bounds) or min(x,y)<0 or min(w,h)<=0 or x+w>WIDTH or y+h>HEIGHT:raise ValueError('Invalid text bounds.')
    px=min(MARGIN,(WIDTH-w)//2);py=min(MARGIN,(HEIGHT-h)//2)
    return (max(px-x,min(WIDTH-px-x-w,dx)),max(py-y,min(HEIGHT-py-y-h,dy)))

def move_bitmap(image,dx,dy):
    from .windows import Pixels
    bounds=ink_bounds(image);dx,dy=clamp_offset(bounds,dx,dy)
    if not dx and not dy:return image
    x,y,w,h=bounds;result=bytearray(b'\xff'*(WIDTH*HEIGHT*4))
    for row in range(y,y+h):
        source=(row*WIDTH+x)*4;target=((row+dy)*WIDTH+x+dx)*4
        result[target:target+w*4]=image.bgra[source:source+w*4]
    return Pixels(WIDTH,HEIGHT,bytes(result),True)

@dataclass(frozen=True)
class TextLabel:
    text:str
    font:int=14
    bold:bool=False
    align:str='center'
    valign:str='middle'
    auto_fit:bool=True
    dx:int=0
    dy:int=0

    def normalized(self):
        if not isinstance(self.text,str) or len(self.text)>4000:raise ValueError('Use up to 4,000 characters of label text.')
        text=self.text.replace('\r\n','\n').replace('\r','\n').expandtabs(4)
        if not text.strip():raise ValueError('Enter the text to print.')
        if len(text)>4000 or any(unicodedata.category(c) in ('Cc','Cs') and c!='\n' for c in text):raise ValueError('Use plain printable text and line breaks, up to 4,000 characters.')
        if type(self.font) is not int or not 6<=self.font<=48:raise ValueError('Font size must be between 6 and 48 pt.')
        if type(self.bold) is not bool or type(self.auto_fit) is not bool:raise ValueError('Choose valid text formatting options.')
        if self.align not in ('left','center','right') or self.valign not in ('top','middle','bottom'):raise ValueError('Choose a valid text alignment.')
        if type(self.dx) is not int or type(self.dy) is not int:raise ValueError('Text movement must use whole label pixels.')
        return replace(self,text=text)

    def image(self,api):
        from .windows import Surface
        model=self.normalized();pixels=round(model.font*DPI/72);minimum=round(6*DPI/72)
        with Surface(api,WIDTH,HEIGHT) as surface:
            for size in (range(pixels,minimum-1,-1) if model.auto_fit else (pixels,)):
                try:surface.text(model.text,12,12,WIDTH-24,HEIGHT-24,size,model.bold,align=model.align,wrap=True,smooth=False,fit=False,valign=model.valign)
                except ValueError:continue
                return move_bitmap(surface.pixels().thermal(),model.dx,model.dy)
        raise ValueError('Text does not fit this 2 × 1 label. Reduce the font, enable Auto fit, or shorten the text.')
