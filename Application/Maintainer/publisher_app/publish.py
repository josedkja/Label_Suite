"""Validate a local full release, upload a draft, verify GitHub digest, then publish."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import quote,urlsplit
from urllib.request import Request,build_opener,HTTPSHandler,HTTPRedirectHandler,ProxyHandler
import zipfile
from label_suite.security import local
from label_suite.release_policy import validate_files,screen_source
from label_suite.updates import safe_name,version,UpdateError,REQUIRED,MAX_TREE,MAX_FILES,MAX_ZIP

REPO='josedkja/Label_Suite'
BASE='https://api.github.com/repos/'+REPO
class PublishError(ValueError):pass

@dataclass(frozen=True)
class Package:
    path:Path
    number:str
    size:int
    digest:str
    source_files:int

def inspect_package(path):
    path=local(path)
    if path.suffix.lower()!='.zip' or not 0<path.stat().st_size<=MAX_ZIP:raise PublishError('Select a complete Windows ZIP within the supported size limit.')
    with zipfile.ZipFile(path) as z:
        infos=z.infolist();seen=set()
        if len(infos)>MAX_FILES or sum(i.file_size for i in infos)>MAX_TREE:raise PublishError('Package exceeds archive limits.')
        for item in infos:
            name=str(safe_name(item.filename.rstrip('/')));key=name.casefold()
            if key in seen or name.split('/')[0]!='Label-Suite' or item.flag_bits&1:raise PublishError('Unsafe or duplicate package entries.')
            seen.add(key)
            if ((item.external_attr>>16)&0o170000) not in (0,0o100000,0o040000):raise PublishError('Linked or special archive entries are blocked.')
        prefix='Label-Suite/Application/'
        if z.getinfo(prefix+'MANIFEST.json').file_size>4*1024*1024:raise PublishError('Manifest exceeds its limit.')
        raw=z.read(prefix+'MANIFEST.json')
        if len(raw)>4*1024*1024:raise PublishError('Manifest exceeds its limit.')
        obj=json.loads(raw);number=obj.get('version');files=obj.get('files')
        if not isinstance(number,str) or not re.fullmatch(r'\d{1,4}\.\d{1,4}\.\d{1,4}',number) or not isinstance(files,dict):raise PublishError('Invalid release manifest.')
        expected={prefix+n for n in files}|{prefix+'MANIFEST.json','Label-Suite/Label_Suite_Installer.cmd'}
        actual={i.filename for i in infos if not i.is_dir()}
        if actual!=expected or not REQUIRED<=set(files):raise PublishError('The complete source and runtime must match the manifest.')
        for name,digest in files.items():
            safe_name(name)
            if name.casefold().startswith('layouts/'):raise PublishError('Saved user layouts cannot be published in a release.')
            if Path(name).suffix.lower() in ('.ps1','.vbs'):raise PublishError('Legacy scripts cannot be published.')
            if name.endswith(('.py','.pyw','.cmd','.md','.txt','.json')) and not name.startswith('Runtime/'):
                if z.getinfo(prefix+name).file_size>4*1024*1024:raise PublishError('Source file exceeds publication limits.')
                try:screen_source(z.read(prefix+name),name)
                except ValueError as exc:raise PublishError(str(exc)) from None
            with z.open(prefix+name) as stream:
                if hashlib.file_digest(stream,'sha256').hexdigest()!=digest:raise PublishError('A package file checksum is invalid.')
        try:validate_files(files)
        except ValueError as exc:raise PublishError(str(exc)) from None
        if z.read('Label-Suite/Label_Suite_Installer.cmd')!=z.read(prefix+'Tools/installer.cmd'):raise PublishError('The outer installer launcher differs from the reviewed source launcher.')
        if path.name!=f'Label-Suite-{number}-Full-Windows-x64.zip':raise PublishError('Use the full installer filename matching its version.')
    with path.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
    return Package(path,number,path.stat().st_size,digest,len(files))

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):raise PublishError('Authenticated GitHub redirects are blocked. No credential was forwarded.')

class GitHub:
    def __init__(self,token):self.token=token;self.opener=build_opener(ProxyHandler({}),HTTPSHandler(context=ssl.create_default_context()),NoRedirect())
    def request(self,method,url,payload=None,binary=False):
        parts=urlsplit(url)
        if parts.scheme!='https' or parts.hostname not in ('api.github.com','uploads.github.com') or parts.port not in (None,443) or parts.username is not None or parts.password is not None:raise PublishError('Unexpected authenticated GitHub endpoint.')
        if parts.path!='/repos/'+REPO and not parts.path.startswith('/repos/'+REPO+'/'):raise PublishError('Authenticated request targets another repository.')
        body=payload if binary else (json.dumps(payload).encode() if payload is not None else None)
        headers={'Authorization':'Bearer '+self.token,'Accept':'application/vnd.github+json','User-Agent':'Label-Suite-Maintainer','Content-Type':'application/zip' if binary else 'application/json'}
        try:
            with self.opener.open(Request(url,data=body,method=method,headers=headers),timeout=120) as response:raw=response.read(4*1024*1024+1)
            if len(raw)>4*1024*1024:raise PublishError('GitHub response exceeded its limit.')
            return json.loads(raw) if raw else None
        except HTTPError as exc:
            if exc.code==404:return None
            if exc.code in (401,403):raise PublishError('GitHub denied access. Check token expiry, repository access and Contents read/write permission.') from None
            if exc.code in (409,422):raise PublishError('GitHub rejected the source or release change. Check branch protection, concurrent commits and existing versions; protection is not bypassed.') from None
            raise PublishError('GitHub could not complete the publishing request. Review the draft release before retrying.') from None
        except (OSError,ValueError) as exc:
            if isinstance(exc,PublishError):raise
            raise PublishError('Publishing connection failed. Review GitHub drafts before retrying; no secrets are logged.') from None
    def check_newer_than_latest(self,number):
        latest=self.request('GET',BASE+'/releases/latest')
        if latest is None:return
        if not isinstance(latest,dict) or latest.get('draft') is not False or latest.get('prerelease') is not False:
            raise PublishError('Could not verify the current stable release. Nothing was promoted.')
        try:current=version(latest.get('tag_name'))
        except UpdateError as exc:raise PublishError('Current stable tag is not a supported version.') from exc
        if version(number)<=current:
            raise PublishError('The new release must be newer than the current GitHub Latest version.')

    def publish(self,package,notify=lambda text:None,progress=lambda value:None):
        # Re-read and re-hash immediately before uploading to avoid stale selections.
        current=inspect_package(package.path)
        if current!=package:raise PublishError('The selected package changed. Select and validate it again.')
        repository=self.request('GET',BASE)
        if not isinstance(repository,dict) or str(repository.get('full_name','')).lower()!=REPO.lower() or repository.get('private') is not False or repository.get('archived') or repository.get('disabled'):raise PublishError('Publishing requires the configured public, active repository so installed suites can download releases.')
        tag='v'+package.number;notify('Checking whether this version is already published…');progress(10)
        existing=self.request('GET',BASE+'/releases/tags/'+tag)
        if existing is not None:raise PublishError('This release/tag already exists. Use a new version; drafts and published assets are never overwritten.')
        if self.request('GET',BASE+'/git/ref/tags/'+tag) is not None:raise PublishError('This version tag already exists. Choose a new version; tags are never overwritten.')
        self.check_newer_than_latest(package.number)
        from .source_sync import sync
        source_commit=sync(self,package,repository,notify,progress)
        notes=f'Label Suite {package.number}\n\nComplete Windows x64 installer with Python included. Extract all files and run Label_Suite_Installer.cmd. Source code is included under Application in the full installer.\n\nSHA-256: {package.digest}\n\nPer-user setup requests no administrator elevation. Retains settings and inventory.'
        notify('Creating a draft release…');release=self.request('POST',BASE+'/releases',{'tag_name':tag,'name':'Label Suite '+package.number,'body':notes,'draft':True,'prerelease':False,'target_commitish':source_commit})
        if not isinstance(release,dict) or type(release.get('id')) is not int:raise PublishError('GitHub did not return a valid draft release.')
        identifier=release['id'];url=f'https://uploads.github.com/repos/{REPO}/releases/{identifier}/assets?name='+quote(package.path.name,safe='')
        progress(25);notify('Uploading the full Windows installer to the draft…')
        data=package.path.read_bytes()
        if len(data)!=package.size or hashlib.sha256(data).hexdigest()!=package.digest:raise PublishError('The release package changed during upload preparation. The draft was not published.')
        asset=self.request('POST',url,data,True)
        if not isinstance(asset,dict) or type(asset.get('id')) is not int:raise PublishError('Asset upload was not confirmed. The release remains a draft.')
        progress(75);notify('Verifying GitHub’s uploaded SHA-256…')
        for attempt in range(5):
            if asset.get('digest'):break
            time.sleep(1);asset=self.request('GET',BASE+'/releases/assets/'+str(asset['id']))
            if not isinstance(asset,dict):raise PublishError('Uploaded asset verification failed. The release remains a draft.')
        if asset.get('digest')!='sha256:'+package.digest or asset.get('size')!=package.size:raise PublishError('GitHub asset digest/size did not match. The release remains a draft; no update is published.')
        self.check_newer_than_latest(package.number)
        notify('Publishing the verified stable release…');progress(90)
        published=self.request('PATCH',BASE+'/releases/'+str(identifier),{'draft':False,'prerelease':False,'make_latest':'true'})
        if not isinstance(published,dict) or published.get('draft') is not False:raise PublishError('Publication was not confirmed. Check GitHub before retrying.')
        progress(100);notify('Published '+tag+'. Installed suites can now check for this version.')
        return 'https://github.com/'+REPO+'/releases/tag/'+tag
