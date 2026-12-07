import queue
import threading
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from . import credentials,publish
from label_suite import VERSION
from pathlib import Path

class Publisher:
    def __init__(self,root):
        self.root=root;self.busy=False;self.package=None;self.events=queue.Queue()
        root.title(f'Label Suite — Maintainer Publisher {VERSION}')
        try:root.iconbitmap(str(Path(__file__).absolute().parents[2]/'Media/DKJA-Label-Suite.ico'))
        except tk.TclError:pass
        root.geometry('820x650');root.minsize(700,560)
        style=ttk.Style(root);style.theme_use('clam');style.configure('TButton',padding=9,borderwidth=1,relief='solid',bordercolor='#cbd5e1')
        body=ttk.Frame(root,padding=20);body.pack(fill='both',expand=True)
        ttk.Label(body,text='Label Suite Publisher',font=('Segoe UI',20,'bold')).pack(anchor='w')
        ttk.Label(body,text='Maintainer only • josedkja/Label_Suite • publishes a new stable release').pack(anchor='w',pady=(4,14))
        self.path=tk.StringVar();ttk.Entry(body,textvariable=self.path,state='readonly').pack(fill='x')
        self.select=ttk.Button(body,text='Select full release ZIP…',command=self.choose);self.select.pack(anchor='w',pady=8)
        self.password=tk.StringVar();ttk.Label(body,text='Publishing password (not your GitHub password)').pack(anchor='w')
        self.entry=ttk.Entry(body,textvariable=self.password,show='●');self.entry.pack(fill='x',pady=5)
        controls=ttk.Frame(body);controls.pack(fill='x',pady=8)
        self.publish=ttk.Button(controls,text='Upload source & publish',command=self.begin,state='disabled');self.publish.pack(side='left')
        self.configure=ttk.Button(controls,text='Set up publishing…',command=self.setup);self.configure.pack(side='left',padx=8)
        self.forget=ttk.Button(controls,text='Forget credential',command=self.remove);self.forget.pack(side='right')
        self.progress=ttk.Progressbar(body,maximum=100);self.progress.pack(fill='x',pady=8)
        self.status=tk.StringVar(value='Choose a complete release ZIP. Publishing credentials are separate from Label Suite.')
        ttk.Label(body,textvariable=self.status,wraplength=740).pack(anchor='w',pady=5)
        self.log=tk.Text(body,height=10,state='disabled',wrap='word',font=('Segoe UI',10));self.log.pack(fill='both',expand=True)
        ttk.Label(body,text='No password or token is sent to diagnostics. Setup stores an encrypted token in this Windows account’s Credential Manager. Close the publisher after use.',wraplength=740).pack(anchor='w',pady=(10,0))
        root.report_callback_exception=lambda kind,value,tb:messagebox.showerror('Publisher','The action could not complete. No password, token or raw exception was logged.',parent=root)
        root.protocol('WM_DELETE_WINDOW',self.close);root.after(100,self.poll)
    def log_line(self,text):
        self.status.set(text);self.log.configure(state='normal');self.log.insert('end',text+'\n');self.log.see('end');self.log.configure(state='disabled')
    def run(self,job,kind):
        if self.busy:return
        self.busy=True
        for button in (self.select,self.publish,self.configure,self.forget):button.configure(state='disabled')
        self.entry.configure(state='disabled')
        def work():
            try:self.events.put((kind,job()))
            except Exception as exc:self.events.put(('failed',str(exc) if isinstance(exc,(credentials.CredentialError,publish.PublishError)) else 'Action failed. Check the package, connectivity and GitHub release state. No secrets were logged.'))
        threading.Thread(target=work,daemon=False).start()
    def choose(self):
        path=filedialog.askopenfilename(parent=self.root,title='Select complete Label Suite release',filetypes=[('Full Windows ZIP','*.zip')])
        if path:self.path.set(path);self.package=None;self.run(lambda:publish.inspect_package(path),'validated')
    def begin(self):
        if not self.package:return
        if not messagebox.askyesno('Publish release',f'Update the managed source, README and documentation on the default branch of josedkja/Label_Suite, then publish Label Suite {self.package.number}? Unrelated files and workflows are retained. Branch protection is respected. If a later upload fails, the source commit or draft may remain. Other PCs can download the published release.',parent=self.root):return
        password=self.password.get();self.password.set('');package=self.package;self.progress['value']=0
        def job():
            token=credentials.unlock(password)
            try:return publish.GitHub(token).publish(package,lambda text:self.events.put(('log',text)),lambda p:self.events.put(('progress',p)))
            finally:token=None
        self.run(job,'published')
    def setup(self):
        d=tk.Toplevel(self.root);d.title('Set up maintainer publishing');d.geometry('660x460');d.transient(self.root);d.grab_set()
        box=ttk.Frame(d,padding=18);box.pack(fill='both',expand=True)
        ttk.Label(box,text='Create a fine-grained GitHub token for ONLY josedkja/Label_Suite, with Contents: Read and write. Give it an expiry date. Enter it here locally; never send it in chat or add it to the repository.',wraplength=600).pack(anchor='w',pady=(0,12))
        values=[]
        for label in ('GitHub fine-grained token','New publishing password (12–256 characters)','Confirm publishing password'):
            ttk.Label(box,text=label).pack(anchor='w');value=tk.StringVar();values.append(value);ttk.Entry(box,textvariable=value,show='●').pack(fill='x',pady=(3,10))
        def save():
            token,password,again=(v.get() for v in values)
            if password!=again:messagebox.showwarning('Password','The passwords do not match.',parent=d);return
            try:credentials.key(password,b'0'*16);credentials.token_value(token)
            except credentials.CredentialError as exc:messagebox.showwarning('Setup',str(exc),parent=d);return
            if not messagebox.askyesno('Save publishing credential','Save or replace the publishing credential for this Windows account? Use the new password for future publishing.',parent=d):return
            for value in values:value.set('')
            d.destroy();self.run(lambda:credentials.save(password,token),'saved')
        ttk.Button(box,text='Save securely on this PC',command=save).pack(anchor='w',pady=8)
    def remove(self):
        if messagebox.askyesno('Forget publishing credential','Delete the saved publishing credential from this Windows account? This does not revoke the token on GitHub.',parent=self.root):self.run(credentials.forget,'forgotten')
    def poll(self):
        for _ in range(100):
            try:kind,value=self.events.get_nowait()
            except queue.Empty:break
            if kind=='progress':self.progress['value']=value;continue
            if kind=='log':self.log_line(value);continue
            self.busy=False;self.entry.configure(state='normal')
            for button in (self.select,self.configure,self.forget):button.configure(state='normal')
            self.publish.configure(state='normal' if self.package else 'disabled')
            if kind=='validated':self.package=value;self.publish.configure(state='normal');self.log_line(f'Validated {value.number}: {value.size:,} bytes; all {value.source_files} source/runtime files match. SHA-256: {value.digest}')
            elif kind=='published':self.log_line('Successful: '+value)
            elif kind=='saved':self.log_line('Credential saved securely. Enter the publishing password when uploading a release.')
            elif kind=='forgotten':self.log_line('Saved credential deleted. Revoke the token separately in GitHub if needed.')
            else:self.log_line(value)
        self.root.after(100,self.poll)
    def close(self):
        if self.busy:messagebox.showinfo('Publishing','Wait for the current action to finish. Network requests have bounded timeouts.',parent=self.root);return
        self.password.set('');self.root.destroy()
