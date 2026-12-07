"""Bounded, leased per-user application caches; never user labels or credentials."""
from contextlib import contextmanager,nullcontext
import json
from pathlib import Path
import re
import shutil
import time
from .security import local,tree,data_path,atomic_bytes,event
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

def prune_cache(base,keep,active=lambda path:False,now=None,retain=2,guard=None):
    """Only owned UUID directories, at least ten minutes old, under exact base."""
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
        if path in protected or now-path.stat().st_mtime<600 or active(path):continue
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


def maintain():
    """Background task; serialize maintenance and skip every leased cache."""
    from .updates import previous
    api=API();setup=None
    try:
        setup=Mutex(api,r'Local\LabelSuite.Maintenance')
        if not setup.acquire(0):return
        @contextmanager
        def guard(path):
            lock=Mutex(api,'Local\\LabelSuite.Cache.'+path.name)
            try:
                acquired=lock.acquire(0)
                yield acquired and not runtime_busy(path)
            finally:lock.close()
        adopt_verified(data_path('Updates'));adopt_verified(data_path('Recovery'))
        prune_cache(data_path('Updates'),[],retain=2,guard=guard)
        try:
            package,number=previous();mark(package)
            prune_cache(data_path('Recovery'),[package.parent],retain=1,guard=guard)
        except (OSError,ValueError,KeyError,TypeError):pass
        prune_cache(data_path('UninstallHelper'),[],retain=0,guard=guard)
    except Exception as exc:event(data_path('Diagnostics'),'cache_cleanup_failed',error=exc)
    finally:
        if setup:setup.close()
        api.shutdown()
