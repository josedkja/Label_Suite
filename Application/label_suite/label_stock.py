"""Supported per-category label stocks and backward-compatible defaults."""
PAPER_SIZES={'2 x 1 in':(2,1),'3.4 x 2.3 in':(3.4,2.3),'4 x 6 in':(4,6),'Letter':(8.5,11),'A4':(8.27,11.69),'Printer default':None}
STANDARD=('2 x 1 in','3.4 x 2.3 in','4 x 6 in','Printer default')
DEFAULT_STOCKS={'Student Device':'2 x 1 in','Docu Cam':'2 x 1 in','Shipping Label':'4 x 6 in','Visitor':'3.4 x 2.3 in','Mailing Address':'3.4 x 2.3 in','QR Generator':'2 x 1 in','Label Designer':'2 x 1 in'}
LABEL_STOCKS={category:STANDARD for category in DEFAULT_STOCKS}
LABEL_STOCKS['Shipping Label']=('4 x 6 in','Letter','A4','Printer default')
LABEL_STOCKS['Label Designer']=('2 x 1 in','3.4 x 2.3 in','4 x 6 in')

def stock_name(settings,category):
    value=settings.get('stocks',{}).get(category)
    return value if value in LABEL_STOCKS[category] else DEFAULT_STOCKS[category]


def printer_for(settings,category,stock=None):
    """An explicit designer size choice takes precedence, including manual selection."""
    if category=='Label Designer':
        stock=stock or stock_name(settings,category)
        choices=settings.get('designer_printers',{})
        if stock in LABEL_STOCKS[category] and stock in choices:return choices[stock]
    return settings.get('printers',{}).get(category,'')
