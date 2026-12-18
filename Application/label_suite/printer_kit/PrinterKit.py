import os,sys,tempfile,threading,queue,ctypes,shutil
from pathlib import Path
from datetime import datetime
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
helper_call=len(sys.argv)>1 and sys.argv[1]=='install'
if helper_call and sys.platform=='win32':
    # The launch path was verified before UAC. Use only the protected Tcl/Tk
    # libraries, not locations inherited from the interactive account.
    if not ctypes.WinDLL('kernel32',winmode=0x800).SetDefaultDllDirectories(0x1000):
        raise SystemExit('Could not restrict the helper library search.')
    os.environ.pop('TCLLIBPATH',None)
    for key,folder in [('TCL_LIBRARY','tcl9.0'),('TK_LIBRARY','tk9.0')]:
        os.environ[key]=str(HERE.parents[1]/'Runtime'/'tcl'/folder)
else:
    for key,folder in [('TCL_LIBRARY','tcl9.0'),('TK_LIBRARY','tk9.0')]:
        if (HERE/'Runtime/tcl'/folder).exists():os.environ[key]=str(HERE/'Runtime/tcl'/folder)
if helper_call:
    import protected as _guard
    _stage,_exe,_script=_guard.helper_paths()
    if Path(sys.executable)!=_exe or HERE/'PrinterKit.py'!=_script or not sys.flags.isolated or not sys.flags.no_site:
        raise SystemExit('Use the protected Printer Kit helper installed by IT.')
import tkinter as tk
from tkinter import ttk,filedialog as fd,messagebox as mb
import archive as a
import engine as e
import protected as guard
navy='#173d6f';paper='#f2f5f9';ink='#233247';line='#d7e0eb'
def btn(parent,title,command,primary=False):
    return ttk.Button(parent,text=title,command=command,cursor='hand2',
                      style='Primary.TButton' if primary else 'TButton')

def theme(root):
    st=ttk.Style(root);st.theme_use('clam')
    for name,bg,fg,active in [('TButton','white',navy,'#eaf1fa'),('Primary.TButton',navy,'white','#254f84')]:
        st.configure(name,font=('Segoe UI',10,'bold'),padding=(12,7),background=bg,foreground=fg,
                     borderwidth=1,bordercolor='#cbd5e1',lightcolor=bg,darkcolor=bg,relief='solid',width=-1)
        st.map(name,background=[('active',active)],bordercolor=[('focus','#477bb8')])
    st.configure('TEntry',padding=(8,6),fieldbackground='white',foreground=ink,bordercolor=line)
    st.configure('Horizontal.TProgressbar',background=navy,troughcolor='#e2e8f0',thickness=5)
    st.configure('Treeview',rowheight=max(32,int(root.winfo_fpixels('24p'))),font=('Segoe UI',10),foreground=ink,borderwidth=0)
    st.configure('Treeview.Heading',background='#edf2f7',foreground=navy,font=('Segoe UI',10,'bold'),padding=6)
    st.map('Treeview',background=[('selected','#dbeafe')],foreground=[('selected',navy)])

def initial_size(width,height,helper):
    return min(820 if helper else 1140,max(320,width-64)),min(480 if helper else 760,max(260,height-110))

def layout(width,unit):
    return width<740*unit,width<650*unit,max(width,int(430*unit))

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
    if expected:
        with guard.open_input(path) as source, copy.open('xb') as target:
            total=0
            while chunk:=source.read(1024*1024):
                total+=len(chunk)
                if total>guard.MAX_INPUT:raise ValueError('Printer export ZIP exceeds limits')
                target.write(chunk)
    else:shutil.copyfile(path,copy)
    sha=a.digest(copy)
    if expected and expected!=sha:raise ValueError('The ZIP changed. Please reopen it.')
    unpacked=root/'files';a.unpack(copy,unpacked)
    base,rows=a.read(unpacked)
    return base,rows,sha

class Window:
    def __init__(self,root):
        self.root=root;self.busy=False;self.events=queue.Queue();self.code=1
        self.rows=[];self.checked=set();self.path=None;self.hash=None;self.install_ready=False;self.install_note=None;self.install_button=None
        root.title('Label Suite   /   Printer Kit');root.configure(bg=paper)
        root.protocol('WM_DELETE_WINDOW',self.close)
        root.option_add('*Font','{Segoe UI} 10')
        theme(root)
        icon=HERE.parents[1]/'Media/DKJA-Label-Suite.ico'
        if sys.platform=='win32' and icon.exists():
            try:root.iconbitmap(str(icon))
            except tk.TclError:pass
        self.unit=max(1,root.winfo_fpixels('1i')/96)
        root.columnconfigure(0,weight=1);root.rowconfigure(0,weight=1)
        self.canvas=cv=tk.Canvas(root,bg=paper,highlightthickness=0,borderwidth=0)
        cv.grid(row=0,column=0,sticky='nsew')
        self.vert=ttk.Scrollbar(root,command=cv.yview)
        self.horiz=ttk.Scrollbar(root,orient='horizontal',command=cv.xview)
        cv.configure(yscrollcommand=self.vert.set,xscrollcommand=self.horiz.set)
        self.page=page=tk.Frame(cv,bg=paper)
        self.item=cv.create_window(0,0,anchor='nw',window=page)
        head=tk.Frame(page,bg=navy);head.pack(fill='x')
        tk.Label(head,text='Printer Kit',bg=navy,fg='white',font=('Segoe UI',17,'bold')).pack(side='left',padx=18,pady=10)
        self.title=tk.Label(head,text='LABEL SUITE',bg=navy,fg='#dbeafe',font=('Segoe UI',9,'bold'))
        self.title.pack(side='right',padx=16)
        self.entry=sys.argv[1] if len(sys.argv)==2 and sys.argv[1] in ('--install','--export') else None
        self.helper=len(sys.argv)>1 and not self.entry
        w,h=initial_size(root.winfo_screenwidth(),root.winfo_screenheight(),self.helper)
        root.geometry(f'{w}x{h}');root.minsize(min(460,w),min(340,h));root.resizable(True,True)
        self.body=tk.Frame(page,bg=paper)
        self.body.pack(fill='both',expand=True)
        if self.helper:self.title.configure(text='ADMINISTRATOR')
        else:self.controls()
        foot=tk.Frame(self.body,bg=paper);foot.pack(side='bottom',fill='x',padx=16,pady=7)
        self.status=tk.StringVar(value='Ready')
        tk.Label(foot,textvariable=self.status,bg=paper,fg=navy,anchor='w',width=1).pack(side='left',fill='x',expand=True)
        btn(foot,'Clear activity',self.clear_activity).pack(side='right')
        btn(foot,'Close',self.close).pack(side='right',padx=6)
        self.progress=ttk.Progressbar(self.body,mode='determinate')
        self.progress.pack(side='bottom',fill='x',padx=16)
        self.activity=tk.Frame(self.body,bg='white',highlightthickness=1,highlightbackground=line)
        self.activity.pack(side='bottom',fill='both',expand=self.helper,padx=16,pady=6)
        self.console=tk.Text(self.activity,width=1,height=6 if self.helper else 3,bg='white',fg=ink,relief='flat',font=('Consolas',10),padx=9,pady=5,state='disabled',wrap='word')
        scroll=ttk.Scrollbar(self.activity,command=self.console.yview)
        scroll.pack(side='right',fill='y');self.console.configure(yscrollcommand=scroll.set)
        self.console.pack(fill='both',expand=True)
        if not self.helper:self.tableframe.pack(fill='both',expand=True,padx=16)
        root.after(80,self.poll)
        if self.helper:
            root.after(160,self.admin)
        else:
            self.landing=tk.Frame(page,bg=paper)
            panel=tk.Frame(self.landing,bg=paper)
            panel.pack(expand=True,fill='x',padx=20,pady=14)
            tk.Label(panel,text='Manage printers',bg=paper,fg=navy,font=('Segoe UI',18,'bold')).pack(pady=(0,14))
            self.choices=tk.Frame(panel,bg=paper);self.choices.pack(fill='x')
            self.cards=[]
            for name,description,cmd in [
                ('Install / restore printers','Open a trusted ZIP. Machine installs need the protected IT helper; your own preferences do not.',self.openzip),
                ('Export printers','Save selected printers, label sizes and available drivers to a ZIP.',self.refresh)]:
                card=tk.Frame(self.choices,bg='white',highlightbackground=line,highlightthickness=1)
                tk.Frame(card,bg=navy,height=3).pack(fill='x')
                action=btn(card,name,cmd,True)
                action.pack(side='bottom',fill='x',padx=18,pady=(6,16))
                label=tk.Label(card,text=description,bg='white',fg=ink,justify='left',anchor='w',wraplength=300)
                label.pack(fill='both',expand=True,padx=18,pady=(16,8))
                self.cards.append((card,label))
                if len(self.cards)==1:self.first=action
            self.note=tk.Label(panel,text='Only installing selected printers requests administrator permission. Exports are saved in your own session.',bg=paper,fg='#475569')
            self.note.pack(pady=14)
            btn(panel,'Close',self.close).pack()
            self.home()
            self.readiness_result=queue.Queue();self.readiness_pending=False
            root.after(300,self.check_readiness)
            if self.entry=='--export':root.after(160,self.refresh)
        self.pending=None
        for widget in (cv,page,self.body):
            widget.bind('<Configure>',self.schedule)
        root.bind('<MouseWheel>',self.wheel,add='+')
        self.schedule()
    def wheel(self,event):
        if isinstance(event.widget,(ttk.Treeview,tk.Text)):return
        if self.vert.winfo_ismapped():self.canvas.yview_scroll(-1 if event.delta>0 else 1,'units')
    def schedule(self,*_):
        if self.pending is None:self.pending=self.root.after_idle(self.resize)
    def resize(self):
        self.pending=None
        cv=self.canvas
        if cv.winfo_width()<2:return
        stack,narrow,width=layout(cv.winfo_width(),self.unit)
        if not self.helper:
            self.choices.columnconfigure(0,weight=1,uniform='cards')
            self.choices.columnconfigure(1,weight=0 if stack else 1,uniform='' if stack else 'cards')
            for i,(card,label) in enumerate(self.cards):
                card.grid(row=i if stack else 0,column=0 if stack else i,sticky='nsew',padx=6,pady=5)
                label.configure(wraplength=max(100,(width-40)//(1 if stack else 2)-54))
            self.note.configure(wraplength=width-70)
            self.preview.configure(wraplength=width-65)
            self.total.grid(row=1 if narrow else 0,column=0 if narrow else 4,columnspan=4 if narrow else 1,sticky='w' if narrow else 'e',padx=4)
            buttons=self.actions.winfo_children()
            split=sum(b.winfo_reqwidth()+10 for b in buttons)>width-36
            for i,button in enumerate(buttons):
                button.grid(row=i if split else 0,column=0 if split else len(buttons)-1-i,sticky='ew',padx=3,pady=2)
            self.console.configure(height=2 if cv.winfo_height()<630*self.unit else 3)
        self.canvas.itemconfigure(self.item,width=width)
        self.root.after_idle(self.fit)
    def fit(self):
        cv=self.canvas
        w=max(cv.winfo_width(),int(430*self.unit),self.page.winfo_reqwidth())
        h=max(cv.winfo_height(),self.page.winfo_reqheight())
        cv.itemconfigure(self.item,width=w,height=h)
        cv.configure(scrollregion=(0,0,w,h))
        if h>cv.winfo_height():self.vert.grid(row=0,column=1,sticky='ns')
        else:self.vert.grid_remove();cv.yview_moveto(0)
        if w>cv.winfo_width():self.horiz.grid(row=1,column=0,sticky='ew')
        else:self.horiz.grid_remove();cv.xview_moveto(0)
    def home(self):
        if self.busy:return
        self.clear_activity()
        self.body.pack_forget()
        self.landing.pack(fill='both',expand=True)
        self.title.configure(text='LABEL SUITE')
        self.first.focus_set()
        if hasattr(self,'pending'):self.canvas.yview_moveto(0);self.schedule()
    def workspace(self,install):
        self.clear_activity()
        self.landing.pack_forget();self.canvas.yview_moveto(0);self.schedule()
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
        self.source=tk.Label(top,width=1,bg=paper,fg=navy,anchor='w')
        self.source.pack(side='left',fill='x',expand=True)
        bar=tk.Frame(self.body,bg=paper);bar.pack(fill='x',padx=16,pady=(0,9))
        bar.columnconfigure(1,weight=1)
        tk.Label(bar,text='Filter',bg=paper,fg=navy).grid(row=0,column=0,padx=(0,8))
        self.search=tk.StringVar()
        ttk.Entry(bar,textvariable=self.search,width=6).grid(row=0,column=1,sticky='ew')
        btn(bar,'Check visible',self.all).grid(row=0,column=2,padx=6)
        btn(bar,'Clear',self.clear).grid(row=0,column=3)
        self.total=tk.Label(bar,bg=paper,fg=navy,font=('Segoe UI',9,'bold'))
        self.actions=tk.Frame(self.body,bg=paper);self.actions.pack(side='bottom',fill='x',padx=16,pady=8)
        self.preview=tk.Label(self.body,anchor='w',justify='left',wraplength=840,fg=navy,bg='#e4edf9',padx=12,pady=9)
        self.preview.pack(side='bottom',fill='x',padx=16,pady=(8,0))
        self.tableframe=tk.Frame(self.body,highlightbackground=line,highlightthickness=1)
        self.table=ttk.Treeview(self.tableframe,columns=('mark','name','ip','label','state','driver'),show='headings',selectmode='browse',height=4)
        for col,title,w in zip(self.table['columns'],['✓','Printer','Address / Port','Paper or label','Status','Driver'],[44,219,137,280,136,210]):
            self.table.heading(col,text=title,anchor='w');self.table.column(col,width=round(w*self.unit),minwidth=round(w*.84*self.unit),stretch=col!='mark')
        self.table.tag_configure('yes',background='#e8f5ed',foreground='#176439')
        vs=ttk.Scrollbar(self.tableframe,command=self.table.yview);vs.pack(side='right',fill='y')
        hs=ttk.Scrollbar(self.tableframe,orient='horizontal',command=self.table.xview);hs.pack(side='bottom',fill='x')
        self.table.configure(yscrollcommand=vs.set,xscrollcommand=hs.set)
        self.table.pack(fill='both',expand=True)
        self.tableframe.pack_propagate(False)
        self.tableframe.configure(width=1,height=int(188*self.unit))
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
    def check_readiness(self):
        if self.readiness_pending:return
        self.readiness_pending=True
        def work():self.readiness_result.put(guard.readiness())
        threading.Thread(target=work,daemon=True).start()

    def poll(self):
        if not self.helper:
            try:self.install_ready,self.install_note=self.readiness_result.get_nowait()
            except queue.Empty:pass
            else:
                self.readiness_pending=False
                self.note.configure(text=self.install_note)
                if self.install_button is not None:
                    self.install_button.configure(state='normal' if self.install_ready else 'disabled')
                self.log(self.install_note)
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
        self.install_button=None
        if path:
            self.install_button=btn(self.actions,'Install checked',lambda:self.perform('install'),True)
            self.install_button.configure(state='normal' if self.install_ready else 'disabled')
            if not self.install_ready:self.log(self.install_note or 'Checking the IT helper. Your own saved preferences do not need it.')
            btn(self.actions,'Check install readiness',self.check_readiness)
            btn(self.actions,'Apply my preferences',lambda:self.perform('personal'))
        else:
            btn(self.actions,'Export with drivers',lambda:self.perform('bundle'),True)
            btn(self.actions,'Settings only',lambda:self.perform('settings'))
        self.schedule()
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
        self.count();self.schedule()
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
        self.preview.configure(text=detail);self.schedule()
    def perform(self,action):
        if self.busy:return
        rows=[dict(self.rows[i]) for i in sorted(self.checked)]
        if not rows:return mb.showinfo('Printer Kit','Check at least one printer.')
        if action=='personal':bad=[r for r in rows if not r.get('personal')]
        elif action=='install':bad=[r for r in rows if r['state'] not in ('Driver bundled','Ready')]
        elif action=='bundle':bad=[r for r in rows if not r.get('version')]
        else:bad=[]
        if bad:return mb.showwarning('Cannot apply selection','Uncheck these printers or resolve their status first. Installation requires TCP/IP and a matching driver. Personal preferences require a separate saved profile.\n\n'+'\n'.join(x['name'] for x in bad))
        dest=choose_save() if action in ('settings','bundle') else None
        if action in ('settings','bundle') and not dest:return
        if action=='install' and not self.install_ready:
            mb.showinfo('Printer Kit',self.install_note or 'Check install readiness before requesting administrator approval.')
            return
        if self.path and action=='personal':
            if not mb.askyesno('Apply your printing preferences',
                    'Replace your printing preferences for these queues? Only continue with a trusted private ZIP.\n\n'+'\n'.join(r['name'] for r in rows)):return
        def task():
            with tempfile.TemporaryDirectory() as t:
                tmp=Path(t)
                if not self.path:
                    base=tmp/'files';base.mkdir()
                    e.capture(rows,base,self.log)
                    if action=='bundle':e.bundle(base,rows,self.log)
                    commit(base,dest)
                    return 'Saved '+dest
                else:
                    path=tmp/'selected.zip';shutil.copyfile(self.path,path)
                    if a.digest(path)!=self.hash:raise ValueError('ZIP changed. Reopen it.')
                ids=[r['id'] for r in rows]
                if action=='personal':
                    root=tmp/'prefs';a.unpack(path,root);base,items=a.read(root)
                    return self.apply_many(base,[r for r in items if r['id'] in ids],True)
                if action!='install':raise ValueError('Unsupported printer action')
                e.grant_helper_read(path)
                self.log('Approve Windows elevation, then review the selected queues in the protected helper.')
                e.elevate(action,path,ids)
                return 'Administrator window closed. Reopen the export to refresh installed driver status.'
        self.run(task,lambda msg:self.log(msg),len(rows))
    def apply_many(self,base,rows,personal):
        completed=[];failures=[]
        if not personal:e.preflight_install(base,rows)
        for i,r in enumerate(rows,1):
            self.log(r['name'],i-1)
            try:e.apply(base,r,personal,self.log)
            except Exception as exc:
                failures.append(r['name']);self.log('ERROR — '+str(exc))
                if not personal:break
            else:completed.append(r['name'])
            self.log(f'{i} of {len(rows)} processed',i)
        if failures:
            pending=[r['name'] for r in rows if r['name'] not in completed+failures]
            display=lambda names:', '.join(names[:8])+(' …' if len(names)>8 else '') if names else 'none'
            raise RuntimeError('Succeeded: '+display(completed)+'\nNeeds review: '+display(failures)
                               +'\nNot attempted: '+display(pending)+'\nSee the activity window before retrying.')
        return 'Finished. Check warnings and print a test label on each printer.'
    def admin(self):
        action,path,sha,ids=sys.argv[1:]
        if action!='install' or not ctypes.windll.shell32.IsUserAnAdmin():return self.close()
        try:
            stage,exe,script=guard.verified_helper()
            if Path(sys.executable)!=exe or HERE/'PrinterKit.py'!=script:
                raise ValueError('The per-user copy cannot install printers with administrator permissions.')
            jobs=guard.private_jobs(stage)
            self.temp=tempfile.TemporaryDirectory(dir=jobs)
            tempfile.tempdir=self.temp.name
        except (OSError,ValueError) as exc:
            mb.showerror('Printer Kit',str(exc),parent=self.root)
            return self.close()
        def prepare():
            base,rows,_=load(path,Path(self.temp.name),sha)
            selected=[r for r in rows if r['id'] in ids.split(',')]
            if not selected or len(selected)!=len(ids.split(',')):raise ValueError('Selection mismatch')
            return base,selected
        def confirm(data):
            base,rows=data
            summary='\n'.join(r['name']+'   '+r['port']['HostAddress'] for r in rows)
            self.log(summary)
            if not mb.askyesno('Administrator confirmation','Install the following printer queues from this trusted export?\n\n'+summary,parent=self.root):
                return self.close()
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
