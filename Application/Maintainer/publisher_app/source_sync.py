"""Publish verified project source with normal Git commits; no workflow writes."""
import base64
import hashlib
import io
import json
import re
import zipfile
from urllib.parse import quote

MARKER='label-suite-source.json'
MAX_SOURCE=24*1024*1024

def source_files(package):
    from .publish import PublishError,inspect_package
    from label_suite.release_policy import SOURCE_FILES
    files={};total=0
    from label_suite.updates import MAX_ZIP
    with package.path.open('rb') as stream:archive=stream.read(MAX_ZIP+1)
    if len(archive)!=package.size or hashlib.sha256(archive).hexdigest()!=package.digest:raise PublishError('The release package changed before source preparation. Nothing was committed.')
    if inspect_package(package.path)!=package:raise PublishError("The package changed before source preparation.")
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        for item in z.infolist():
            prefix='Label-Suite/'
            if item.is_dir() or not item.filename.startswith(prefix):continue
            name=item.filename[len(prefix):]
            if name=='Label_Suite_Installer.cmd':pass
            elif name.startswith('Application/'):
                relative=name[len('Application/'):]
                if relative not in SOURCE_FILES:continue
            else:continue
            if item.file_size>4*1024*1024:raise PublishError('A source file exceeds the repository upload limit.')
            raw=z.read(item);total+=len(raw)
            if total>MAX_SOURCE:raise PublishError('Project source exceeds the supported upload limit.')
            if re.search(rb'github_pat_[A-Za-z0-9_]{30,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',raw):raise PublishError('Source upload blocked by a possible embedded credential.')
            files[name]=raw
    number=package.number
    files['README.md']=f'''# Label Suite {number}

Windows label printing and offline Website/Wi-Fi/Text QR generation. Includes Student Device, Docu Cam, Visitor, Mailing Address, Shipping Label, QR Generator and a slide-style Label Designer with text/image objects and saved layouts.

## Install

Download **Label-Suite-{number}-Full-Windows-x64.zip** from [Releases](https://github.com/josedkja/Label_Suite/releases/latest), extract the entire ZIP and run Label_Suite_Installer.cmd. Use Install or Repair/Update. The full ZIP includes Python 3.14.11 x64, icons and source; no separate Python installation or administrator elevation is requested. Settings > Printer Kit manages printer exports and installs with elevation when needed. Settings > Updates updates both tools in one release.

GitHub's Source code ZIP is the source repository, not a complete installer. Runtime files are excluded from repository commits.

## Updates and Publisher

Opening Settings → Updates checks for the latest stable release. The single Update button downloads/verifies it, restarts the suite and shows installation progress. Managed old versions are removed after the installed app starts and verifies successfully; failed or unfinished updates retain recovery.

The optional Label Suite Publisher is available from Settings > Publisher on maintainer installations. It updates this repository's project source and documentation through a normal commit on its default branch, then publishes a matching stable installer release. Branch protections are respected. Source and release publication are separate remote transactions: if a later upload fails, the source commit may remain and the release may remain a draft. Review the Publisher activity log before retrying.

## Source and documentation

- [Application guide](Application/README.md)
- [Security policy](SECURITY.md)
- [Windows acceptance](Application/Docs/WINDOWS-ACCEPTANCE.md)
- [Audit fixes](Application/Docs/AUDIT-FIXES-3.0.27.md)
- [Build instructions](Application/Docs/BUILD-WINDOWS.md)

GitHub workflow files and unrelated repository files are preserved. Previously Publisher-managed source files that no longer ship are removed; unknown older files are retained. Version and managed source hashes are recorded in label-suite-source.json.

Native Windows installation, credentials, updates and physical printer acceptance remain required before wider deployment. Automated tests are not a security certification.
'''.encode()
    files['CHANGELOG.md']=f'# Label Suite {number}\n\nCurrent version: **{number}**. See [application release notes](Application/README.md) and [validation](Application/Docs/VALIDATION.md).\n'.encode()
    files['SECURITY.md']=b'''# Security\n\nDo not post tokens, passwords, student names, addresses or screenshots containing private data in public issues. Report security findings privately to the repository owner. No dedicated external security contact is configured by this package.\n\nPer-user setup does not request elevation. File operations reject network/linked paths; installed network printers are allowed. GitHub access is limited to explicit updater/Publisher actions. QR contents are not fetched. Docu Cam serials, copy counts and timestamps remain local. Printer Kit activity is not logged to disk. Printer exports contain private configuration and must stay outside source and releases.\n\nUse expiring fine-grained tokens limited to this repository with Contents read/write. Protect the maintainer account with MFA and follow repository branch protections. The Publisher does not change GitHub Actions workflows or bypass protection. Checksums provide integrity, not independent publisher signing. Complete Windows validation and dependency/security review before deployment.\n\nSee [audit remediation](Application/Docs/AUDIT-FIXES-3.0.27.md).\n'''
    files[MARKER]=(json.dumps({'format':1,'version':number,'files':{n:hashlib.sha256(raw).hexdigest() for n,raw in sorted(files.items())}},indent=2)+'\n').encode()
    return files

def managed_path(name):
    from label_suite.updates import safe_name
    try:safe_name(name)
    except (ValueError,TypeError):return False
    return name in ('README.md','CHANGELOG.md','SECURITY.md','Label_Suite_Installer.cmd') or name.startswith('Application/') and not name.startswith('Application/Runtime/')

def sha(value):
    from .publish import PublishError
    if not isinstance(value,str) or not re.fullmatch('[a-f0-9]{40}',value):raise PublishError('GitHub returned an invalid source object.')
    return value

def sync(client,package,repository,notify,progress):
    from .publish import PublishError,BASE
    branch=repository.get('default_branch')
    if not isinstance(branch,str) or not 0<len(branch)<=200 or any(ord(c)<32 for c in branch):raise PublishError('Repository default branch is unavailable.')
    ref='/heads/'+quote(branch,safe='')
    head=client.request('GET',BASE+'/git/ref'+ref)
    if not isinstance(head,dict) or not isinstance(head.get('object'),dict):raise PublishError('An initialized repository default branch is required.')
    parent=sha(head['object'].get('sha'));commit=client.request('GET',BASE+'/git/commits/'+parent)
    if not isinstance(commit,dict) or not isinstance(commit.get('tree'),dict):raise PublishError('Source commit could not be read.')
    tree_sha=sha(commit['tree'].get('sha'));tree=client.request('GET',BASE+'/git/trees/'+tree_sha+'?recursive=1')
    if not isinstance(tree,dict) or tree.get('truncated') is not False or not isinstance(tree.get('tree'),list):raise PublishError('Repository tree could not be read completely.')
    existing={item['path']:item for item in tree['tree'] if isinstance(item,dict) and isinstance(item.get('path'),str)}
    files=source_files(package);previous={}
    if MARKER in existing:
        blob=client.request('GET',BASE+'/git/blobs/'+sha(existing[MARKER].get('sha')))
        try:
            if not isinstance(blob,dict) or blob.get('encoding')!='base64' or type(blob.get('size')) is not int or blob['size']>1024*1024:raise ValueError()
            raw=base64.b64decode(blob['content'].replace('\n',''),validate=True)
            if len(raw)>1024*1024:raise ValueError()
            marker=json.loads(raw)
            if not isinstance(marker,dict) or marker.get('format')!=1 or not isinstance(marker.get('files'),dict):raise ValueError()
            previous=marker['files']
            if any(not isinstance(n,str) or not managed_path(n) or not isinstance(d,str) or not re.fullmatch('[a-f0-9]{64}',d) for n,d in previous.items()):raise ValueError()
        except (ValueError,TypeError,KeyError):raise PublishError('Publisher source manifest is invalid. Repository files were not changed.') from None
    entries=[];notify('Preparing source code, icons and repository documentation…')
    for index,(name,raw) in enumerate(files.items(),1):
        digest=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw,usedforsecurity=False).hexdigest()
        if existing.get(name,{}).get('sha')==digest:continue
        item={'path':name,'mode':'100644','type':'blob'}
        try:item['content']=raw.decode('utf-8')
        except UnicodeError:
            blob=client.request('POST',BASE+'/git/blobs',{'encoding':'base64','content':base64.b64encode(raw).decode('ascii')})
            item['sha']=sha(blob.get('sha') if isinstance(blob,dict) else None)
        entries.append(item);progress(10+10*index/max(len(files),1))
    for name in previous:
        if name not in files and name in existing:entries.append({'path':name,'mode':'100644','type':'blob','sha':None})
    if not entries:return parent
    response=client.request('POST',BASE+'/git/trees',{'base_tree':tree_sha,'tree':entries});new_tree=sha(response.get('sha') if isinstance(response,dict) else None)
    response=client.request('POST',BASE+'/git/commits',{'message':'Release Label Suite '+package.number,'tree':new_tree,'parents':[parent]});new_commit=sha(response.get('sha') if isinstance(response,dict) else None)
    latest=client.request('GET',BASE+'/git/ref'+ref)
    if not isinstance(latest,dict) or latest.get('object',{}).get('sha')!=parent:raise PublishError('The repository changed during preparation. No branch was overwritten; retry after reviewing it.')
    notify('Committing managed source to the default branch…')
    response=client.request('PATCH',BASE+'/git/refs'+ref,{'sha':new_commit,'force':False})
    if not isinstance(response,dict) or response.get('object',{}).get('sha')!=new_commit:raise PublishError('Source update was not confirmed. Check branch protection and repository history before retrying.')
    return new_commit
