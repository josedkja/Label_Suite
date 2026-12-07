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
    subprocess.Popen([str(runtime),'-I','-B',str(entry)],creationflags=subprocess.CREATE_NO_WINDOW,close_fds=True)


def main(root):
    from .installer_ui import ProgressWindow
    destination=local(known('data')/'Programs'/'DKJA'/'Label Suite')
    log=data_path('Diagnostics');state={'success':False,'restarted':False}
    ui=ProgressWindow(title='Label Suite — Updating')
    ui.result_text.configure(text='Updating Label Suite. Progress and the final result appear here. The app reopens when the update finishes.')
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
                ui.outcome.configure(text='Needs attention',background='#fff0bd',foreground='#805600')
                ui.result_text.configure(text='The update finished but Label Suite could not reopen. Open it from Windows Search or use Repair/Update.')
                return
            if state['success']:ui.root.after(1200,ui.dismiss)
            else:ui.result_text.configure(text='The update failed. The previous installation was retained or restored where possible. Label Suite was reopened if available. Review the activity log or use Repair/Update from your full offline installer.')
        # Completion callbacks run inside log processing; defer widget destruction.
        ui.root.after(100,restart)
    ui.finished=finish
    ui.root.after(100,lambda:ui.start(job,'Update completed. Reopening Label Suite…'))
    ui.run()
