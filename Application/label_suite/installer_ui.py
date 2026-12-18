"""Responsive, local-only setup UI. Workers never call Tk APIs."""
from .ui_helpers import AutoScrollbar
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime
from pathlib import Path
from . import VERSION
from .security import local, known, atomic_bytes

def failure_summary(exc):
    from .deployment import RollbackUncertain
    if isinstance(exc,RollbackUncertain):return 'Recovery could not finish restoring all files or installation registration. Keep your offline installer and recovery copy, close Label Suite windows, then retry Repair/Update. Recovery files have been retained.'
    code=int(getattr(exc,'winerror',0) or getattr(exc,'errno',0) or 0)
    if code in (32,33):
        return f'Windows is keeping an application file or folder open (code {code}). Close other Label Suite installer/update windows, then retry Repair/Update from the extracted bundle. Any existing recovery copy is retained.'
    return f'Operation failed ({type(exc).__name__}; Windows code {code}). Review the last activity below or save the log, then retry Repair/Update from the extracted bundle.'

class ProgressWindow:
    def __init__(self,title='Label Suite Setup'):
        self.root=tk.Tk();self.root.title(title);self.root.geometry(f'{min(1040,self.root.winfo_screenwidth()-80)}x{min(760,self.root.winfo_screenheight()-100)}');self.root.minsize(720,min(600,self.root.winfo_screenheight()-100))
        try:self.root.iconbitmap(default=str(local(Path(__file__).absolute().parents[1]/'Media/DKJA-Label-Suite.ico')))
        except (OSError,ValueError,tk.TclError):pass
        self.root.configure(background='#f3f6fa');self.messages=queue.Queue();self.busy=False;self.lines=[];self.finished=None;self.last_activity='Ready';self.warning='';self.action_controls=[];self.final_report=''
        style=ttk.Style(self.root);style.theme_use('clam')
        style.configure('TFrame',background='#f3f6fa');style.configure('TLabel',background='#f3f6fa',font=('Segoe UI',10))
        style.configure('TButton',font=('Segoe UI',10),padding=(14,8),background='white',foreground='#173b63',borderwidth=1,relief='solid',bordercolor='#cbd5e1',lightcolor='#cbd5e1',darkcolor='#cbd5e1')
        style.map('TButton',bordercolor=[('disabled','#e2e8f0'),('active','#bac9da')],lightcolor=[('disabled','#e2e8f0'),('active','#bac9da')],darkcolor=[('disabled','#e2e8f0'),('active','#bac9da')],background=[('active','#eaf1fa')])
        frame=ttk.Frame(self.root,padding=22);frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='Label Suite',font=('Segoe UI',22,'bold'),foreground='#173b63').pack(anchor='w')
        ttk.Label(frame,text=f'Setup • Version {VERSION} • Current user installation').pack(anchor='w',pady=(2,14))
        self.options=ttk.Frame(frame);self.options.pack(fill='x')
        self.status=tk.StringVar(value='Choose an action below.');status_label=ttk.Label(frame,textvariable=self.status,wraplength=700);status_label.pack(fill='x',pady=(16,8))
        frame.bind('<Configure>',lambda e:status_label.configure(wraplength=max(300,e.width-44)))
        self.bar=ttk.Progressbar(frame,maximum=100);self.bar.pack(fill='x')
        self.percent=tk.StringVar(value='0%');ttk.Label(frame,textvariable=self.percent).pack(anchor='e')
        body=ttk.Frame(frame);body.pack(fill='both',expand=True,pady=(10,0))
        # Uniform columns allocate real width rather than letting long result
        # text squeeze the log down to its one-character requested width.
        body.columnconfigure(0,weight=3,uniform='setup-panels');body.columnconfigure(1,weight=2,uniform='setup-panels');body.rowconfigure(0,weight=1)
        left=ttk.Frame(body);left.grid(row=0,column=0,sticky='nsew',padx=(0,16))
        left.pack_propagate(False)
        ttk.Label(left,text='Activity log',font=('Segoe UI',10,'bold')).pack(anchor='w',pady=(0,5))
        holder=ttk.Frame(left);holder.pack(fill='both',expand=True)
        self.log=tk.Text(holder,height=12,width=1,wrap='word',state='disabled',font=('Consolas',10),background='white',relief='solid',borderwidth=1)
        scroll=AutoScrollbar(holder,command=self.log.yview);self.log.configure(yscrollcommand=scroll.set)
        self.log.pack(side='left',fill='both',expand=True);scroll.pack(side='right',fill='y')
        result=tk.Frame(body,background='white',highlightbackground='#d5dfea',highlightthickness=1,padx=18,pady=18);result.grid(row=0,column=1,sticky='nsew');result.pack_propagate(False)
        tk.Label(result,text='Activity result',background='white',foreground='#173b63',font=('Segoe UI',14,'bold')).pack(anchor='w')
        self.outcome=tk.Label(result,text='Ready',background='#e8eef5',foreground='#173b63',font=('Segoe UI',12,'bold'),padx=12,pady=9);self.outcome.pack(fill='x',pady=(16,12))
        report=tk.Frame(result,background='white');report.pack(fill='both',expand=True)
        report_scroll=AutoScrollbar(report);report_scroll.pack(side='right',fill='y')
        self.result_text=tk.Text(report,width=1,height=1,wrap='word',state='disabled',background='white',foreground='#233247',font=('Segoe UI',10),borderwidth=0,highlightthickness=0,yscrollcommand=report_scroll.set)
        self.result_text.pack(side='left',fill='both',expand=True);report_scroll.configure(command=self.result_text.yview)
        self.set_result('Choose Install, Repair/Update, or Remove. The final result will appear here.')
        foot=ttk.Frame(frame);foot.pack(fill='x',pady=(14,0))
        ttk.Button(foot,text='Save log…',command=self.save).pack(side='left')
        self.close=ttk.Button(foot,text='Close',command=self.dismiss);self.close.pack(side='right')
        self.root.protocol('WM_DELETE_WINDOW',self.dismiss);self.root.after(60,self.poll)
    def set_result(self,text):
        self.result_text.configure(state='normal');self.result_text.delete('1.0','end');self.result_text.insert('1.0',text);self.result_text.configure(state='disabled');self.result_text.yview_moveto(0)
    def dismiss(self):
        if not self.busy:self.root.destroy()
    def write(self,text):self.messages.put(('log',text))
    def progress(self,value):self.messages.put(('progress',value))
    def start(self,job,success):
        if self.busy:return
        self.busy=True;self.final_report='';self.close.configure(state='disabled');self.bar['value']=0;self.percent.set('0%')
        self.outcome.configure(text='In progress',background='#e8eef5',foreground='#173b63');self.set_result('Working. Please keep this window open.');self.last_activity='Starting operation';self.warning=''
        for w in (self.action_controls or self.options.winfo_children()):w.configure(state='disabled')
        self.write('Operation started. Saved settings and print inventory will be retained.')
        def work():
            try:job(self.write,self.progress)
            except Exception as exc:
                from .setup import SetupNeedsAttention
                if isinstance(exc,SetupNeedsAttention):self.messages.put(('attention',str(exc)))
                else:self.messages.put(('failed',failure_summary(exc)))
            else:self.messages.put(('done',success))
        threading.Thread(target=work,daemon=False).start()
    def poll(self):
        # Bound each drain so fast copy callbacks cannot starve Tk events.
        for _ in range(150):
            try:kind,value=self.messages.get_nowait()
            except queue.Empty:break
            if kind=='progress':self.bar['value']=value;self.percent.set(f'{int(value)}%');continue
            if kind in ('done','failed','attention'):
                self.busy=False;self.close.configure(state='normal')
                if kind=='done':self.bar['value']=100;self.percent.set('100%')
                if kind=='done' and self.warning:value+='\n'+self.warning
                state=outcome_state(kind,value)
                title,bg,fg=state
                self.outcome.configure(text=title,background=bg,foreground=fg)
                self.final_report=value+'\n\nLast activity:\n'+self.last_activity+'\n\nSaved settings and print inventory are retained.'
                self.set_result(self.final_report)
                if self.finished:self.finished()
            else:
                self.last_activity=value
                if value.startswith('Needs attention:') or 'recovery folder could not be removed' in value or 'could not be verified for recovery' in value:self.warning=value
            line=f'[{datetime.now():%H:%M:%S}] {value}';self.lines.append(line)
            self.log.configure(state='normal');self.log.insert('end',line+'\n');self.log.see('end');self.log.configure(state='disabled')
            self.status.set(title if kind in ('done','failed','attention') else value)
        self.root.after(60,self.poll)
    def save(self):
        target=filedialog.asksaveasfilename(parent=self.root,title='Save setup activity log',defaultextension='.txt',initialfile='Label-Suite-Setup.log',filetypes=[('Text log','*.log'),('Text file','*.txt')])
        if target:
            try:atomic_bytes(local(target),('\n'.join(self.lines)+'\n').encode('utf-8'))
            except (OSError,ValueError):messagebox.showerror('Save log','Choose a writable local file path.',parent=self.root)
    def run(self):self.root.mainloop()

def outcome_state(kind,text):
    if kind=='failed':return ('Failed','#fde3e3','#a32121')
    if kind=='attention' or 'Needs attention:' in text or 'recovery folder could not be removed' in text or 'helper started' in text.lower() or 'could not be verified for recovery' in text:return ('Needs attention','#fff0bd','#805600')
    return ('Successful','#dff3e5','#176b35')

def can_run_suite(destination):
    from .components import installed_components
    try:
        destination=local(destination)
        return (local(destination/'INSTALL-ID').is_file()
                and installed_components(destination)['suite']
                and local(destination/'Runtime/pythonw.exe').is_file()
                and local(destination/'app.pyw').is_file())
    except (OSError,ValueError):return False


def main(package):
    from .setup import install,uninstall,prepare_working_directory
    from .components import installed_components,publisher_available,remaining_components,LABELS
    destination=local(known('data')/'Programs'/'DKJA'/'Label Suite');prepare_working_directory(package,destination)
    ui=ProgressWindow()
    choice_frame=ttk.LabelFrame(ui.options,text='Applications to install, repair/update or remove',padding=10);choice_frame.pack(fill='x',pady=(0,8))
    current=installed_components(destination)
    suite=tk.BooleanVar(value=current['suite'] if any(current.values()) else True)
    publisher=tk.BooleanVar(value=False)
    choices={'suite':suite,'publisher':publisher}
    suite_box=ttk.Checkbutton(choice_frame,text='Label Suite — label printing and QR tools',variable=suite);suite_box.pack(anchor='w',pady=3)
    publisher_box=ttk.Checkbutton(choice_frame,text='Maintainer Publisher — password-protected GitHub publishing',variable=publisher);publisher_box.pack(anchor='w',pady=3)
    ttk.Label(choice_frame,text='Each selected application gets its own desktop and Start menu shortcut. Publishing credentials remain in Windows Credential Manager.',wraplength=640).pack(anchor='w',pady=(6,0))
    controls=ttk.Frame(ui.options);controls.pack(fill='x');buttons={}
    def selection():return {name:value.get() for name,value in choices.items()}
    def refresh_actions():
        selected=selection();installed=installed_components(destination)
        suite_box.configure(state='normal');publisher_box.configure(state='normal' if publisher_available(package) else 'disabled')
        if not publisher_available(package):
            if publisher.get():publisher.set(False)
            selected['publisher']=False
        buttons['run'].configure(state='normal' if not ui.busy and can_run_suite(destination) else 'disabled')
        buttons['install'].configure(state='normal' if any(selected[n] and not installed[n] for n in selected) else 'disabled')
        buttons['repair'].configure(state='normal' if destination.exists() and any(selected.values()) else 'disabled')
        buttons['remove'].configure(state='normal' if (destination/'INSTALL-ID').is_file() and any(selected[n] and installed[n] for n in selected) else 'disabled')
    def run(job,success):
        ui.start(job,success)
    def apply(mode):
        selected=selection()
        if not any(selected.values()):messagebox.showwarning('Applications','Select at least one application.',parent=ui.root);return
        installed=installed_components(destination)
        desired={n:selected[n] or installed[n] for n in selected}
        names=', '.join(LABELS[n] for n in selected if selected[n])
        if not messagebox.askyesno(mode,mode+': '+names+'? Open Label Suite applications will close. Already installed applications are retained; use Remove to uninstall a checked component. Saved settings, inventory and publishing credentials are retained.',parent=ui.root):return
        run(lambda log,progress:install(package,log,progress,components=desired),mode+' completed. Separate application shortcuts are ready.')
    buttons['install']=ttk.Button(controls,text='Install',command=lambda:apply('Install'));buttons['install'].pack(side='left',padx=(0,8))
    buttons['repair']=ttk.Button(controls,text='Repair/Update',command=lambda:apply('Repair/Update'));buttons['repair'].pack(side='left',padx=(0,8))
    def remove():
        selected=selection();installed=installed_components(destination);remaining=remaining_components(installed,selected)
        if not messagebox.askyesno('Remove selected applications','Remove the checked installed applications? Unchecked installed applications, saved settings, inventory and credentials are retained.',parent=ui.root):return
        if any(remaining.values()):
            run(lambda log,progress:install(package,log,progress,components=remaining),'Selected application removed; the other application and its shortcut are retained.')
        else:run(lambda log,progress:uninstall(destination,confirm=False,notify=log,progress=progress,source=package),'Removal helper started. Follow its progress window to completion.')
    buttons['remove']=ttk.Button(controls,text='Remove',command=remove);buttons['remove'].pack(side='left')
    def launch_suite():
        if ui.busy or not can_run_suite(destination):
            refresh_actions();return
        try:
            from .silent_update import reopen
            reopen(destination)
        except (OSError,ValueError):
            messagebox.showerror('Run Label Suite','Label Suite could not start. Choose Repair/Update and try again.',parent=ui.root)
    buttons['run']=ttk.Button(controls,text='Run Label Suite',command=launch_suite,state='disabled');buttons['run'].pack(side='right')
    for value in choices.values():value.trace_add('write',lambda *args:None if ui.busy else refresh_actions())
    ui.action_controls=[*buttons.values(),suite_box,publisher_box]
    ui.finished=refresh_actions;refresh_actions();ui.status.set('Choose applications, then Install | Repair/Update | Remove. No administrator approval is requested.')
    ui.run()
