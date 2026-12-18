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

def _files(package,relative,maximum,count_limit):
    """Only exact data paths are exempt from installed-file manifest checks."""
    package=local(package);folder=local(package/relative)
    if not folder.is_dir():return ()
    found=[]
    for path in folder.iterdir():
        path=local(path)
        if not path.is_file() or path.suffix!='.json' or filename(path.stem)!=path.name:raise ValueError('Unexpected file in the saved layouts folder.')
        if path.stat().st_size>maximum:raise ValueError('A saved layout exceeds its size limit.')
        found.append(path)
        if len(found)>count_limit:raise ValueError('The saved layout count exceeds its limit.')
    if sum(path.stat().st_size for path in found)>100*1024*1024:raise ValueError('Saved layouts exceed 100 MB.')
    return tuple(sorted(found,key=lambda p:p.name.casefold()))

def user_files(package):return _files(package,RELATIVE,qr_layout.MAX_TEMPLATE,MAX_LAYOUTS)
def designer_files(package):return _files(package,'Layouts/Designer',8*1024*1024,50)
def data_files(package):return user_files(package)+designer_files(package)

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

def preserve(source,target,*,replace=True):
    """Merge only bounded JSON data; program manifests and code are never changed."""
    target=local(target);copied=0
    for relative,reader,maximum,limit in ((RELATIVE,user_files,qr_layout.MAX_TEMPLATE,MAX_LAYOUTS),('Layouts/Designer',designer_files,8*1024*1024,50)):
        files=reader(source);existing={p.name.casefold():p.stat().st_size for p in reader(target)}
        existing.update({p.name.casefold():p.stat().st_size for p in files})
        if len(existing)>limit or sum(existing.values())>100*1024*1024:raise ValueError('The saved layout storage limit was exceeded.')
        for path in files:
            if not replace and local(target/relative/path.name).exists():continue
            with path.open('rb') as stream:raw=stream.read(maximum+1)
            if len(raw)>maximum:raise ValueError('A saved layout exceeds its size limit.')
            atomic_bytes(local(target/relative/path.name),raw);copied+=1
    return copied
