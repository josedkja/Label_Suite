"""Responsive, local-only setup UI. Workers never call Tk APIs."""
from .ui_helpers import AutoScrollbar
import queue
import struct
import zlib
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

def wordmark_png(pixels):
    """Render ink from the bundled white-paper wordmark onto a transparent Tk image."""
    data=pixels.bgra;rows=bytearray()
    stride=pixels.width*4
    for start in range(0,len(data),stride):
        rows.append(0)  # unfiltered RGBA row
        for offset in range(start,start+stride,4):
            b,g,r,_=data[offset:offset+4]
            paper=min(r,g,b);alpha=255-paper
            if alpha<=10:
                rows.extend((0,0,0,0))  # clean near-white JPEG pixels
            else:
                # Remove the white matte before blending over the setup background.
                rows.extend(((r-paper)*255//alpha,(g-paper)*255//alpha,
                             (b-paper)*255//alpha,alpha))
    def chunk(kind,raw):
        return struct.pack('>I',len(raw))+kind+raw+struct.pack('>I',zlib.crc32(kind+raw))
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',pixels.width,pixels.height,8,6,0,0,0))
            +chunk(b'IDAT',zlib.compress(rows))+chunk(b'IEND',b''))


def setup_logo(parent,package,max_size=(204,43)):
    """Display the existing school wordmark without adding a Windows dependency."""
    from .windows import API
    from .windows import scaled
    api=None
    try:
        api=API()
        source=api.load_image(local(package/'Media'/'DKJA-Logo.jpg'))
        target=scaled(api,source,*max_size)
        return tk.PhotoImage(master=parent,data=wordmark_png(target),format='PNG')
    except (OSError,ValueError,tk.TclError):
        return None
    finally:
        if api is not None:api.shutdown()


def set_window_icon(root,package):
    """Use the Label Suite ICO for this window and subsequent Windows dialogs."""
    try:
        icon=str(local(package/'Media'/'DKJA-Label-Suite.ico'))
        root.iconbitmap(icon)
        root.iconbitmap(default=icon)
    except (OSError,ValueError,tk.TclError):
        pass


def update_header(header,subtitle,status_label,package):
    """Center the right-hand logo across the full header above the progress bar."""
    photo=setup_logo(header,package,(244,51))
    gutter=0
    if photo is not None:
        gutter=photo.width()+14
        ttk.Label(header,image=photo).grid(row=0,column=1,rowspan=3,sticky='e',padx=(14,0))
    status_label.grid(row=2,column=0,sticky='ew',pady=(6,0))
    def wrap(event):
        width=max(100,event.width-gutter-4)
        subtitle.configure(wraplength=width)
        status_label.configure(wraplength=width)
    header.bind('<Configure>',wrap)
    return photo


class ProgressWindow:
    def __init__(self,title='Label Suite Setup',compact=False,updating=False):
        self.root=tk.Tk();self.root.title(title);self.root.geometry(f'{min(940,self.root.winfo_screenwidth()-80)}x{min(625 if compact else 760,self.root.winfo_screenheight()-100)}');self.root.minsize(min(620,self.root.winfo_screenwidth()-80),min(440,self.root.winfo_screenheight()-100))
        package=Path(__file__).absolute().parents[1]
        set_window_icon(self.root,package)
        self.root.configure(background='#f3f6fa');self.messages=queue.Queue();self.busy=False;self.lines=[];self.finished=None;self.last_activity='Ready';self.warning='';self.action_controls=[];self.final_report=''
        style=ttk.Style(self.root);style.theme_use('clam')
        style.configure('TFrame',background='#f3f6fa');style.configure('TLabel',background='#f3f6fa',font=('Segoe UI',10))
        style.configure('TButton',font=('Segoe UI',10),padding=(14,8),background='white',foreground='#173b63',borderwidth=1,relief='solid',bordercolor='#cbd5e1',lightcolor='#cbd5e1',darkcolor='#cbd5e1')
        style.map('TButton',bordercolor=[('disabled','#e2e8f0'),('active','#bac9da')],lightcolor=[('disabled','#e2e8f0'),('active','#bac9da')],darkcolor=[('disabled','#e2e8f0'),('active','#bac9da')],background=[('active','#eaf1fa')])
        frame=ttk.Frame(self.root,padding=(18,7,18,16) if compact or updating else 22);frame.pack(fill='both',expand=True)
        self.header=header=ttk.Frame(frame);header.pack(fill='x')
        header.columnconfigure(0,weight=1)
        ttk.Label(header,text='Label Suite',font=('Segoe UI',22,'bold'),foreground='#173b63').grid(row=0,column=0,sticky='w')
        subtitle=ttk.Label(header,text=f'Setup • Version {VERSION} • Current user installation')
        subtitle.grid(row=1,column=0,sticky='w',pady=(1,0 if updating else 6 if compact else 14))
        self.options=ttk.Frame(header)
        if not updating:self.options.grid(row=3,column=0,sticky='ew')
        self.status=tk.StringVar(value='Choose an action below.')
        if updating:
            status_label=ttk.Label(header,textvariable=self.status,wraplength=325)
            self.brand_photo=update_header(header,subtitle,status_label,package)
        else:
            status_label=ttk.Label(frame,textvariable=self.status,wraplength=700)
            status_label.pack(fill='x',pady=(8,5) if compact else (16,8))
            frame.bind('<Configure>',lambda e:status_label.configure(wraplength=max(300,e.width-44)))
        self.bar=ttk.Progressbar(frame,maximum=100);self.bar.pack(fill='x',pady=(7,0) if updating else 0)
        self.percent=tk.StringVar(value='0%');ttk.Label(frame,textvariable=self.percent).pack(anchor='e')
        body=ttk.Frame(frame);body.pack(fill='both',expand=True,pady=(10,0))
        # Uniform columns allocate real width rather than letting long result
        # text squeeze the log down to its one-character requested width.
        body.columnconfigure(0,weight=3,uniform='setup-panels')
        body.columnconfigure(1,weight=2,uniform='setup-panels')
        body.rowconfigure(0,weight=1)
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
        if compact:
            def details():
                expanded=left.winfo_ismapped()
                if expanded:left.grid_remove()
                else:left.grid()
                group='' if expanded else 'setup-panels'
                body.columnconfigure(0,weight=0 if expanded else 3,uniform=group)
                body.columnconfigure(1,weight=2,uniform=group)
                toggle.configure(text='Show details' if expanded else 'Hide details')
            toggle=ttk.Button(foot,text='Hide details',command=details)
            toggle.pack(side='left',padx=(0,8))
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
    from .setup import install,prepare_working_directory,removal_instance,remove_installation,installed_version,pending_removal
    from .updates import version
    destination=local(known('data')/'Programs'/'DKJA'/'Label Suite')
    prepare_working_directory(package,destination)
    ui=ProgressWindow(compact=True)
    ttk.Label(ui.header,text='Printer Kit and Publisher are included in Label Suite Settings.',
              wraplength=350).grid(row=2,column=0,sticky='w',pady=(0,6))
    ui.brand_photo=setup_logo(ui.header,package)
    if ui.brand_photo is not None:
        ttk.Label(ui.header,image=ui.brand_photo).grid(row=0,column=1,rowspan=3,sticky='ne',padx=(14,0),pady=(0,4))
    controls=ttk.Frame(ui.options);controls.pack(fill='x')
    buttons={}

    def refresh_actions():
        registered=(destination/'INSTALL-ID').is_file()
        label='Repair/Update' if registered else 'Repair installation' if destination.exists() else 'Install'
        try:pending=pending_removal() is not None
        except (OSError,ValueError):pending=True
        buttons['apply'].configure(text=label,state='disabled' if pending else 'normal')
        buttons['remove'].configure(text='Finish removal' if pending else 'Remove',state='normal' if registered or pending else 'disabled')
        buttons['run'].configure(state='normal' if not pending and can_run_suite(destination) else 'disabled')
        return pending

    def apply():
        if ui.busy:return
        changing=destination.exists()
        current=installed_version(destination)
        downgrade=bool(current and version(current)>version(VERSION))
        if changing:
            title='Confirm downgrade' if downgrade else 'Repair/Update Label Suite'
            target=f'Installed: {current or "not verified"}\nThis installer: {VERSION}\n\n'
            body=('You are about to replace a newer version with an older one. Continue only if you intended to roll back. ' if downgrade else '')+(
                'Label Suite windows will close. Unsaved label work will be lost. Choose No to return and save or export it. Saved settings, inventory and publishing credentials are retained.')
            if not messagebox.askyesno(title,target+body,parent=ui.root):return
        ui.start(lambda log,progress:install(package,log,progress,approved_downgrade=current if downgrade else None),
                 'Label Suite is ready. Open Printer Kit or Publisher from Settings when you need them.')

    def remove():
        if ui.busy:return
        try:instance=removal_instance(destination)
        except (OSError,ValueError):
            messagebox.showerror('Remove Label Suite','The installation could not be verified. No files were removed.',parent=ui.root)
            return
        if not messagebox.askyesno('Remove Label Suite',
                'Remove Label Suite and its built-in tools for this Windows account? Saved settings, inventory, Windows print queues and credentials will be kept.',parent=ui.root):return
        ui.start(lambda log,progress:remove_installation(destination,instance,log,progress),
                 'Label Suite was removed. Your saved data and Windows print queues were retained.')

    def launch_suite():
        if ui.busy or not can_run_suite(destination):return
        try:
            from .silent_update import reopen
            reopen(destination)
        except (OSError,ValueError):
            messagebox.showerror('Run Label Suite','Label Suite could not start. Choose Repair/Update and try again.',parent=ui.root)

    buttons['apply']=ttk.Button(controls,text='Install',command=apply)
    buttons['apply'].pack(side='left',padx=(0,8))
    buttons['remove']=ttk.Button(controls,text='Remove',command=remove)
    buttons['remove'].pack(side='left')
    buttons['run']=ttk.Button(ui.header,text='Run Label Suite',command=launch_suite)
    buttons['run'].grid(row=3,column=1,sticky='ew',padx=(14,0))
    ui.action_controls=list(buttons.values())
    ui.finished=refresh_actions
    pending=refresh_actions()
    ui.status.set('Setup works in this Windows account. No administrator approval or publishing is requested.')
    ui.set_result('An earlier removal did not finish. Choose Finish removal to continue.' if pending else 'Choose Install or Repair/Update. The progress and result stay in this window.')
    ui.run()
