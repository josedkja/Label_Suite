"""Per-user native setup/uninstall. Never invokes or retains legacy script code."""
from contextlib import contextmanager, ExitStack, nullcontext
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import time
import uuid
from . import VERSION
from .security import local, tree, known, data_path, atomic_bytes, event
from .windows import API, Mutex
from .deployment import deploy
from .app_shutdown import ClosingWindows, ShutdownBlocked
from .components import installed_components,integrated_selection,checked_selection,stage_components,shortcut_entries

KEY=r'Software\Microsoft\Windows\CurrentVersion\Uninstall\DKJALabelSuite'
SETUP_LOCK=r'Local\DKJALabelSuite.Setup'
APP_LOCK=r'Local\DKJALabelSuite'
CLOSE_EVENT=r'Local\DKJALabelSuite.Close'


class SetupNeedsAttention(ValueError):
    """Fixed, non-personal setup message safe to display in the activity log."""

def prepare_working_directory(package,destination):
    """Detach setup from an inherited installed cwd before starting any workers."""
    package=local(package);destination=local(destination)
    runtime=local(Path(sys.executable).absolute())
    if package==destination or destination in package.parents or destination in runtime.parents:
        raise SetupNeedsAttention('Run Repair/Update from a fully extracted installer outside the installed Label Suite folder. No application files were replaced.')
    os.chdir(package)

@contextmanager
def setup_lock(api,notify=lambda text:None,seconds=60):
    lock=Mutex(api,SETUP_LOCK);deadline=time.monotonic()+seconds;reported=False
    try:
        while not lock.acquire(0):
            if not reported:notify('Waiting for another Label Suite setup or update to finish…');reported=True
            if time.monotonic()>=deadline:raise SetupNeedsAttention('Another Label Suite installer or update is still running. Close other installer, update or removal windows, wait for them to finish, then retry. No application files were replaced.')
            time.sleep(.25)
        yield
    finally:lock.close()


@contextmanager
def replacement_lock(api):
    lock=Mutex(api,APP_LOCK)
    try:
        if not lock.acquire(30000):
            raise SetupNeedsAttention('Label Suite is still open or printing. No application files were replaced. Close it and retry Repair/Update.')
        yield
    finally:lock.close()


@contextmanager
def closed_application(api,destination,notify):
    windows=ClosingWindows(destination)
    try:
        notify('Requesting all installed Label Suite windows to close…')
        count=windows.request()
        close=api.check(api.CreateEventW(None,False,False,CLOSE_EVENT))
        try:api.check(api.SetEvent(close))
        finally:api.CloseHandle(close)
        notify('Waiting for Label Suite to exit before copying or replacing files…')
        with replacement_lock(api):
            windows.wait(30)
            notify('Label Suite has exited.' if count else 'No open installed Label Suite windows remain.')
            yield
    except ShutdownBlocked as exc:
        raise SetupNeedsAttention(str(exc)) from None
    finally:windows.close()


def verify_package(root, progress=lambda value:None):
    root=tree(root)
    manifest=json.loads(local(root/'MANIFEST.json').read_text(encoding='utf-8'))
    if manifest.get('version')!=VERSION:raise ValueError('Package version mismatch.')
    expected=manifest['files']
    if any(name.casefold().startswith('layouts/') for name in expected):raise ValueError('User layouts cannot be included in a release manifest.')
    actual={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and p.relative_to(root).as_posix() not in ('MANIFEST.json','INSTALL-ID')}
    if actual!=set(expected):raise ValueError('Package file list differs from its manifest.')
    for index,(name,digest) in enumerate(expected.items(),1):
        p=local(root/name)
        if '..' in Path(name).parts or p.relative_to(root).as_posix()!=name:raise ValueError('Unsafe manifest path.')
        h=hashlib.sha256()
        with p.open('rb') as f:
            for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
        if h.hexdigest()!=digest:raise ValueError('Package checksum mismatch.')
        progress(index/len(expected))


def shortcut(path, pythonw, script, icon):
    """IShellLinkW/IPersistFile, not WScript or a shell command."""
    path=local(path);pythonw=local(pythonw);script=local(script);icon=local(icon)
    ole=C.OleDLL('ole32');P=C.c_void_p;HRESULT=C.c_long
    ole.CoInitializeEx.argtypes=[P,W.DWORD];ole.CoInitializeEx.restype=HRESULT
    ole.CoCreateInstance.argtypes=[P,P,W.DWORD,P,C.POINTER(P)];ole.CoCreateInstance.restype=HRESULT
    ole.CoUninitialize.argtypes=[]
    def guid(value):return C.create_string_buffer(uuid.UUID(value).bytes_le)
    def call(ptr,index,args,values):
        table=C.cast(ptr,C.POINTER(C.POINTER(P))).contents
        result=C.WINFUNCTYPE(HRESULT,P,*args)(table[index])(ptr,*values)
        if result<0:raise OSError('Shortcut operation failed.')
    started=ole.CoInitializeEx(None,2)>=0
    link=P();persist=P()
    try:
        if ole.CoCreateInstance(guid('00021401-0000-0000-c000-000000000046'),None,1,guid('000214f9-0000-0000-c000-000000000046'),C.byref(link))<0:raise OSError('Cannot create shortcut.')
        call(link,20,[W.LPCWSTR],[str(pythonw)])
        call(link,11,[W.LPCWSTR],['-I -B '+subprocess.list2cmdline([str(script)])])
        call(link,9,[W.LPCWSTR],[str(script.parent)])
        call(link,7,[W.LPCWSTR],[path.stem])
        call(link,17,[W.LPCWSTR,C.c_int],[str(icon),0])
        call(link,15,[C.c_int],[1])
        call(link,0,[P,C.POINTER(P)],[guid('0000010b-0000-0000-c000-000000000046'),C.byref(persist)])
        temporary=local(path.parent/('.label-suite-'+uuid.uuid4().hex+'.lnk'))
        path.parent.mkdir(parents=True,exist_ok=True)
        try:call(persist,6,[W.LPCWSTR,W.BOOL],[str(temporary),True]);os.replace(temporary,path)
        finally:
            if temporary.exists():temporary.unlink()
    finally:
        for ptr in (persist,link):
            if ptr:
                table=C.cast(ptr,C.POINTER(C.POINTER(P))).contents
                C.WINFUNCTYPE(W.ULONG,P)(table[2])(ptr)
        if started:ole.CoUninitialize()


def registry_snapshot():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,KEY) as key:
            values=[];i=0
            while True:
                try:values.append(winreg.EnumValue(key,i));i+=1
                except OSError:break
            return values
    except FileNotFoundError:return None


def registry_restore(snapshot):
    import winreg
    try:winreg.DeleteKey(winreg.HKEY_CURRENT_USER,KEY)
    except FileNotFoundError:pass
    if snapshot is not None:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER,KEY) as key:
            for name,value,kind in snapshot:winreg.SetValueEx(key,name,0,kind,value)


def installed_version(destination):
    from .updates import version
    try:
        manifest=local(destination/'MANIFEST.json')
        with manifest.open('rb') as stream:raw=stream.read(4*1024*1024+1)
        if len(raw)>4*1024*1024:return None
        number=json.loads(raw)['version'];version(number)
        return number
    except (OSError,ValueError,KeyError,TypeError):return None


def install(root, notify=lambda text:None, progress=lambda value:None, components=None, approved_downgrade=None):
    root=local(root);destination=local(known('data')/'Programs'/'DKJA'/'Label Suite')
    prepare_working_directory(root,destination)
    if components is None:components=integrated_selection()
    components=checked_selection(components)
    api=API()
    log=data_path('Diagnostics');stage=local(str(destination)+'.build-'+uuid.uuid4().hex)
    metadata={};old_registry=None;restore_ready=False;phase=0
    def rollback():
        if not restore_ready:return
        failures=[]
        try:registry_restore(old_registry)
        except OSError:failures.append('registry')
        for p,content in metadata.items():
            try:
                if content is None:
                    if local(p).exists():p.unlink()
                else:atomic_bytes(p,content)
            except OSError:failures.append('shortcut')
        if failures:raise OSError('Some metadata could not be restored. Program folder rollback still runs.')
    try:
        with setup_lock(api,notify), ExitStack() as shutdown:
            from .updates import version
            if pending_removal() is not None:
                raise SetupNeedsAttention('Finish the earlier removal in the offline installer before installing again. No files were replaced.')
            current=installed_version(destination)
            if current and version(current)>version(VERSION) and approved_downgrade!=current:
                raise SetupNeedsAttention('A newer Label Suite version is installed. Use the matching installer, or deliberately confirm a downgrade in offline setup. Nothing was changed.')
            event(log,'install_begin');notify('Verifying local files and runtime…')
            phase=1;event(log,'install_phase',phase=phase);verify_package(root,lambda v:progress(v*20))
            phase=2;event(log,'install_phase',phase=phase);notify('Checking bundled Python and Tk runtime…');progress(22)
            for name in ('python.exe','pythonw.exe'):
                if not local(root/'Runtime'/name).is_file():raise ValueError('The bundled Windows runtime is missing.')
            if not local(root/'Runtime'/'DLLs'/'_tkinter.pyd').is_file():raise ValueError('The runtime must include Tcl/Tk.')
            if any(p.suffix.lower() in ('.ps1','.vbs') for p in root.rglob('*') if p.is_file()):raise ValueError('Legacy script files are not allowed in the Python package.')
            initial=local(destination/'INSTALL-ID')
            initial_id=initial.read_text(encoding='ascii').strip() if initial.is_file() and initial.stat().st_size<=4096 else None
            pending={'version':VERSION,'token':uuid.uuid4().hex,'initial_id':initial_id,'state':'installing'}
            from .maintenance import install_transaction
            shutdown.enter_context(install_transaction(destination,pending))
            phase=6;event(log,'install_phase',phase=phase)
            shutdown.enter_context(closed_application(api,destination,notify))
            if destination.exists():
                from .updates import snapshot,UpdateError
                try:snapshot(destination,notify)
                except (UpdateError,ValueError,KeyError):
                    notify('Existing files could not be verified for recovery. Repair continues; any earlier validated recovery copy is retained. Keep your offline installer.')

            phase=3;event(log,'install_phase',phase=phase);notify('Backing up shortcut and installation registration…');progress(25)
            folders=[]
            for kind in ('desktop','programs'):
                try:
                    folder=known(kind)
                    if kind=='programs':folder=local(folder/'DKJA')
                    folder.mkdir(parents=True,exist_ok=True);folders.append(folder)
                except (OSError,ValueError):
                    event(log,'install_phase',phase=10)
                    notify('Needs attention: a Desktop or Start menu shortcut location is unavailable. The application can still be launched from the installer.')
            paths=[]
            for f in folders:
                paths.extend(local(f/n) for n in ('Label Suite.lnk','Label Suite Publisher.lnk','DKJA Label Suite.lnk','Uninstall Label Suite.lnk'))
            metadata={p:(p.read_bytes() if p.exists() else None) for p in paths}
            old_registry=registry_snapshot();restore_ready=True
            notify('Preparing the new version…')
            if stage.exists():raise ValueError('Unexpected staging folder.')
            stage.parent.mkdir(parents=True,exist_ok=True)
            phase=4;event(log,'install_phase',phase=phase)
            total=sum(p.stat().st_size for p in root.rglob('*') if p.is_file());copied=0
            def copy_file(source,target):
                nonlocal copied
                result=shutil.copy2(source,target);copied+=Path(source).stat().st_size
                progress(25+35*copied/max(total,1));return result
            notify('Copying application and private runtime…');shutil.copytree(root,stage,copy_function=copy_file)
            phase=5;event(log,'install_phase',phase=phase);notify('Verifying copied file checksums…');verify_package(stage,lambda v:progress(60+v*20))
            notify('Setting up integrated Printer Kit and Publisher…');stage_components(stage,components);verify_package(stage)
            from .saved_layouts import preserve
            notify('Preserving saved layouts…')
            # Migrate once, retaining any newer user-edited copy.
            user_layouts=data_path('UserFiles')
            preserve(destination,user_layouts,replace=False)
            preserve(data_path('RetainedLayouts'),user_layouts,replace=False)
            phase=7;event(log,'install_phase',phase=phase);progress(85)
            with nullcontext():  # App lock is already held by shutdown until setup finishes.
                def apply():
                    nonlocal phase
                    phase=9;event(log,'install_phase',phase=phase);notify('Creating shortcuts and updating Installed Apps…');progress(92)
                    import winreg
                    atomic_bytes(destination/'INSTALL-ID',uuid.uuid4().hex.encode('ascii'))
                    pythonw=destination/'Runtime'/'pythonw.exe';icon=destination/'Media'/'DKJA-Label-Suite.ico'
                    for folder in folders:
                        desired=shortcut_entries(components)
                        for name,entry in desired:shortcut(folder/name,pythonw,destination/entry,icon)
                        for name in ('Label Suite.lnk','Label Suite Publisher.lnk'):
                            if name not in {n for n,_ in desired}:
                                old=local(folder/name)
                                if old.exists():old.unlink()
                        if folder.name=='DKJA':shortcut(folder/'Uninstall Label Suite.lnk',pythonw,destination/'uninstall.pyw',icon)
                    command=subprocess.list2cmdline([str(pythonw),'-I','-B',str(destination/'uninstall.pyw')])
                    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,KEY) as key:
                        for name,value in {'DisplayName':'Label Suite','DisplayVersion':VERSION,'Publisher':'DKJA','InstallLocation':str(destination),'DisplayIcon':str(icon),'UninstallString':command}.items():
                            winreg.SetValueEx(key,name,0,winreg.REG_SZ,value)
                        for name in ('NoModify','NoRepair'):winreg.SetValueEx(key,name,0,winreg.REG_DWORD,1)
                    for folder in folders:
                        previous=local(folder/'DKJA Label Suite.lnk')
                        if previous.exists():previous.unlink()
                    if not (destination/'app.pyw').is_file():raise OSError('Launcher verification failed.')
                notify('Updating files, shortcuts and uninstall registration…')
                phase=8;event(log,'install_phase',phase=phase);clean=deploy(stage,destination,apply,rollback,notify)
                pending.update(state='committed',committed_id=local(destination/'INSTALL-ID').read_text(encoding='ascii').strip())
                atomic_bytes(data_path('PendingInstall.json'),json.dumps(pending).encode())
                event(log,'install_done',phase=0 if clean else 1);progress(100)
                notify('Installed. Search Windows for Label Suite.' if clean else 'Installed. A previous-version recovery folder could not be removed.')
        return destination
    except BaseException as e:
        event(log,'install_failed',phase=phase,error=e)
        raise
    finally:
        if stage.exists():
            try:tree(stage);shutil.rmtree(stage)
            except OSError:pass
        api.shutdown()


def uninstall(root, confirm=True, notify=lambda text:None, progress=lambda value:None, source=None):
    import tkinter as tk
    from tkinter import messagebox
    root=local(root);expected=local(known('data')/'Programs'/'DKJA'/'Label Suite')
    if root!=expected:raise ValueError('Run the installed uninstaller.')
    source=local(source) if source is not None else root
    owner=None;api=API()
    if confirm:owner=tk.Tk();owner.withdraw()
    try:
        if confirm and not messagebox.askyesno('Uninstall Label Suite','Remove all installed Label Suite applications, including Publisher if installed? Settings, print logs and saved publishing credentials will be kept.',parent=owner):return
        notify('Preparing a separate removal runtime…');progress(10)
        with setup_lock(api,notify):
            tree(root)
            instance=local(root/'INSTALL-ID').read_text(encoding='ascii').strip()
            if len(instance)!=32:raise ValueError('Installation marker is missing or invalid.')
            uuid.UUID(instance)
            helper=data_path('UninstallHelper')/uuid.uuid4().hex
            helper=local(helper);helper.mkdir(parents=True)
            shutil.copytree(tree(root/'Runtime'),helper/'Runtime');notify('Removal runtime copied. Preparing cleanup…');progress(70)
            shutil.copytree(tree(source/'label_suite'),helper/'label_suite')
            atomic_bytes(helper/'cleanup.pyw',local(source/'cleanup.pyw').read_bytes())
            subprocess.Popen([str(helper/'Runtime'/'pythonw.exe'),'-I','-B',str(helper/'cleanup.pyw'),str(root),instance],cwd=str(helper),creationflags=subprocess.CREATE_NO_WINDOW,close_fds=True)
        notify('Removal helper launched.');progress(100)
        # The helper rechecks INSTALL-ID under the full setup lock. A newer install is never removed.
    finally:
        api.shutdown()
        if owner is not None:owner.destroy()


def removal_command(cmd):
    # /s removes the outer quote pair. The inner pair protects the single
    # environment expansion, including spaces, &, parentheses and % in a path.
    return subprocess.list2cmdline([str(local(cmd))])+' /d /s /v:off /q /c '+chr(34)*2+'%LS_HELPER_SCRIPT%'+chr(34)*2


def read_instance(path):
    with local(path).open('rb') as stream:value=stream.read(64).strip()
    if not re.fullmatch(rb'[0-9a-f]{32}',value):raise ValueError('Installation marker is not valid.')
    return value.decode('ascii')


def pending_removal():
    try:return read_instance(data_path('PendingRemoval.id'))
    except FileNotFoundError:return None


def removal_instance(root):
    root=local(root)
    pending=pending_removal()
    if not root.exists() and pending is not None:return pending
    current=read_instance(root/'INSTALL-ID')
    if pending is not None and pending!=current:
        raise ValueError('The installation changed during removal.')
    return current


def retry_removal_step(job):
    # The parent uninstaller can retain a DLL briefly. Keep the setup lock.
    for attempt in range(30):
        try:return job()
        except OSError:
            if attempt==29:raise
            time.sleep(0.25)


def remove_installation(root,instance,notify=lambda text:None,progress=lambda value:None):
    """Remove only the confirmed per-user instance; resume interrupted cleanup."""
    root=local(root);api=API();log=data_path('Diagnostics')
    try:
        if root!=local(known('data')/'Programs'/'DKJA'/'Label Suite'):raise ValueError('Unexpected cleanup target.')
        with setup_lock(api,notify):
            try:current=removal_instance(root)
            except FileNotFoundError:current=None
            if current!=instance:
                raise ValueError('Installation changed during removal handoff; no files removed.')
            journal=data_path('PendingRemoval.id')
            parked=local(root.with_name(root.name+'.removing-'+instance))
            event(log,'uninstall_begin');progress(15)
            try:
                if root.exists():
                    if parked.exists():raise ValueError('An unexpected removal folder already exists.')
                    with closed_application(api,root,notify):
                        from .saved_layouts import preserve
                        notify('Retaining saved layouts with user data…');preserve(root,data_path('RetainedLayouts'))
                        # Journal before detaching the tree, so cleanup is retryable
                        # even if deletion removed INSTALL-ID before hitting a lock.
                        tree(root);atomic_bytes(journal,instance.encode('ascii'))
                        notify('Detaching application and private runtime…');progress(35)
                        retry_removal_step(lambda:root.rename(parked))
                if parked.exists():
                    notify('Removing application and private runtime…')
                    tree(parked)
                    retry_removal_step(lambda:shutil.rmtree(parked) if parked.exists() else None)
                notify('Removing shortcuts and Installed Apps registration…');progress(80)
                for kind in ('desktop','programs'):
                    folder=known(kind)
                    if kind=='programs':folder=local(folder/'DKJA')
                    for name in ('Label Suite.lnk','Label Suite Publisher.lnk','DKJA Label Suite.lnk','Uninstall Label Suite.lnk'):
                        local(folder/name).unlink(missing_ok=True)
                registry_restore(None)
                journal.unlink()
            except (OSError,ValueError):
                if pending_removal()==instance:
                    raise SetupNeedsAttention('Removal did not finish. Close other setup windows and choose Finish removal to retry. Saved data was retained.') from None
                raise
            event(log,'uninstall_done')
        notify('Settings and print inventory retained.');progress(100)
    except (OSError,ValueError) as exc:
        event(log,'install_failed',error=exc)
        raise
    finally:
        api.shutdown()


def cleanup(root,instance,helper):
    helper=tree(helper);root=local(root);os.chdir(helper);api=API()
    from .installer_ui import ProgressWindow
    ui=ProgressWindow('Remove Label Suite')
    def operation(notify,progress):
        remove_installation(root,instance,notify,progress)
    from tkinter import ttk
    def start():
        ui.start(operation,'Label Suite has been removed. Saved user data was retained.')
    retry=ttk.Button(ui.options,text='Finish removal',command=start)
    retry.pack(side='left')
    def refresh():
        try:enabled=pending_removal()==instance and removal_instance(root)==instance
        except (OSError,ValueError):enabled=False
        retry.configure(state='normal' if enabled else 'disabled')
    ui.finished=refresh
    try:
        start();ui.run()
    finally:
        # Native bridge deletes only this unique helper cache after its interpreter exits.
        script=local(helper/'remove-helper.cmd')
        text='@echo off\r\nsetlocal DisableDelayedExpansion\r\nfor /l %%I in (1,1,30) do (\r\n  "%LS_SYSTEM%\\timeout.exe" /t 1 /nobreak >nul\r\n  rmdir /s /q "%LS_HELPER_CACHE%" >nul 2>&1\r\n  if not exist "%LS_HELPER_CACHE%" exit /b 0\r\n)\r\n'
        atomic_bytes(script,text.encode('utf-8'))
        env=dict(os.environ,LS_HELPER_CACHE=str(helper),LS_HELPER_SCRIPT=str(script),LS_SYSTEM=str(api.system('cmd.exe').parent))
        startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
        subprocess.Popen(removal_command(api.system('cmd.exe')),executable=str(api.system('cmd.exe')),cwd=str(local(helper.parent)),env=env,startupinfo=startup,creationflags=subprocess.CREATE_NEW_CONSOLE,close_fds=True)
        api.shutdown()
