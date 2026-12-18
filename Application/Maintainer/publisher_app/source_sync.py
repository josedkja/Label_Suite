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

Print labels and create QR codes on Windows x64. Label Suite includes Printer Kit and a credential-gated Publisher in Settings.

**[Download the latest Windows release](https://github.com/josedkja/Label_Suite/releases/latest)** · [Application guide](Application/README.md) · [Release history](CHANGELOG.md) · [Privacy and security](SECURITY.md)

## Install or update

1. Under **Assets**, download the file ending in `-Full-Windows-x64.zip`. GitHub’s **Source code** archives omit the Windows runtime.
2. Extract the entire ZIP to a local folder. Run `Label_Suite_Installer.cmd` and choose **Install** or **Repair/Update**. Python and Tk are included.
3. Open **Settings → Categories & printers**, choose the installed printer for each label size and print one sample with fictional data.

Already installed? Save your work, close Printer Kit and open **Settings → Updates**. One update covers both tools. It leaves Windows printer queues unchanged.

## Find a task

| I want to… | Guide |
| --- | --- |
| Print student, visitor, equipment or shipping labels | [Choose a category](Application/README.md#features-implemented) |
| Create a QR code or save a reusable design | [QR and saved content](Application/README.md#saved-content) · [Label Designer](Application/Docs/LABEL-DESIGNER.md) |
| Print a mailing list | [CSV and Excel import](Application/Docs/MAILING-IMPORT.md) |
| Move printers, drivers and label settings to another PC | [Printer Kit](Application/label_suite/printer_kit/Guide.txt) |
| Fix print size or a missing printer | [Troubleshooting](Application/README.md#troubleshooting) |
| Recover from an interrupted update | [Updates and recovery](Application/Docs/GITHUB-UPDATES.md) |

## Maintain a release

1. [Build the Windows ZIP](Application/Docs/BUILD-WINDOWS.md) and review [automated coverage](Application/Docs/VALIDATION.md).
2. [Test on Windows](Application/Docs/WINDOWS-ACCEPTANCE.md) with the intended printers.
3. [Set up Publisher](Application/Maintainer/Docs/README.md) and [publish source and release](Application/Docs/PUBLISHER-SOURCE-UPDATES.md).

Keep printer exports, saved layouts, credentials and real user or device data out of GitHub. Report sensitive issues privately.
'''.encode()
    files['CHANGELOG.md']=f'''# Release history

Repository version **{number}** · [Published installers and release notes](https://github.com/josedkja/Label_Suite/releases)

These highlights describe selected changes. A source commit can precede publication of its installer.

## 3.0.57

- The in-app updater centers the DKJA wordmark in the tighter header above the progress bar. The wordmark has no white box, the title bar uses the Label Suite icon, and the live activity log remains visible.

## 3.0.56

- Setup shows a larger, undistorted DKJA wordmark near the top and can finish interrupted removal without reinstalling.
- Printing stops if Windows cannot draw label text. Closing Settings cancels an update before it starts. Support exports retain bounded, redacted diagnostics from older versions.
- Publisher stops before replacing or deleting repository paths that have changed since the previous source sync.

## 3.0.55

- Setup waits for verified startup, warns before discarding drafts or downgrading, and keeps the editor available when printer discovery fails. Visitor batches show a total and render in the background. Printer Kit checks readiness and conflicts before writing, and uses the updated protected install helper.

## 3.0.54

- Setup uses a tighter header, shows the DKJA wordmark above Run Label Suite, and shows the live activity log by default. Install and Repair/Update behavior is unchanged.

## 3.0.53

- Setup installs Label Suite and its integrated Settings tools together with one shortcut and one progress window.

## 3.0.52

- Printer Kit installation requires a matching helper provisioned by IT in Program Files. Exports and personal preferences remain in the operator session.

## 3.0.51

- Printer Kit saves exports in the operator session and requests administrator approval only for installation. New driver bundles require verifiable file hashes. Publisher checks that new releases advance the stable version.

## 3.0.50

- Printer Kit now uses the Label Suite theme. The start screen adapts to narrow windows, and the printer list, details and actions adapt as you resize.
- Reorganized guides for users and maintainers, including the documentation generated by Publisher.

## 3.0.49

- Open **Settings → Publisher** when both components are installed. Publishing still requires a password and explicit confirmation.

## 3.0.48

- Export and install selected printers from **Settings → Printer Kit**. Label Suite updates include Printer Kit.

## Earlier highlights

| Version | Change |
| --- | --- |
| 3.0.44 | Improved 2 × 1 inch print scaling and hardware margin handling. |
| 3.0.43 | Added separate horizontal and vertical alignment buttons for text boxes. |
| 3.0.42 | Added multiline Unicode text to QR Generator. |
| 3.0.41 | [Audit fixes and remaining checks](Application/Docs/AUDIT-FIXES-3.0.41.md) |
| 3.0.40 | Improved preview controls and small-window layouts. |
| 3.0.27 | [Earlier audit fixes](Application/Docs/AUDIT-FIXES-3.0.27.md) |
'''.encode()
    files['SECURITY.md']=f'''# Privacy and security

## Report a concern

Contact the repository owner privately. Include the suite version, the action that failed and steps using fictional data. Leave credentials, student records, computer names, network addresses, printer exports and unredacted screenshots out of issues and attachments.

## What stays on the PC

| Feature | Handling |
| --- | --- |
| Mailing import | Records and edits stay in memory. Clear the batch when finished. Original files remain on disk. |
| QR Generator | Templates retain layout settings. Anyone with the printed or exported code can read the encoded content, including Wi-Fi credentials. |
| Label Designer | Saved designs contain text and embedded images. Use generic templates and keep private designs out of releases. |
| Docu Cam | Serial numbers, timestamps and copy counts are stored locally. |
| Printer Kit | Explicit exports can contain IP addresses, driver settings and driver files. Transfer privately and install only trusted exports. |

Windows and printer drivers can retain spool jobs independently. Review diagnostic exports before sharing them. Per-user setup does not request elevation. Only selected printer installation prompts for administrator approval; exports and personal preferences use the signed-in operator.

## Release controls

Use an expiring token scoped to this repository with Contents read/write. Protect the maintainer account with MFA. [Publisher](Application/Maintainer/Docs/README.md) respects branch protection and leaves workflows alone. Review the source inventory before confirming. Checksums verify integrity but cannot independently establish who published a release.

[Windows acceptance](Application/Docs/WINDOWS-ACCEPTANCE.md) · [Audit record for 3.0.41](Application/Docs/AUDIT-FIXES-3.0.41.md) · [Audit record for 3.0.27](Application/Docs/AUDIT-FIXES-3.0.27.md)
'''.encode()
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

def git_blob_id(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw,usedforsecurity=False).hexdigest()


def read_blob(client,base,entry,limit):
    from .publish import PublishError
    object_id=sha(entry.get('sha'))
    blob=client.request('GET',base+'/git/blobs/'+object_id)
    try:
        if not isinstance(blob,dict) or blob.get('encoding')!='base64':raise ValueError()
        size=blob.get('size');content=blob.get('content')
        if type(size) is not int or not 0<=size<=limit or not isinstance(content,str):raise ValueError()
        raw=base64.b64decode(content.replace('\n',''),validate=True)
        if len(raw)!=size or git_blob_id(raw)!=object_id:raise ValueError()
        return raw
    except (ValueError,TypeError,KeyError):
        raise PublishError('Repository contents could not be verified. No files were changed.') from None


def check_source_conflicts(client,base,existing,previous,desired):
    """Check every pending overwrite/deletion before creating any remote objects."""
    from .publish import PublishError
    conflicts=[]
    for name in sorted((set(previous)|set(desired))-{MARKER}):
        entry=existing.get(name);target=desired.get(name)
        if entry is None:
            if name in previous and target is not None:conflicts.append(name)
            continue
        if entry.get('type')!='blob' or entry.get('mode')!='100644':
            conflicts.append(name);continue
        if target is not None and entry.get('sha')==git_blob_id(target):continue
        if name not in previous:
            conflicts.append(name);continue
        raw=read_blob(client,base,entry,4*1024*1024)
        if hashlib.sha256(raw).hexdigest()!=previous[name]:conflicts.append(name)
    if conflicts:
        names=', '.join(n[:160] for n in conflicts[:5])
        if len(conflicts)>5:names+=f' (and {len(conflicts)-5} more)'
        raise PublishError('Source conflict: '+names+'. Review the GitHub changes and reconcile them with the release package before retrying. Nothing was published.')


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
        if existing[MARKER].get('type')!='blob' or existing[MARKER].get('mode')!='100644':
            raise PublishError('Publisher source manifest is invalid. Repository files were not changed.')
        try:
            raw=read_blob(client,BASE,existing[MARKER],1024*1024)
            marker=json.loads(raw)
            if not isinstance(marker,dict) or marker.get('format')!=1 or not isinstance(marker.get('files'),dict):raise ValueError()
            previous=marker['files']
            if any(not isinstance(n,str) or not managed_path(n) or not isinstance(d,str) or not re.fullmatch('[a-f0-9]{64}',d) for n,d in previous.items()):raise ValueError()
        except (ValueError,TypeError,KeyError):raise PublishError('Publisher source manifest is invalid. Repository files were not changed.') from None
    notify('Checking for changes made directly on GitHub…')
    check_source_conflicts(client,BASE,existing,previous,files)
    entries=[];notify('Preparing source code, icons and repository documentation…')
    for index,(name,raw) in enumerate(files.items(),1):
        digest=git_blob_id(raw)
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
