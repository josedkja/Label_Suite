"""Manual update checks; all network/disk work is outside the Tk thread."""
import queue
import threading
import tkinter as tk
from tkinter import ttk,messagebox
from . import VERSION,updates
from .security import event
from .printer_settings import kit_running

class UpdatePanel:
    """Checks only when the Settings section opens; one Update action."""
    def __init__(self,suite,parent):
        self.suite=suite;self.parent=parent;self.busy=False;self.release=None;self.package=None;self.events=queue.Queue();self.cancel=threading.Event();self.closed=False;self.visible=False;self.poll_job=None
        suite.update_cancel=self.cancel
        ttk.Label(parent,text=f'Label Suite {VERSION}  ·  Includes Printer Kit',font=('Segoe UI',12,'bold')).pack(anchor='w',pady=(0,12))
        self.status=ttk.Label(parent,text='Open Updates to check for a newer version.',wraplength=600,font=('Segoe UI',11));self.status.pack(anchor='w',pady=(0,12))
        self.apply=ttk.Button(parent,text='Update',style='Primary.TButton',state='disabled',command=self.download);self.apply.pack(anchor='w',pady=6)
        self.bar=ttk.Progressbar(parent,maximum=100);self.bar.pack(fill='x',pady=10)
        self.log=tk.Text(parent,height=8,state='disabled',wrap='word',font=('Segoe UI',10));self.log.pack(fill='both',expand=True)
        parent.bind('<Destroy>',self.destroyed,add='+');self.poll_job=parent.after(100,self.poll)

    def destroyed(self,event):
        if event.widget!=self.parent:return
        self.suite.updating_kit=False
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
        if not force and self.package is not None and self.release is not None:
            self.visible=True
            self.append('Update ready. Click Update when you are ready to restart.')
            self.apply.configure(state='normal')
            return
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
                self.events.put(('error',str(exc) if isinstance(exc,updates.UpdateError) else 'Update could not complete. Open Updates again to retry.'))
        threading.Thread(target=run,daemon=False).start()

    def download(self):
        if self.closed or self.busy or not self.release:return
        if self.suite.busy:self.append('Wait for the print submission to finish, then click Update.');return
        if self.package is not None:self.handoff();return
        self.cancel.clear();self.bar.configure(mode='determinate');self.bar['value']=0
        self.append('Downloading and verifying. Label Suite will restart; unsaved label entries will be cleared.')
        self.worker(lambda:updates.download(self.release,lambda p:self.events.put(('progress',p)),self.cancel),'downloaded')

    def handoff(self):
        if self.closed or self.busy or self.cancel.is_set() or not UpdatePanel.can_start(self):return
        package=self.package;number=self.release.number
        self.append('Verifying the package before restarting…')
        self.worker(lambda:updates.prepare_launch(package,silent=True,number=number),'prepared')

    def can_start(self):
        if getattr(getattr(self.suite,'publisher_panel',None),'busy',False) is True:
            self.append('Wait for Publisher to finish, then click Update again.');self.apply.configure(state='normal');return False
        if kit_running(self.suite):
            self.append('Close Printer Kit, then click Update again.');self.apply.configure(state='normal');return False
        if self.suite.busy:
            self.append('Download verified. Finish printing, then click Update.');self.apply.configure(state='normal');return False
        return True

    def commit(self,start):
        if self.closed or self.cancel.is_set() or not UpdatePanel.can_start(self):return False
        drafts=getattr(self.suite,'has_unsaved_labels',None)
        if callable(drafts) and drafts() is True:
            proceed=messagebox.askyesno('Unsaved label work',
                'Updating will discard unsaved labels, imported rows and pasted text. To keep your work, choose No, then save or export it in Label Suite. Choose Yes only if you want to discard it and update.',
                parent=self.parent.winfo_toplevel())
            if self.closed or self.cancel.is_set():return False
            if not proceed:
                self.append('Update ready. Save your work and click Update again, or continue working.')
                self.apply.configure(state='normal')
                return False
        # Closing Settings during verification (or the confirmation dialog)
        # drops the prepared action. Only the Tk thread can actually start it.
        if self.closed or self.cancel.is_set() or not UpdatePanel.can_start(self):return False
        try:start()
        except OSError as exc:
            event(self.suite.logs,'update_failed',error=exc)
            self.append('Could not start the update. Click Update to retry, or use the offline installer.')
            self.apply.configure(state='normal')
            return False
        self.suite.updating_kit=True
        self.suite.close()
        return True

    def poll(self):
        if self.closed:return
        for _ in range(150):
            try:kind,value=self.events.get_nowait()
            except queue.Empty:break
            if kind=='progress':self.bar['value']=value;continue
            if kind=='error':self.suite.updating_kit=False
            self.busy=False;self.bar.stop();self.bar.configure(mode='determinate')
            if kind=='checked':
                self.release=value;self.package=None;self.bar['value']=0
                self.append(f'Update available: {value.number}' if value else f'You’re up to date — {VERSION}', '#173d6f' if value else '#176b35')
                self.apply.configure(state='normal' if value else 'disabled')
            elif kind=='downloaded':self.package=value;self.bar['value']=100;self.handoff()
            elif kind=='prepared':
                if UpdatePanel.commit(self,value) or self.closed:return
            else:
                self.append(value,'#9a5800');self.apply.configure(state='normal' if self.release else 'disabled')
        self.poll_job=self.parent.after(100,self.poll)
