"""Unattended per-user update with visible progress and transactional rollback."""
import subprocess
import time
import re
from . import VERSION
from .security import local,known,data_path,event,bounded_json
from .components import installed_components
from .setup import install


def reopen(destination):
    destination=local(destination)
    if not installed_components(destination)['suite']:raise OSError('Installed suite is unavailable.')
    runtime=local(destination/'Runtime/pythonw.exe');entry=local(destination/'app.pyw')
    if not runtime.is_file() or not entry.is_file():raise OSError('Installed launcher unavailable.')
    return subprocess.Popen([str(runtime),'-I','-B',str(entry)],cwd=str(destination),creationflags=subprocess.CREATE_NO_WINDOW,close_fds=True)


def startup_state(process,identity,deadline):
    """The verified marker belongs to one installed version and one install ID."""
    if process is None:return 'failed'
    try:
        if process.poll() is not None:return 'failed'
        with local(data_path('VerifiedInstall.json')).open('rb') as stream:
            record=bounded_json(stream.read(4097),limit=4096)
        if isinstance(identity,str) and re.fullmatch('[a-f0-9]{32}',identity) and record=={'version':VERSION,'install_id':identity}:
            return 'ready'
    except (OSError,ValueError,TypeError):pass
    return 'timeout' if time.monotonic()>=deadline else 'waiting'


def main(root):
    from .installer_ui import ProgressWindow
    destination=local(known('data')/'Programs'/'DKJA'/'Label Suite')
    from .setup import prepare_working_directory
    prepare_working_directory(root,destination)
    log=data_path('Diagnostics');state={'success':False,'restarted':False}
    ui=ProgressWindow(title='Label Suite — Updating',updating=True)
    ui.set_result('Updating Label Suite. Progress and the final result appear here. The app reopens when the update finishes.')
    def job(notify,progress):
        if not destination.is_dir() or not installed_components(destination)['suite']:
            raise ValueError('An installed suite is required.')
        install(root,notify=notify,progress=progress)
        state['success']=True
    def finish():
        def needs_attention(text,failed=False):
            ui.outcome.configure(text='Failed' if failed else 'Needs attention',background='#fff0bd' if not failed else '#fde3e3',foreground='#805600' if not failed else '#a32121')
            ui.set_result(getattr(ui,'final_report','')+'\n\n'+text)
        def restart():
            if state['restarted']:return
            state['restarted']=True
            try:process=reopen(destination)
            except (OSError,ValueError) as exc:
                try:event(log,'automatic_restart_failed',error=exc)
                except Exception:pass
                needs_attention('The update could not reopen Label Suite. Try opening it from Windows Search. If it does not open, use Repair/Update from the full offline installer.',not state['success'])
                return
            if not state['success']:
                ui.set_result(getattr(ui,'final_report','')+'\n\nThe update failed. The previous installation was retained or restored where possible. Label Suite was reopened if available. Use Repair/Update from your full offline installer to retry.')
                return
            try:
                with local(destination/'INSTALL-ID').open('r',encoding='ascii') as stream:
                    identity=stream.read(64).strip()
            except (OSError,UnicodeError,ValueError):identity=None
            if identity is None:
                needs_attention('Files were updated, but setup could not verify the installed instance. Keep the offline ZIP and use Repair/Update if Label Suite does not open.')
                return
            ui.outcome.configure(text='Verifying startup',background='#e8eef5',foreground='#173b63')
            ui.set_result('Files updated. Waiting for Label Suite to start and verify the installation…')
            deadline=time.monotonic()+45
            def check():
                result=startup_state(process,identity,deadline)
                if result=='waiting':
                    ui.root.after(400,check)
                    return
                if result=='ready':
                    ui.outcome.configure(text='Successful',background='#dff3e5',foreground='#176b35')
                    ui.set_result('Label Suite started and verified the updated installation.')
                    ui.root.after(1200,ui.dismiss)
                    return
                try:event(log,'automatic_restart_failed')
                except Exception:pass
                needs_attention('Files were updated, but Label Suite did not confirm startup. Keep the offline ZIP and recovery files. Try opening Label Suite once from Windows Search, or run Repair/Update if it still does not open.')
            ui.root.after(400,check)
        ui.root.after(100,restart)
    ui.finished=finish
    ui.root.after(100,lambda:ui.start(job,'Files updated. Checking that Label Suite starts…'))
    ui.run()
