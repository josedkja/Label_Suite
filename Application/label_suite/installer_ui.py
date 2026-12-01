"""Responsive, local-only setup UI. Workers never call Tk APIs."""
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime
from . import VERSION
from .security import local, known, atomic_bytes

class ProgressWindow:
    def __init__(self,title='Label Suite Setup'):
        self.root=tk.Tk();self.root.title(title);self.root.geometry('1040x650');self.root.minsize(720,540)
        self.root.configure(background='#f3f6fa');self.messages=queue.Queue();self.busy=False;self.lines=[];self.finished=None;self.last_activity='Ready';self.warning=''
        style=ttk.Style(self.root);style.theme_use('clam')
        style.configure('TFrame',background='#f3f6fa');style.configure('TLabel',background='#f3f6fa',font=('Segoe UI',10))
        style.configure('TButton',font=('Segoe UI',10),padding=(14,8),background='white',foreground='#173b63',borderwidth=1,relief='solid',bordercolor='#cbd5e1',lightcolor='#cbd5e1',darkcolor='#cbd5e1')
        style.map('TButton',bordercolor=[('disabled','#e2e8f0'),('active','#bac9da')],lightcolor=[('disabled','#e2e8f0'),('active','#bac9da')],darkcolor=[('disabled','#e2e8f0'),('active','#bac9da')],background=[('active','#eaf1fa')])
        frame=ttk.Frame(self.root,padding=22);frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='Label Suite',font=('Segoe UI',22,'bold'),foreground='#173b63').pack(anchor='w')
        ttk.Label(frame,text=f'Setup • Version {VERSION} • Current user installation').pack(anchor='w',pady=(2,14))
        self.options=ttk.Frame(frame);self.options.pack(fill='x')
        self.status=tk.StringVar(value='Choose an action below.');ttk.Label(frame,textvariable=self.status,wraplength=700).pack(anchor='w',pady=(16,8))
        self.bar=ttk.Progressbar(frame,maximum=100);self.bar.pack(fill='x')
        self.percent=tk.StringVar(value='0%');ttk.Label(frame,textvariable=self.percent).pack(anchor='e')
        body=ttk.Frame(frame);body.pack(fill='both',expand=True,pady=(10,0));body.columnconfigure(0,weight=3);body.columnconfigure(1,weight=2);body.rowconfigure(0,weight=1)
        left=ttk.Frame(body);left.grid(row=0,column=0,sticky='nsew',padx=(0,16))
        ttk.Label(left,text='Activity log',font=('Segoe UI',10,'bold')).pack(anchor='w',pady=(0,5))
        holder=ttk.Frame(left);holder.pack(fill='both',expand=True)
        self.log=tk.Text(holder,height=12,width=1,wrap='word',state='disabled',font=('Consolas',10),background='white',relief='solid',borderwidth=1)
        scroll=ttk.Scrollbar(holder,command=self.log.yview);self.log.configure(yscrollcommand=scroll.set)
        self.log.pack(side='left',fill='both',expand=True);scroll.pack(side='right',fill='y')
        result=tk.Frame(body,background='white',highlightbackground='#d5dfea',highlightthickness=1,padx=18,pady=18);result.grid(row=0,column=1,sticky='nsew')
        tk.Label(result,text='Activity result',background='white',foreground='#173b63',font=('Segoe UI',14,'bold')).pack(anchor='w')
        self.outcome=tk.Label(result,text='Ready',background='#e8eef5',foreground='#173b63',font=('Segoe UI',12,'bold'),padx=12,pady=9);self.outcome.pack(fill='x',pady=(16,12))
        self.result_text=tk.Label(result,text='Choose Install, Repair/Update, or Remove. The final result and next step will appear here.',background='white',foreground='#233247',justify='left',anchor='nw',wraplength=300,font=('Segoe UI',10));self.result_text.pack(fill='both',expand=True)
        result.bind('<Configure>',lambda e:self.result_text.configure(wraplength=max(160,e.width-40)))
        foot=ttk.Frame(frame);foot.pack(fill='x',pady=(14,0))
        ttk.Button(foot,text='Save log…',command=self.save).pack(side='left')
        self.close=ttk.Button(foot,text='Close',command=self.dismiss);self.close.pack(side='right')
        self.root.protocol('WM_DELETE_WINDOW',self.dismiss);self.root.after(60,self.poll)
    def dismiss(self):
        if not self.busy:self.root.destroy()
    def write(self,text):self.messages.put(('log',text))
    def progress(self,value):self.messages.put(('progress',value))
    def start(self,job,success):
        if self.busy:return
        self.busy=True;self.close.configure(state='disabled');self.bar['value']=0;self.percent.set('0%')
        self.outcome.configure(text='In progress',background='#e8eef5',foreground='#173b63');self.result_text.configure(text='Working. Please keep this window open.');self.last_activity='Starting operation';self.warning=''
        for w in self.options.winfo_children():w.configure(state='disabled')
        self.write('Operation started. Saved settings and print inventory will be retained.')
        def work():
            try:job(self.write,self.progress)
            except Exception as exc:
                from .setup import SetupNeedsAttention
                if isinstance(exc,SetupNeedsAttention):self.messages.put(('attention',str(exc)))
                else:self.messages.put(('failed',f'Operation failed ({type(exc).__name__}). Check the activity stage and local diagnostic event codes, then retry Repair/Update using a freshly extracted complete bundle.'))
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
                self.result_text.configure(text=value+'\n\nLast activity:\n'+self.last_activity+'\n\nSaved settings and print inventory are retained. Use Save log to keep this report.')
                if self.finished:self.finished()
            else:
                self.last_activity=value
                if 'recovery folder could not be removed' in value:self.warning=value
            line=f'[{datetime.now():%H:%M:%S}] {value}';self.lines.append(line)
            self.log.configure(state='normal');self.log.insert('end',line+'\n');self.log.see('end');self.log.configure(state='disabled');self.status.set(value)
        self.root.after(60,self.poll)
    def save(self):
        target=filedialog.asksaveasfilename(parent=self.root,title='Save setup activity log',defaultextension='.txt',initialfile='Label-Suite-Setup.log',filetypes=[('Text log','*.log'),('Text file','*.txt')])
        if target:
            try:atomic_bytes(local(target),('\n'.join(self.lines)+'\n').encode('utf-8'))
            except (OSError,ValueError):messagebox.showerror('Save log','Choose a writable local file path.',parent=self.root)
    def run(self):self.root.mainloop()

def outcome_state(kind,text):
    if kind=='failed':return ('Failed','#fde3e3','#a32121')
    if kind=='attention' or 'recovery folder could not be removed' in text or 'helper started' in text.lower():return ('Needs attention','#fff0bd','#805600')
    return ('Successful','#dff3e5','#176b35')

def main(package):
    from .setup import install, uninstall
    ui=ProgressWindow();destination=local(known('data')/'Programs'/'DKJA'/'Label Suite')
    buttons={}
    def refresh_actions():
        present=destination.exists()
        buttons['install'].configure(state='disabled' if present else 'normal')
        buttons['repair'].configure(state='normal' if present else 'disabled')
        buttons['remove'].configure(state='normal' if (destination/'INSTALL-ID').is_file() else 'disabled')
    def apply(mode):
        if not messagebox.askyesno(mode+' Label Suite',mode+' Label Suite? The app will close and unsaved entries will be discarded. Settings and print inventory are retained.',parent=ui.root):return
        def job(log,progress):
            install(package,log,progress)
        ui.start(job,mode+' completed. Search Windows for Label Suite.')
    buttons['install']=ttk.Button(ui.options,text='Install',command=lambda:apply('Install'));buttons['install'].pack(side='left',padx=(0,8))
    buttons['repair']=ttk.Button(ui.options,text='Repair/Update',command=lambda:apply('Repair/Update'));buttons['repair'].pack(side='left',padx=(0,8))
    def remove():
        if messagebox.askyesno('Remove Label Suite','Remove the program? Settings and print inventory will be retained.',parent=ui.root):
            ui.start(lambda log,progress:uninstall(destination,confirm=False,notify=log,progress=progress,source=package),'Removal helper started. Follow its progress window to completion.')
    buttons['remove']=ttk.Button(ui.options,text='Remove',command=remove);buttons['remove'].pack(side='left')
    ui.finished=refresh_actions;refresh_actions();ui.status.set('Choose Install, Repair/Update, or Remove. No administrator approval is requested.')
    ui.run()
