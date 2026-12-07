"""Maintainer-only GitHub runner build; never invoked by the installed app."""
import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import ssl
import subprocess
import sys
from pathlib import PurePosixPath
import zipfile
from urllib.request import urlopen

APP=Path(__file__).absolute().parents[1]
PINNED_URL='https://www.python.org/ftp/python/3.14.10/python-3.14.10-amd64.exe'
PINNED_SHA='92480239264744fe0386a1bd8275786fefa126e3129e56a68e22b52c73329965'

def source_version():
    for node in ast.parse((APP/'label_suite/__init__.py').read_text()).body:
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='VERSION' for t in node.targets):return ast.literal_eval(node.value)
    raise ValueError('VERSION is missing.')

def main():
    if os.name!='nt' or os.environ.get('GITHUB_ACTIONS')!='true':raise SystemExit('Run this maintainer build in the supplied Windows GitHub workflow.')
    temp=Path(os.environ['RUNNER_TEMP'])/'label-suite-python-build';temp.mkdir(exist_ok=False)
    installer=temp/'python-3.14.10-amd64.exe';runtime=temp/'Runtime'
    digest=hashlib.sha256();total=0
    with urlopen(PINNED_URL,context=ssl.create_default_context(),timeout=60) as source,installer.open('xb') as output:
        while block:=source.read(1024*1024):
            total+=len(block)
            if total>64*1024*1024:raise ValueError('Runtime installer exceeds the size limit.')
            digest.update(block);output.write(block)
    if digest.hexdigest()!=PINNED_SHA:raise ValueError('Official runtime installer checksum does not match the pinned release.')
    # Per-user target in ephemeral runner storage, no launcher or OS path change.
    subprocess.run([str(installer),'/quiet','InstallAllUsers=0','Include_launcher=0','InstallLauncherAllUsers=0','Include_pip=0','Include_tcltk=1','Include_test=0','Include_doc=0','Shortcuts=0','PrependPath=0','AssociateFiles=0','TargetDir='+str(runtime)],check=True,timeout=600)
    # Mirror the portable Tcl/Tk layout used by the existing suite bundle.
    for archive_name,folder,prefix,required in [('libtcl9.0.4.zip','tcl9.0','tcl_library','init.tcl'),('libtk9.0.4.zip','tk9.0','tk_library','tk.tcl')]:
        destination=runtime/'tcl'/folder
        if not (destination/required).is_file():
            with zipfile.ZipFile(runtime/'tcl'/archive_name) as archive:
                for item in archive.infolist():
                    path=PurePosixPath(item.filename)
                    if path.is_absolute() or '..' in path.parts or not path.parts or path.parts[0]!=prefix:raise ValueError('Unsafe Tcl/Tk archive path.')
                    target=destination.joinpath(*path.parts[1:])
                    if item.is_dir():target.mkdir(parents=True,exist_ok=True)
                    else:target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(archive.read(item))
    os.environ['TCL_LIBRARY']=str(runtime/'tcl/tcl9.0');os.environ['TK_LIBRARY']=str(runtime/'tcl/tk9.0')
    python=runtime/'python.exe'
    subprocess.run([str(python),'-I','-B','-c','import tkinter as tk; r=tk.Tk(); r.withdraw(); r.update_idletasks(); r.destroy()'],check=True,timeout=30)
    subprocess.run([str(python),'-I','-B','-m','unittest','discover','-s',str(APP/'Tests'),'-v'],check=True,timeout=300)
    (APP/'Docs/BUILD-PROVENANCE.json').write_text(json.dumps({'method':'Verified official installer executed per-user in an ephemeral GitHub Windows runner.','source_installer_sha256':PINNED_SHA,'source_commit':os.environ.get('GITHUB_SHA',''),'runtime_version':'3.14.10','previous_provenance':'RUNTIME-PROVENANCE.json describes the historical offline-extracted runtime, not this fresh CI build.'},indent=2)+'\n')
    if (APP/'Maintainer/Tests').is_dir():subprocess.run([str(python),'-I','-B','-m','unittest','discover','-s',str(APP/'Maintainer/Tests'),'-v'],check=True,timeout=300)
    number=source_version();out=APP.parent/'Releases'/f'Label-Suite-{number}-Full-Windows-x64.zip'
    subprocess.run([str(python),'-I','-B',str(APP/'Tools/build_bundle.py'),'--runtime',str(runtime),'--output',str(out)],check=True,timeout=600)
    checksum=hashlib.sha256(out.read_bytes()).hexdigest()
    (out.parent/'SHA256SUMS.txt').write_text(checksum+'  '+out.name+'\n',encoding='ascii')
    # Describe this newly built runtime accurately; archived 3.0.14 provenance is historical.
    print('Built full Windows asset:',out.name)

if __name__=='__main__':main()
