"""Bounded local user layouts, separate from verified executable package files."""
import re
from . import qr_layout
from .security import local,atomic_bytes

RELATIVE='Layouts/QR'
MAX_LAYOUTS=200

def filename(name):
    if not isinstance(name,str):raise ValueError('Enter a layout name.')
    name=name.strip()
    if name.lower().endswith('.json'):name=name[:-5]
    reserved={'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))}
    if not re.fullmatch(r'[\w][\w .()-]{0,79}',name) or name.endswith((' ','.')) or name.split('.')[0].upper() in reserved:raise ValueError('Use a layout name of 1–80 letters, numbers, spaces, dots, parentheses, dashes or underscores.')
    return name+'.json'

def user_files(package):
    """Only exact data paths are exempt from installed-file manifest checks."""
    package=local(package);folder=local(package/RELATIVE)
    if not folder.is_dir():return ()
    found=[]
    for path in folder.iterdir():
        path=local(path)
        if not path.is_file() or path.suffix!='.json' or filename(path.stem)!=path.name:raise ValueError('Unexpected file in the saved QR layouts folder.')
        if path.stat().st_size>qr_layout.MAX_TEMPLATE:raise ValueError('A saved QR layout exceeds 16 KB.')
        found.append(path)
        if len(found)>MAX_LAYOUTS:raise ValueError('The saved QR layout limit is 200 files.')
    return tuple(sorted(found,key=lambda p:p.name.casefold()))

def save(package,name,stock,count,boxes):
    package=local(package);path=local(package/RELATIVE/filename(name));files=user_files(package)
    if not path.exists() and len(files)>=MAX_LAYOUTS:raise ValueError('The saved QR layout limit is 200 files.')
    atomic_bytes(path,qr_layout.dump_template(stock,count,boxes));return path

def load(path):
    path=local(path)
    with path.open('rb') as stream:return qr_layout.load_template(stream.read(qr_layout.MAX_TEMPLATE+1))

def catalog(package):
    records=[]
    for path in user_files(package):
        try:stock,count,_=load(path)
        except ValueError:continue  # Retain damaged data for repair; never execute it.
        records.append((path,stock,count))
    return tuple(records)

def preserve(source,target):
    """Merge only bounded JSON data; program manifests and code are never changed."""
    files=user_files(source)
    target=local(target);existing={p.name.casefold() for p in user_files(target)}
    if len(existing|{p.name.casefold() for p in files})>MAX_LAYOUTS:raise ValueError('The saved QR layout limit is 200 files.')
    for path in files:
        with path.open('rb') as stream:raw=stream.read(qr_layout.MAX_TEMPLATE+1)
        if len(raw)>qr_layout.MAX_TEMPLATE:raise ValueError('A saved QR layout exceeds 16 KB.')
        atomic_bytes(local(target/RELATIVE/path.name),raw)
    return len(files)
