import os,sys,tempfile,threading,queue,ctypes,shutil
from pathlib import Path
from datetime import datetime
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
for key,folder in [('TCL_LIBRARY','tcl9.0'),('TK_LIBRARY','tk9.0')]:
    if (HERE/'Runtime/tcl'/folder).exists():os.environ[key]=str(HERE/'Runtime/tcl'/folder)
import tkinter as tk
from tkinter import ttk,filedialog as fd,messagebox as mb
import archive as a
import engine as e
navy='#152d45';teal='#006b64';paper='#f1f5f8'
def btn(parent,title,command,primary=False):
    return tk.Button(parent,text=title,command=command,bg=teal if primary else 'white',fg='white' if primary else navy,
                     activebackground='#d4ebe8',font=('Segoe UI',10,'bold'),relief='flat',padx=13,pady=7,cursor='hand2')
def choose_save():
    return fd.asksaveasfilename(title='Save printer export',initialfile=datetime.now().strftime('Printers-%Y%m%d-%H%M.zip'),defaultextension='.zip',filetypes=[('Printer ZIP','*.zip')])
def commit(root,target):
    resolved=Path(target).resolve()
    if resolved.is_relative_to(HERE.parents[1]) or any((p/'.git').exists() for p in resolved.parents):
        raise ValueError('Save printer exports outside the application and source repository.')

    with tempfile.NamedTemporaryFile(dir=Path(target).parent,suffix='.tmp',delete=False) as f:part=Path(f.name)
    try:
        a.pack(root,part)
        a.verify_zip(root,part)
        os.replace(part,target)
    finally:part.unlink(missing_ok=True)
def load(path,root,expected=None):
    copy=root/'source.zip'
    shutil.copyfile(path,copy)
    sha=a.digest(copy)
    if expected and expected!=sha:raise ValueError('The ZIP changed. Please reopen it.')
    unpacked=root/'files';a.unpack(copy,unpacked)
    base,rows=a.read(unpacked)
    return base,rows,sha

class Window:
    def __init__(self,root):
        self.root=root;self.busy=False;self.events=queue.Queue();self.code=1
        self.rows=[];self.checked=set();self.path=None;self.hash=None
        root.title('Label Suite   /   Printer Kit');root.configure(bg=paper)
        root.protocol('WM_DELETE_WINDOW',self.close)
        root.option_add('*Font','{Segoe UI} 10')
        head=tk.Frame(root,bg=navy);head.pack(fill='x')
        tk.Label(head,text='Printer Kit',bg=navy,fg='white',font=('Segoe UI',19,'bold')).pack(side='left',padx=20,pady=12)
        self.title=tk.Label(head,text='LABEL SUITE',bg=navy,fg='#acd9d6')
        self.title.pack(side='right',padx=20)
        self.entry=sys.argv[1] if len(sys.argv)==2 and sys.argv[1] in ('--install','--export') else None
        self.helper=len(sys.argv)>1 and not self.entry
        self.body=tk.Frame(root,bg=paper)
        self.body.pack(fill='both',expand=True)
        if self.helper:
            root.geometry('790x460');self.title.configure(text='ADMINISTRATOR')
        else:
            root.geometry('1140x760');root.minsize(880,620)
            self.controls()
        foot=tk.Frame(self.body,bg=paper);foot.pack(side='bottom',fill='x',padx=16,pady=7)
        self.status=tk.StringVar(value='Ready')
        tk.Label(foot,textvariable=self.status,bg=paper,fg=navy,anchor='w').pack(side='left',fill='x',expand=True)
        btn(foot,'Clear activity',self.clear_activity).pack(side='right')
        btn(foot,'Close',self.close).pack(side='right',padx=6)
        self.progress=ttk.Progressbar(self.body,mode='determinate')
        self.progress.pack(side='bottom',fill='x',padx=16)
        self.console=tk.Text(self.body,height=5,bg='#e2ebf1',fg=navy,relief='flat',font=('Consolas',10),padx=9,pady=6,state='disabled',wrap='word')
        self.console.pack(side='bottom',fill='both',expand=self.helper,padx=16,pady=8)
        if not self.helper:self.tableframe.pack(fill='both',expand=True,padx=16)
        root.after(80,self.poll)
        if self.helper:
            root.after(160,self.admin)
        else:
            self.landing=tk.Frame(root,bg=paper)
            panel=tk.Frame(self.landing,bg=paper)
            panel.place(relx=.5,rely=.48,anchor='center',relwidth=.88)
            tk.Label(panel,text='What would you like to do?',bg=paper,fg=navy,font=('Segoe UI',21,'bold')).pack(pady=(0,24))
            choices=tk.Frame(panel,bg=paper)
            choices.pack(fill='x')
            for col,(name,description,cmd) in enumerate([
                ('Install printers','Open a printer ZIP and choose which printers to install on this computer.',self.openzip),
                ('Export printers','Select printers on this computer and save their settings and available drivers to a ZIP.',self.refresh)]):
                choices.columnconfigure(col,weight=1,uniform='cards')
                card=tk.Frame(choices,bg='white',highlightbackground='#d7e2eb',highlightthickness=1)
                card.grid(row=0,column=col,sticky='nsew',padx=8)
                action=btn(card,name,cmd,True)
                action.configure(font=('Segoe UI',13,'bold'),pady=13)
                action.pack(fill='x',padx=22,pady=(24,14))
                tk.Label(card,text=description,bg='white',fg=navy,wraplength=290,justify='center').pack(padx=12,pady=(0,26))
                if col==0:self.first=action
            tk.Label(panel,text='Windows will ask for administrator permission only when needed.',bg=paper,fg='#4c6578').pack(pady=(24,10))
            btn(panel,'Close',self.close).pack()
            self.home()
            if self.entry:root.after(160,self.openzip if self.entry=='--install' else self.refresh)
    def home(self):
        if self.busy:return
        self.clear_activity()
        self.body.pack_forget()
        self.landing.pack(fill='both',expand=True)
        self.title.configure(text='LABEL SUITE')
        self.first.focus_set()
    def workspace(self,install):
        self.clear_activity()
        self.landing.pack_forget()
        self.body.pack(fill='both',expand=True)
        self.title.configure(text='INSTALL PRINTERS' if install else 'EXPORT PRINTERS')
        self.reload.configure(text='Open another ZIP' if install else 'Refresh printers',command=self.openzip if install else self.refresh)
        self.rows=[];self.path=None;self.hash=None;self.checked.clear()
        self.search.set('')
        self.source.configure(text='Loading…')
        for child in self.actions.winfo_children():child.destroy()
    def controls(self):
        top=tk.Frame(self.body,bg=paper);top.pack(fill='x',padx=16,pady=12)
        btn(top,'‹  Main menu',self.home).pack(side='left')
        self.reload=btn(top,'Refresh printers',self.refresh,True)
        self.reload.pack(side='left',padx=8)
        self.source=tk.Label(top,bg=paper,fg=navy,anchor='w')
        self.source.pack(side='left',fill='x',expand=True)
        bar=tk.Frame(self.body,bg=paper);bar.pack(fill='x',padx=16,pady=(0,9))
        tk.Label(bar,text='Filter  ',bg=paper,fg=navy).pack(side='left')
        self.search=tk.StringVar()
        ttk.Entry(bar,textvariable=self.search,width=26).pack(side='left',ipady=4)
        btn(bar,'Check visible',self.all).pack(side='left',padx=6)
        btn(bar,'Clear',self.clear).pack(side='left')
        self.total=tk.Label(bar,bg=paper,fg=navy);self.total.pack(side='right')
        self.actions=tk.Frame(self.body,bg=paper);self.actions.pack(side='bottom',fill='x',padx=16,pady=8)
        self.preview=tk.Label(self.body,anchor='w',justify='left',wraplength=840,fg=navy,bg='#d6ebe8',padx=12,pady=9)
        self.preview.pack(side='bottom',fill='x',padx=16,pady=(8,0))
        self.tableframe=tk.Frame(self.body)
        style=ttk.Style()
        style.theme_use('clam');style.configure('Treeview',rowheight=34,font=('Segoe UI',10),borderwidth=0)
        style.configure('Treeview.Heading',background='#dae4ed',foreground=navy,font=('Segoe UI',10,'bold'),padding=6)
        style.map('Treeview',background=[('selected','#cce9e5')],foreground=[('selected',navy)])
        self.table=ttk.Treeview(self.tableframe,columns=('mark','name','ip','label','state','driver'),show='headings',selectmode='browse')
        for col,title,w in zip(self.table['columns'],['✓','Printer','Address / Port','Paper or label','Status','Driver'],[44,219,137,280,136,210]):
            self.table.heading(col,text=title,anchor='w');self.table.column(col,width=w,minwidth=40,stretch=col!='mark')
        self.table.tag_configure('yes',background='#e6f5f2')
        vs=ttk.Scrollbar(self.tableframe,command=self.table.yview);vs.pack(side='right',fill='y')
        hs=ttk.Scrollbar(self.tableframe,orient='horizontal',command=self.table.xview);hs.pack(side='bottom',fill='x')
        self.table.configure(yscrollcommand=vs.set,xscrollcommand=hs.set)
        self.table.pack(fill='both',expand=True)
        self.table.bind('<Button-1>',self.toggle);self.table.bind('<space>',self.toggle)
        self.table.bind('<<TreeviewSelect>>',self.details)
        self.search.trace_add('write',lambda *_:self.draw())
    def clear_activity(self):
        self.console.configure(state='normal')
        self.console.delete('1.0','end')
        self.console.configure(state='disabled')
        self.status.set('Ready')
    def close(self):
        if not self.busy:self.root.destroy()
    def log(self,msg,n=None):self.events.put(('log',str(msg),n))
    def run(self,task,done,count=1):
        if self.busy:return
        self.busy=True;self.done=done;self.progress.configure(value=0,maximum=count)
        self.status.set('Working…');self.root.configure(cursor='watch')
        def worker():
            try:self.events.put(('done',task(),None))
            except Exception as exc:
                self.events.put(('error',str(exc),None))
        threading.Thread(target=worker,daemon=True).start()
    def poll(self):
        while not self.events.empty():
            kind,msg,n=self.events.get()
            if kind=='log':
                self.console.configure(state='normal');self.console.insert('end',msg+'\n');self.console.see('end');self.console.configure(state='disabled')
                if n is not None:self.progress['value']=n
                self.status.set(msg[:90]);continue
            self.busy=False;self.root.configure(cursor='')
            if kind=='error':
                self.status.set('Needs attention')
                if not self.helper and not self.rows:self.source.configure(text='Try again or return to the main menu')
                mb.showerror('Printer Kit',msg)
            else:
                self.progress['value']=self.progress['maximum'];self.status.set('Finished')
                self.done(msg)
        self.root.after(90,self.poll)
    def refresh(self):
        if self.busy:return
        self.workspace(False)
        self.log('Reading local queues and label preferences…')
        self.run(lambda:e.windows('list'),lambda rows:self.show(rows,None,None))
    def openzip(self):
        if self.busy:return
        path=fd.askopenfilename(title='Open a trusted printer export',filetypes=[('Printer export','*.zip')])
        if not path:return
        self.workspace(True)
        self.log('Reading export and checking installed drivers…')
        def task():
            with tempfile.TemporaryDirectory() as t:
                _,rows,sha=load(path,Path(t))
                drivers={x['name'].lower():x['version'] for x in e.windows('drivers')}
                for r in rows:r['state']=a.status(r,drivers)
                return rows,path,sha
        self.run(task,lambda args:self.show(*args))
    def show(self,rows,path,sha):
        self.rows=rows;self.path=path;self.hash=sha;self.checked.clear()
        self.source.configure(text=Path(path).name if path else 'Installed printers')
        self.search.set('');self.draw()
        for c in self.actions.winfo_children():c.destroy()
        if path:
            btn(self.actions,'Install checked',lambda:self.perform('install'),True).pack(side='right')
            btn(self.actions,'Apply my preferences',lambda:self.perform('personal')).pack(side='right',padx=8)
        else:
            btn(self.actions,'Export with drivers',lambda:self.perform('bundle'),True).pack(side='right')
            btn(self.actions,'Force driver extraction',lambda:self.perform('force')).pack(side='right',padx=5)
            btn(self.actions,'Settings only',lambda:self.perform('settings')).pack(side='right',padx=8)
        self.log(f'{len(rows)} printers found. Click a row to check it and preview its settings.')
    def values(self,i):
        r=self.rows[i]
        return ('☑' if i in self.checked else '☐',r['name'],(r.get('port') or {}).get('HostAddress') or r.get('portname','—'),a.describe(r.get('media')),r['state'],r['driver'])
    def draw(self):
        self.table.delete(*self.table.get_children());self.preview.configure(text='Click a printer to see details. Filtered selections stay checked.')
        for i in range(len(self.rows)):
            values=self.values(i)
            if self.search.get().lower() in ' '.join(map(str,values)).lower():
                self.table.insert('','end',iid=str(i),values=values,tags=('yes',) if i in self.checked else ())
        self.count()
    def count(self):
        hidden=self.checked-set(map(int,self.table.get_children()))
        self.total.configure(text=f'{len(self.checked)} checked   /   {len(hidden)} hidden by filter')
    def all(self):
        if not self.busy:self.checked.update(map(int,self.table.get_children()));self.draw()
    def clear(self):
        if not self.busy:self.checked.clear();self.draw()
    def toggle(self,event):
        if self.busy:return 'break'
        key=self.table.focus() if event.keysym=='space' else self.table.identify_row(event.y)
        if not key:return
        i=int(key);self.checked.symmetric_difference_update({i})
        self.table.item(key,values=self.values(i),tags=('yes',) if i in self.checked else ())
        self.table.focus_set();self.table.focus(key);self.table.selection_set(key);self.count();self.details()
        return 'break'
    def details(self,*_):
        if not self.table.selection():return
        r=self.rows[int(self.table.selection()[0])];p=r.get('port') or {};m=r.get('media') or {}
        port={1:'RAW',2:'LPR'}.get(p.get('Protocol'),'Local / other')
        detail=f"{r['name']}   |   {port} {p.get('PortNumber','')} {p.get('Queue') or ''}   |   Driver version {r.get('version') or 'unknown'}\n{a.describe(m)}   |   Stock code {m.get('code','—')}"
        if self.path:
            detail+='   |   Driver in ZIP: '+('Yes' if r.get('inf') else 'No')
            detail+='   |   Personal settings: '+('yes' if r.get('personal') else 'no')
            machine=r.get('machine') or {}
            if any(k in machine and k in m and abs(machine[k]-m[k])>.015 for k in ('width','height')):
                detail+='\nCheck before printing. Machine size differs: '+a.describe(machine)
        self.preview.configure(text=detail)
    def perform(self,action):
        if self.busy:return
        rows=[dict(self.rows[i]) for i in sorted(self.checked)]
        if not rows:return mb.showinfo('Printer Kit','Check at least one printer.')
        if action=='personal':bad=[r for r in rows if not r.get('personal')]
        elif action=='install':bad=[r for r in rows if r['state'] not in ('Driver bundled','Ready')]
        elif action in ('bundle','force'):bad=[r for r in rows if not r.get('port') or not r.get('version')]
        else:bad=[]
        if bad:return mb.showwarning('Cannot apply selection','Uncheck these printers or resolve their status first. Installation requires TCP/IP and a matching driver. Personal preferences require a separate saved profile.\n\n'+'\n'.join(x['name'] for x in bad))
        dest=choose_save() if action=='settings' else None
        if action=='settings' and not dest:return
        if self.path and not mb.askyesno('Confirm trusted export','Selected settings may overwrite existing defaults. Only continue with a trusted ZIP.\n\n'+'\n'.join(r['name'] for r in rows)):return
        def task():
            with tempfile.TemporaryDirectory() as t:
                tmp=Path(t)
                if not self.path:
                    base=tmp/'files';base.mkdir()
                    e.capture(rows,base,self.log)
                    if dest:commit(base,dest);return 'Saved '+dest
                    path=tmp/'settings.zip';a.pack(base,path)
                else:
                    path=tmp/'selected.zip';shutil.copyfile(self.path,path)
                    if a.digest(path)!=self.hash:raise ValueError('ZIP changed. Reopen it.')
                ids=[r['id'] for r in rows]
                if action=='personal':
                    root=tmp/'prefs';a.unpack(path,root);base,items=a.read(root)
                    return self.apply_many(base,[r for r in items if r['id'] in ids],True)
                self.log('Approve Windows elevation, then finish in the administrator window.')
                e.elevate(action,path,ids)
                return 'Administrator window closed. Reopen the export to refresh installed driver status.'
        self.run(task,lambda msg:self.log(msg),len(rows))
    def apply_many(self,base,rows,personal):
        failed=0
        for i,r in enumerate(rows,1):
            self.log(r['name'],i-1)
            try:e.apply(base,r,personal,self.log)
            except Exception as exc:failed+=1;self.log('ERROR — '+str(exc))
            self.log(f'{i} of {len(rows)} processed',i)
        if failed:raise RuntimeError(f'{failed} of {len(rows)} failed. Review the activity window before retrying.')
        return 'Finished. Check warnings and print a test label on each printer.'
    def admin(self):
        action,path,sha,ids=sys.argv[1:]
        if action not in ('install','bundle','force') or not ctypes.windll.shell32.IsUserAnAdmin():return self.close()
        self.temp=tempfile.TemporaryDirectory()
        def prepare():
            base,rows,_=load(path,Path(self.temp.name),sha)
            selected=[r for r in rows if r['id'] in ids.split(',')]
            if not selected or len(selected)!=len(ids.split(',')):raise ValueError('Selection mismatch')
            return base,selected
        def confirm(data):
            base,rows=data
            summary='\n'.join(r['name']+'   '+r['port']['HostAddress'] for r in rows)
            self.log(summary)
            if action in ('bundle','force'):
                dest=choose_save()
                if not dest:return self.close()
                def task():
                    e.bundle(base,rows,self.log,force=action=='force')
                    report='\n'.join(f"{r['name']}: {r['extraction']} / {len(r['driver_files'])} files" for r in rows)
                    commit(base,dest)
                    return f'Verified driver files for all {len(rows)} printers.\n{report}\n\nSaved {dest}'
            else:
                if not mb.askyesno('Install printers','Install only these queues and restore machine defaults?\n\n'+summary):return self.close()
                def task():return self.apply_many(base,rows,False)
            def complete(text):
                self.code=0;mb.showinfo('Printer Kit',text);self.root.after(100,self.close)
            self.run(task,complete,len(rows))
        self.run(prepare,confirm)

if __name__=='__main__':
    if sys.platform=='win32':ctypes.windll.user32.SetProcessDPIAware()
    root=tk.Tk()
    def error(cls,exc,tb):
        mb.showerror('Printer Kit','The action could not be completed. Review the settings and retry.')
    root.report_callback_exception=error
    window=Window(root);root.mainloop()
    if window.helper:
        if hasattr(window,'temp'):window.temp.cleanup()
        sys.exit(window.code)
