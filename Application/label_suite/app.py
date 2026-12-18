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
from tkinter import ttk, messagebox, simpledialog, filedialog
from . import VERSION, CATEGORIES
from .model import Student, InputError, identity, parse_student, address, visible_categories
from .security import local, data_path, load_settings, save_settings, event, export_diagnostics, inventory_append, atomic_bytes, private_defaults, restore_defaults
from .windows import API, Mutex, Printer, scaled
from . import render, qr
from .label_stock import stock_name,PAPER_SIZES,printer_for
from .label_designer import CATEGORY as DESIGNER_CATEGORY
from .ui_helpers import AutoScrollbar,StackedPages
from .setup import SETUP_LOCK, APP_LOCK, CLOSE_EVENT

BG='#f2f5f9';NAVY='#173d6f'

class Suite:
    def __init__(self,root,package,api):
        self.root=root;self.package=local(package);self.layout_root=data_path("UserFiles");self.api=api;self.printer=Printer(api)
        self.busy=False;self.pending_close=False;self.sync=False;self.problem='';self.identity_problem='';self.shipping=None;self.preview=None;self.photo=None
        self.publisher_panel=None
        self.current=CATEGORIES[0];self.category_copies={c:(2 if c=='Student Device' else 1) for c in CATEGORIES};self.today=date.today();self.results=queue.Queue();self.settings_file=data_path('PrinterDefaults.json');self.logs=data_path('Diagnostics')
        self.settings_notices=[]
        try:self.settings=load_settings(self.settings_file,recover=True,notice=self.settings_notices.append)
        except (ValueError,TypeError,OSError) as exc:
            self.settings={'order':list(CATEGORIES),'printers':{c:'' for c in CATEGORIES}}
            event(self.logs,'settings_failed',error=exc)
        self.installed=[];self.printer_scan=None;self.printer_scan_error=None;self.printer_scan_ok=False
        self.printer_scan_results=queue.Queue();self.printer_scan_callbacks=[]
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
        self.preview_header=ttk.Frame(self.preview_card,style='White.TFrame');self.preview_header.pack(fill='x')
        ttk.Label(self.preview_header,text='Label preview',style='CardTitle.TLabel').pack(side='left',anchor='w')
        self.preview_intro=ttk.Label(self.preview_card,text='Review the label before printing.',style='CardMuted.TLabel');self.preview_intro.pack(anchor='w',pady=(3,12))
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
        self.queue_box.grid(row=1,column=0,sticky='ew',padx=(0,8));self.queue_box.bind('<<ComboboxSelected>>',self.printer_selected)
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
        self.student_editor();self.docu_editor();self.visitor_editor();self.address_editor();self.shipping_editor();self.qr_editor();self.label_designer_view()
        self.rebuild_navigation();self.select(visible_categories(self.settings)[0])
        root.protocol('WM_DELETE_WINDOW',self.close)
        root.bind_all('<Control-v>',self.paste_key,add='+')
        root.report_callback_exception=self.callback_error
        root.after(200,self.poll)
        root.after_idle(self.refresh)
        event(self.logs,'startup')
        for notice in self.settings_notices:root.after(0,lambda text=notice:messagebox.showwarning('Settings recovery',text,parent=root))
        root.after(1000,self.confirm_startup)
        root.after(5000,self.clean_caches)

    def confirm_startup(self):
        def work():
            from .maintenance import confirm_install,maintain
            try:
                if confirm_install(self.package):self._startup_confirmed=True;maintain()
            except Exception as exc:event(self.logs,'cache_cleanup_failed',error=exc)
        threading.Thread(target=work,daemon=False).start()

    def clean_caches(self):
        self.root.after(15*60*1000,self.clean_caches)
        def work():
            from .maintenance import confirm_install,maintain
            try:
                if not getattr(self,'_startup_confirmed',False):self._startup_confirmed=confirm_install(self.package)
                maintain()
            except Exception as exc:event(self.logs,'cache_cleanup_failed',error=exc)
        threading.Thread(target=work,daemon=False).start()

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
        style.configure('Mode.TButton',font=('Segoe UI',10,'bold'),padding=(14,9),background='white',foreground=NAVY,borderwidth=1,relief='solid',bordercolor='#cbd5e1')
        style.map('Mode.TButton',background=[('active','#f6faf7'),('!disabled','white')],foreground=[('selected','#22804a'),('!selected',NAVY)],bordercolor=[('selected','#22804a'),('!selected','#cbd5e1')],lightcolor=[('selected','#22804a'),('!selected','#cbd5e1')],darkcolor=[('selected','#22804a'),('!selected','#cbd5e1')])
        for name,color in (('EnableCategory.TButton','#22804a'),('DisableCategory.TButton','#b42318')):
            style.configure(name,padding=(16,9),foreground=color,background='white',bordercolor=color,lightcolor=color,darkcolor=color,borderwidth=1,relief='solid')
        style.configure('Pages.TNotebook',borderwidth=0,tabmargins=0)
        style.layout('Pages.TNotebook.Tab',[])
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
        if event.widget.winfo_toplevel()!=self.root or isinstance(event.widget,(tk.Text,ttk.Combobox,ttk.Spinbox,ttk.Treeview)):return
        if self.current=='Student Device':return
        if event.delta:self.canvas.yview_scroll(-max(1,abs(event.delta)//120)*3 if event.delta>0 else max(1,abs(event.delta)//120)*3,'units')

    def card(self,parent,title):
        frame=ttk.Frame(parent,style='Card.TFrame',padding=(14,12));frame.pack(fill='x',pady=(0,12))
        ttk.Label(frame,text=title,style='CardTitle.TLabel').pack(anchor='w',pady=(0,8))
        return frame

    def text_editor(self,parent,height=5):
        holder=ttk.Frame(parent,style='White.TFrame');holder.pack(fill='x');holder.columnconfigure(0,weight=1);holder.rowconfigure(0,weight=1)
        text=tk.Text(holder,width=1,height=height,font=('Segoe UI',10),wrap='word',background='white',foreground='#233247',insertbackground=NAVY,borderwidth=0,highlightthickness=1,highlightbackground='#ccd7e3',highlightcolor='#477bb8',padx=9,pady=7,undo=True)
        text.grid(row=0,column=0,sticky='ew');scroll=AutoScrollbar(holder,orient='vertical',command=text.yview);scroll.grid(row=0,column=1,sticky='ns');text.configure(yscrollcommand=scroll.set)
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
        incident_buttons=[]
        def set_incident(value):
            if not self.busy:self.incident.set(value);self.student_changed()
        def update_incident_buttons(*args):
            for value,button in incident_buttons:button.state(['selected' if self.incident.get()==value else '!selected'])
        for value in ('Broken','Missing'):
            button=ttk.Button(radios,text=value+' device',style='Mode.TButton',command=lambda choice=value:set_incident(choice));button.pack(side='left',padx=(0,8));incident_buttons.append((value,button))
        self.incident.trace_add('write',update_incident_buttons);update_incident_buttons()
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
        ttk.Label(card,text='Your input stays after printing. Only serial, copy count and time are recorded in local inventory.',style='CardMuted.TLabel',wraplength=440).pack(anchor='w',pady=(12,0))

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
        f=ttk.Frame(self.left);self.views['Mailing Address']=f
        heading=ttk.Frame(f);heading.pack(fill='x',pady=(0,12))
        ttk.Label(heading,text='Mailing Address',style='PageTitle.TLabel').pack(side='left')
        modes=ttk.Frame(heading);modes.pack(side='right')
        notebook=StackedPages(f);notebook.pack(fill='both',expand=True)
        single=ttk.Frame(notebook);batch=ttk.Frame(notebook);notebook.add(single,text='Single label');notebook.add(batch,text='Import / batch')
        paste=self.card(single,'Paste one complete address')
        self.address_raw=self.text_editor(paste,4)
        label=self.card(single,'Label text — editable')
        self.address_text=self.text_editor(label,5)
        self.address_problem=''
        self.address_raw.bind('<<Modified>>',self.address_paste);self.address_text.bind('<<Modified>>',self.address_edit)
        ttk.Button(label,text='Clear address',command=self.clear_address).pack(anchor='e',pady=(10,0))
        from .mail_batch_ui import MailingBatch
        self.mailing_batch=MailingBatch(self,batch,notebook)
        mode_buttons=[]
        def select_mode(page):
            if not self.busy:notebook.select(page)
        def refresh_modes(event=None):
            for page,button in mode_buttons:button.state(['selected' if notebook.select()==str(page) else '!selected'])
        for page,text in ((single,'Single label'),(batch,'Import / batch')):
            button=ttk.Button(modes,text=text,style='Mode.TButton',command=lambda target=page:select_mode(target));button.pack(side='left',padx=(6,0));mode_buttons.append((page,button))
        notebook.bind('<<NotebookTabChanged>>',refresh_modes,add='+');refresh_modes()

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
        ttk.Label(card,text='Paper size',style='Card.TLabel').pack(anchor='w',pady=(4,5));self.paper=tk.StringVar(value=self.settings.get('stocks',{}).get('Shipping Label','4 x 6 in'))
        paper=ttk.Combobox(card,textvariable=self.paper,values=['4 x 6 in','Letter','A4','Printer default'],state='readonly',width=24);paper.pack(anchor='w');paper.bind('<<ComboboxSelected>>',lambda e:self.update_stock_hint())
        self.paper.trace_add('write',lambda *args:self.remember_stock('Shipping Label',self.paper.get()))
        ttk.Label(card,text='The image fits the printable area without cropping. Postage must already be on the label.',style='CardMuted.TLabel',wraplength=440).pack(anchor='w',pady=(14,0))

    def remember_stock(self,category,value):
        from .security import LABEL_STOCKS
        if value not in LABEL_STOCKS.get(category,()):return
        if self.settings.get('stocks',{}).get(category)==value:return
        next_settings={**self.settings,'stocks':{**self.settings.get('stocks',{}),category:value}}
        try:save_settings(self.settings_file,private_defaults(next_settings))
        except (OSError,ValueError) as exc:
            event(self.logs,'settings_failed',error=exc)
            messagebox.showwarning('Label size','Selected for this session, but the label size could not be saved.',parent=self.root);return
        self.settings=next_settings;event(self.logs,'settings_saved')

    def qr_editor(self):
        from .qr_layout_ui import InlineQR
        f=self.new_view('QR Generator')
        self.inline_qr=InlineQR(self,f);self.qr_paper=self.inline_qr.stock

    def apply_designer_printer(self):
        if self.current!=DESIGNER_CATEGORY:return
        default=printer_for(self.settings,DESIGNER_CATEGORY,self.label_designer.stock.get())
        self.queue_name.set(default if default in self.installed else '')

    def label_designer_view(self):
        from .label_designer_ui import LabelDesigner
        self.label_designer=LabelDesigner(self,self.new_view(DESIGNER_CATEGORY))

    def qr_preview(self):
        self.inline_qr.draw()

    def paste_key(self,event):
        if self.current==DESIGNER_CATEGORY and event.widget.winfo_toplevel()==self.root:
            self.label_designer.paste();return 'break'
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
        for category in visible_categories(self.settings):
            button=ttk.Button(self.nav,text=category,style='Nav.TButton',command=lambda name=category:self.select(name))
            button.state(['selected' if category==self.current else '!selected'])
            self.nav_buttons.append(button)
        self.layout_navigation()
        self.root.after_idle(self.layout_navigation)

    def select(self,name):
        if self.busy:return
        visible=visible_categories(self.settings)
        if name not in visible:name=visible[0]
        try:self.category_copies[self.current]=self.copies.get()
        except tk.TclError:pass
        self.current=name
        for frame in self.views.values():frame.pack_forget()
        self.views[name].pack(fill='both',expand=True)
        default=printer_for(self.settings,name,self.label_designer.stock.get() if name==DESIGNER_CATEGORY else None);self.queue_name.set(default if default in self.installed else '')
        self.copies.set(self.category_copies[name])
        for button in self.nav_buttons:button.state(['selected' if button.cget('text')==name else '!selected'])
        self.copies_caption.configure(text='Copies each' if name=='Visitor' else 'Copies')
        self.preview_host.configure(height=360 if name==DESIGNER_CATEGORY else 300 if name=='QR Generator' else 330 if name=='Shipping Label' else 245)
        self.inline_qr.show(name=='QR Generator')
        self.label_designer.show(name==DESIGNER_CATEGORY)
        self.preview_layout()
        self.update_stock_hint();self.canvas.yview_moveto(0);self.update_preview()
        self.root.after_idle(self.workspace_resize)

    def preview_layout(self):
        if self.current==DESIGNER_CATEGORY:
            self.preview_intro.pack_forget();self.stock_hint.pack_forget();self.preview_message.pack_forget();self.preview_host.pack_configure(pady=(12,0))
        else:
            self.preview_host.pack_configure(pady=0)
            if self.current=='QR Generator':self.preview_intro.pack_forget()
            else:self.preview_intro.pack(anchor='w',pady=(3,12),before=self.preview_host)
            after=self.inline_qr.tools if self.current=='QR Generator' else self.preview_host
            self.stock_hint.pack(anchor='w',pady=(10,0),after=after);self.preview_message.pack(anchor='w',fill='x',pady=(10,0),after=self.stock_hint)

    def printer_selected(self,event_arg=None):
        category=self.current;selected=self.queue_name.get()
        if self.busy:return
        self.update_preview()
        if selected not in self.installed:return
        # Persist a separate copy so a failed write cannot claim a saved default.
        if category==DESIGNER_CATEGORY:
            stock=self.label_designer.stock.get();defaults=self.settings.get('designer_printers',{})
            if defaults.get(stock):return
            next_settings={**self.settings,'designer_printers':{**defaults,stock:selected}};caption=category+' — '+stock
        else:
            if self.settings['printers'].get(category):return
            next_settings={**self.settings,'printers':{**self.settings['printers'],category:selected}};caption=category
        try:save_settings(self.settings_file,private_defaults(next_settings))
        except (OSError,ValueError) as exc:
            event(self.logs,'settings_failed',error=exc)
            messagebox.showwarning('Printer default','Printer selected for this session, but its default could not be saved. Try Settings > Save settings.',parent=self.root)
            return
        self.settings=next_settings;event(self.logs,'settings_saved')
        self.status.configure(text='Default printer saved for '+caption+'. Change it in Settings.')

    def request_printers(self,on_result=None):
        """Enumerate installed queues without blocking the editor or startup."""
        if on_result is not None:self.printer_scan_callbacks.append(on_result)
        if self.printer_scan is not None:return
        self.status.configure(text='Checking Windows printers… You can keep editing.')
        def work():
            try:result=self.api.printers()
            except (OSError,ValueError) as exc:self.printer_scan_results.put((None,exc))
            else:self.printer_scan_results.put((result,None))
        self.printer_scan=threading.Thread(target=work,daemon=True)
        self.printer_scan.start()

    def poll_printers(self):
        try:items,error=self.printer_scan_results.get_nowait()
        except queue.Empty:return
        self.printer_scan=None;callbacks,self.printer_scan_callbacks=self.printer_scan_callbacks,[]
        self.printer_scan_error=error
        if error is None:
            self.printer_scan_ok=True
            self.installed=items
            self.settings=restore_defaults(self.settings,items,keep_missing=True)
            self.queue_box.configure(values=items)
            if self.queue_name.get() not in items:
                default=printer_for(self.settings,self.current,self.label_designer.stock.get() if self.current==DESIGNER_CATEGORY else None)
                self.queue_name.set(default if default in items else '')
            self.update_preview()
        else:
            self.printer_scan_ok=False
            self.status.configure(text='Windows could not list printers. Design and QR export still work. Click Refresh to retry.')
            try:event(self.logs,'print_failed',error=error)
            except (ValueError,OSError):pass
        for callback in callbacks:
            try:callback(items,error)
            except tk.TclError:pass  # The picker or Settings may have closed meanwhile.

    def refresh(self):
        self.request_printers()

    def properties(self):
        if self.busy:return
        try:self.printer.properties(self.queue_name.get(),self.root.winfo_id())
        except (ValueError,OSError):messagebox.showerror('Print setup','Choose an available installed queue and review its paper properties.',parent=self.root)

    def make_images(self,all_visitors=False):
        c=self.current
        def fitted(image):return render.stock_label(self.api,image,c,stock_name(self.settings,c))
        if c==DESIGNER_CATEGORY:return [self.label_designer.image()]
        if c=='Student Device':
            if self.problem:raise InputError(self.problem)
            return [fitted(render.device(self.api,c,self.student_model().label()))]
        if c=='Docu Cam':return [fitted(render.device(self.api,c,(self.serial.get().strip(),self.location.get().strip())))]
        if c=='Visitor':
            values=[v.get().strip() for _,v,_ in self.visitor_rows]
            if not any(values):raise InputError('Enter a visitor name.')
            names=[v for v in values if v] if all_visitors else [values[min(self.visitor_selected,len(values)-1)] or next(v for v in values if v)]
            return [fitted(render.brother(self.api,c,n,self.logo)) for n in names]
        if c=='Mailing Address':
            if self.mailing_batch.active():return [fitted(render.family(self.api,self.mailing_batch.preview_text()))]
            if self.address_problem:raise InputError(self.address_problem)
            return [fitted(render.brother(self.api,c,self.address_text.get('1.0','end-1c'),self.logo))]
        if c=='QR Generator':
            return [self.inline_qr.image()]
        if not self.shipping:raise InputError('Paste a shipping screenshot.')
        return [self.shipping]

    def update_stock_hint(self):
        text=self.paper.get()
        if self.current in ('Student Device','Docu Cam','Visitor','Mailing Address'):
            name=stock_name(self.settings,self.current);dpi=203 if self.current in ('Student Device','Docu Cam') else 300
            text=name.replace(' x ',' × ')+f'  ·  {dpi} dpi'
        if self.current==DESIGNER_CATEGORY:
            from .label_designer import STOCKS
            value=self.label_designer.stock.get();text=value.replace(' x ',' × ')+f'  ·  {STOCKS[value][1]} dpi'
        if self.current=='QR Generator':text=self.qr_paper.get()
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
        elif self.current=='Mailing Address' and self.mailing_batch.active():issues.extend(self.mailing_batch.issues())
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
        if self.current=='QR Generator':self.qr_preview();self.offer_printer_selection();return
        try:
            self.preview=self.make_images()[0];self.display_preview()
            available=self.queue_name.get() in self.installed
            self.status.configure(text='Ready to print.' if available else 'Preview ready. Choose an installed printer below.')
            self.preview_message.configure(text='Review the name and replacement device before printing.' if self.current=='Student Device' else 'Preview ready. Check the selected printer and paper.')
            self.print_button.configure(state='normal' if available else 'disabled')
            if self.current=='Mailing Address' and self.mailing_batch.active():
                issues=self.mailing_batch.issues();count=sum(r.include for r in self.mailing_batch.records)
                self.preview_message.configure(text=' '.join(issues) if issues else f'{count} mailing labels included. Use Previous/Next to review; Print sends the entire included batch.')
                if issues:self.print_button.configure(state='disabled');self.status.configure(text='Correct or exclude incomplete batch rows before printing.')
        except (ValueError,OSError) as error:
            self.preview=None;self.photo=None;self.preview_label.configure(image='',text='Your label will appear here')
            if self.current==DESIGNER_CATEGORY:self.label_designer.draw(None)
            self.preview_message.configure(text=str(error) if isinstance(error,ValueError) else 'The label could not be rendered.')
            issues=self.required_issues()
            self.preview_message.configure(text='Please review:\n'+'\n'.join('• '+v for v in issues) if issues else self.preview_message.cget('text'))
            self.status.configure(text='Missing or invalid information. Select Check required info.' if self.current==DESIGNER_CATEGORY else 'Missing or invalid information. See the preview checklist or select Check required info.');self.print_button.configure(state='disabled')
            if self.current=='Mailing Address' and self.mailing_batch.active() and self.mailing_batch.records and not self.mailing_batch.records[self.mailing_batch.selected].include:
                issues=self.mailing_batch.issues();available=self.queue_name.get() in self.installed
                self.preview_message.configure(text='This row is excluded. '+(' '.join(issues) if issues else 'The included labels are ready to print.'))
                self.print_button.configure(state='normal' if available and not issues else 'disabled')
                self.status.configure(text='Excluded row selected. Review or print the included labels.')

        self.offer_printer_selection()

    def offer_printer_selection(self):
        if self.queue_name.get() in self.installed:
            self.print_button.configure(text='Print labels');return
        issues=[issue for issue in self.required_issues() if issue!='Select an installed Windows printer.']
        if not issues:
            self.print_button.configure(text='Select printer…',state='normal')
            self.preview_message.configure(text='Select a Windows printer to continue. Click Select printer… below to open the printer picker.')
            self.status.configure(text='Label ready. Select a printer before printing.')
        else:self.print_button.configure(text='Print labels',state='disabled')

    def choose_printer(self):
        if self.busy:return
        dialog=tk.Toplevel(self.root);dialog.title('Select a printer');dialog.geometry('650x260');dialog.transient(self.root);dialog.grab_set()
        body=ttk.Frame(dialog,padding=18);body.pack(fill='both',expand=True)
        ttk.Label(body,text='Choose an installed Windows printer',font=('Segoe UI',13,'bold')).pack(anchor='w')
        selected=tk.StringVar();info=tk.StringVar();box=ttk.Combobox(body,textvariable=selected,state='readonly',width=60);box.pack(fill='x',pady=14)
        ttk.Label(body,textvariable=info,wraplength=600).pack(anchor='w')
        actions=ttk.Frame(body);actions.pack(fill='x',pady=15)
        def populate(items,error):
            if not dialog.winfo_exists():return
            if error is not None:info.set('Windows could not list printers. Check Windows printer settings and retry.');return
            box.configure(values=self.installed)
            default=printer_for(self.settings,self.current,self.label_designer.stock.get() if self.current==DESIGNER_CATEGORY else None)
            if selected.get() not in self.installed:selected.set(default if default in self.installed else '')
            info.set('Choose a printer, then select Use printer. Nothing prints until you press Print labels.' if self.installed else 'No installed printer queues were found. Install your printer in Windows, then click Refresh.')
        def refresh():
            info.set('Checking Windows printers…')
            self.request_printers(populate)
        def apply():
            if selected.get() not in self.installed:info.set('Select an available printer first.');return
            self.queue_name.set(selected.get());self.printer_selected();dialog.destroy()
        ttk.Button(actions,text='Refresh',command=refresh).pack(side='left');ttk.Button(actions,text='Use printer',command=apply).pack(side='right');ttk.Button(actions,text='Cancel',command=dialog.destroy).pack(side='right',padx=8)
        refresh()

    def display_preview(self):
        if self.current=='QR Generator':
            if hasattr(self,'inline_qr'):self.inline_qr.draw()
            return
        if self.current==DESIGNER_CATEGORY:
            self.label_designer.draw(self.preview);return
        if not self.preview:return
        try:
            w=max(100,min(650,self.preview_label.winfo_width()-16));h=max(80,self.preview_host.winfo_height()-40)
            p=scaled(self.api,self.preview,w,h);self.photo=tk.PhotoImage(data=p.ppm(),format='PPM');self.preview_label.configure(image=self.photo,text='')
        except (OSError,ValueError,tk.TclError):self.preview_label.configure(image='',text='Preview could not be displayed.')

    def print_labels(self):
        if self.busy:return
        if self.queue_name.get() not in self.installed:self.choose_printer();return
        if self.required_issues():self.check_required();return
        try:
            count=self.copies.get();name=self.queue_name.get()
            if not 1<=count<=100:raise InputError('Choose 1 to 100 copies.')
            category=self.current;batch_texts=();batch_rows=()
            selected_stock=stock_name(self.settings,category)
            if category=='Mailing Address' and self.mailing_batch.active():
                batch_texts=tuple(self.mailing_batch.texts());batch_rows=tuple(r.row for r in self.mailing_batch.records if r.include)
            elif category=='Visitor':
                entries=[(i,v.get().strip()) for i,(_,v,_) in enumerate(self.visitor_rows,1)]
                batch_rows=tuple(i for i,v in entries if v);batch_texts=tuple(v for _,v in entries if v)
            if batch_texts:
                total=len(batch_texts)*count
                if total>2000:raise InputError('A print job may contain at most 2,000 labels. Use fewer rows or copies.')
                if total>1 and not messagebox.askyesno(f'Print {category.lower()} batch',
                        f'Print {total} labels ({len(batch_texts)} entries, {count} copies each)?\n\nPrinter: {name}\nStock: {selected_stock}',
                        parent=self.root):return
                images=None
            else:images=self.make_images()
            paper=PAPER_SIZES[selected_stock] if category in ('Student Device','Docu Cam','Visitor','Mailing Address',DESIGNER_CATEGORY) else PAPER_SIZES[self.paper.get()]
            if category==DESIGNER_CATEGORY:paper=PAPER_SIZES[self.label_designer.stock.get()]
            if category=='QR Generator':paper=qr.STOCKS[self.qr_paper.get()][0]
            inventory=None
            if category=='Docu Cam':
                path=data_path('PrintLogs/DocuCam.jsonl');path.parent.mkdir(parents=True,exist_ok=True)
                with local(path).open('a',encoding='utf-8'):pass
                inventory=(path,self.serial.get().strip(),'',count,'')
            self.busy=True;self.mailing_batch.set_busy(True);self.print_button.configure(state='disabled');self.status.configure(text='Submitting to Windows. Do not retry until the queue/output is checked.')
            def work():
                try:
                    self.printer.submission_started=False;self.printer.debug={}
                    if name not in self.api.printers():
                        self.results.put(('not_sent','The selected printer is no longer available. Click Refresh.'));return
                    job_images=images
                    if batch_texts:
                        def image_for(text):
                            image=render.family(self.api,text) if category=='Mailing Address' else render.brother(self.api,category,text,self.logo)
                            return render.stock_label(self.api,image,category,selected_stock)
                        # Preflight every layout without retaining all bitmaps in memory.
                        for row,text in zip(batch_rows,batch_texts):
                            try:image_for(text)
                            except (ValueError,OSError) as exc:
                                event(self.logs,'print_failed',error=exc);self.results.put(('not_sent',f'Source row {row} could not fit or render. Edit or exclude it, then retry.'));return
                        job_images=render.ImageSequence(batch_texts,image_for)
                    self.printer.submit(name,job_images,count,paper)
                    log_failed=False
                    if inventory:
                        try:inventory_append(*inventory)
                        except (OSError,ValueError) as e:log_failed=True;event(self.logs,'inventory_failed',error=e)
                    event(self.logs,'print_debug',metrics=self.printer.debug)
                    event(self.logs,'print_submitted');self.results.put(('printed',log_failed))
                except Exception as e:
                    event(self.logs,'print_debug',metrics=self.printer.debug)
                    event(self.logs,'print_failed',error=e)
                    self.results.put(('failed' if self.printer.submission_started else 'not_sent',self.printer.failure_text()))
            threading.Thread(target=work,daemon=False).start()
        except (ValueError,OSError,tk.TclError) as e:messagebox.showwarning('Print labels',str(e) if isinstance(e,ValueError) else 'Print preflight failed. No label was submitted.',parent=self.root)

    def poll(self):
        if getattr(self,'printer_scan_results',None) is not None:self.poll_printers()
        self.mailing_batch.poll()
        self.inline_qr.poll()
        if self.today!=date.today() and not self.busy:
            self.today=date.today()
            if self.current=='Visitor':self.update_preview()
        if self.api.WaitForSingleObject(self.close_event,0)==0:self.pending_close=True
        try:
            result,value=self.results.get_nowait();self.busy=False;self.update_preview()
            if result=='printed':self.status.configure(text='Submitted. Inputs retained. Check physical output.' if not value else 'Job submitted, but inventory logging failed. Do not reprint to fix the log.')
            elif result=='not_sent':self.status.configure(text='No job was submitted. '+str(value or 'Check Print setup.'));messagebox.showerror('Print labels',self.status.cget('text'),parent=self.root)
            else:self.status.configure(text='Submission failed or is uncertain. Check the queue/output before retrying. '+str(value or ''));messagebox.showerror('Print labels',self.status.cget('text'),parent=self.root)
        except queue.Empty:pass
        self.mailing_batch.set_busy(self.busy)
        if self.pending_close and not self.busy and not self.publisher_busy():self.close();return
        self.root.after(200,self.poll)

    def has_unsaved_labels(self):
        # Only inspect in-memory controls; never serialize this data for updates.
        if self.shipping is not None or self.mailing_batch.active():return True
        if any(v.get().strip() for v in (*self.student_fields.values(), self.serial,self.location)):return True
        if any(v.get().strip() for _,v,_ in self.visitor_rows):return True
        if any(w.get('1.0','end-1c').strip() for w in (self.address_text,self.address_raw)):return True
        if any(fields[k].get().strip() for fields in self.inline_qr.inputs for k in ('url','text','ssid','password','title')):return True
        if self.inline_qr.history:return True
        editor=self.label_designer
        if getattr(editor,'editor_pending',False) or editor.doc.items and getattr(editor,'saved_design',None)!=(editor.doc.stock,tuple(editor.doc.items)):
            return True
        item=editor.doc.current()
        return bool(item and item.kind=='text' and editor.text.get('1.0','end-1c')!=item.text)

    def publisher_busy(self):
        panel=getattr(self,'publisher_panel',None)
        return panel is not None and panel.busy is True

    def close(self):
        if self.publisher_busy():
            messagebox.showinfo('Publisher','Wait for Publisher to finish before closing Label Suite.',parent=self.root)
            return
        if self.busy:self.pending_close=True;self.status.configure(text='Waiting for the current print submission before closing.');return
        if hasattr(self,'update_cancel'):self.update_cancel.set()
        self.api.CloseHandle(self.close_event);self.close_event=None;self.root.destroy()

    def show_inventory(self):
        dialog=tk.Toplevel(self.root);dialog.title('Docu Cam inventory — local data');dialog.geometry('900x500')
        columns=('time','serial','copies');view=ttk.Treeview(dialog,columns=columns,show='headings')
        for c in columns:view.heading(c,text=c.title());view.column(c,width=150)
        view.pack(fill='both',expand=True)
        path=data_path('PrintLogs/DocuCam.jsonl')
        if path.exists():
            # Bounded tail without loading an unbounded inventory file into memory.
            from collections import deque
            from .security import jsonl_tail
            for o in deque(jsonl_tail(path),maxlen=1000):
                try:view.insert('', 'end',values=[o.get(c,'') for c in columns])
                except (ValueError,TypeError):continue
        ttk.Label(dialog,text='Latest 1,000 records. This is operational inventory, not a support export. Legacy CSV files are retained separately.',wraplength=800).pack(pady=10)

    def show_print_debug(self,owner):
        from .windows import PRINT_STAGES,PRINT_REASONS
        import tempfile
        d=tk.Toplevel(owner);d.title('Print debug log');d.geometry('820x580');d.minsize(540,350);d.transient(owner);d.grab_set()
        frame=ttk.Frame(d,padding=12);frame.pack(fill='both',expand=True)
        scroll=AutoScrollbar(frame);scroll.pack(side='right',fill='y')
        text=tk.Text(frame,wrap='word',font=('Consolas',10),yscrollcommand=scroll.set);text.pack(fill='both',expand=True);scroll.configure(command=text.yview)
        def refresh():
            try:
                with tempfile.TemporaryDirectory(prefix='label-debug-') as folder:
                    path=Path(folder)/'report.json';export_diagnostics(self.logs,path);records=json.loads(path.read_text())
                lines=['Print diagnostics — no queue names, IP addresses, label text or credentials.\n']
                for record in records[-200:]:
                    if record.get('event') not in ('print_debug','print_failed','print_submitted'):continue
                    lines.append(record['time']+' '+record['event'])
                    metrics=record.get('metrics',{})
                    if metrics:
                        lines.append('Stage: '+PRINT_STAGES.get(metrics.get('stage'), 'Unknown')+'; '+PRINT_REASONS.get(metrics.get('code'),'Unknown'))
                        lines.append(json.dumps(metrics,sort_keys=True))
                text.configure(state='normal');text.delete('1.0','end');text.insert('1.0','\n'.join(lines));text.configure(state='disabled');text.see('end')
            except (OSError,ValueError):messagebox.showwarning('Debug log','Debug records could not be loaded.',parent=d)
        def close():d.destroy();owner.grab_set()
        bar=ttk.Frame(d,padding=10);bar.pack(fill='x');ttk.Button(bar,text='Refresh',command=refresh).pack(side='left');ttk.Button(bar,text='Close',command=close).pack(side='right')
        d.protocol('WM_DELETE_WINDOW',close);refresh()

    def show_faq(self,owner):
        from .help_content import FAQ
        d=tk.Toplevel(owner);d.title('Label Suite FAQ');d.geometry('720x540');d.minsize(500,350);d.transient(owner);d.grab_set()
        frame=ttk.Frame(d,padding=16);frame.pack(fill='both',expand=True)
        scroll=AutoScrollbar(frame);scroll.pack(side='right',fill='y')
        text=tk.Text(frame,wrap='word',font=('Segoe UI',11),padx=12,pady=12,yscrollcommand=scroll.set)
        text.pack(fill='both',expand=True);scroll.configure(command=text.yview)
        text.insert('1.0',FAQ);text.configure(state='disabled')
        def close():
            d.destroy();owner.grab_set()
        ttk.Button(d,text='Close',command=close).pack(pady=10);d.protocol('WM_DELETE_WINDOW',close)

    def open_settings(self):
        if self.busy:return
        d=tk.Toplevel(self.root);d.title('Label Suite Settings');d.geometry('980x700');d.minsize(680,500);d.transient(self.root);d.grab_set()
        sections=ttk.Frame(d);sections.pack(fill='x',padx=12,pady=(12,0));section_buttons=[];update_panel=None;update_tab=None
        notebook=ttk.Notebook(d,style='Pages.TNotebook');notebook.pack(fill='both',expand=True,padx=12,pady=(8,0))
        publisher_tab=None
        def refresh_sections(event=None):
            if self.publisher_panel is not None and notebook.select()!=str(publisher_tab):
                self.publisher_panel.password.set('')
            for tab,button in section_buttons:button.state(['selected' if notebook.select()==str(tab) else '!selected'])
            if update_panel is not None:
                if notebook.select()==str(update_tab):update_panel.on_open()
                else:update_panel.visible=False
        def section_resize(event=None):
            columns=len(section_buttons) if sections.winfo_width()>=900 else 2
            if len(section_buttons)==5 and columns==2:columns=3
            for i,(_,button) in enumerate(section_buttons):button.grid(row=i//columns,column=i%columns,sticky='ew',padx=3,pady=3)
            for i in range(5):sections.columnconfigure(i,weight=1 if i<columns else 0,minsize=0)
        notebook.bind('<<NotebookTabChanged>>',refresh_sections);sections.bind('<Configure>',section_resize)
        def select_section(tab):
            if update_panel is not None and tab==update_tab and notebook.select()==str(tab):update_panel.on_open(force=True)
            else:notebook.select(tab)
        def page(title):
            tab=ttk.Frame(notebook);notebook.add(tab,text=title)
            button=ttk.Button(sections,text=title,style='Nav.TButton',command=lambda:select_section(tab));section_buttons.append((tab,button));section_resize();refresh_sections()
            canvas=tk.Canvas(tab,bg=BG,highlightthickness=0)
            scroll=AutoScrollbar(tab,orient='vertical',command=canvas.yview)
            scroll.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True)
            canvas.configure(yscrollcommand=scroll.set)
            body=ttk.Frame(canvas,padding=16);item=canvas.create_window(0,0,anchor='nw',window=body)
            body.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
            canvas.bind('<Configure>',lambda e:canvas.itemconfigure(item,width=e.width))
            def wheel(e):
                canvas.yview_scroll(-1 if e.delta>0 else 1,'units');return 'break'
            canvas.bind('<MouseWheel>',wheel);body.bind('<MouseWheel>',wheel)
            return body
        categories=page('Categories & printers');kit_page=page('Printer Kit');update_page=page('Updates');update_tab=section_buttons[-1][0]
        from .components import publisher_in_settings
        if publisher_in_settings(self.package):
            publisher_page=page('Publisher')
            publisher_tab=section_buttons[-1][0]
            try:
                from .security import tree
                tree(self.package/'Maintainer'/'publisher_app')
                from Maintainer.publisher_app.ui import Publisher
                self.publisher_panel=Publisher(d,parent=publisher_page,suite=self)
            except (ImportError,OSError,ValueError):
                ttk.Label(publisher_page,text='Publisher could not load. Repair the Maintainer Publisher component.',wraplength=480).pack(anchor='w')
        support=page('Help & diagnostics')
        def allow_close():
            if not self.publisher_busy():return True
            messagebox.showinfo('Publisher','Wait for Publisher to finish before leaving Settings.',parent=d)
            return False
        def cancel_settings():
            if allow_close():d.destroy()
        d.protocol('WM_DELETE_WINDOW',cancel_settings)
        left=ttk.LabelFrame(categories,text='Categories & printers',padding=10);left.pack(fill='both',expand=True)
        from .category_ui import CategoryList
        category_list=CategoryList(left,self.settings,d,printers=self.installed)
        def save():
            if not allow_close():return
            categories=category_list.snapshot()
            if not any(categories['enabled'].values()):
                messagebox.showwarning('Enabled categories','Keep at least one category enabled. Settings were not changed.',parent=d);return
            next_settings={**self.settings,'order':categories['order'],'printers':categories['printers'],'stocks':categories['stocks'],'designer_printers':categories['designer_printers']}
            next_settings['enabled']=categories['enabled']
            if not self.printer_scan_ok:
                for key in ('printers','designer_printers'):
                    next_settings[key]={**next_settings[key],**{name:value for name,value in self.settings.get(key,{}).items()
                                                                if value and not next_settings[key].get(name)}}
            try:save_settings(self.settings_file,private_defaults(next_settings))
            except (OSError,ValueError) as e:event(self.logs,'settings_failed',error=e);messagebox.showerror('Settings','Settings were not changed. Check local write access.',parent=d);return
            self.settings=next_settings;event(self.logs,'settings_saved')
            self.paper.set(categories['stocks']['Shipping Label'])
            self.label_designer.stock.set(categories['stocks'][DESIGNER_CATEGORY])
            if self.qr_paper.get()!=categories['stocks']['QR Generator']:
                self.qr_paper.set(categories['stocks']['QR Generator']);self.inline_qr.reset()
            self.rebuild_navigation();d.destroy();self.select(self.current)
        actions=ttk.Frame(d,padding=(12,10));actions.pack(side='bottom',fill='x')
        ttk.Button(actions,text='Save settings',style='Primary.TButton',command=save).pack(side='left');ttk.Button(actions,text='Cancel',command=cancel_settings).pack(side='right')
        def reload_printers():
            def refreshed(items,error):
                if not d.winfo_exists():return
                if error is not None:messagebox.showwarning('Printers','Installed printer queues could not be refreshed.',parent=d)
                else:category_list.refresh_printers(items)
            self.request_printers(refreshed)
        from .printer_settings import printer_panel
        printer_panel(kit_page,d,self.package,reload_printers,self)
        from .update_ui import UpdatePanel
        update_panel=UpdatePanel(self,update_page)
        ttk.Button(support,text='View print debug log',command=lambda:self.show_print_debug(d)).pack(fill='x',pady=4)
        ttk.Button(support,text='FAQ / Printer help',command=lambda:self.show_faq(d)).pack(fill='x',pady=4)
        ttk.Button(left,text='Refresh printers',command=reload_printers).pack(fill='x',pady=4)
        def export():
            target=simpledialog.askstring('Export safe diagnostics','Full local path for the JSON support report. Inventory and pasted label contents are excluded.',parent=d)
            if target:
                try:export_diagnostics(self.logs,local(target));messagebox.showinfo('Diagnostics','Redacted diagnostic events exported.',parent=d)
                except (OSError,ValueError):messagebox.showerror('Diagnostics','Use a writable local file path.',parent=d)
        ttk.Button(support,text='Export redacted diagnostics…',command=export).pack(fill='x',pady=4)
        def remove():
            if not allow_close():return
            runtime=local(Path(sys.executable).with_name('pythonw.exe'));script=local(self.package/'uninstall.pyw')
            if not runtime.is_file():messagebox.showerror('Uninstall','Use the installed application to uninstall.',parent=d);return
            subprocess.Popen([str(runtime),'-I','-B',str(script)],cwd=str(self.package),creationflags=subprocess.CREATE_NO_WINDOW,close_fds=True);d.destroy()
        ttk.Button(support,text='Uninstall Label Suite…',command=remove).pack(fill='x',pady=4)
        ttk.Label(support,text=f'Version {VERSION}. Diagnostics include event codes and numeric print measurements. Network printer queues are allowed; network file paths are blocked.',wraplength=390).pack(anchor='w',pady=8)


def main(package):
    from .components import installed_components
    if (Path(package)/'COMPONENTS.json').is_file() and not installed_components(package)['suite']:
        owner=tk.Tk();owner.withdraw();messagebox.showinfo('Label Suite','Enable Label Suite using the installer to create its application shortcut.',parent=owner);owner.destroy();return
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
