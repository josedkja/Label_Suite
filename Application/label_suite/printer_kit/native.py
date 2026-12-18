"""Local x64 print spooler and SetupAPI bindings for the integrated Printer Kit."""
import ctypes as c
from contextlib import contextmanager
from pathlib import Path
import csv, os, re, struct
import archive
from protected import system_directory

P=c.c_void_p
U=c.c_uint32
S=c.c_wchar_p
W=c.c_wchar
REF=c.byref
SIZE=c.sizeof
SYSTEM=system_directory() if os.name=='nt' else Path('/unused-windows-system-directory')
if os.name=='nt':
    import winreg
    spool=c.WinDLL('winspool.drv',use_last_error=True,winmode=0x800)
    setup=c.WinDLL('setupapi.dll',use_last_error=True,winmode=0x800)
    spool.AddPrinterW.restype=P
    spool.DeviceCapabilitiesW.restype=c.c_int

class Queue(c.Structure):
    _fields_=[(s,S) for s in 'server name share port driver comment location'.split()]+[
        ('mode',P),('sep',S),('processor',S),('datatype',S),('params',S),('security',P)]+[
        (s,U) for s in 'attributes priority defaultpriority start until status jobs ppm'.split()]

class Driver(c.Structure):
    _fields_=[('level',U),('name',S),('env',S),('unused',P*8),('date',U*2),
              ('version',c.c_uint64),('extra',P*7),('inf',S),('attrs',U),
              ('deps',P),('mindate',U*2),('minver',c.c_uint64)]

class Port(c.Structure):
    _fields_=[('name',W*64),('version',U),('protocol',U),('size',U),('reserved',U),
              ('address',W*49),('community',W*33),('double',U),('queue',W*33),
              ('ip',W*16),('pad',c.c_byte*540),('number',U),('snmp',U),('index',U)]

class Defaults(c.Structure):
    _fields_=[('data',P),('mode',P),('access',U)]

class Form(c.Structure):
    _fields_=[('flags',U),('name',S),('width',c.c_int),('height',c.c_int),('bounds',c.c_int*4)]

def check(ok):
    if not ok:raise c.WinError(c.get_last_error())

@contextmanager
def opened(name,admin=False):
    h=P()
    opts=Defaults(None,None,1)
    check(spool.OpenPrinterW(name,REF(h),REF(opts) if admin else None))
    try:yield h
    finally:spool.ClosePrinter(h)

def records(fn,args,kind):
    need=U();count=U()
    if fn(*args,None,0,REF(need),REF(count)):return []
    if not 0<need.value<=128*1024**2:check(False)
    buf=c.create_string_buffer(need.value)
    check(fn(*args,buf,SIZE(buf),REF(need),REF(count)))
    if count.value*SIZE(kind)>SIZE(buf):raise ValueError('Invalid spooler response')
    return (kind*count.value).from_buffer(buf)

def drivers():
    return [dict(name=d.name,version=str(d.version),inf=d.inf) for d in
            records(spool.EnumPrinterDriversW,(None,'Windows x64',8),Driver) if d.name]

def port(name):
    if not name or chr(92) in name:return None
    key=r'SYSTEM\CurrentControlSet\Control\Print\Monitors\Standard TCP/IP Port\Ports'
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,key+chr(92)+name) as k:
            def value(n,default=''):
                try:return winreg.QueryValueEx(k,n)[0]
                except FileNotFoundError:return default
            protocol=value('Protocol',0)
            if protocol not in (1,2):return None
            return dict(Name=name,HostAddress=value('HostName') or value('IPAddress'),
                        Protocol=protocol,PortNumber=value('PortNumber',515 if protocol==2 else 9100),
                        Queue=value('Queue'),ByteCount=bool(value('Double Spool',0)),
                        SNMPEnabled=bool(value('SNMP Enabled',0)),SNMPDevIndex=value('SNMP Index',1),
                        SNMPCommunity=value('SNMP Community') if value('SNMP Enabled',0) else '')
    except (PermissionError,FileNotFoundError):return None

def mode_bytes(h,level):
    need=U()
    spool.GetPrinterW(h,level,None,0,REF(need))
    if not 8<=need.value<=16*1024**2:check(False)
    buf=c.create_string_buffer(need.value)
    check(spool.GetPrinterW(h,level,buf,SIZE(buf),REF(need)))
    ptr=P.from_buffer(buf).value
    if not ptr:return b''
    offset=ptr-c.addressof(buf)
    if not 0<=offset<=SIZE(buf)-76:raise ValueError('Invalid settings address')
    length=sum(struct.unpack_from('<HH',buf,offset+68))
    if length<76 or offset+length>SIZE(buf):raise ValueError('Invalid settings length')
    return buf[offset:offset+length]

def paper(name,portname,raw):
    m=archive.mode_bytes(raw)
    if not m.get('code'):return m
    fn=spool.DeviceCapabilitiesW
    dev=c.create_string_buffer(raw)
    count=fn(name,portname,2,None,dev)
    if not 0<count<=4096:return m
    ids=(c.c_uint16*65536)()
    sizes=(c.c_int32*131072)()
    if fn(name,portname,2,ids,dev)!=count:return m
    if fn(name,portname,3,None,dev)!=count or fn(name,portname,3,sizes,dev)!=count:return m
    hits=[i for i in range(count) if ids[i]==m['code']]
    if len(hits)==1:
        i=hits[0]*2
        if sizes[i]>0 and sizes[i+1]>0:m.update(width=sizes[i]/254,height=sizes[i+1]/254)
    return m

def queues(media=True):
    versions={x['name']:x['version'] for x in drivers()}
    result=[]
    for q in records(spool.EnumPrintersW,(6,None,2),Queue):
        m={}
        if media:
            try:
                with opened(q.name) as h:m=paper(q.name,q.port,mode_bytes(h,9) or mode_bytes(h,8))
            except (OSError,ValueError):pass
        result.append(dict(name=q.name,driver=q.driver,portname=q.port,port=port(q.port),
                           version=versions.get(q.driver),media=m,state='Offline' if q.status&128 else 'Installed'))
    return sorted(result,key=lambda r:r['name'].casefold())

def details(name,base):
    notes=[]
    with opened(name) as h:
        for level in (8,9):
            try:
                raw=mode_bytes(h,level)
                if raw:(base/f'mode{level}.bin').write_bytes(raw)
            except (ValueError,OSError) as exc:notes.append(str(exc))
        try:
            with (base/'Forms.csv').open('w',encoding='utf-8-sig',newline='') as f:
                out=csv.writer(f);out.writerow(['Name','Width microns','Height microns','Left','Top','Right','Bottom'])
                for item in records(spool.EnumFormsW,(h,1),Form):
                    out.writerow([item.name,item.width,item.height,*item.bounds])
        except OSError as exc:notes.append(str(exc))
    return notes

def inf_path(source,published):
    output=c.create_unicode_buffer(32768)
    if published:
        check(setup.SetupGetInfPublishedNameW(str(source),output,len(output),None))
    else:
        check(setup.SetupGetInfDriverStoreLocationW(str(source),None,None,output,len(output),None))
    return Path(output.value)

def ensure_port(p,create):
    current=port(p['Name'])
    if current:
        keys=['HostAddress','Protocol','PortNumber','SNMPEnabled']
        if p['Protocol']==2:keys+=['Queue','ByteCount']
        if p['SNMPEnabled']:keys+=['SNMPCommunity','SNMPDevIndex']
        for key in keys:
            if current[key]!=p.get(key):raise ValueError('Port conflict: '+key)
        return True
    if not create:return False
    data=Port()
    data.version=1;data.size=SIZE(data)
    data.protocol=p['Protocol'];data.number=p['PortNumber']
    data.double=int(bool(p.get('ByteCount')))
    data.snmp=int(bool(p.get('SNMPEnabled')));data.index=int(p.get('SNMPDevIndex') or 1)
    for attr,val,limit in [('name',p['Name'],64),('address',p['HostAddress'],49),
                           ('community',p.get('SNMPCommunity') or '',33),('queue',p.get('Queue') or '',33)]:
        if not isinstance(val,str) or chr(0) in val or len(val.encode('utf-16-le'))>=limit*2:
            raise ValueError('Invalid TCP/IP field '+attr)
        setattr(data,attr,val)
    if re.fullmatch(r'[0-9.]{7,15}',data.address):data.ip=data.address
    needed=U();status=U();out=Port()
    with opened(',XcvMonitor Standard TCP/IP Port',True) as h:
        xcv=getattr(spool,'XcvDataW',None) or spool.XcvData
        check(xcv(h,'AddPort',REF(data),SIZE(data),REF(out),SIZE(out),REF(needed),REF(status)))
        if status.value:raise c.WinError(status.value)
    if not ensure_port(p,False):raise ValueError('Port not found after creation')
    return True

def preflight(r):
    name=r['name'];p=r['port'];driver=r['driver']
    if any(not isinstance(v,str) or not v or chr(0) in v for v in (name,driver,p['Name'],p['HostAddress'])) or any(chr(92) in v for v in (name,p['Name'])):
        raise ValueError('Only local TCP/IP queues can be installed')
    for value,limit in ((p['Name'],64),(p['HostAddress'],49),(p.get('SNMPCommunity') or '',33),(p.get('Queue') or '',33)):
        if not isinstance(value,str) or len(value.encode('utf-16-le'))>=limit*2 or any(ord(c)<32 for c in value):
            raise ValueError('Invalid TCP/IP port data')
    q=next((x for x in queues(False) if x['name'].casefold()==name.casefold()),None)
    if q and (q['driver']!=driver or q['portname']!=p['Name']):raise ValueError('Printer name conflict')
    port_exists=ensure_port(p,False)
    d=next((item for item in drivers() if item['name'].casefold()==driver.casefold()),None)
    if not d and not r.get('inf'):raise ValueError('Driver missing. Obtain the signed matching driver or export with drivers first.')
    if d and d['version']!=r['version']:raise ValueError('Installed driver version conflicts with the package')
    return q,port_exists,d


class NewQueue:
    """Hold the handle returned by AddPrinter; never delete by a supplied name."""
    def __init__(self,handle):
        self.handle=P(handle)
    def close(self):
        if self.handle:
            spool.ClosePrinter(self.handle)
            self.handle=None
    def remove_if_unused(self):
        needed=U()
        spool.GetPrinterW(self.handle,2,None,0,REF(needed))
        if not SIZE(Queue)<=needed.value<=16*1024*1024:return False
        buf=c.create_string_buffer(needed.value)
        check(spool.GetPrinterW(self.handle,2,buf,SIZE(buf),REF(needed)))
        q=Queue.from_buffer(buf)
        if q.jobs or q.attributes & 8:return False
        check(spool.DeletePrinter(self.handle))
        return True


def install(r,run):
    name=r['name'];p=r['port'];driver=r['driver']
    q,port_exists,d=preflight(r)
    added=not d
    def active():return next((item for item in drivers() if item['name'].casefold()==driver.casefold()),None)
    if not d:
        run([SYSTEM/'pnputil.exe','/add-driver',r['inf']])
        if not active():
            run([SYSTEM/'rundll32.exe',str(SYSTEM/'printui.dll')+',PrintUIEntry','/ia','/q','/m',driver,'/f',r['inf']])
        d=active()
    if not d or d['version']!=r['version']:raise ValueError('Matching driver version could not be registered')
    ensure_port(p,True)
    created=None
    if not q:
        info=Queue();info.name=name;info.port=p['Name'];info.driver=driver
        info.processor='winprint';info.datatype='RAW';info.attributes=64
        handle=spool.AddPrinterW(None,2,REF(info));check(handle)
        created=NewQueue(handle)
    return {'queue':created,'driver_added':added,'port_added':not port_exists}
