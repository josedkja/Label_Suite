"""Integrated tools and compatibility with earlier installed component markers."""
import json
from pathlib import Path
import shutil
from .security import local,tree,atomic_bytes

NAMES=('suite','publisher')
LABELS={'suite':'Label Suite','publisher':'Maintainer Publisher'}

def integrated_selection():
    return {'suite':True,'publisher':True}


def checked_selection(value):
    if not isinstance(value,dict) or set(value)!=set(NAMES) or any(type(value[n]) is not bool for n in NAMES) or not any(value.values()):raise ValueError('Select at least one application.')
    return dict(value)

def installed_components(root):
    root=local(root)
    if not root.exists():return {n:False for n in NAMES}
    marker=local(root/'COMPONENTS.json')
    if marker.is_file() and marker.stat().st_size<=4096:
        try:return checked_selection(json.loads(marker.read_text(encoding='utf-8')))
        except (ValueError,TypeError,UnicodeError):pass
    return {'suite':True,'publisher':False}  # Existing 3.0.x install.

def publisher_available(root):return local(Path(root)/'Maintainer/publisher_app/ui.py').is_file() and local(Path(root)/'publisher.pyw').is_file()

def publisher_in_settings(root):
    selected=installed_components(root)
    return selected['suite'] and selected['publisher'] and publisher_available(root)

def stage_components(root,selection):
    root=tree(root);selection=checked_selection(selection)
    if selection['publisher'] and not publisher_available(root):raise ValueError('This package has no Publisher component. Use the complete installer.')
    if not selection['publisher']:
        folder=local(root/'Maintainer')
        if folder.exists():shutil.rmtree(tree(folder))
        entry=local(root/'publisher.pyw')
        if entry.exists():entry.unlink()
    atomic_bytes(root/'COMPONENTS.json',(json.dumps(selection,indent=2)+'\n').encode())
    # Regenerate the exact manifest only after selecting from a verified source tree.
    previous=json.loads(local(root/'MANIFEST.json').read_text())
    import hashlib
    files={}
    for p in sorted(root.rglob('*')):
        if p.is_file() and p.relative_to(root).as_posix() not in ('MANIFEST.json','INSTALL-ID'):
            with p.open('rb') as stream:files[p.relative_to(root).as_posix()]=hashlib.file_digest(stream,'sha256').hexdigest()
    atomic_bytes(root/'MANIFEST.json',(json.dumps({'version':previous['version'],'files':files},indent=2)+'\n').encode())

def shortcut_entries(selection):
    checked_selection(selection);result=[]
    if selection['suite']:result.append(('Label Suite.lnk','app.pyw'))
    elif selection['publisher']:result.append(('Label Suite Publisher.lnk','publisher.pyw'))
    return result

def remaining_components(installed,selected):return {n:bool(installed.get(n)) and not bool(selected.get(n)) for n in NAMES}
