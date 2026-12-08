"""Same fixed-size label bitmaps for on-screen preview and native printing."""
from datetime import date
from .windows import Surface,Pixels,print_fit

def stock_label(api,image,category,stock):
    """Preview the same centered, aspect-preserving fit that is sent to print."""
    from .label_stock import LABEL_STOCKS,DEFAULT_STOCKS,PAPER_SIZES
    if stock not in LABEL_STOCKS[category]:raise ValueError('Choose a supported label size.')
    paper=PAPER_SIZES[stock]
    if stock==DEFAULT_STOCKS[category] or paper is None:return image
    dpi=203 if category in ('Student Device','Docu Cam') else 300
    width,height=(round(value*dpi) for value in paper)
    x,y,w,h=print_fit(image.width,image.height,width,height,dpi,dpi)
    with Surface(api,width,height) as surface:
        surface.image(image,x,y,w,h);pixels=surface.pixels()
        # Mono source images use COLORONCOLOR, so fitting adds no gray pixels.
        return Pixels(pixels.width,pixels.height,pixels.bgra,image.monochrome)

PATTERNS = ('212222', '222122', '222221', '121223', '121322', '131222', '122213', '122312', '132212', '221213', '221312', '231212', '112232', '122132', '122231', '113222', '123122', '123221', '223211', '221132', '221231', '213212', '223112', '312131', '311222', '321122', '321221', '312212', '322112', '322211', '212123', '212321', '232121', '111323', '131123', '131321', '112313', '132113', '132311', '211313', '231113', '231311', '112133', '112331', '132131', '113123', '113321', '133121', '313121', '211331', '231131', '213113', '213311', '213131', '311123', '311321', '331121', '312113', '312311', '332111', '314111', '221411', '431111', '111224', '111422', '121124', '121421', '141122', '141221', '112214', '112412', '122114', '122411', '142112', '142211', '241211', '221114', '413111', '241112', '134111', '111242', '121142', '121241', '114212', '124112', '124211', '411212', '421112', '421211', '212141', '214121', '412121', '111143', '111341', '131141', '114113', '114311', '411113', '411311', '113141', '114131', '311141', '411131', '211412', '211214', '211232', '2331112')

def barcode(value):
    if not value or len(value)>100 or any(not 32<=ord(c)<=126 for c in value):
        raise ValueError('Use printable ASCII characters in the serial.')
    codes=[104];checksum=104
    for i,c in enumerate(value,1):
        n=ord(c)-32;codes.append(n);checksum+=i*n
    codes.extend([checksum%103,106])
    runs=''.join(PATTERNS[n] for n in codes)
    modules=20+sum(map(int,runs));scale=386//modules
    if scale<1:raise ValueError('Serial is too long for a readable barcode.')
    x=(406-modules*scale)//2+10*scale;bars=[];black=True
    for n in runs:
        width=int(n)*scale
        if black:bars.append((x,width))
        x+=width;black=not black
    return bars

def device(api,kind,fields):
    with Surface(api,406,203) as s:
        if kind=='Student Device':
            for text,y,h,size,bold in zip(fields,(16,49,81,134,157),(33,32,26,23,23),(28,28,22,19,19),(True,False,False,False,False)):
                s.text(text,0,y,406,h,size,bold,smooth=False)
        else:
            serial,location=fields
            if not location.strip():raise ValueError('Enter a location.')
            for x,w in barcode(serial):s.rect(x,18,w,80)
            s.text(serial,0,105,406,32,25,True,smooth=False)
            s.text(location,0,148,406,36,28,smooth=False)
        return s.pixels().thermal()

def brother(api,kind,text,logo,today=None):
    with Surface(api,1020,690) as s:
        if kind=='Visitor':
            width=449;height=round(width*logo.height/logo.width)
            s.image(logo,(1020-width)//2,47,width,height)
            s.text(text,47,165,925,402,183,True,wrap=True)
            s.text('Visitor',59,591,354,47,37,True,align='left')
            today=today or date.today()
            stamp=today.strftime('%b')+f' {today.day}, {today.year}'
            s.text(stamp,512,591,449,47,33)
        else:
            lines=[line.strip() for line in text.splitlines() if line.strip()]
            if not 2<=len(lines)<=7:raise ValueError('Use two to seven address lines.')
            s.text('\n'.join(lines),71,83,878,525,58,False,align='left',wrap=True)
        return s.pixels()


def family(api,text):
    """Family heading followed by separated address lines on Brother mailing stock."""
    lines=[value.strip() for value in text.splitlines() if value.strip()]
    if not 3<=len(lines)<=4 or not lines[0].startswith('The ') or not lines[0].endswith(' Family'):raise ValueError('Review the family mailing label fields.')
    with Surface(api,1020,690) as surface:
        body_height=72*(len(lines)-1);top=(690-(100+26+body_height))//2
        surface.text(lines[0],71,top,878,100,64,True,align='left',wrap=True)
        surface.text('\n'.join(lines[1:]),71,top+126,878,body_height,58,False,align='left',wrap=True)
        return surface.pixels()


class ImageSequence:
    """Sized/reiterable page source without storing a bitmap for every record."""
    def __init__(self,values,renderer):self.values=tuple(values);self.renderer=renderer
    def __len__(self):return len(self.values)
    def __iter__(self):
        for value in self.values:yield self.renderer(value)
