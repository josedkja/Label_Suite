from pathlib import Path
import csv, io, json, re, struct, zipfile, shutil, hashlib
import xml.etree.ElementTree as ET

def digest(path):
    with open(path,'rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def unpack(path,root):
    with zipfile.ZipFile(path) as z:
        if len(z.infolist())>15000 or sum(x.file_size for x in z.infolist())>2_000_000_000:
            raise ValueError('Archive exceeds 2 GB or 15,000 files')
        seen=set()
        for obj in z.infolist():
            n=obj.filename.rstrip('/')
            if any(not s or s.endswith((' ','.')) or re.search(r'[<>:"\\|?*\x00-\x1f]',s) or
                   re.match(r'(?i)^(con|prn|aux|nul|com\d|lpt\d)(\.|$)',s) for s in n.split('/')):
                raise ValueError('Unsafe ZIP path')
            if n.casefold() in seen: raise ValueError('Duplicate ZIP entry')
            seen.add(n.casefold())
            dest=root/n
            if not obj.is_dir():
                dest.parent.mkdir(parents=True,exist_ok=True)
                with z.open(obj) as src,dest.open('xb') as out: shutil.copyfileobj(src,out)

def verify_zip(root,target):
    records=json.loads((root/'PrinterKit.json').read_text(encoding='utf-8'))
    with zipfile.ZipFile(target) as z:
        if z.testzip() is not None:raise ValueError('ZIP integrity check failed')
        if len(z.infolist())>15000 or sum(x.file_size for x in z.infolist())>2_000_000_000:
            raise ValueError('Export exceeds import limits. Select fewer printers.')
        for r in records:
            if not r.get('inf'):continue
            files=r['driver_files']
            if r['inf'].removeprefix('driver/') not in files:raise ValueError('Driver INF absent from file list')
            for n,expected in files.items():
                with z.open(r['id']+'/driver/'+n) as src:
                    if hashlib.file_digest(src,'sha256').hexdigest()!=expected:raise ValueError('Driver ZIP mismatch: '+n)

def pack(root,target):
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
        for f in root.rglob('*'):
            if f.is_file() and f.name!='request.json': z.write(f,f.relative_to(root))

def mode(f):
    if not f.exists():return {}
    return mode_bytes(f.read_bytes())

def mode_bytes(b):
    if len(b)<84 or sum(struct.unpack_from('<HH',b,68))!=len(b):return {}
    fields,orientation,code,h,w=struct.unpack_from('<Ihhhh',b,72)
    m={}
    if fields&1:m['landscape']=orientation==2
    if fields&2:m['code']=code
    if fields&12==12 and w>0 and h>0:m.update(width=w/254,height=h/254)
    if fields&65536:m['stock']=b[102:166].decode('utf-16le','replace').split(chr(0))[0]
    return m

def describe(m):
    if not m:return 'Unknown'
    title=m.get('stock','')
    if m.get('width') and m.get('height'):
        size=f"{m['width']:.3g} × {m['height']:.3g} in"
        if title and title.lower()!='custom':size=title+'  ('+size+')'
    else:size=title or 'Custom'
    return size+('  •  Landscape' if m.get('landscape') else '  •  Portrait' if 'landscape' in m else '')

def differences(a,b):
    return [k for k in ('width','height','code','landscape','stock') if k in a and
            (k not in b or (abs(a[k]-b[k])>.015 if k in ('width','height') else a[k]!=b[k]))]

def fields(f):
    if f.stat().st_size>16000000:raise ValueError('XML too large')
    d={}
    for el in ET.parse(f).iter():
        if el.get('N'):d.setdefault(el.get('N'),el.text or '')
    return d

def legacy(base):
    result=[]
    with (base/'Paper-and-labels.csv').open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
    for sub in sorted(base.iterdir()):
        if not sub.is_dir() or not sub.name.isdecimal():continue
        q=fields(sub/'Queue.xml')
        d=fields(sub/'Driver.xml')
        p=fields(sub/'Port.xml') if (sub/'Port.xml').exists() else {}
        port=None
        if p.get('PrinterHostAddress') and p.get('Protocol') in ('1','2'):
            port=dict(Name=p['Name'],HostAddress=p['PrinterHostAddress'],Protocol=int(p['Protocol']),
                      PortNumber=int(p['PortNumber']),Queue=p.get('LprQueueName',''),ByteCount=p.get('LprByteCounting')=='true',
                      SNMPEnabled=p.get('SNMPEnabled')=='true',SNMPCommunity=p.get('SNMPCommunity',''),SNMPDevIndex=int(p.get('SNMPIndex') or 1))
        m=mode(sub/'Machine.bin')
        for row in rows:
            if row['Folder']==sub.name and row['Source'].startswith('Current user') and row['Width_in']:
                m=dict(stock=row['Stock'],width=float(row['Width_in']),height=float(row['Height_in']),landscape=row['Orientation']=='Landscape')
                if row['PaperCode']:m['code']=int(row['PaperCode'])
        result.append(dict(id=sub.name,name=q['Name'],driver=d['Name'],version=d['DriverVersion'],port=port,media=m,
                           machine=mode(sub/'Machine.bin'),personal=(sub/'User.bin').exists(),kind='snapshot'))
    return result

def read(root):
    found=[p for p in root.rglob('*') if p.name in ('queues.json','Paper-and-labels.csv','PrinterKit.json') and p.is_file()]
    if len(found)!=1:raise ValueError('Open one Printer Kit export or ZIP a single Deployment folder.')
    f=found[0];base=f.parent
    if f.suffix=='.csv':items=legacy(base)
    else:
        if f.stat().st_size>5000000:raise ValueError('Manifest too large')
        items=json.loads(f.read_text(encoding='utf-8-sig'))
        if isinstance(items,dict):items=[items]
        if f.name=='queues.json':
            items=[dict(id=str(r['Id']),name=r['Name'],driver=r['Driver'],version=str(r['Version']),port=r['Port'],
                        inf=(r.get('Inf') or '').replace(chr(92),'/'),personal=(base/str(r['Id'])/'user.dat').exists(),kind='v1') for r in items]
    seen=set()
    for r in items:
        if not re.fullmatch('[0-9]{1,6}',r['id']) or r['id'] in seen:raise ValueError('Invalid printer number')
        seen.add(r['id'])
        if any(not isinstance(r.get(k),str) or not r[k] or re.search(r'["\x00-\x1f]',r[k]) for k in ('driver','name')):raise ValueError('Invalid printer name')
        sub=base/r['id']
        if r.get('inf'):
            inf=r['inf']
            if not isinstance(inf,str):raise ValueError('Invalid driver file')
            file=(sub/inf).resolve()
            if not file.is_relative_to(sub.resolve()) or file.suffix.lower()!='.inf' or not file.is_file():raise ValueError('Invalid driver file')
            if f.name=='PrinterKit.json':
                hashes=r.get('driver_files')
                if not isinstance(hashes,dict) or not hashes or not inf.startswith('driver/') or inf[7:] not in hashes:
                    raise ValueError('Bundled drivers require a complete file manifest')
                if any(not isinstance(v,str) or not re.fullmatch('[0-9a-f]{64}',v) for v in hashes.values()):
                    raise ValueError('Invalid driver file hash')
                from engine import package_files
                if package_files(sub/'driver')!=hashes or not any(n.lower().endswith('.cat') and (sub/'driver'/n).stat().st_size for n in hashes):
                    raise ValueError('Driver integrity or catalog check failed: '+r['name'])
            else:
                # Historical exports can restore preferences but may not stage a driver.
                r['inf']=''
        elif r.get('driver_files'):
            raise ValueError('A driver manifest has no referenced INF')
        if r.get('kind')!='v1':
            r['personal']=bool(r.get('personal') and (sub/'PrintUI-u.dat').exists())
    if not items:raise ValueError('Empty export')
    return base,items

def status(r,drivers):
    if not r.get('port'):return 'Unsupported port'
    v=drivers.get(r['driver'].lower())
    if v:return 'Ready' if v==r.get('version') else 'Version conflict'
    return 'Driver bundled' if r.get('inf') else 'Needs driver'
