"""Unattended per-user update with visible progress and transactional rollback."""
import subprocess
from .security import local,known,data_path,event
from .components import installed_components
from .setup import install


def reopen(destination):
    destination=local(destination)
    if not installed_components(destination)['suite']:return
    runtime=local(destination/'Runtime/pythonw.exe');entry=local(destination/'app.pyw')
    if not runtime.is_file() or not entry.is_file():raise OSError('Installed launcher unavailable.')
    subprocess.Popen([str(runtime),'-I','-B',str(entry)],cwd=str(destination),creationflags=subprocess.CREATE_NO_WINDOW,close_fds=True)


def main(root):
    from .installer_ui import ProgressWindow
    destination=local(known('data')/'Programs'/'DKJA'/'Label Suite')
    from .setup import prepare_working_directory
    prepare_working_directory(root,destination)
    log=data_path('Diagnostics');state={'success':False,'restarted':False}
    ui=ProgressWindow(title='Label Suite — Updating')
    ui.set_result('Updating Label Suite. Progress and the final result appear here. The app reopens when the update finishes.')
    def job(notify,progress):
        if not destination.is_dir() or not installed_components(destination)['suite']:
            raise ValueError('An installed suite is required.')
        install(root,notify=notify,progress=progress)
        state['success']=True
    def finish():
        def restart():
            if state['restarted']:return
            state['restarted']=True
            try:reopen(destination)
            except (OSError,ValueError) as exc:
                try:event(log,'automatic_restart_failed',error=exc)
                except Exception:pass
                ui.outcome.configure(text='Needs attention' if state['success'] else 'Failed',background='#fff0bd' if state['success'] else '#fde3e3',foreground='#805600' if state['success'] else '#a32121')
                restart_note='The update finished but Label Suite could not reopen. Open it from Windows Search or use Repair/Update.' if state['success'] else 'The update failed and Label Suite could not reopen. Use Repair/Update from the full offline installer.'
                ui.set_result(getattr(ui,'final_report','')+'\n\n'+restart_note)
                return
            if state['success']:ui.root.after(1200,ui.dismiss)
            else:ui.set_result(getattr(ui,'final_report','')+'\n\nThe update failed. The previous installation was retained or restored where possible. Label Suite was reopened if available. Use Repair/Update from your full offline installer to retry.')
        # Completion callbacks run inside log processing; defer widget destruction.
        ui.root.after(100,restart)
    ui.finished=finish
    ui.root.after(100,lambda:ui.start(job,'Update completed. Reopening Label Suite…'))
    ui.run()
