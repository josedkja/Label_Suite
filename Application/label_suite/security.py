"""Local file policy, redacted diagnostic events and literal JSONL inventory."""
import ctypes
import json
import ntpath
import os
import re
from collections import deque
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

def private_defaults(settings):
    """Save opaque local references instead of queue names or network paths."""
    import hashlib
    def encode(value):
        if not value or value.startswith('queue-v1:'):return value
        salt=os.urandom(16).hex()
        return 'queue-v1:'+salt+':'+hashlib.sha256((salt+value.casefold()).encode()).hexdigest()
    return {**settings,**{key:{k:encode(v) for k,v in settings.get(key,{}).items()}
                          for key in ('printers','designer_printers')}}

def restore_defaults(settings,installed,keep_missing=False):
    import hashlib
    def lookup(value):
        if not value.startswith('queue-v1:'):return value
        parts=value.split(':')
        if len(parts)!=3:return ''
        _,salt,expected=parts
        return next((n for n in installed if hashlib.sha256((salt+n.casefold()).encode()).hexdigest()==expected),value if keep_missing else '')
    return {**settings,**{key:{k:lookup(v) for k,v in settings.get(key,{}).items()}
                          for key in ('printers','designer_printers')}}

def save_settings(path, settings):
    payload = json.dumps(settings, indent=2, ensure_ascii=False).encode('utf-8')
    path = local(path)
    if path.exists():
        # Never replace a good recovery backup with a corrupt original.
        try:previous=_load_settings(path)
        except (OSError,ValueError,TypeError,RecursionError):pass
        else:
            backup=path.read_bytes()
            if path.name.casefold()=='printerdefaults.json' or any(v.startswith('queue-v1:') for key in ('printers','designer_printers') for v in settings.get(key,{}).values()):
                backup=json.dumps(private_defaults(previous)).encode()
            atomic_bytes(local(str(path)+'.bak'),backup)
    atomic_bytes(path, payload)

from .label_stock import LABEL_STOCKS

def bounded_json(raw,limit=128*1024,max_depth=32):
    """Bound nesting before invoking the recursive JSON decoder; ignore string braces."""
    if len(raw)>limit:raise ValueError('JSON exceeds its size limit.')
    if isinstance(raw,bytes):raw=raw.decode('utf-8-sig')
    quoted=False;escaped=False;depth=0
    for char in raw:
        if quoted:
            if escaped:escaped=False
            elif char=='\\':escaped=True
            elif char=='"':quoted=False
        elif char=='"':quoted=True
        elif char in '[{':
            depth+=1
            if depth>max_depth:raise ValueError('JSON nesting exceeds its limit.')
        elif char in ']}':depth-=1
    try:return json.loads(raw)
    except RecursionError:raise ValueError('JSON nesting exceeds its limit.') from None


def _load_settings(path):
    result = {'order':list(CATEGORIES), 'printers':{c:'' for c in CATEGORIES}, 'enabled':{c:True for c in CATEGORIES},'stocks':{'Shipping Label':'4 x 6 in','QR Generator':'2 x 1 in'},'designer_printers':{}}
    path = local(path)
    if not path.exists():
        return result
    if path.stat().st_size > 128*1024:
        raise ValueError('Settings file is too large.')
    with path.open('rb') as stream:obj=bounded_json(stream.read(128*1024+1))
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

def load_settings(path,recover=False,notice=lambda text:None):
    """Recover only validated local preferences; never erase the damaged original."""
    try:return _load_settings(path)
    except (OSError,ValueError,TypeError,RecursionError):
        if not recover:raise
    backup=local(str(local(path))+'.bak')
    try:
        if backup.is_file():
            result=_load_settings(backup)
            notice('Settings could not be read. The last valid backup was loaded. Review settings before saving; the original file was kept.')
            return result
    except (OSError,ValueError,TypeError,RecursionError):pass
    # Obtain defaults without following another user-controlled filename.
    result={'order':list(CATEGORIES),'printers':{c:'' for c in CATEGORIES},'enabled':{c:True for c in CATEGORIES},'stocks':{'Shipping Label':'4 x 6 in','QR Generator':'2 x 1 in'},'designer_printers':{}}
    notice('Settings and their backup could not be read. Default settings were loaded. The original files were kept; review settings before saving.')
    return result

EVENTS = {'startup','startup_failed','settings_saved','settings_failed','print_submitted','print_failed','inventory_failed','install_begin','install_phase','install_failed','install_done','uninstall_begin','uninstall_done','diagnostic_export','runtime_checked','print_debug','update_failed','automatic_restart_failed','cache_cleanup_failed'}

PRINT_METRICS={"physical_px_w","physical_px_h","printable_w","printable_h","offset_x","offset_y","source_w","source_h","dest_x","dest_y","dest_w","dest_h","shift_x","shift_y","scale_percent","actual_size","stage","code","custom_attempt","rotated","expected_w","expected_h","actual_w","actual_h","copies","pages","devmode_bytes","using_saved","orientation","paper_id","dm_width","dm_length","dpi_x","dpi_y","os_error"}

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
    records=deque(maxlen=5000)
    for f in sorted(local(directory).glob('events-*.jsonl'))[-32:]:
        for row in jsonl_tail(f):
            code=row.get('event');number=row.get('version');phase=row.get('phase')
            if not isinstance(code,str) or code not in EVENTS or type(phase) is not int:continue
            if not isinstance(number,str) or not re.fullmatch(r'(?:0|[1-9][0-9]{0,3})(?:\.(?:0|[1-9][0-9]{0,3})){2}',number):continue
            kind=row.get('error_type');os_error=row.get('os_error')
            if 'error_type' in row and kind not in ('InputError','OSError','RuntimeError'):continue
            if 'os_error' in row and type(os_error) is not int:continue
            try: stamp=datetime.fromisoformat(row['time']).isoformat()
            except (ValueError,KeyError,TypeError):continue
            record={'time':stamp,'version':number,'event':code,'phase':phase}
            if 'error_type' in row:record['error_type']=kind
            if 'os_error' in row:record['os_error']=os_error
            if isinstance(row.get('metrics'),dict):
                record['metrics']={k:v for k,v in row['metrics'].items() if k in PRINT_METRICS and type(v) is int}
            records.append(record)
    atomic_bytes(target, json.dumps(list(records),indent=2).encode('utf-8'))


def inventory_append(path, serial, location, copies, printer):
    """Deliberate local operational data, never a diagnostic export or CSV formula."""
    path=local(path);path.parent.mkdir(parents=True,exist_ok=True)
    entry={'time':datetime.now(timezone.utc).isoformat(),'serial':serial,'copies':int(copies)}
    if location:entry['location']=location
    if printer:entry['printer']=printer
    with path.open('a',encoding='utf-8',newline='\n') as f:
        f.write(json.dumps(entry,ensure_ascii=False)+'\n'); f.flush();os.fsync(f.fileno())
