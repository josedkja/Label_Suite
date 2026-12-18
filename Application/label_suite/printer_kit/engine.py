import csv,os,sys,subprocess,json,ctypes as C,tempfile,shutil
from pathlib import Path
import archive as a
APP=Path(__file__).resolve().parent
from protected import system_directory, verified_helper
SYS=system_directory() if os.name=='nt' else Path('/unused-windows-system-directory')

def run(args):
    env=None
    if len(sys.argv)>1 and sys.argv[1]=='install':
        temp=tempfile.gettempdir()
        env={'SystemRoot':str(SYS.parent),'WINDIR':str(SYS.parent),'PATH':str(SYS),
             'TEMP':temp,'TMP':temp,'ComSpec':str(SYS/'cmd.exe')}
    p=subprocess.run([str(x) for x in args],capture_output=True,creationflags=0x08000000,timeout=300,env=env)
    if p.returncode:raise RuntimeError((p.stderr or p.stdout).decode('utf-8','replace').strip()[:700] or f'Windows error {p.returncode}')
    return p.stdout.decode('utf-8-sig','replace')

def windows(action,data=None,base=None):
    import native
    if action=='list':return native.queues()
    if action=='drivers':return native.drivers()
    if action=='details':return native.details(data['name'],base)
    if action=='install':return [native.install(data,run)]
    if action=='preflight':return native.preflight(data)
    if action=='lookup':return [str(native.inf_path(SYS.parent/'INF'/data['oem'],False))]
    if action=='verify':
        name=data['name']
        with native.opened(name) as handle:
            raw=native.mode_bytes(handle,8)
            if raw:(Path(base)/'check.bin').write_bytes(raw)
            current=native.mode_bytes(handle,9) or raw
        q=next(x for x in native.queues(False) if x['name']==name)
        return [native.paper(name,q['portname'],current)]
    raise ValueError('Unknown Windows operation')

def ui(r,file,flags,restore=False):
    if restore and (not file.exists() or not file.stat().st_size):raise ValueError('Missing '+file.name)
    run([SYS/'rundll32.exe',str(SYS/'printui.dll')+',PrintUIEntry','/Sr' if restore else '/Ss','/q','/n',r['name'],'/a',file,*flags])
    if not file.exists() or not file.stat().st_size:raise RuntimeError('PrintUI failed for '+file.name)

def save(root,rows):
    with (root/'Printer-summary.csv').open('w',encoding='utf-8-sig',newline='') as out:
        writer=csv.writer(out)
        writer.writerow(['Printer','Address','Driver','Driver bundled','Current paper','Machine paper','Separate user settings'])
        for r in rows:
            cells=[r['name'],(r.get('port') or {}).get('HostAddress',''),r['driver'],bool(r.get('inf')),a.describe(r.get('media')),a.describe(r.get('machine')),r.get('personal')]
            writer.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v for v in cells])
    (root/'PrinterKit.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')

def capture(rows,root,log):
    for i,r in enumerate(rows,1):
        log(f"Reading {r['name']}",i-1)
        r.update(id=str(i),personal=False,kind='kit2')
        sub=root/str(i);sub.mkdir()
        for warning in windows('details',dict(name=r['name']),sub):log('Warning: '+warning)
        r['machine']=a.mode(sub/'mode8.bin')
        for flag in ('g','d','u'):
            if flag=='u' and not (sub/'mode9.bin').exists():continue
            try:
                ui(r,sub/f'PrintUI-{flag}.dat',flag)
                if flag=='u':r['personal']=True
            except Exception as e:
                if flag!='u':raise
                log('Personal settings unavailable: '+str(e))
        log(a.describe(r.get('media')),i)
    save(root,rows)

def store_inf(r):
    found=[x for x in windows('drivers') if x['name'].casefold()==r['driver'].casefold() and x['version']==r['version']]
    if len(found)!=1 or not found[0].get('inf'):
        raise ValueError('No unique installed driver of the captured version')
    raw=Path(found[0]['inf'])
    store=(SYS/'DriverStore/FileRepository').resolve(strict=True)
    if raw.suffix.lower()!='.inf':raise ValueError('Driver does not expose an INF')
    def valid(f):
        f=f.resolve(strict=True)
        return f.is_file() and f.parent.parent==store and f.parent.name.casefold().startswith(f.name.casefold()+'_')
    if raw.is_absolute() and raw.exists() and valid(raw):return raw.resolve()
    import re
    if re.fullmatch(r'oem\d+\.inf',raw.name,re.I):
        items=windows('lookup',{'oem':raw.name})
        if len(items)==1 and valid(Path(items[0])):return Path(items[0]).resolve()
        raise ValueError('No Driver Store mapping for '+raw.name)
    paths=[x/raw.name for x in store.iterdir() if x.name.casefold().startswith(raw.name.casefold()+'_') and (x/raw.name).is_file() and valid(x/raw.name)]
    if len(paths)>1 and raw.is_absolute() and raw.is_file():
        paths=[x for x in paths if a.digest(x)==a.digest(raw)]
    if len(paths)!=1:raise ValueError(f'{len(paths)} possible packages for {raw.name}. Cannot safely choose one.')
    return paths[0].resolve()

def package_files(folder):
    import stat
    files={}
    for f in folder.rglob('*'):
        st=f.lstat()
        if f.is_symlink() or getattr(st,'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError('Driver package contains a linked path')
        if f.is_file():files[f.relative_to(folder).as_posix()]=a.digest(f)
    return files

def validate_driver(folder,leaf):
    files=package_files(folder)
    inf=[s for s in files if Path(s).name.casefold()==leaf.casefold() and s.lower().endswith('.inf')]
    if len(inf)!=1 or not (folder/inf[0]).stat().st_size:raise ValueError('Matching INF missing or ambiguous')
    if not any(n.lower().endswith('.cat') and (folder/n).stat().st_size for n in files):
        raise ValueError('Missing driver catalog (.cat)')
    return inf[0],files

def bundle(root,rows,log):
    # Copy from the OS-owned Driver Store as the caller. Do not relaunch the app
    # or open a dialog under the credentials used for printer installation.
    failures=[]
    for i,r in enumerate(rows,1):
        folder=root/r['id']/'driver'
        log('Collecting '+r['driver'],i-1)
        if r.get('inf') or folder.exists():raise ValueError('Unexpected existing driver folder')
        try:
            src=store_inf(r)
            expected=package_files(src.parent)
            shutil.copytree(src.parent,folder)
            rel,files=validate_driver(folder,src.name)
            if files!=expected:raise ValueError('Driver Store copy failed hash verification')
            r.update(inf='driver/'+rel,driver_files=files,extraction='Driver Store')
            log(f'Driver Store: {rel} and catalog found, {len(files)} files',i)
        except (OSError,ValueError,RuntimeError) as exc:
            if folder.exists():shutil.rmtree(folder)
            failures.append(r['name']+' — '+str(exc))
    if failures:
        raise RuntimeError('No ZIP was saved. The driver could not be copied in your Windows session. '
                           'Use Settings only or ask IT for the official driver package.\n\n'+'\n'.join(failures))
    save(root,rows)

def install_request(root,r):
    p=r.get('port')
    if not isinstance(p,dict) or p.get('Protocol') not in (1,2) or not p.get('HostAddress') or not p.get('Name') or type(p.get('PortNumber')) is not int or not 1<=p['PortNumber']<=65535 or (p['Protocol']==2 and not p.get('Queue')):
        raise ValueError('Incomplete or unsupported TCP/IP port')
    sub=root/r['id']
    parts=[('global.dat','dg')] if r.get('kind')=='v1' else [('PrintUI-d.dat','d'),('PrintUI-g.dat','g')]
    for n,_ in parts:
        if not (sub/n).is_file() or not (sub/n).stat().st_size:raise ValueError('Missing or empty '+n)
    inf=str((sub/r['inf']).resolve()) if r.get('inf') else None
    return dict(name=r['name'],driver=r['driver'],port=p,version=r['version'],inf=inf),parts


def preflight_install(root,rows):
    """Fail the whole selection before making any changes on predictable errors."""
    names=set();ports={};drivers={}
    for r in rows:
        request,_=install_request(root,r)
        name=r['name'].casefold();key=r['port']['Name'].casefold();driver=r['driver'].casefold()
        if name in names:raise ValueError('Two selected rows use the same printer queue name')
        names.add(name)
        if key in ports and ports[key]!=r['port']:
            raise ValueError('Two selected rows use conflicting settings for one port')
        ports[key]=r['port']
        if driver in drivers and drivers[driver]!=r['version']:
            raise ValueError('Two selected rows need different versions of the same driver')
        drivers[driver]=r['version']
        try:windows('preflight',request)
        except (OSError,ValueError,RuntimeError) as error:
            raise ValueError(f"{r['name']}: {error}. No selected queue was changed.") from error


def grant_helper_read(path):
    # This is a newly staged private copy, not the source archive or its folder.
    run([SYS/'icacls.exe',path,'/grant','*S-1-5-32-544:(R)'])


def apply(root,r,personal,log):
    sub=root/r['id'];v1=r.get('kind')=='v1'
    if personal:
        if not r.get('personal'):raise ValueError('No separate preferences in this export')
        q=next((x for x in windows('list') if x['name']==r['name']),None)
        if not r.get('port') or not q or q['driver']!=r['driver'] or q['version']!=r['version'] or q['portname']!=r['port']['Name']:
            raise ValueError('Install matching queue, port and driver first')
        ui(r,sub/('user.dat' if v1 else 'PrintUI-u.dat'),'u',True)
    else:
        request,parts=install_request(root,r)
        p=request['port']
        existing=next((q for q in windows('list') if q['name'].casefold()==r['name'].casefold()),None)
        with tempfile.TemporaryDirectory() as backup:
            flags=('d','g')
            backups=[(Path(backup)/('previous-'+flag+'.dat'),flag) for flag in flags]
            if existing:
                if existing['driver']!=r['driver'] or existing['version']!=r['version'] or existing['portname']!=p['Name']:
                    raise ValueError('Existing queue, driver version or port conflicts; nothing changed')
                for file,flag in backups:ui(r,file,flag)
            try:
                change=windows('install',request)[0]
                created=change.get('queue') if isinstance(change,dict) else None
                if isinstance(change,dict):
                    log('Machine changes: '+('new queue' if created else 'existing queue')+
                        ('; driver registered' if change['driver_added'] else '; existing driver')+
                        ('; port added' if change['port_added'] else '; existing port'))
                else:log(change)
            except (OSError,RuntimeError,ValueError) as error:
                raise RuntimeError(f'Installation did not finish: {error}. Verify the driver, port and queue before retrying.') from error
            try:
                for n,flag in parts:ui(r,sub/n,flag,True)
                if created:log('New queue created and machine defaults applied.')
            except (OSError,RuntimeError,ValueError) as error:
                if not existing:
                    try:removed=bool(created and created.remove_if_unused())
                    except (OSError,RuntimeError,ValueError):removed=False
                    state='The new unused queue was removed.' if removed else 'The new queue may remain; check it before use.'
                    raise RuntimeError(f'Defaults not fully restored: {error}. {state} Shared ports and drivers are retained.') from error
                restored=True
                for file,flag in backups:
                    try:ui(r,file,flag,True)
                    except (OSError,RuntimeError,ValueError):restored=False
                state='Windows accepted the previous defaults; verify the queue.' if restored else 'Previous defaults could not be fully restored; verify the queue before use.'
                raise RuntimeError(f'Defaults failed: {error}. {state}') from error
            finally:
                if created:created.close()

    with tempfile.TemporaryDirectory() as t:
        actual=windows('verify',dict(name=r['name']),t)[0]
        if personal:
            log('Your preferences: '+a.describe(actual))
            diff=a.differences(r.get('media') or {},actual)
        else:
            machine=a.mode(Path(t)/'check.bin')
            log('Machine defaults: '+a.describe(machine)+'. Check the normal operator profile separately.')
            diff=['machine '+k for k in a.differences(r.get('machine') or {},machine)]
        if diff:log('WARNING — review '+', '.join(diff))
        elif r.get('media'):log('Reported media matches. Test a physical label.')
        else:log('Check media manually. This export has no size reference.')

def elevate(action,path,ids):
    if action!='install':raise ValueError('Only printer installation can request elevation')
    from ctypes import wintypes as w
    class Info(C.Structure):
        _fields_=[('size',w.DWORD),('mask',w.ULONG),('hwnd',w.HWND),('verb',w.LPCWSTR),('file',w.LPCWSTR),
                  ('params',w.LPCWSTR),('cwd',w.LPCWSTR),('show',C.c_int),('inst',w.HINSTANCE),('idl',C.c_void_p),
                  ('cls',w.LPCWSTR),('key',w.HKEY),('hot',w.DWORD),('icon',w.HANDLE),('process',w.HANDLE)]
    stage,executable,script=verified_helper()
    args=['-I','-S','-B',str(script),action,str(path),a.digest(path),','.join(ids)]
    info=Info(C.sizeof(Info),0x40|0x100,None,'runas',str(executable),subprocess.list2cmdline(args),str(stage),1)
    shell=C.WinDLL('shell32',use_last_error=True)
    if not shell.ShellExecuteExW(C.byref(info)):raise C.WinError(C.get_last_error())
    k=C.windll.kernel32
    handle=w.HANDLE(info.process)
    try:
        k.WaitForSingleObject(handle,0xffffffff)
        code=w.DWORD()
        if not k.GetExitCodeProcess(handle,C.byref(code)) or code.value:raise RuntimeError('Administrator operation cancelled or incomplete. Review the administrator window.')
    finally:k.CloseHandle(handle)
