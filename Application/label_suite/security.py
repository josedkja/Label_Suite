"""Local file policy, redacted diagnostic events and literal JSONL inventory."""
import ctypes
import json
import ntpath
import os
from pathlib import Path
import stat
import tempfile
from datetime import datetime, timezone, timedelta
import uuid
from . import VERSION, CATEGORIES

KNOWN = {'data':'f1b32785-6fba-4fcf-9d55-7b8e7f157091', 'desktop':'b4bfcc3a-db2c-424c-b029-7fe99a87c641', 'programs':'a77f5d77-2e2b-44c3-a6a2-aba601054a51'}

class LocalPathError(ValueError):
    pass

def local(path):
    value = os.fspath(path)
    if os.name == 'nt':
        drive, tail = ntpath.splitdrive(value)
        if len(drive) != 2 or drive[1] != ':' or not tail.startswith(('\\','/')) or ':' in tail or any(ord(c)<32 or c in '<>"|?*' for c in tail):
            raise LocalPathError('Use a full local drive path; network, device and relative paths are blocked.')
        value = ntpath.normpath(value)
        api = ctypes.WinDLL('kernel32', use_last_error=True).GetDriveTypeW
        api.argtypes = [ctypes.c_wchar_p]; api.restype = ctypes.c_uint
        if api(value[:3]) not in (2,3):
            raise LocalPathError('Network or unsupported drive type.')
    elif not os.path.isabs(value):
        raise LocalPathError('An absolute local path is required.')
    p = Path(os.path.abspath(value))
    for item in [*reversed(p.parents), p]:
        try:
            s = item.lstat()
        except FileNotFoundError:
            break
        if stat.S_ISLNK(s.st_mode) or getattr(s, 'st_file_attributes', 0) & 0x400:
            raise LocalPathError('Links, junctions and cloud placeholders are blocked.')
    return p

def tree(path):
    p = local(path)
    if p.is_dir():
        for child in p.iterdir():
            tree(child)
    return p

def known(name):
    if os.name != 'nt':
        raise OSError('Windows is required.')
    shell = ctypes.WinDLL('shell32', use_last_error=True)
    fn = shell.SHGetKnownFolderPath
    fn.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    fn.restype = ctypes.c_long
    guid = ctypes.create_string_buffer(uuid.UUID(KNOWN[name]).bytes_le)
    result = ctypes.c_void_p()
    if fn(guid, 0x4000, None, ctypes.byref(result)) != 0:
        raise OSError('Known folder lookup failed.')
    free = ctypes.WinDLL('ole32').CoTaskMemFree
    free.argtypes = [ctypes.c_void_p]
    try:
        return local(ctypes.wstring_at(result))
    finally:
        free(result)

def data_path(relative=''):
    return local(known('data') / 'DKJALabelSuite' / relative)

def atomic_bytes(path, content):
    path = local(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.label-suite-', suffix='.tmp', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(content); f.flush(); os.fsync(f.fileno())
        local(name)
        os.replace(name, path)
    finally:
        if Path(name).exists():
            local(name).unlink()

def save_settings(path, settings):
    payload = json.dumps(settings, indent=2, ensure_ascii=False).encode('utf-8')
    path = local(path)
    if path.exists():
        atomic_bytes(local(str(path)+'.bak'), path.read_bytes())
    atomic_bytes(path, payload)

from .label_stock import LABEL_STOCKS

def load_settings(path):
    result = {'order':list(CATEGORIES), 'printers':{c:'' for c in CATEGORIES}, 'enabled':{c:True for c in CATEGORIES},'stocks':{'Shipping Label':'4 x 6 in','QR Generator':'2 x 1 in'},'designer_printers':{}}
    path = local(path)
    if not path.exists():
        return result
    if path.stat().st_size > 128*1024:
        raise ValueError('Settings file is too large.')
    obj = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(obj, dict):
        raise ValueError('Invalid settings object.')
    from .model import category_order
    if 'printers' in obj:
        order = obj.get('order', [])
        values = obj.get('printers', {})
    else:
        ids = obj.get('__CategoryOrder', [2,3,0,1,4])
        modes = ['Visitor','Mailing Address','Student Device','Docu Cam','Shipping Label']
        order = [modes[i] for i in ids if isinstance(i,int) and 0 <= i < 5]
        values = dict(obj)
        values.setdefault('Student Device', values.get('Student Replacement',''))
        values.setdefault('Docu Cam', values.get('Serial / Location',''))
    stocks=obj.get('stocks',{})
    if isinstance(stocks,dict):stocks=dict(stocks);stocks.setdefault('Label Designer',stocks.get('2×1 Label Editor'))
    if isinstance(stocks,dict):
        for category,allowed in LABEL_STOCKS.items():
            value=stocks.get(category)
            if isinstance(value,str) and value in allowed:result['stocks'][category]=value
    result['order'] = category_order(order)
    enabled=obj.get('enabled',{})
    if isinstance(enabled,dict):enabled=dict(enabled);enabled.setdefault('Label Designer',enabled.get('2×1 Label Editor',True))
    if isinstance(enabled,dict):
        result['enabled']={c:enabled.get(c,True) is not False for c in CATEGORIES}
    if not any(result['enabled'].values()):result['enabled'][result['order'][0]]=True
    if not isinstance(values,dict):
        raise ValueError('Invalid printer settings.')
    values=dict(values);values.setdefault('Label Designer',values.get('2×1 Label Editor',''))
    for c in CATEGORIES:
        v = values.get(c, '')
        if isinstance(v,str) and len(v)<=1024 and not any(ord(ch)<32 for ch in v):
            result['printers'][c] = v  # Queue identifiers may name installed network queues.
    choices=obj.get('designer_printers',{})
    if isinstance(choices,dict):
        for stock in LABEL_STOCKS['Label Designer']:
            value=choices.get(stock)
            if isinstance(value,str) and len(value)<=1024 and not any(ord(ch)<32 for ch in value):result['designer_printers'][stock]=value
    return result

EVENTS = {'startup','startup_failed','settings_saved','settings_failed','print_submitted','print_failed','inventory_failed','install_begin','install_phase','install_failed','install_done','uninstall_begin','uninstall_done','diagnostic_export','runtime_checked','print_debug','update_failed','automatic_restart_failed','cache_cleanup_failed'}

PRINT_METRICS={"stage","code","custom_attempt","rotated","expected_w","expected_h","actual_w","actual_h","copies","pages","devmode_bytes","using_saved","orientation","paper_id","dm_width","dm_length","dpi_x","dpi_y","os_error"}

def event(directory, code, phase=0, error=None, metrics=None):
    """Never persist exception messages, source lines, machine/account names or input."""
    if code not in EVENTS:return False
    try:
        folder = local(directory); folder.mkdir(parents=True,exist_ok=True)
        now = datetime.now(timezone.utc)
        for f in folder.glob('events-*.jsonl'):
            f = local(f)
            if now.timestamp()-f.stat().st_mtime > 7*86400:
                f.unlink()
        target = local(folder / ('events-'+now.strftime('%Y%m%d')+'.jsonl'))
        if target.exists() and target.stat().st_size > 256*1024:
            target.unlink()
        record = {'time':now.isoformat(),'version':VERSION,'event':code,'phase':int(phase)}
        if metrics is not None:record['metrics']={k:v for k,v in metrics.items() if k in PRINT_METRICS and type(v) is int}
        if error is not None:
            record['error_type'] = 'InputError' if isinstance(error,ValueError) else 'OSError' if isinstance(error,OSError) else 'RuntimeError'
            record['os_error'] = int(getattr(error,'winerror',None) or getattr(error,'errno',None) or 0)
        with target.open('a',encoding='utf-8',newline='\n') as f:
            f.write(json.dumps(record)+'\n')
    except (OSError, ValueError):
        pass  # Diagnostics must not turn a successful print into a retry suggestion.

def jsonl_tail(path,max_bytes=2*1024*1024,max_line=16384):
    """Read a bounded tail; skip partial, oversized, invalid and non-object rows."""
    path=local(path)
    with path.open('rb') as stream:
        size=stream.seek(0,2);start=max(0,size-max_bytes);stream.seek(start)
        raw=stream.read(max_bytes)
    if start:
        split=raw.find(b'\n');raw=raw[split+1:] if split>=0 else b''
    for line in raw.splitlines():
        if not line or len(line)>max_line:continue
        try:
            value=json.loads(line)
            if isinstance(value,dict):yield value
        except (ValueError,TypeError,UnicodeError,RecursionError):continue


def export_diagnostics(directory, target):
    records = []
    for f in sorted(local(directory).glob('events-*.jsonl'))[-32:]:
        for o in jsonl_tail(f):
            if o.get('event') not in EVENTS:continue
            record={k:o[k] for k in ('time','version','event','phase','error_type','os_error') if k in o and isinstance(o[k],(str,int))}
            if isinstance(o.get('metrics'),dict):record['metrics']={k:v for k,v in o['metrics'].items() if k in PRINT_METRICS and type(v) is int}
            records.append(record)
            if len(records)>5000:del records[:len(records)-5000]
    # Reconstruct from safe, allowlisted fields; reject manually inserted strings.
    safe=[]
    for o in records:
        if o.get('version') != VERSION or not isinstance(o.get('phase'),int):continue
        if any(k in o and (not isinstance(o[k],int)) for k in ('os_error',)):continue
        if 'error_type' in o and o['error_type'] not in ('InputError','OSError','RuntimeError'):continue
        try: o['time']=datetime.fromisoformat(o['time']).isoformat()
        except (ValueError,KeyError,TypeError):continue
        safe.append(o)
    atomic_bytes(target, json.dumps(safe,indent=2).encode('utf-8'))

def inventory_append(path, serial, location, copies, printer):
    """Deliberate local operational data, never a diagnostic export or CSV formula."""
    path=local(path);path.parent.mkdir(parents=True,exist_ok=True)
    entry={'time':datetime.now(timezone.utc).isoformat(),'serial':serial,'location':location,'copies':int(copies),'printer':printer}
    with path.open('a',encoding='utf-8',newline='\n') as f:
        f.write(json.dumps(entry,ensure_ascii=False)+'\n'); f.flush();os.fsync(f.fileno())
