"""Publish a built full ZIP using GitHub CLI's temporary workflow token."""
import ast
import hashlib
import os
from pathlib import Path
import re
import subprocess
import zipfile

APP=Path(__file__).absolute().parents[1]

def get_version():
    for node in ast.parse((APP/'label_suite/__init__.py').read_text()).body:
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='VERSION' for t in node.targets):
            value=ast.literal_eval(node.value)
            if re.fullmatch(r'\d{1,4}\.\d{1,4}\.\d{1,4}',value):return value
    raise ValueError('Invalid version.')

def main():
    if os.environ.get('GITHUB_ACTIONS')!='true' or not os.environ.get('GH_TOKEN'):raise SystemExit('Use the supplied GitHub workflow. No personal token belongs in source or the app.')
    repo=os.environ.get('GITHUB_REPOSITORY','')
    if repo.lower()!='josedkja/label_suite':raise ValueError('Unexpected publishing repository; review the updater repository before publishing a fork.')
    number=get_version();tag='v'+number;sha=os.environ['GITHUB_SHA'];asset=APP.parent/'Releases'/f'Label-Suite-{number}-Full-Windows-x64.zip';checksum=asset.parent/'SHA256SUMS.txt'
    if not re.fullmatch('[a-fA-F0-9]{40}',sha):raise ValueError('Invalid source commit.')
    import sys
    sys.path.insert(0,str(APP));sys.path.insert(0,str(APP/'Maintainer'))
    from publisher_app.publish import inspect_package,GitHub
    if inspect_package(asset).number!=number:raise ValueError('Asset/source version mismatch.')
    with zipfile.ZipFile(asset) as z:
        if z.testzip() is not None:raise ValueError('Full ZIP integrity failed.')
        import json
        manifest=json.loads(z.read('Label-Suite/Application/MANIFEST.json'))
        if manifest['version']!=number:raise ValueError('Asset/source version mismatch.')
    expected=hashlib.sha256(asset.read_bytes()).hexdigest()+'  '+asset.name
    if checksum.read_text().strip()!=expected:raise ValueError('Release checksum mismatch.')
    client=GitHub(os.environ['GH_TOKEN'])
    client.check_newer_than_latest(number)
    found=subprocess.run(['gh','release','view',tag,'--repo',repo],capture_output=True)
    if found.returncode==0:raise ValueError('This release already exists. Increment VERSION; published assets are never overwritten.')
    existing=subprocess.run(['git','rev-parse','--verify','refs/tags/'+tag+'^{commit}'],capture_output=True,text=True)
    if existing.returncode==0 and existing.stdout.strip()!=sha:raise ValueError('Version tag points to another commit.')
    notes=asset.parent/'RELEASE-NOTES.md'
    notes.write_text(f'Label Suite {number}\n\nFull Windows x64 package with Python 3.14.11 and Tcl/Tk included.\nExtract all files and run Label_Suite_Installer.cmd.\nNo administrator elevation is requested by per-user setup.\n\nRead Application/Docs/GITHUB-UPDATES.md for update/recovery behavior.\nWindows UI and physical printer acceptance must be completed before wider deployment.\n',encoding='utf-8')
    command=['gh','release','create',tag,str(asset),str(checksum),'--repo',repo,'--target',sha,'--title','Label Suite '+number,'--notes-file',str(notes)]
    if os.environ.get('PUBLISH_RELEASE','false').lower()!='true':command.append('--draft')
    else:command.append('--latest')
    client.check_newer_than_latest(number)
    subprocess.run(command,check=True,timeout=300)
    print('Release created. Review the full ZIP and Windows acceptance before publishing a draft.')

if __name__=='__main__':main()
