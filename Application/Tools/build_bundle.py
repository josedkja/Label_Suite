"""Build a complete offline Windows ZIP from a clean, official installed runtime.

No downloads, pip, compilation, PowerShell, antivirus exclusions or credentials.
Use a clean Windows x64 Python 3.14.11 runtime including Tcl/Tk.
"""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT=Path(__file__).absolute().parents[1]
VERSION=next(ast.literal_eval(node.value) for node in ast.parse((ROOT/'label_suite/__init__.py').read_text()).body if isinstance(node,ast.Assign) and any(isinstance(target,ast.Name) and target.id=='VERSION' for target in node.targets))
REQUIRED_RUNTIME=(3,14,11)

def runtime_payload(runtime):
    """The only files copied from the fresh official Windows build runtime."""
    for source in sorted(runtime.rglob('*')):
        if not source.is_file():continue
        relative=source.relative_to(runtime)
        if any(part in ('__pycache__','site-packages') for part in relative.parts) or source.suffix.lower() in ('.pyc','.ps1','.vbs'):continue
        if relative.parts[0] in ('DLLs','Lib','tcl') or len(relative.parts)==1 and (source.name in ('python.exe','pythonw.exe','LICENSE.txt') or source.suffix.lower()=='.dll'):
            yield source,relative

def record_official_runtime(runtime,installer):
    """Maintainer build step, after the pinned official installer was verified."""
    sys.path.insert(0,str(ROOT))
    from label_suite.release_policy import RUNTIME_INSTALLER,RUNTIME_SHA
    from label_suite.security import tree
    runtime=tree(runtime)
    from label_suite.security import local
    installer=local(installer)
    if not 0<installer.stat().st_size<=64*1024*1024:raise ValueError('Unexpected official installer size.')
    with installer.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
    if digest!=RUNTIME_SHA:raise ValueError('Official runtime installer checksum does not match the pinned release.')
    files={'Runtime/'+relative.as_posix():hashlib.sha256(source.read_bytes()).hexdigest() for source,relative in runtime_payload(runtime)}
    record={'format':2,'source_installer':RUNTIME_INSTALLER,'source_installer_sha256':RUNTIME_SHA,
        'source_release_page':'https://www.python.org/downloads/release/python-31411/',
        'method':'Pinned official installer verified by SHA-256, installed per-user in a fresh ephemeral Windows build directory; runtime copied without pip, tests, scripts or site packages.',
        'files':files}
    (ROOT/'Docs/RUNTIME-PROVENANCE.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')

def manifest(root):
    sys.path.insert(0,str(ROOT))
    from label_suite.release_policy import validate_files,screen_source
    if (root/'Layouts').exists():raise ValueError('Use clean source without saved user layouts to build a release.')
    result={}
    for p in sorted(root.rglob('*')):
        if p.is_file() and p.relative_to(root).as_posix()!='MANIFEST.json':
            name=p.relative_to(root).as_posix()
            if not name.startswith('Runtime/') and p.suffix.lower() in ('.py','.pyw','.cmd','.md','.txt','.json'):
                screen_source(p.read_bytes(),name)
            h=hashlib.sha256()
            with p.open('rb') as f:
                for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
            result[p.relative_to(root).as_posix()]=h.hexdigest()
    validate_files(result)
    (root/'MANIFEST.json').write_text(json.dumps({'version':VERSION,'files':result},indent=2)+'\n',encoding='utf-8',newline='\n')

def build(runtime,output):
    if os.name!='nt':raise RuntimeError('Build the Windows runtime bundle on Windows. No Linux runtime is substituted.')
    sys.path.insert(0,str(ROOT))
    from label_suite.security import local,tree
    tree(ROOT)
    runtime=tree(runtime);output=local(output)
    executable=local(runtime/'python.exe')
    image=executable.read_bytes()
    if image[:2]!=b'MZ':raise ValueError('Invalid Windows interpreter image.')
    offset=int.from_bytes(image[60:64],'little')
    if image[offset:offset+4]!=b'PE\0\0' or int.from_bytes(image[offset+4:offset+6],'little')!=0x8664:
        raise ValueError('Use the official AMD64 interpreter, not an ARM64 or 32-bit runtime.')
    code='import sys,struct,tkinter,json;print(json.dumps([list(sys.version_info[:3]),struct.calcsize("P")*8]))'
    result=subprocess.run([str(executable),'-I','-S','-c',code],capture_output=True,text=True,check=True,timeout=30)
    version,bits=json.loads(result.stdout)
    if tuple(version)!=REQUIRED_RUNTIME or bits!=64:raise ValueError('Use a clean Windows x64 Python 3.14.11 runtime including Tcl/Tk.')
    required=('python.exe','pythonw.exe','python3.dll','python314.dll','DLLs','Lib','tcl')
    if any(not local(runtime/n).exists() for n in required):raise ValueError('Required runtime files are missing.')
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='label-suite-build-',dir=output.parent) as temporary:
        package_root=Path(temporary)/'Label-Suite';staging=package_root/'Application';staging.mkdir(parents=True)
        shutil.copy2(local(ROOT/'Tools/installer.cmd'),package_root/'Label_Suite_Installer.cmd')
        from label_suite.release_policy import SOURCE_FILES
        # Inspect the complete source before copying, including hidden/unknown files.
        for source in ROOT.rglob('*'):
            if source.is_file():
                name=source.relative_to(ROOT).as_posix()
                if name.startswith('Runtime/') or name=='MANIFEST.json':continue
                if name not in SOURCE_FILES:raise ValueError('Unapproved local file in build source. Build from a clean source tree.')
        for name in sorted(SOURCE_FILES):
            source=local(ROOT/name);target_file=staging/name
            target_file.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target_file)
        target=staging/'Runtime';target.mkdir()
        for source,relative in runtime_payload(runtime):
            target_file=target/relative;target_file.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(local(source),target_file)
        if not (target/'LICENSE.txt').is_file():raise ValueError('The official Python license is missing.')
        readme=staging/'README.md'
        content=readme.read_text(encoding='utf-8')
        start=content.index('## Features implemented')
        content=f'# Label Suite — Python {VERSION}\n\n**Complete offline Windows x64 bundle: Python 3.14.11 and Tcl/Tk are included.**\nExtract the entire ZIP to a local drive and run Label_Suite_Installer.cmd.\nTarget PCs do not need a separate Python installation. Windows native tests\nand physical printer acceptance remain required.\n\n'+content[start:]
        readme.write_text(content,encoding='utf-8',newline='\n')
        manifest(staging)
        with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
            for p in sorted(package_root.rglob('*')):
                if p.is_file():z.write(p,'Label-Suite/'+p.relative_to(package_root).as_posix())
        with zipfile.ZipFile(output) as z:
            if z.testzip():raise ValueError('ZIP integrity verification failed.')
    print('Offline bundle built:',output.name)
    print('SHA256:',hashlib.sha256(output.read_bytes()).hexdigest())

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime',type=Path,default=Path(sys.base_prefix))
    parser.add_argument('--output',type=Path,default=ROOT.parent/'Releases'/f'Label-Suite-{VERSION}-Full-Windows-x64.zip')
    args=parser.parse_args();build(args.runtime,args.output)
