"""Opt-in GitHub Release updates. No credentials, elevation or label-data uploads."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path,PurePosixPath
import re
import shutil
import ssl
import stat
import subprocess
import time
from urllib.error import HTTPError,URLError
from urllib.parse import urlsplit
from urllib.request import Request,build_opener,HTTPSHandler,HTTPRedirectHandler,ProxyHandler
import uuid
import zipfile
from . import VERSION
from .security import local,tree,data_path,atomic_bytes

REPOSITORY='josedkja/Label_Suite'
API=f'https://api.github.com/repos/{REPOSITORY}/releases/latest'
MAX_ZIP=512*1024*1024
MAX_TREE=1536*1024*1024
MAX_FILES=12000
REQUIRED={'install.pyw','app.pyw','uninstall.pyw','cleanup.pyw','Runtime/python.exe','Runtime/pythonw.exe','Runtime/python314.dll','Runtime/DLLs/_tkinter.pyd','Runtime/tcl/tk9.0/tk.tcl','label_suite/__init__.py'}
CDN={'github.com','release-assets.githubusercontent.com','objects.githubusercontent.com'}

class UpdateError(ValueError):pass

def version(value):
    if not isinstance(value,str) or not re.fullmatch(r'v?\d{1,4}\.\d{1,4}\.\d{1,4}',value):raise UpdateError('A stable three-part version is required.')
    return tuple(map(int,value.removeprefix('v').split('.')))

def allowed_url(value,metadata=False):
    if not isinstance(value,str) or any(ord(c)<32 for c in value):raise UpdateError('Unsafe update address.')
    try:p=urlsplit(value);port=p.port
    except ValueError:raise UpdateError('Unsafe update address.') from None
    hosts={'api.github.com'} if metadata else CDN
    if p.scheme!='https' or p.hostname not in hosts or port not in (443,None) or p.username is not None or p.password is not None or p.fragment:raise UpdateError('Update address is outside the allowed GitHub HTTPS hosts.')
    if metadata and value!=API:raise UpdateError('Release metadata cannot redirect outside the configured repository.')
    return value

class Redirect(HTTPRedirectHandler):
    def __init__(self,metadata):super().__init__();self.metadata=metadata
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        allowed_url(newurl,self.metadata)
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def connect(url,metadata=False):
    allowed_url(url,metadata)
    opener=build_opener(ProxyHandler({}),HTTPSHandler(context=ssl.create_default_context()),Redirect(metadata))
    return opener.open(Request(url,headers={'User-Agent':'Label-Suite/'+VERSION,'Accept':'application/vnd.github+json' if metadata else 'application/octet-stream'}),timeout=20)

@dataclass(frozen=True)
class Release:
    number:str
    asset:str
    address:str
    digest:str
    size:int


def release_info(obj,current=VERSION):
    if not isinstance(obj,dict) or obj.get('draft') is not False or obj.get('prerelease') is not False:raise UpdateError('Only public, published stable releases are supported.')
    tag=obj.get('tag_name');target=version(tag)
    if target<=version(current):return None
    number=tag.removeprefix('v');name=f'Label-Suite-{number}-Full-Windows-x64.zip'
    assets=obj.get('assets')
    if not isinstance(assets,list):raise UpdateError('Release assets are missing.')
    matches=[a for a in assets if isinstance(a,dict) and a.get('name')==name]
    if len(matches)!=1:raise UpdateError('The release must contain the full Windows installer ZIP. Source archives cannot update the app.')
    a=matches[0];digest=a.get('digest');size=a.get('size')
    if not isinstance(digest,str) or not re.fullmatch('sha256:[a-fA-F0-9]{64}',digest):raise UpdateError('GitHub did not provide a SHA-256 digest. Update blocked.')
    if type(size) is not int or not 0<size<=MAX_ZIP:raise UpdateError('Update asset size is invalid.')
    expected=f'https://github.com/{REPOSITORY}/releases/download/{tag}/{name}'
    if a.get('browser_download_url')!=expected:raise UpdateError('Update asset does not match the configured repository and release tag.')
    return Release(number,name,allowed_url(expected),digest[7:].lower(),size)


def check_latest(current=VERSION):
    try:
        with connect(API,True) as response:raw=response.read(2*1024*1024+1)
        if len(raw)>2*1024*1024:raise UpdateError('Release metadata is too large.')
        return release_info(json.loads(raw),current)
    except HTTPError as e:
        if e.code==404:raise UpdateError('No public release was found. Publish a full stable release; private repositories need a separate authentication design.') from None
        if e.code in (403,429):raise UpdateError('GitHub access is restricted or rate limited. Try later; printing is unaffected.') from None
        raise UpdateError('GitHub could not complete the update check.') from None
    except (OSError,ValueError) as e:
        if isinstance(e,UpdateError):raise
        raise UpdateError('Update check failed. Check Internet access. Existing printing remains available.') from None


def safe_name(name):
    if not isinstance(name,str) or '\\' in name or any(ord(c)<32 for c in name):raise UpdateError('Unsafe package path.')
    p=PurePosixPath(name)
    reserved={'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))}
    if p.is_absolute() or not p.parts or any(v in ('.','..','') for v in name.split('/')):raise UpdateError('Unsafe package path.')
    for v in p.parts:
        if v.endswith((' ','.')) or any(c in v for c in ':<>"|?*') or v.split('.')[0].upper() in reserved:raise UpdateError('Unsafe Windows package path.')
    return p


def verify_application(root,number,progress=lambda value:None,allow_layouts=False):
    version(number);root=tree(root);manifest=local(root/'MANIFEST.json')
    if manifest.stat().st_size>4*1024*1024:raise UpdateError('Package manifest exceeds limits.')
    obj=json.loads(manifest.read_text(encoding='utf-8'))
    if not isinstance(obj,dict):raise UpdateError('Invalid package manifest.')
    files=obj.get('files')
    if obj.get('version')!=number or not isinstance(files,dict) or not 0<len(files)<MAX_FILES:raise UpdateError('Package version or manifest is invalid.')
    if any(name.casefold().startswith('layouts/') for name in files):raise UpdateError('User layouts cannot be included in a release manifest.')
    from .saved_layouts import data_files
    data={p.relative_to(root).as_posix() for p in data_files(root)} if allow_layouts else set()
    actual={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and p.relative_to(root).as_posix() not in {'MANIFEST.json','INSTALL-ID'}|data}
    if actual!=set(files) or not REQUIRED<=set(files):raise UpdateError('The complete application/runtime package is required.')
    for index,(name,digest) in enumerate(files.items(),1):
        safe_name(name)
        if not isinstance(digest,str) or not re.fullmatch('[a-f0-9]{64}',digest):raise UpdateError('Invalid package digest.')
        if Path(name).suffix.lower() in ('.ps1','.vbs'):raise UpdateError('Legacy scripts cannot be part of this update.')
        with local(root/name).open('rb') as stream:actual_digest=hashlib.file_digest(stream,'sha256').hexdigest()
        if actual_digest!=digest:raise UpdateError('Package file checksum mismatch. Nothing was installed.')
        progress(index/len(files))
    return root


def unpack(archive,destination,number,progress=lambda value:None):
    destination=local(destination);destination.mkdir(parents=True,exist_ok=False)
    try:
        with zipfile.ZipFile(local(archive)) as z:
            infos=z.infolist()
            if len(infos)>MAX_FILES or sum(i.file_size for i in infos)>MAX_TREE:raise UpdateError('Update archive exceeds limits.')
            seen=set()
            for index,item in enumerate(infos,1):
                path=safe_name(item.filename.rstrip('/'));key=str(path).casefold()
                if key in seen or path.parts[0]!='Label-Suite':raise UpdateError('Duplicate or unexpected archive path.')
                seen.add(key);kind=(item.external_attr>>16)&0o170000
                if kind not in (0,stat.S_IFREG,stat.S_IFDIR) or item.flag_bits&1:raise UpdateError('Linked, encrypted or special archive entries are blocked.')
                target=local(destination.joinpath(*path.parts))
                if item.is_dir():target.mkdir(parents=True,exist_ok=True);continue
                target.parent.mkdir(parents=True,exist_ok=True)
                with z.open(item) as source,target.open('xb') as output:shutil.copyfileobj(source,output,1024*1024)
                progress(60+20*index/max(len(infos),1))
        expected={'Label-Suite/Label_Suite_Installer.cmd'}
        files={p.relative_to(destination).as_posix() for p in destination.rglob('*') if p.is_file()}
        if not expected<=files or any(not n.startswith('Label-Suite/Application/') and n not in expected for n in files):raise UpdateError('Unexpected top-level update files.')
        app=destination/'Label-Suite/Application'
        return verify_application(app,number,lambda p:progress(80+20*p))
    except BaseException:
        shutil.rmtree(tree(destination));raise


def download(release,progress=lambda value:None,cancel=None):
    folder=data_path('Updates')/uuid.uuid4().hex;folder.mkdir(parents=True)
    from .maintenance import mark
    mark(folder);archive=local(folder/'download.zip')
    try:
        digest=hashlib.sha256();size=0;deadline=time.monotonic()+600
        with connect(release.address) as response,archive.open('xb') as output:
            while True:
                if cancel is not None and cancel.is_set():raise UpdateError('Update cancelled. Nothing was installed.')
                if time.monotonic()>deadline:raise UpdateError('Update download timed out.')
                block=response.read(1024*1024)
                if not block:break
                size+=len(block)
                if size>release.size or size>MAX_ZIP:raise UpdateError('Update exceeds its declared size.')
                digest.update(block);output.write(block);progress(60*size/release.size)
        if cancel is not None and cancel.is_set():raise UpdateError('Update cancelled. Nothing was installed.')
        if size!=release.size or digest.hexdigest()!=release.digest:raise UpdateError('Downloaded size or SHA-256 did not match GitHub. Nothing was installed.')
        return unpack(archive,folder/'Package',release.number,progress)
    except (OSError,ValueError,zipfile.BadZipFile) as e:
        shutil.rmtree(tree(folder))
        if isinstance(e,UpdateError):raise
        raise UpdateError('Download or extraction failed. No installation was started.') from None
    finally:
        if archive.exists():local(archive).unlink()


def snapshot(package,notify=lambda text:None):
    package=tree(package);manifest=local(package/'MANIFEST.json')
    if not manifest.is_file() or manifest.stat().st_size>4*1024*1024:raise UpdateError('Installed manifest is unavailable; use your saved offline installer for recovery.')
    obj=json.loads(manifest.read_text(encoding='utf-8'))
    if not isinstance(obj,dict) or 'version' not in obj:raise UpdateError('Installed manifest is invalid; keep the previous offline installer.')
    number=obj['version'];verify_application(package,number,allow_layouts=True)
    folder=data_path('Recovery')/uuid.uuid4().hex;folder.mkdir(parents=True);target=folder/'Application'
    try:
        notify('Saving the installed version as a local recovery copy…')
        def omit(folder,names):
            return [n for n in names if n in ('INSTALL-ID','__pycache__') or n.endswith('.pyc') or folder==str(package) and n=='Layouts']
        shutil.copytree(package,target,ignore=omit)
        verify_application(target,number)
        from .maintenance import mark
        mark(target)
        cmd='@echo off\r\nstart "" /b "%~dp0Application\\Runtime\\pythonw.exe" -I -B "%~dp0Application\\install.pyw"\r\n'
        atomic_bytes(folder/'Restore_Label_Suite.cmd',cmd.encode('ascii'))
        atomic_bytes(data_path('Recovery/previous.json'),json.dumps({'version':number,'folder':str(target)}).encode())
        return target
    except BaseException:shutil.rmtree(tree(folder));raise


def previous():
    marker=data_path('Recovery/previous.json')
    if not marker.exists():raise UpdateError('No previous-version recovery copy exists. Use the full offline installer you saved.')
    if marker.stat().st_size>8192:raise UpdateError('Recovery marker is invalid.')
    obj=json.loads(marker.read_text());number=obj['version'];root=local(obj['folder'])
    if root.name!='Application' or root.parent.parent!=data_path('Recovery') or not re.fullmatch('[a-f0-9]{32}',root.parent.name):raise UpdateError('Recovery path is invalid.')
    return verify_application(root,number),number


def prepare_launch(package,silent=False,number=None):
    """Verify in a worker; return a process start for the UI to commit or discard."""
    package=tree(package)
    try:
        if number is None:
            manifest=local(package/'MANIFEST.json')
            with manifest.open('rb') as stream:raw=stream.read(4*1024*1024+1)
            if len(raw)>4*1024*1024:raise UpdateError('Invalid package manifest.')
            number=json.loads(raw)['version']
        verify_application(package,number)
    except (OSError,ValueError,TypeError,KeyError):raise UpdateError('The update package changed or is unavailable. Nothing was launched.') from None
    entry=local(package/('silent_update.pyw' if silent else 'install.pyw'))
    if silent and not entry.is_file():raise UpdateError('This release does not support automatic installation. Use the offline installer.')
    # A regular per-user process; never runas, ShellExecute or an elevation broker.
    argv=[str(local(package/'Runtime/pythonw.exe')),'-I','-B',str(entry)]
    return lambda:subprocess.Popen(argv,cwd=str(package),creationflags=subprocess.CREATE_NO_WINDOW,close_fds=True)


def launch(package,silent=False,number=None):
    return prepare_launch(package,silent,number)()
