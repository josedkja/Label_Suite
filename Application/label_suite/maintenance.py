"""Bounded, leased per-user application caches; never user labels or credentials."""
from contextlib import contextmanager,nullcontext
import json
from pathlib import Path
import re
import shutil
import time
from .security import local,tree,data_path,known,atomic_bytes,event
from . import VERSION
from .windows import API,Mutex

MARKER='.label-suite-cache-v1'
KINDS=('Updates','Recovery','UninstallHelper')

def locate(path):
    path=local(path)
    for kind in KINDS:
        base=data_path(kind)
        for item in (path,*path.parents):
            if item.parent==base and re.fullmatch('[a-f0-9]{32}',item.name):return kind,item
    return None

def mark(path):
    found=locate(path)
    if found:
        root=found[1];atomic_bytes(root/MARKER,b'Label Suite managed cache v1\n')

@contextmanager
def cache_lease(path):
    found=locate(path)
    if not found:yield;return
    api=API();lock=None
    try:
        lock=Mutex(api,'Local\\LabelSuite.Cache.'+found[1].name)
        if not lock.acquire(0):raise OSError('This cached package is already in use.')
        mark(path);yield
    finally:
        if lock:lock.close()
        api.shutdown()

def prune_cache(base,keep,active=lambda path:False,now=None,retain=2,guard=None,min_age=600,eligible=lambda path:True):
    """Only owned UUID directories under the exact base and selected age policy."""
    base=local(base);now=time.time() if now is None else now
    if not base.is_dir():return 0
    candidates=[]
    for path in base.iterdir():
        if not re.fullmatch('[a-f0-9]{32}',path.name):continue
        path=local(path)
        if path.is_dir() and local(path/MARKER).is_file():candidates.append(path)
    candidates.sort(key=lambda p:p.stat().st_mtime,reverse=True)
    protected=set(candidates[:retain])|{local(p) for p in keep};removed=0
    for path in candidates:
        if path in protected or now-path.stat().st_mtime<min_age or active(path) or not eligible(path):continue
        try:
            with (guard(path) if guard else nullcontext(True)) as allowed:
                if allowed:shutil.rmtree(tree(path));removed+=1
        except OSError:pass  # A locked runtime remains for a later pass.
    return removed

def runtime_busy(folder):
    from .app_shutdown import ClosingWindows
    package=folder/'Package/Label-Suite/Application'
    if not package.is_dir():package=folder/'Application'
    if not package.is_dir():package=folder
    windows=ClosingWindows(package)
    try:return bool(windows.request(close=False))
    finally:windows.close()


def adopt_verified(base):
    """Migrate recognizable legacy packages only; never unknown helper folders."""
    from .updates import verify_application
    if not base.is_dir():return
    for folder in list(base.iterdir())[:64]:
        if not re.fullmatch('[a-f0-9]{32}',folder.name):continue
        folder=local(folder)
        if local(folder/MARKER).exists() or runtime_busy(folder):continue
        package=folder/'Package/Label-Suite/Application' if base.name=='Updates' else folder/'Application'
        try:
            with local(package/'MANIFEST.json').open('rb') as stream:raw=stream.read(4*1024*1024+1)
            if len(raw)>4*1024*1024:continue
            verify_application(package,json.loads(raw)['version']);mark(package)
        except (OSError,ValueError,KeyError,TypeError):continue


def installed_root():return local(known('data')/'Programs'/'DKJA'/'Label Suite')

def read_small(path,limit=4096):
    with local(path).open('rb') as stream:raw=stream.read(limit+1)
    if len(raw)>limit:raise ValueError('Metadata exceeds limit.')
    return raw

def healthy_install():
    try:
        if data_path('PendingInstall.json').exists():return False
        root=installed_root();identity=read_small(root/'INSTALL-ID').decode('ascii').strip()
        record=json.loads(read_small(data_path('VerifiedInstall.json')))
        return re.fullmatch('[a-f0-9]{32}',identity) is not None and isinstance(record,dict) and record=={'version':VERSION,'install_id':identity}
    except (OSError,ValueError,TypeError):return False

def confirm_install(package):
    from .updates import verify_application
    from .setup import SETUP_LOCK
    package=local(package)
    if package!=installed_root():return False
    api=API();lock=None
    try:
        lock=Mutex(api,SETUP_LOCK)
        if not lock.acquire(0):return False
        identity=read_small(package/'INSTALL-ID').decode('ascii').strip()
        if not re.fullmatch('[a-f0-9]{32}',identity):return False
        verify_application(package,VERSION,allow_layouts=True)
        if read_small(package/'INSTALL-ID').decode('ascii').strip()!=identity:return False
        atomic_bytes(data_path('VerifiedInstall.json'),json.dumps({'version':VERSION,'install_id':identity}).encode())
        pending_path=data_path('PendingInstall.json')
        if pending_path.exists():
            try:
                pending=json.loads(read_small(pending_path))
                if isinstance(pending,dict) and pending.get('version')==VERSION and re.fullmatch('[a-f0-9]{32}',pending.get('token','')) and (pending.get('committed_id')==identity or 'initial_id' in pending and pending['initial_id']!=identity):pending_path.unlink()
            except (OSError,ValueError,TypeError):pass
        return True
    finally:
        if lock:lock.close()
        api.shutdown()

def completed_update(folder):
    from .updates import version
    try:
        package=folder/'Package/Label-Suite/Application'
        manifest=json.loads(read_small(package/'MANIFEST.json',4*1024*1024))
        return version(manifest['version'])<=version(VERSION)
    except (OSError,ValueError,KeyError,TypeError):return False

def clear_legacy_logs():
    folder=data_path('Logs')
    if folder.is_dir():
        for path in folder.glob('*.log'):
            try:local(path).unlink()
            except OSError:pass

def clear_previous_folders(api):
    from .updates import verify_application
    from .setup import SETUP_LOCK
    root=installed_root()
    if not root.parent.is_dir():return
    for path in root.parent.glob('Label Suite.previous-*'):
        if not re.fullmatch(r'Label Suite\.previous-[a-f0-9]{32}',path.name):continue
        try:
            path=local(path)
            if runtime_busy(path):continue
            obj=json.loads(read_small(path/'MANIFEST.json',4*1024*1024));verify_application(path,obj['version'],allow_layouts=True)
            lock=Mutex(api,SETUP_LOCK)
            try:
                if lock.acquire(0) and healthy_install() and not runtime_busy(path):shutil.rmtree(tree(path))
            finally:lock.close()
        except (OSError,ValueError,KeyError,TypeError):continue


def maintain():
    """Background task; serialize maintenance and skip every leased cache."""
    api=API();setup=None
    try:
        setup=Mutex(api,r'Local\LabelSuite.Maintenance')
        if not setup.acquire(0):return
        @contextmanager
        def guard(path):
            from .setup import SETUP_LOCK
            setup_guard=Mutex(api,SETUP_LOCK);lock=Mutex(api,'Local\\LabelSuite.Cache.'+path.name)
            try:
                acquired=setup_guard.acquire(0) and lock.acquire(0)
                yield acquired and (not healthy or healthy_install()) and not runtime_busy(path)
            finally:lock.close();setup_guard.close()
        adopt_verified(data_path('Updates'));adopt_verified(data_path('Recovery'))
        healthy=healthy_install()
        if healthy:
            prune_cache(data_path('Updates'),[],retain=0,guard=guard,min_age=0,eligible=completed_update)
            prune_cache(data_path('Recovery'),[],retain=0,guard=guard,min_age=0)
            from .setup import SETUP_LOCK
            pointer_lock=Mutex(api,SETUP_LOCK)
            try:
                if pointer_lock.acquire(0) and healthy_install():
                    marker=data_path('Recovery/previous.json')
                    if marker.is_file():
                        try:
                            obj=json.loads(read_small(marker));target=local(obj['folder'])
                            if target.parent.parent==data_path('Recovery') and not target.exists():marker.unlink()
                        except (OSError,ValueError,KeyError,TypeError):pass
            finally:pointer_lock.close()
            clear_previous_folders(api);clear_legacy_logs()
        else:
            # Startup verification has not succeeded; preserve recovery copies.
            prune_cache(data_path('Updates'),[],retain=2,guard=guard,eligible=completed_update)
        prune_cache(data_path('UninstallHelper'),[],retain=0,guard=guard)
    except Exception as exc:event(data_path('Diagnostics'),'cache_cleanup_failed',error=exc)
    finally:
        if setup:setup.close()
        api.shutdown()
