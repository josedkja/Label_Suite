"""Manual update checks; all network/disk work is outside the Tk thread."""
import queue
import threading
import tkinter as tk
from tkinter import ttk,messagebox
from . import VERSION,updates
from .security import event

class UpdateWindow:
    def __init__(self,suite,owner):
        self.suite=suite;self.owner=owner;self.busy=False;self.release=None;self.package=None;self.events=queue.Queue();self.cancel=threading.Event();suite.update_cancel=self.cancel
        self.window=tk.Toplevel(owner);self.window.title('Label Suite Updates');self.window.geometry('760x540');self.window.minsize(580,440);self.window.transient(owner);self.window.grab_set()
        body=ttk.Frame(self.window,padding=16);body.pack(fill='both',expand=True)
        ttk.Label(body,text='Updates & recovery',font=('Segoe UI',17,'bold')).pack(anchor='w')
        ttk.Label(body,text=f'Installed: {VERSION} • {updates.REPOSITORY}').pack(anchor='w',pady=5)
        ttk.Label(body,text='Manual GitHub checks only. Publishing uses the separate GitHub workflow; no GitHub credentials are stored on this PC.',wraplength=680).pack(anchor='w',pady=5)
        self.status=tk.StringVar(value='Choose Check for updates. Existing printing stays offline.');ttk.Label(body,textvariable=self.status,wraplength=680).pack(anchor='w',pady=8)
        self.bar=ttk.Progressbar(body,maximum=100);self.bar.pack(fill='x')
        self.percent=tk.StringVar(value='0%');ttk.Label(body,textvariable=self.percent).pack(anchor='e')
        self.log=tk.Text(body,height=10,state='disabled',wrap='word',font=('Segoe UI',10));self.log.pack(fill='both',expand=True,pady=10)
        actions=ttk.Frame(body);actions.pack(fill='x')
        self.check=ttk.Button(actions,text='Check for updates',command=self.check_latest);self.check.pack(side='left',padx=(0,6))
        self.apply=ttk.Button(actions,text='Update and restart',state='disabled',command=self.download);self.apply.pack(side='left')
        self.restore=ttk.Button(body,text='Restore previous installed version…',command=self.recover);self.restore.pack(fill='x',pady=(10,0))
        self.abort=ttk.Button(body,text='Cancel download',command=self.cancel.set,state='disabled');self.abort.pack(anchor='w',pady=(8,0))
        self.close=ttk.Button(actions,text='Close',command=self.dismiss);self.close.pack(side='right')
        self.window.protocol('WM_DELETE_WINDOW',self.dismiss);self.window.after(100,self.poll)
    def dismiss(self):
        if not self.busy:self.window.destroy();self.owner.grab_set()
    def append(self,text):
        self.status.set(text);self.log.configure(state='normal');self.log.insert('end',text+'\n');self.log.see('end');self.log.configure(state='disabled')
    def worker(self,job,kind):
        if self.busy:return
        self.busy=True
        for button in (self.check,self.apply,self.restore,self.close):button.configure(state='disabled')
        def run():
            try:self.events.put((kind,job()))
            except Exception as exc:
                event(self.suite.logs,'update_failed',error=exc)
                self.events.put(('error',str(exc) if isinstance(exc,updates.UpdateError) else 'This update action could not complete. No administrator request was made; keep using the installed version or your offline installer.'))
        threading.Thread(target=run,daemon=False).start()
    def check_latest(self):
        self.append('Checking the latest public stable GitHub release…');self.bar['value']=0;self.percent.set('0%');self.worker(updates.check_latest,'checked')
    def download(self):
        if self.package is not None:self.apply_update(self.package);return
        if not self.release:return
        self.cancel.clear();self.abort.configure(state='normal')
        self.append('Downloading and checking SHA-256. When verified, Label Suite will close, update and reopen. Unsaved label entries will be discarded.')
        self.worker(lambda:updates.download(self.release,lambda p:self.events.put(('progress',p)),self.cancel),'downloaded')
    def recover(self):
        self.append('Checking the saved previous installation…');self.worker(updates.previous,'recovery')
    def apply_update(self,package):
        if self.suite.busy:
            self.append('Download verified. Finish the current print submission, then select Update and restart.');return
        try:updates.launch(package,silent=True,number=self.release.number)
        except (OSError,ValueError):
            self.append('Automatic update could not start. Label Suite remains open; use your full offline installer.');return
        self.suite.close()
        return True

    def open_setup(self,package):
        if self.suite.busy:self.append('Wait for the current print submission to finish.');return
        if not messagebox.askyesno('Open per-user setup','Open setup now? Choose Repair/Update there. Unsaved label entries will be discarded when setup closes Label Suite. Settings and inventory are retained. No administrator elevation is requested.',parent=self.window):return
        try:updates.launch(package)
        except (OSError,ValueError):self.append('Setup could not start. Use the full offline installer.');return
        self.append('Setup opened. Choose Repair/Update to continue. Review its progress and final result; this window does not indicate installation success.')
    def poll(self):
        for _ in range(150):
            try:kind,value=self.events.get_nowait()
            except queue.Empty:break
            if kind=='progress':self.bar['value']=value;self.percent.set(f'{int(value)}%');continue
            self.busy=False;self.abort.configure(state='disabled')
            for button in (self.check,self.restore,self.close):button.configure(state='normal')
            if kind=='checked':
                self.release=value;self.package=None;self.apply.configure(text='Update and restart',state='normal' if value else 'disabled')
                self.append(f'Version {value.number} is available.' if value else 'No newer published stable release is available.')
            elif kind=='downloaded':
                self.package=value;self.apply.configure(text='Update and restart',state='normal');self.bar['value']=100;self.percent.set('100%')
                self.append('Download verified. Closing Label Suite to apply the update and restart…')
                if self.apply_update(value):return
            elif kind=='recovery':
                package,number=value
                if messagebox.askyesno('Restore previous version',f'Open the verified recovery installer for {number}? Your current printer preferences and saved inventory are retained.',parent=self.window):self.open_setup(package)
            else:
                self.append(value)
                if self.release:self.apply.configure(state='normal')
        self.window.after(100,self.poll)


class UpdatePanel:
    """Checks only when the Settings section opens; one Update action."""
    def __init__(self,suite,parent):
        self.suite=suite;self.parent=parent;self.busy=False;self.release=None;self.package=None;self.events=queue.Queue();self.cancel=threading.Event();self.closed=False;self.visible=False;self.poll_job=None
        suite.update_cancel=self.cancel
        ttk.Label(parent,text=f'Installed version: {VERSION}',font=('Segoe UI',12,'bold')).pack(anchor='w',pady=(0,12))
        self.status=ttk.Label(parent,text='Open Updates to check for a newer version.',wraplength=600,font=('Segoe UI',11));self.status.pack(anchor='w',pady=(0,12))
        self.apply=ttk.Button(parent,text='Update',style='Primary.TButton',state='disabled',command=self.download);self.apply.pack(anchor='w',pady=6)
        self.bar=ttk.Progressbar(parent,maximum=100);self.bar.pack(fill='x',pady=10)
        self.log=tk.Text(parent,height=8,state='disabled',wrap='word',font=('Segoe UI',10));self.log.pack(fill='both',expand=True)
        parent.bind('<Destroy>',self.destroyed,add='+');self.poll_job=parent.after(100,self.poll)

    def destroyed(self,event):
        if event.widget!=self.parent:return
        self.closed=True;self.cancel.set()
        if self.poll_job is not None:
            try:self.parent.after_cancel(self.poll_job)
            except tk.TclError:pass
            self.poll_job=None

    def append(self,text,color='#233247'):
        self.status.configure(text=text,foreground=color);self.log.configure(state='normal');self.log.insert('end',text+'\n');self.log.see('end');self.log.configure(state='disabled')

    def on_open(self,force=False):
        if self.closed or self.busy:return
        if self.visible and not force:return
        self.visible=True;self.release=None;self.package=None;self.cancel.clear()
        self.append('Checking for updates…');self.bar.configure(mode='indeterminate');self.bar.start(12)
        self.worker(updates.check_latest,'checked')

    def worker(self,job,kind):
        if self.closed or self.busy:return
        self.busy=True;self.apply.configure(state='disabled')
        def run():
            try:self.events.put((kind,job()))
            except Exception as exc:
                try:event(self.suite.logs,'update_failed',error=exc)
                except Exception:pass
                self.events.put(('recovery_error' if kind.startswith('recovery') else 'error',str(exc) if isinstance(exc,updates.UpdateError) else 'Update could not complete. Open Updates again to retry.'))
        threading.Thread(target=run,daemon=False).start()

    def download(self):
        if self.closed or self.busy or not self.release:return
        if self.suite.busy:self.append('Wait for the print submission to finish, then click Update.');return
        if self.package is not None:self.handoff();return
        self.cancel.clear();self.bar.configure(mode='determinate');self.bar['value']=0
        self.append('Downloading and verifying. Label Suite will restart; unsaved label entries will be cleared.')
        self.worker(lambda:updates.download(self.release,lambda p:self.events.put(('progress',p)),self.cancel),'downloaded')

    def handoff(self):
        if self.suite.busy:
            self.append('Download verified. Finish printing, then click Update.');self.apply.configure(state='normal');return
        self.append('Verifying the package and starting the update…')
        self.worker(lambda:updates.launch(self.package,silent=True,number=self.release.number),'launched')

    def recover(self,owner):
        if self.closed or self.busy:return
        self.worker(updates.previous,'recovery')

    def poll(self):
        if self.closed:return
        for _ in range(150):
            try:kind,value=self.events.get_nowait()
            except queue.Empty:break
            if kind=='progress':self.bar['value']=value;continue
            self.busy=False;self.bar.stop();self.bar.configure(mode='determinate')
            if kind=='checked':
                self.release=value;self.package=None;self.bar['value']=0
                self.append(f'Update available: {value.number}' if value else f'You’re up to date — {VERSION}', '#173d6f' if value else '#176b35')
                self.apply.configure(state='normal' if value else 'disabled')
            elif kind=='downloaded':self.package=value;self.bar['value']=100;self.handoff()
            elif kind=='launched':self.suite.close();return
            elif kind=='recovery':
                package,number=value
                if messagebox.askyesno('Restore previous version',f'Open the verified recovery installer for {number}? Saved settings and inventory are retained.',parent=self.parent.winfo_toplevel()):
                    self.worker(lambda:updates.launch(package),'recovery_opened')
                else:self.apply.configure(state='normal' if self.release else 'disabled')
            elif kind=='recovery_opened':self.append('Recovery setup opened.');self.apply.configure(state='normal' if self.release else 'disabled')
            else:
                self.append(value,'#9a5800');self.apply.configure(state='normal' if self.release else 'disabled')
                if kind=='recovery_error':messagebox.showwarning('Restore previous version',value,parent=self.parent.winfo_toplevel())
        self.poll_job=self.parent.after(100,self.poll)
