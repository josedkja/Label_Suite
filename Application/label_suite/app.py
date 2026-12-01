"""Tkinter suite. UI input is never interpolated into commands or diagnostics."""
import ctypes as C
from dataclasses import asdict
from datetime import date
import json
from pathlib import Path
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from . import VERSION, CATEGORIES
from .model import Student, InputError, identity, parse_student, address
from .security import local, data_path, load_settings, save_settings, event, export_diagnostics, inventory_append
from .windows import API, Mutex, Printer, scaled
from . import render
from .setup import SETUP_LOCK, APP_LOCK, CLOSE_EVENT

BG='#f2f5f9';NAVY='#173d6f'

class Suite:
    def __init__(self,root,package,api):
        self.root=root;self.package=local(package);self.api=api;self.printer=Printer(api)
        self.busy=False;self.pending_close=False;self.sync=False;self.problem='';self.identity_problem='';self.shipping=None;self.preview=None;self.photo=None
        self.current=CATEGORIES[0];self.category_copies={c:(2 if c=='Student Device' else 1) for c in CATEGORIES};self.today=date.today();self.results=queue.Queue();self.settings_file=data_path('PrinterDefaults.json');self.logs=data_path('Diagnostics')
        try:self.settings=load_settings(self.settings_file)
        except (ValueError,TypeError,OSError) as exc:
            self.settings={'order':list(CATEGORIES),'printers':{c:'' for c in CATEGORIES}}
            event(self.logs,'settings_failed',error=exc)
        self.installed=api.printers()
        self.logo=api.load_image(package/'Media'/'DKJA-Logo.jpg')
        self.close_event=api.check(api.CreateEventW(None,False,False,CLOSE_EVENT))
        root.title('Label Suite');root.configure(bg=BG);root.geometry('1280x900');root.minsize(650,480)
        try:root.state('zoomed');root.iconbitmap(str(local(package/'Media'/'DKJA-Label-Suite.ico')))
        except tk.TclError:pass
        self.configure_styles()
        root.columnconfigure(0,weight=1);root.rowconfigure(3,weight=1)
        root.minsize(720,520)
        header=ttk.Frame(root,style='Card.TFrame',padding=(20,10));header.grid(row=0,column=0,sticky='ew');header.columnconfigure(1,weight=1)
        try:
            brand=scaled(api,api.load_image(local(package/'Media'/'DKJA-Label-Suite.png')),60,60)
            self.brand=tk.PhotoImage(data=brand.ppm(),format='PPM')
        except (OSError,ValueError,tk.TclError):
            self.brand=tk.PhotoImage(file=str(local(package/'Media'/'DKJA-Label-Suite.png'))).subsample(20)
        self.brand_label=ttk.Label(header,image=self.brand,style='Card.TLabel');self.brand_label.grid(row=0,column=0,padx=(0,12))
        heading=ttk.Frame(header,style='White.TFrame');self.heading=heading;self.header=header;heading.grid(row=0,column=1,sticky='w')
        ttk.Label(heading,text=f'Label Suite  ·  {VERSION}',style='Brand.TLabel').pack(anchor='w')
        ttk.Label(heading,text='Choose a label, review the preview, and print.',style='CardMuted.TLabel').pack(anchor='w',pady=(2,0))
        self.nav=ttk.Frame(header,style='White.TFrame');self.nav.grid(row=0,column=2,sticky='e',padx=(20,0))
        self.nav_buttons=[];self._nav_columns=0;self.nav.grid_anchor('e')
        header.bind('<Configure>',self.layout_navigation)
        workspace=ttk.Frame(root);workspace.grid(row=3,column=0,sticky='nsew');workspace.columnconfigure(0,weight=1);workspace.rowconfigure(0,weight=1)
        self.canvas=tk.Canvas(workspace,bg=BG,highlightthickness=0,yscrollincrement=12);self.canvas.grid(row=0,column=0,sticky='nsew')
        self.scroll=ttk.Scrollbar(workspace,orient='vertical',command=self.canvas.yview);self.scroll.grid(row=0,column=1,sticky='ns');self.canvas.configure(yscrollcommand=self.scroll.set)
        self.body=ttk.Frame(self.canvas,padding=(20,8,20,16));self.body_id=self.canvas.create_window(0,0,anchor='nw',window=self.body)
        self.body.bind('<Configure>',self.update_scroll_region);self.canvas.bind('<Configure>',self.workspace_resize)
        self.left=ttk.Frame(self.body);self.left.grid(row=0,column=0,sticky='new',padx=(0,18))
        self.preview_card=ttk.Frame(self.body,style='Card.TFrame',padding=16);self.preview_card.grid(row=0,column=1,sticky='new')
        ttk.Label(self.preview_card,text='Label preview',style='CardTitle.TLabel').pack(anchor='w')
        ttk.Label(self.preview_card,text='Review the label before printing.',style='CardMuted.TLabel').pack(anchor='w',pady=(3,12))
        self.preview_host=tk.Frame(self.preview_card,bg='#edf2f7',height=245,highlightthickness=1,highlightbackground='#d7e0eb',borderwidth=0)
        self.preview_host.pack(fill='x');self.preview_host.pack_propagate(False)
        self.preview_label=ttk.Label(self.preview_host,text='Your label will appear here',style='Preview.TLabel',anchor='center')
        self.preview_label.pack(fill='both',expand=True,padx=12,pady=12)
        self.preview_label.bind('<Configure>',lambda e:self.display_preview())
        self.stock_hint=ttk.Label(self.preview_card,text='',style='CardMuted.TLabel');self.stock_hint.pack(anchor='w',pady=(10,0))
        self.preview_message=ttk.Label(self.preview_card,text='Enter the label details to begin.',style='CardMuted.TLabel',wraplength=350)
        self.preview_message.pack(anchor='w',fill='x',pady=(10,0))
        self.body.columnconfigure(0,weight=3,uniform='workspace');self.body.columnconfigure(1,weight=2,uniform='workspace')
        bar=ttk.Frame(root,style='Card.TFrame',padding=(20,10));bar.grid(row=4,column=0,sticky='ew');bar.columnconfigure(0,weight=1)
        ttk.Label(bar,text='Windows printer',style='CardMuted.TLabel').grid(row=0,column=0,sticky='w',pady=(0,5))
        self.queue_name=tk.StringVar();self.queue_box=ttk.Combobox(bar,textvariable=self.queue_name,values=self.installed,state='readonly',width=30)
        self.queue_box.grid(row=1,column=0,sticky='ew',padx=(0,8));self.queue_box.bind('<<ComboboxSelected>>',lambda e:self.update_preview())
        ttk.Button(bar,text='Refresh',command=self.refresh).grid(row=1,column=1,padx=(0,8))
        ttk.Button(bar,text='Print setup',command=self.properties).grid(row=1,column=2,padx=(0,14))
        self.copies_caption=ttk.Label(bar,text='Copies',style='CardMuted.TLabel');self.copies_caption.grid(row=0,column=3,sticky='w',pady=(0,5))
        self.copies=tk.IntVar(value=2);self.copy_spin=ttk.Spinbox(bar,from_=1,to=100,textvariable=self.copies,width=4)
        self.copy_spin.grid(row=1,column=3,padx=(0,14))
        self.print_button=ttk.Button(bar,text='Print labels',style='Primary.TButton',command=self.print_labels,state='disabled');self.print_button.grid(row=1,column=4,sticky='ew')
        footer=ttk.Frame(root,padding=(20,7));footer.grid(row=5,column=0,sticky='ew');footer.columnconfigure(0,weight=1)
        self.status=ttk.Label(footer,text='Choose a label category.',style='Status.TLabel',wraplength=650);self.status.grid(row=0,column=0,sticky='w')
        ttk.Button(footer,text='Check required info',command=self.check_required).grid(row=0,column=1,sticky='e',padx=(10,0))
        ttk.Button(footer,text='⚙  Settings',command=self.open_settings).grid(row=0,column=2,sticky='e',padx=(12,0))
        root.bind_all('<MouseWheel>',self.mousewheel,add='+')
        self.views={};self.student_fields={k:tk.StringVar() for k in ('name','email','old_serial','old_tag','serial','tag')};self.incident=tk.StringVar(value='Broken')
        self.student_editor();self.docu_editor();self.visitor_editor();self.address_editor();self.shipping_editor()
        self.rebuild_navigation();self.select(self.settings['order'][0])
        root.protocol('WM_DELETE_WINDOW',self.close)
        root.bind_all('<Control-v>',self.paste_key,add='+')
        root.report_callback_exception=self.callback_error
        root.after(200,self.poll)
        event(self.logs,'startup')

    def callback_error(self,kind,value,tb):
        event(self.logs,'startup_failed',error=value)
        messagebox.showerror('Label Suite','The action failed. No raw input was written to diagnostics. Review the fields and try again.',parent=self.root)

    def configure_styles(self):
        style=ttk.Style(self.root);style.theme_use('clam')
        style.configure('.',font=('Segoe UI',10),background=BG,foreground='#233247')
        style.configure('TFrame',background=BG)
        style.configure('TLabel',background=BG,foreground='#233247')
        style.configure('TButton',font=('Segoe UI',10),padding=(12,7),background='white',foreground=NAVY,bordercolor='#cbd5e1',lightcolor='#cbd5e1',darkcolor='#cbd5e1',borderwidth=1,relief='solid')
        style.map('TButton',background=[('active','#eaf1fa')],foreground=[('disabled','#8d9bac')],bordercolor=[('disabled','#e2e8f0'),('active','#bac9da')],lightcolor=[('disabled','#e2e8f0'),('active','#bac9da')],darkcolor=[('disabled','#e2e8f0'),('active','#bac9da')])
        style.configure('Primary.TButton',padding=(20,8),background=NAVY,foreground='white',bordercolor='#cbd5e1',lightcolor='#cbd5e1',darkcolor='#cbd5e1')
        style.map('Primary.TButton',background=[('disabled','#e7edf5'),('active','#254f84'),('!disabled',NAVY)],foreground=[('disabled','#8d9bac'),('!disabled','white')])
        style.configure('Nav.TButton',padding=(10,10),font=('Segoe UI',10,'bold'),borderwidth=1,relief='solid',bordercolor='#cbd5e1',lightcolor='#cbd5e1',darkcolor='#cbd5e1')
        style.map('Nav.TButton',background=[('selected',NAVY),('active','#eaf1fa'),('!selected','white')],foreground=[('selected','white'),('!selected',NAVY)],bordercolor=[('selected','#bac9da'),('active','#bac9da'),('!selected','#cbd5e1')],lightcolor=[('selected','#bac9da'),('active','#bac9da'),('!selected','#cbd5e1')],darkcolor=[('selected','#bac9da'),('active','#bac9da'),('!selected','#cbd5e1')])
        style.configure('TEntry',padding=(8,6),fieldbackground='white',foreground='#233247',bordercolor='#ccd7e3',lightcolor='white',darkcolor='#ccd7e3',borderwidth=1)
        style.map('TEntry',bordercolor=[('focus','#477bb8')])
        style.configure('TCombobox',padding=(7,5),fieldbackground='white',background='white',bordercolor='#ccd7e3',arrowsize=14)
        style.map('TCombobox',fieldbackground=[('readonly','white')],foreground=[('readonly','#233247')],selectbackground=[('readonly','#eaf1fa')],selectforeground=[('readonly','#233247')])
        style.configure('TSpinbox',padding=(5,5),fieldbackground='white',bordercolor='#ccd7e3',arrowsize=12)
        style.configure('Card.TFrame',background='white',bordercolor='#d7e0eb',lightcolor='white',darkcolor='#d7e0eb',borderwidth=1,relief='solid')
        style.configure('White.TFrame',background='white')
        style.configure('Card.TLabel',background='white',foreground='#233247')
        style.configure('CardMuted.TLabel',background='white',foreground='#61738b',font=('Segoe UI',9))
        style.configure('CardTitle.TLabel',background='white',foreground=NAVY,font=('Segoe UI',11,'bold'))
        style.configure('Brand.TLabel',background='white',foreground=NAVY,font=('Segoe UI',20,'bold'))
        style.configure('PageTitle.TLabel',background=BG,foreground=NAVY,font=('Segoe UI',17,'bold'))
        style.configure('Hint.TLabel',background=BG,foreground='#61738b',font=('Segoe UI',9))
        style.configure('Status.TLabel',background=BG,foreground='#61738b',font=('Segoe UI',9))
        style.configure('Preview.TLabel',background='white',foreground='#718198',font=('Segoe UI',10))
        style.configure('Card.TRadiobutton',background='white',foreground='#233247',padding=(2,4))
        style.map('Card.TRadiobutton',background=[('active','white')])
        style.configure('TLabelframe',background=BG,bordercolor='#d7e0eb',lightcolor=BG,darkcolor='#d7e0eb')
        style.configure('TLabelframe.Label',background=BG,foreground=NAVY,font=('Segoe UI',10,'bold'))

    def update_scroll_region(self,event=None):
        if self.current=='Student Device':
            self.scroll.grid_remove()
            self.canvas.configure(yscrollincrement=0,scrollregion=(0,0,self.canvas.winfo_width(),self.canvas.winfo_height()))
            height=max(1,self.canvas.winfo_height())
            if int(float(self.canvas.itemcget(self.body_id,'height')))!=height:self.canvas.itemconfigure(self.body_id,height=height)
            self.canvas.coords(self.body_id,0,0);self.canvas.yview_moveto(0)
            return
        self.canvas.itemconfigure(self.body_id,height=0)
        self.canvas.configure(yscrollincrement=12,scrollregion=self.canvas.bbox('all'))
        if self.body.winfo_reqheight()>self.canvas.winfo_height()+2:self.scroll.grid()
        else:self.scroll.grid_remove()

    def workspace_resize(self,event=None):
        width=self.canvas.winfo_width();self.canvas.itemconfigure(self.body_id,width=max(1,width))
        self.body.rowconfigure(0,weight=1 if self.current=='Student Device' else 0)
        if width<940 and self.current!='Student Device':
            self.body.columnconfigure(0,weight=1,uniform='');self.body.columnconfigure(1,weight=0,uniform='')
            self.left.grid_configure(row=0,column=0,padx=0,sticky='new')
            self.preview_card.grid_configure(row=1,column=0,padx=0,pady=(16,0),sticky='new')
        else:
            self.body.columnconfigure(0,weight=3,uniform='workspace');self.body.columnconfigure(1,weight=2,uniform='workspace')
            self.left.grid_configure(row=0,column=0,padx=(0,18),sticky='nsew' if self.current=='Student Device' else 'new')
            self.preview_card.grid_configure(row=0,column=1,padx=0,pady=0,sticky='new')
        if hasattr(self,'preview_message'):self.preview_message.configure(wraplength=max(240,self.preview_card.winfo_width()-36))
        if hasattr(self,'status'):self.status.configure(wraplength=max(360,self.root.winfo_width()-220))
        self.update_scroll_region()

    def mousewheel(self,event):
        if event.widget.winfo_toplevel()!=self.root or isinstance(event.widget,(tk.Text,ttk.Combobox,ttk.Spinbox)):return
        if self.current=='Student Device':return
        if event.delta:self.canvas.yview_scroll(-max(1,abs(event.delta)//120)*3 if event.delta>0 else max(1,abs(event.delta)//120)*3,'units')

    def card(self,parent,title):
        frame=ttk.Frame(parent,style='Card.TFrame',padding=(14,12));frame.pack(fill='x',pady=(0,12))
        ttk.Label(frame,text=title,style='CardTitle.TLabel').pack(anchor='w',pady=(0,8))
        return frame

    def text_editor(self,parent,height=5):
        holder=ttk.Frame(parent,style='White.TFrame');holder.pack(fill='x');holder.columnconfigure(0,weight=1);holder.rowconfigure(0,weight=1)
        text=tk.Text(holder,width=1,height=height,font=('Segoe UI',10),wrap='word',background='white',foreground='#233247',insertbackground=NAVY,borderwidth=0,highlightthickness=1,highlightbackground='#ccd7e3',highlightcolor='#477bb8',padx=9,pady=7,undo=True)
        text.grid(row=0,column=0,sticky='ew');scroll=ttk.Scrollbar(holder,orient='vertical',command=text.yview);scroll.grid(row=0,column=1,sticky='ns');text.configure(yscrollcommand=scroll.set)
        return text

    def new_view(self,name):
        frame=ttk.Frame(self.left);self.views[name]=frame
        ttk.Label(frame,text=name,style='PageTitle.TLabel').pack(anchor='w',pady=(0,12))
        return frame

    def field(self,parent,label,variable,next_field=None,identity_field=False):
        row=ttk.Frame(parent,style='White.TFrame');row.pack(fill='x',pady=3)
        ttk.Label(row,text=label,width=14,style='Card.TLabel').pack(side='left',padx=(0,8))
        entry=ttk.Entry(row,textvariable=variable,width=12);entry.pack(side='left',fill='x',expand=True)
        if identity_field:
            entry.bind('<<Paste>>',lambda e,v=variable:self.identity_paste(e,v))
            entry.bind('<Control-v>',lambda e,v=variable:self.identity_paste(e,v))
        if next_field:entry.bind('<Return>',lambda e:(next_field.focus_set(),'break')[-1])
        return entry

    def student_editor(self):
        f=self.new_view('Student Device');edit=self.card(f,'1. Enter or scan each field')
        self.student_entries={}
        for key,label in [('name','Name'),('email','Email')]:
            self.student_entries[key]=self.field(edit,label,self.student_fields[key],identity_field=True)
        radios=ttk.Frame(edit,style='White.TFrame');radios.pack(fill='x',pady=(7,3))
        for value in ('Broken','Missing'):ttk.Radiobutton(radios,text=value+' device',style='Card.TRadiobutton',variable=self.incident,value=value,command=self.student_changed).pack(side='left',padx=(0,20))
        self.student_pair(edit,('old_serial','Original SN'),('old_tag','Original TAG'))
        ttk.Label(edit,text='Replacement device',style='CardTitle.TLabel').pack(anchor='w',pady=(9,3))
        self.student_pair(edit,('serial','SN'),('tag','TAG'))
        keys=list(self.student_entries)
        for i,key in enumerate(keys):
            next_entry=self.student_entries[keys[min(i+1,len(keys)-1)]]
            self.student_entries[key].bind('<Return>',lambda e,n=next_entry:(n.focus_set(),'break')[-1])
            self.student_fields[key].trace_add('write',lambda *args,k=key:self.student_changed(k))
        paste=self.card(f,'2. Copy / paste')
        self.student_text=self.text_editor(paste,3)
        holder=self.student_text.master;holder.pack_configure(fill='both',expand=True);self.student_text.grid_configure(sticky='nsew')
        self.student_text.bind('<<Modified>>',self.student_paste_changed)
        actions=ttk.Frame(paste,style='White.TFrame');actions.pack(fill='x',pady=(8,0))
        ttk.Button(actions,text='Copy text',command=self.copy_student).pack(side='left');ttk.Button(actions,text='Clear all',command=self.clear_student).pack(side='right')
        ttk.Label(paste,text='Name and email split on paste. Enter moves to the next field.',style='CardMuted.TLabel',wraplength=470).pack(anchor='w',pady=(8,0))
        title=f.winfo_children()[0]
        for widget in (title,edit,paste):widget.pack_forget()
        title.grid(row=0,column=0,sticky='w',pady=(0,8))
        edit.grid(row=1,column=0,sticky='ew',pady=(0,10))
        paste.grid(row=2,column=0,sticky='nsew')
        f.columnconfigure(0,weight=1);f.rowconfigure(2,weight=1)

    def student_pair(self,parent,first,second):
        group=ttk.Frame(parent,style='White.TFrame');group.pack(fill='x',pady=3)
        for column,(key,label) in enumerate((first,second)):
            group.columnconfigure(column,weight=1,uniform='device_pair')
            cell=ttk.Frame(group,style='White.TFrame');cell.grid(row=0,column=column,sticky='ew',padx=(0,8) if column==0 else (0,0))
            ttk.Label(cell,text=label,style='Card.TLabel').pack(anchor='w',pady=(0,3))
            entry=ttk.Entry(cell,textvariable=self.student_fields[key],width=1);entry.pack(fill='x')
            self.student_entries[key]=entry

    def identity_paste(self,event,variable):
        try:
            text=self.root.clipboard_get();name,email=identity(text)
            if not email:raise InputError('Paste a single name/email pair, or type the name.')
            self.sync=True
            if name:self.student_fields['name'].set(name)
            elif variable is self.student_fields['name']:self.student_fields['name'].set('')
            self.student_fields['email'].set(email);self.sync=False;self.problem='';self.identity_problem='';self.student_changed()
        except (InputError,tk.TclError) as e:
            self.sync=False;self.identity_problem='The pasted identity is ambiguous or unavailable. Paste only one student.';self.problem=self.identity_problem;self.update_preview()
            messagebox.showwarning('Student paste',self.problem,parent=self.root)
        return 'break'

    def student_model(self):
        return Student(**{k:v.get().strip() for k,v in self.student_fields.items()},incident=self.incident.get())

    def student_changed(self,key=None):
        if self.sync:return
        self.sync=True
        try:
            # Typing must never rewrite Name or Email, including partial addresses.
            # Only explicit paste and the lower paste editor perform normalization.
            model=self.student_model()
            if key in ('name','email'):
                try:identity(f'Name: {model.name}\nEmail: {model.email}')
                except InputError:self.identity_problem='Review the student identity. Only one student is allowed.'
                else:self.identity_problem=''
            self.student_text.delete('1.0','end');self.student_text.insert('1.0',model.text());self.student_text.edit_modified(False)
            self.problem=self.identity_problem
        finally:self.sync=False
        if self.current=='Student Device':self.update_preview()

    def student_paste_changed(self,event=None):
        if not self.student_text.edit_modified():return
        self.student_text.edit_modified(False)
        if self.sync:return
        try:
            model=parse_student(self.student_text.get('1.0','end-1c'));self.sync=True
            for key,variable in self.student_fields.items():variable.set(getattr(model,key))
            self.incident.set(model.incident);self.problem='';self.identity_problem=''
        except InputError as e:self.problem=str(e);self.identity_problem=str(e)
        finally:self.sync=False
        self.update_preview()

    def clear_student(self):
        self.student_text.delete('1.0','end');self.student_paste_changed()
        self.sync=True
        for v in self.student_fields.values():v.set('')
        self.incident.set('Broken');self.sync=False;self.problem='';self.identity_problem='';self.student_entries['name'].focus_set();self.update_preview()

    def copy_student(self):
        self.root.clipboard_clear();self.root.clipboard_append(self.student_text.get('1.0','end-1c'))

    def docu_editor(self):
        f=self.new_view('Docu Cam');card=self.card(f,'Device details');self.serial=tk.StringVar();self.location=tk.StringVar()
        entry=self.field(card,'Serial number',self.serial);location=self.field(card,'Location',self.location)
        entry.bind('<Return>',lambda e:(location.focus_set(),'break')[-1]);location.bind('<Return>',lambda e:(self.copy_spin.focus_set(),'break')[-1])
        for variable in (self.serial,self.location):variable.trace_add('write',lambda *args:self.update_preview())
        ttk.Label(card,text='Serial prints as a barcode. Location prints as text only.',style='CardMuted.TLabel',wraplength=440).pack(anchor='w',pady=(10,12))
        actions=ttk.Frame(card,style='White.TFrame');actions.pack(fill='x')
        ttk.Button(actions,text='Clear fields',command=lambda:(self.serial.set(''),self.location.set(''))).pack(side='left')
        ttk.Button(actions,text='Open inventory log',command=self.show_inventory).pack(side='right')
        ttk.Label(card,text='Your input stays after printing. Submitted jobs are recorded in the local inventory log.',style='CardMuted.TLabel',wraplength=440).pack(anchor='w',pady=(12,0))

    def visitor_editor(self):
        f=self.new_view('Visitor');card=self.card(f,'Visitor names');self.visitor_rows=[];self.visitor_selected=0
        self.visitor_container=ttk.Frame(card,style='White.TFrame');self.visitor_container.pack(fill='x')
        self.add_visitor()
        actions=ttk.Frame(card,style='White.TFrame');actions.pack(fill='x',pady=(10,0))
        ttk.Button(actions,text='+ Add visitor',command=self.add_visitor).pack(side='left')
        ttk.Button(actions,text='Clear names',command=self.clear_visitors).pack(side='right')
        ttk.Label(card,text='Click a name to preview it. Each filled name prints separately; copies applies to every name.',style='CardMuted.TLabel',wraplength=440).pack(anchor='w',pady=(12,0))

    def add_visitor(self):
        if len(self.visitor_rows)>=100:return
        row=ttk.Frame(self.visitor_container,style='White.TFrame');row.pack(fill='x',pady=4)
        v=tk.StringVar();entry=ttk.Entry(row,textvariable=v,width=12);entry.pack(side='left',fill='x',expand=True)
        record=(row,v,entry);self.visitor_rows.append(record)
        v.trace_add('write',lambda *a,r=record:self.visitor_focus(r))
        entry.bind('<FocusIn>',lambda e,r=record:self.visitor_focus(r))
        ttk.Button(row,text='−',width=3,command=lambda r=record:self.remove_visitor(r)).pack(side='right')
        entry.focus_set()

    def visitor_focus(self,record):
        if record in self.visitor_rows:self.visitor_selected=self.visitor_rows.index(record)
        if self.current=='Visitor':self.update_preview()

    def remove_visitor(self,record):
        if self.busy:return
        if record in self.visitor_rows:self.visitor_rows.remove(record);record[0].destroy()
        self.visitor_selected=0
        if not self.visitor_rows:self.add_visitor()
        self.update_preview()

    def clear_visitors(self):
        for row,_,_ in self.visitor_rows:row.destroy()
        self.visitor_rows=[];self.visitor_selected=0;self.add_visitor();self.update_preview()

    def address_editor(self):
        f=self.new_view('Mailing Address');paste=self.card(f,'Paste one complete address')
        self.address_raw=self.text_editor(paste,4)
        label=self.card(f,'Label text — editable')
        self.address_text=self.text_editor(label,5)
        self.address_problem=''
        self.address_raw.bind('<<Modified>>',self.address_paste);self.address_text.bind('<<Modified>>',self.address_edit)
        ttk.Button(label,text='Clear address',command=self.clear_address).pack(anchor='e',pady=(10,0))
        ttk.Label(label,text='Use two to seven address lines. No logo or date is added.',style='CardMuted.TLabel',wraplength=440).pack(anchor='w',pady=(8,0))

    def address_paste(self,e=None):
        if not self.address_raw.edit_modified():return
        self.address_raw.edit_modified(False)
        try:
            result=address(self.address_raw.get('1.0','end-1c'));self.address_text.delete('1.0','end');self.address_text.insert('1.0',result);self.address_problem=''
        except InputError as exc:self.address_problem=str(exc)
        self.address_text.edit_modified(False);self.update_preview()

    def address_edit(self,e=None):
        if self.address_text.edit_modified():self.address_text.edit_modified(False);self.address_problem='';self.update_preview()

    def clear_address(self):
        self.address_raw.delete('1.0','end');self.address_text.delete('1.0','end');self.address_problem='';self.update_preview()

    def shipping_editor(self):
        f=self.new_view('Shipping Label');card=self.card(f,'Label image')
        ttk.Label(card,text='Capture just the label with Win + Shift + S, then paste it here.',style='Card.TLabel',wraplength=440).pack(anchor='w',pady=(0,12))
        actions=ttk.Frame(card,style='White.TFrame');actions.pack(fill='x')
        ttk.Button(actions,text='Paste screenshot',style='Primary.TButton',command=self.paste_shipping).pack(side='left',padx=(0,8))
        ttk.Button(actions,text='Open local image…',command=self.open_shipping).pack(side='left')
        edits=ttk.Frame(card,style='White.TFrame');edits.pack(fill='x',pady=(10,14))
        ttk.Button(edits,text='Rotate 90°',command=self.rotate_shipping).pack(side='left',padx=(0,8))
        ttk.Button(edits,text='Clear image',command=self.clear_shipping).pack(side='left')
        ttk.Label(card,text='Paper size',style='Card.TLabel').pack(anchor='w',pady=(4,5));self.paper=tk.StringVar(value='4 x 6 in')
        paper=ttk.Combobox(card,textvariable=self.paper,values=['4 x 6 in','Letter','A4','Printer default'],state='readonly',width=24);paper.pack(anchor='w');paper.bind('<<ComboboxSelected>>',lambda e:self.update_stock_hint())
        ttk.Label(card,text='The image fits the printable area without cropping. Postage must already be on the label.',style='CardMuted.TLabel',wraplength=440).pack(anchor='w',pady=(14,0))

    def paste_key(self,event):
        if self.current=='Shipping Label' and event.widget.winfo_toplevel()==self.root:
            self.paste_shipping();return 'break'

    def paste_shipping(self):
        if self.busy:return
        try:self.shipping=self.api.paste_image(self.root.winfo_id());self.update_preview()
        except (OSError,ValueError) as e:messagebox.showwarning('Paste screenshot',str(e),parent=self.root)

    def open_shipping(self):
        value=simpledialog.askstring('Open local image','Paste the full local path to a PNG, JPG, BMP or GIF. Network paths are blocked.',parent=self.root)
        if value:
            try:self.shipping=self.api.load_image(local(value.strip().strip('"')));self.update_preview()
            except (OSError,ValueError):messagebox.showwarning('Open local image','The local image could not be opened. Check the path, type and size limits.',parent=self.root)

    def rotate_shipping(self):
        if self.shipping and not self.busy:self.shipping=self.shipping.rotate();self.update_preview()
    def clear_shipping(self):self.shipping=None;self.update_preview()

    def layout_navigation(self,event=None):
        if not self.nav_buttons:return
        available=max(160,self.header.winfo_width()-self.brand_label.winfo_reqwidth()-self.heading.winfo_reqwidth()-80)
        widths=[button.winfo_reqwidth() for button in self.nav_buttons]
        columns=1
        for candidate in range(len(widths),0,-1):
            needed=sum(max(widths[column::candidate])+6 for column in range(candidate))
            if needed<=available:columns=candidate;break
        if columns==self._nav_columns:return
        self._nav_columns=columns
        for i in range(len(widths)):self.nav.columnconfigure(i,weight=0,minsize=0)
        for i,button in enumerate(self.nav_buttons):
            button.grid(row=i//columns,column=i%columns,sticky='ew',padx=3,pady=3)

    def rebuild_navigation(self):
        for widget in self.nav.winfo_children():widget.destroy()
        self.nav_buttons=[];self._nav_columns=0
        for category in self.settings['order']:
            button=ttk.Button(self.nav,text=category,style='Nav.TButton',command=lambda name=category:self.select(name))
            button.state(['selected' if category==self.current else '!selected'])
            self.nav_buttons.append(button)
        self.layout_navigation()
        self.root.after_idle(self.layout_navigation)

    def select(self,name):
        if self.busy:return
        try:self.category_copies[self.current]=self.copies.get()
        except tk.TclError:pass
        self.current=name
        for frame in self.views.values():frame.pack_forget()
        self.views[name].pack(fill='both',expand=True)
        default=self.settings['printers'].get(name,'');self.queue_name.set(default if default in self.installed else '')
        self.copies.set(self.category_copies[name])
        for button in self.nav_buttons:button.state(['selected' if button.cget('text')==name else '!selected'])
        self.copies_caption.configure(text='Copies each' if name=='Visitor' else 'Copies')
        self.preview_host.configure(height=330 if name=='Shipping Label' else 245)
        self.update_stock_hint();self.canvas.yview_moveto(0);self.update_preview()
        self.root.after_idle(self.workspace_resize)

    def refresh(self):
        try:self.installed=self.api.printers();self.queue_box.configure(values=self.installed)
        except OSError:messagebox.showerror('Printers','Windows could not enumerate installed printer queues.',parent=self.root)
        if self.queue_name.get() not in self.installed:self.queue_name.set('')
        self.update_preview()

    def properties(self):
        if self.busy:return
        try:self.printer.properties(self.queue_name.get(),self.root.winfo_id())
        except (ValueError,OSError):messagebox.showerror('Print setup','Choose an available installed queue and review its paper properties.',parent=self.root)

    def make_images(self,all_visitors=False):
        c=self.current
        if c=='Student Device':
            if self.problem:raise InputError(self.problem)
            return [render.device(self.api,c,self.student_model().label())]
        if c=='Docu Cam':return [render.device(self.api,c,(self.serial.get().strip(),self.location.get().strip()))]
        if c=='Visitor':
            values=[v.get().strip() for _,v,_ in self.visitor_rows]
            if not any(values):raise InputError('Enter a visitor name.')
            names=[v for v in values if v] if all_visitors else [values[min(self.visitor_selected,len(values)-1)] or next(v for v in values if v)]
            return [render.brother(self.api,c,n,self.logo) for n in names]
        if c=='Mailing Address':
            if self.address_problem:raise InputError(self.address_problem)
            return [render.brother(self.api,c,self.address_text.get('1.0','end-1c'),self.logo)]
        if not self.shipping:raise InputError('Paste a shipping screenshot.')
        return [self.shipping]

    def update_stock_hint(self):
        text='2 × 1 in  ·  203 dpi' if self.current in ('Student Device','Docu Cam') else '3.4 × 2.3 in  ·  300 dpi' if self.current in ('Visitor','Mailing Address') else self.paper.get()
        self.stock_hint.configure(text=text)

    def required_issues(self):
        issues=[]
        if self.current=='Student Device':
            from .model import EMAIL
            model=self.student_model()
            for value,label in ((model.name,'Student name'),(model.email,'Student email'),(model.serial,'Replacement SN'),(model.tag,'Replacement TAG')):
                if not value.strip():issues.append(label+' is required.')
            if model.email and not EMAIL.fullmatch(model.email):issues.append('Student email must be a complete valid address.')
            if model.name and EMAIL.fullmatch(model.email):
                try:model.label()
                except ValueError as exc:
                    if model.serial and model.tag or not str(exc).startswith('Enter one replacement'):issues.append(str(exc))
            if self.problem:issues.append(self.problem)
        elif self.current=='Docu Cam':
            if not self.serial.get().strip():issues.append('Docu Cam serial number is required.')
            if not self.location.get().strip():issues.append('Docu Cam location is required.')
            if self.serial.get().strip():
                try:render.barcode(self.serial.get().strip())
                except ValueError as exc:issues.append(str(exc))
        else:
            try:self.make_images()
            except ValueError as exc:issues.append(str(exc))
            except OSError:issues.append('The label could not be rendered.')
        if self.queue_name.get() not in self.installed:issues.append('Select an installed Windows printer.')
        try:
            if not 1<=self.copies.get()<=100:issues.append('Copies must be between 1 and 100.')
        except (ValueError,tk.TclError):issues.append('Copies must be a whole number between 1 and 100.')
        return list(dict.fromkeys(issues))

    def check_required(self):
        if self.busy:return
        issues=self.required_issues()
        if issues:messagebox.showwarning('Missing or invalid information','Please review:\n\n'+'\n'.join('• '+v for v in issues),parent=self.root)
        else:messagebox.showinfo('Label ready','All required information is present.',parent=self.root)

    def update_preview(self):
        if self.busy:return
        try:
            self.preview=self.make_images()[0];self.display_preview()
            available=self.queue_name.get() in self.installed
            self.status.configure(text='Ready to print.' if available else 'Preview ready. Choose an installed printer below.')
            self.preview_message.configure(text='Review the name and replacement device before printing.' if self.current=='Student Device' else 'Preview ready. Check the selected printer and paper.')
            self.print_button.configure(state='normal' if available else 'disabled')
        except (ValueError,OSError) as error:
            self.preview=None;self.photo=None;self.preview_label.configure(image='',text='Your label will appear here')
            self.preview_message.configure(text=str(error) if isinstance(error,ValueError) else 'The label could not be rendered.')
            issues=self.required_issues()
            self.preview_message.configure(text='Please review:\n'+'\n'.join('• '+v for v in issues) if issues else self.preview_message.cget('text'))
            self.status.configure(text='Missing or invalid information. See the preview checklist or select Check required info.');self.print_button.configure(state='disabled')

    def display_preview(self):
        if not self.preview:return
        try:
            w=max(100,min(650,self.preview_label.winfo_width()-16));h=max(80,self.preview_host.winfo_height()-40)
            p=scaled(self.api,self.preview,w,h);self.photo=tk.PhotoImage(data=p.ppm(),format='PPM');self.preview_label.configure(image=self.photo,text='')
        except (OSError,ValueError,tk.TclError):self.preview_label.configure(image='',text='Preview could not be displayed.')

    def print_labels(self):
        if self.busy:return
        if self.required_issues():self.check_required();return
        try:
            count=self.copies.get();name=self.queue_name.get()
            if name not in self.api.printers():raise InputError('Choose an available installed printer.')
            if not 1<=count<=100:raise InputError('Choose 1 to 100 copies.')
            images=self.make_images(all_visitors=True);category=self.current
            paper=(2,1) if category in ('Student Device','Docu Cam') else (3.4,2.3) if category in ('Visitor','Mailing Address') else {'4 x 6 in':(4,6),'Letter':(8.5,11),'A4':(8.27,11.69),'Printer default':None}[self.paper.get()]
            inventory=None
            if category=='Docu Cam':
                path=data_path('PrintLogs/DocuCam.jsonl');path.parent.mkdir(parents=True,exist_ok=True)
                with local(path).open('a',encoding='utf-8'):pass
                inventory=(path,self.serial.get().strip(),self.location.get().strip(),count,name)
            self.busy=True;self.print_button.configure(state='disabled');self.status.configure(text='Submitting to Windows. Do not retry until the queue/output is checked.')
            def work():
                try:
                    self.printer.submit(name,images,count,paper)
                    log_failed=False
                    if inventory:
                        try:inventory_append(*inventory)
                        except (OSError,ValueError) as e:log_failed=True;event(self.logs,'inventory_failed',error=e)
                    event(self.logs,'print_submitted');self.results.put(('printed',log_failed))
                except Exception as e:event(self.logs,'print_failed',error=e);self.results.put(('failed' if self.printer.submission_started else 'not_sent',None))
            threading.Thread(target=work,daemon=False).start()
        except (ValueError,OSError,tk.TclError) as e:messagebox.showwarning('Print labels',str(e) if isinstance(e,ValueError) else 'Print preflight failed. No label was submitted.',parent=self.root)

    def poll(self):
        if self.today!=date.today() and not self.busy:
            self.today=date.today()
            if self.current=='Visitor':self.update_preview()
        if self.api.WaitForSingleObject(self.close_event,0)==0:self.pending_close=True
        try:
            result,value=self.results.get_nowait();self.busy=False;self.update_preview()
            if result=='printed':self.status.configure(text='Submitted. Inputs retained. Check physical output.' if not value else 'Job submitted, but inventory logging failed. Do not reprint to fix the log.')
            elif result=='not_sent':self.status.configure(text='Print preflight failed; no job was submitted. Check printer properties and paper stock.');messagebox.showerror('Print labels',self.status.cget('text'),parent=self.root)
            else:self.status.configure(text='Submission failed or is uncertain. Check the queue and output before retrying.');messagebox.showerror('Print labels',self.status.cget('text'),parent=self.root)
        except queue.Empty:pass
        if self.pending_close and not self.busy:self.close();return
        self.root.after(200,self.poll)

    def close(self):
        if self.busy:self.pending_close=True;self.status.configure(text='Waiting for the current print submission before closing.');return
        self.api.CloseHandle(self.close_event);self.close_event=None;self.root.destroy()

    def show_inventory(self):
        dialog=tk.Toplevel(self.root);dialog.title('Docu Cam inventory — local data');dialog.geometry('900x500')
        columns=('time','serial','location','copies','printer');view=ttk.Treeview(dialog,columns=columns,show='headings')
        for c in columns:view.heading(c,text=c.title());view.column(c,width=150)
        view.pack(fill='both',expand=True)
        path=data_path('PrintLogs/DocuCam.jsonl')
        if path.exists():
            # Bounded tail without loading an unbounded inventory file into memory.
            from collections import deque
            with path.open(encoding='utf-8') as f:lines=deque(f,maxlen=1000)
            for line in lines:
                try:o=json.loads(line);view.insert('', 'end',values=[o.get(c,'') for c in columns])
                except (ValueError,TypeError):continue
        ttk.Label(dialog,text='Latest 1,000 records. This is operational inventory, not a support export. Legacy CSV files are retained separately.',wraplength=800).pack(pady=10)

    def open_settings(self):
        if self.busy:return
        d=tk.Toplevel(self.root);d.title('Label Suite Settings');d.geometry('900x650');d.minsize(680,480);d.transient(self.root);d.grab_set()
        settings_canvas=tk.Canvas(d,bg=BG,highlightthickness=0);settings_canvas.pack(side='left',fill='both',expand=True)
        settings_scroll=ttk.Scrollbar(d,orient='vertical',command=settings_canvas.yview);settings_scroll.pack(side='right',fill='y');settings_canvas.configure(yscrollcommand=settings_scroll.set)
        box=ttk.Frame(settings_canvas,padding=20);settings_item=settings_canvas.create_window(0,0,anchor='nw',window=box)
        box.bind('<Configure>',lambda e:settings_canvas.configure(scrollregion=settings_canvas.bbox('all')))
        settings_canvas.bind('<Configure>',lambda e:settings_canvas.itemconfigure(settings_item,width=max(650,e.width)))
        left=ttk.LabelFrame(box,text='Category order',padding=10);left.pack(side='left',fill='both',padx=(0,16))
        order=tk.Listbox(left,height=7,width=22,exportselection=False,font=('Segoe UI',10),background='white',foreground='#233247',selectbackground=NAVY,selectforeground='white',highlightthickness=1,highlightbackground='#ccd7e3',borderwidth=0)
        for c in self.settings['order']:order.insert('end',c)
        order.pack(fill='x');order.selection_set(0)
        def move(delta):
            s=order.curselection()
            if not s:return
            i=s[0];j=i+delta
            if 0<=j<order.size():value=order.get(i);order.delete(i);order.insert(j,value);order.selection_clear(0,'end');order.selection_set(j)
        for label,delta in [('Move up',-1),('Move down',1)]:ttk.Button(left,text=label,command=lambda v=delta:move(v)).pack(fill='x',pady=6)
        right=ttk.Frame(box);right.pack(side='left',fill='both',expand=True)
        choices={};choice_boxes={}
        for c in CATEGORIES:
            ttk.Label(right,text=c).pack(anchor='w',pady=(5,3))
            choices[c]=tk.StringVar(value=self.settings['printers'].get(c,'') or '(Choose manually)');values=['(Choose manually)']+self.installed
            if choices[c].get() not in values:values.append(choices[c].get())
            choice_boxes[c]=ttk.Combobox(right,textvariable=choices[c],values=values,state='readonly');choice_boxes[c].pack(fill='x')
        def save():
            next_settings={'order':list(order.get(0,'end')),'printers':{c:('' if v.get()=='(Choose manually)' else v.get()) for c,v in choices.items()}}
            try:save_settings(self.settings_file,next_settings)
            except (OSError,ValueError) as e:event(self.logs,'settings_failed',error=e);messagebox.showerror('Settings','Settings were not changed. Check local write access.',parent=d);return
            self.settings=next_settings;event(self.logs,'settings_saved');self.rebuild_navigation();d.destroy();self.select(self.current)
        actions=ttk.Frame(right);actions.pack(fill='x',pady=14)
        ttk.Button(actions,text='Save settings',style='Primary.TButton',command=save).pack(side='left');ttk.Button(actions,text='Cancel',command=d.destroy).pack(side='right')
        def reload_printers():
            try:
                self.installed=self.api.printers();self.queue_box.configure(values=self.installed)
                for category,combo in choice_boxes.items():
                    selected=choices[category].get();items=['(Choose manually)']+self.installed
                    if selected not in items:items.append(selected)
                    combo.configure(values=items)
            except OSError:messagebox.showwarning('Printers','Installed printer queues could not be refreshed.',parent=d)
        ttk.Button(right,text='Refresh printers',command=reload_printers).pack(fill='x',pady=4)
        def export():
            target=simpledialog.askstring('Export safe diagnostics','Full local path for the JSON support report. Inventory and pasted label contents are excluded.',parent=d)
            if target:
                try:export_diagnostics(self.logs,local(target));messagebox.showinfo('Diagnostics','Redacted diagnostic events exported.',parent=d)
                except (OSError,ValueError):messagebox.showerror('Diagnostics','Use a writable local file path.',parent=d)
        ttk.Button(right,text='Export redacted diagnostics…',command=export).pack(fill='x',pady=4)
        def purge():
            if messagebox.askyesno('Delete old diagnostic logs','Delete the old PowerShell diagnostic .log files? Settings and print inventory are kept.',parent=d):
                try:
                    folder=data_path('Logs')
                    if folder.exists():
                        for f in folder.glob('*.log'):local(f).unlink()
                except (OSError,ValueError):messagebox.showerror('Diagnostics','Some old logs could not be deleted.',parent=d)
        ttk.Button(right,text='Delete legacy diagnostic logs…',command=purge).pack(fill='x',pady=4)
        def remove():
            runtime=local(Path(sys.executable).with_name('pythonw.exe'));script=local(self.package/'uninstall.pyw')
            if not runtime.is_file():messagebox.showerror('Uninstall','Use the installed application to uninstall.',parent=d);return
            subprocess.Popen([str(runtime),'-I','-B',str(script)],creationflags=subprocess.CREATE_NO_WINDOW,close_fds=True);d.destroy()
        ttk.Button(right,text='Uninstall Label Suite…',command=remove).pack(fill='x',pady=4)
        ttk.Label(right,text=f'Version {VERSION}. Diagnostics contain event codes only. Network printer queues are allowed; network file paths are blocked.',wraplength=390).pack(anchor='w',pady=8)


def main(package):
    api=API();setup=Mutex(api,SETUP_LOCK);app=Mutex(api,APP_LOCK);root=None
    try:
        if not setup.acquire(0):raise OSError('Setup is in progress. Try again after it completes.')
        if not app.acquire(0):raise OSError('Label Suite is already open.')
        setup.close()
        root=tk.Tk();Suite(root,package,api);root.mainloop()
    finally:
        if root:
            try:root.destroy()
            except tk.TclError:pass
        setup.close();app.close();api.shutdown()
