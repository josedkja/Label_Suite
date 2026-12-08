"""In-memory family-address batch UI. No source data is persisted to diagnostics."""
from .ui_helpers import AutoScrollbar
import queue
import threading
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from . import mail_import

class MailingBatch:
    def __init__(self,suite,parent,notebook):
        self.suite=suite;self.parent=parent;self.notebook=notebook;self.records=[];self.selected=0;self.loading=False;self.sync=False;self.results=queue.Queue();self.source=None;self.mapping=None
        actions=ttk.Frame(parent);actions.pack(fill='x',pady=(8,10))
        self.import_button=ttk.Button(actions,text='Import CSV / Excel…',command=self.import_file);self.import_button.pack(side='left')
        self.mapping_button=ttk.Button(actions,text='Match columns…',command=self.column_options,state='disabled');self.mapping_button.pack(side='left',padx=6)
        self.clear_button=ttk.Button(actions,text='Clear batch',command=self.clear);self.clear_button.pack(side='right')
        self.status=tk.StringVar(value='Import a local CSV or .xlsx workbook. Candidate last names and Home address are detected automatically.')
        ttk.Label(parent,textvariable=self.status,wraplength=500).pack(anchor='w',pady=(0,8))
        holder=ttk.Frame(parent);holder.pack(fill='x');holder.columnconfigure(0,weight=1)
        self.style=ttk.Style(parent);self.style.map('Mailing.Treeview',background=[('selected','#e5edf5')])
        self.view=ttk.Treeview(holder,style='Mailing.Treeview',columns=('include','first','family','address','status'),show='headings',height=6,selectmode='browse')
        for key,title,width in [('include','Print',45),('first','First name',90),('family','Family Name',110),('address','Address',270),('status','Status',90)]:self.view.heading(key,text=title);self.view.column(key,width=width,minwidth=40,stretch=key=='address')
        self.view.grid(row=0,column=0,sticky='ew');scroll=AutoScrollbar(holder,command=self.view.yview);scroll.grid(row=0,column=1,sticky='ns');self.view.configure(yscrollcommand=scroll.set)
        horizontal=AutoScrollbar(holder,orient='horizontal',command=self.view.xview);horizontal.grid(row=1,column=0,sticky='ew');self.view.configure(xscrollcommand=horizontal.set)
        self.view.tag_configure('needs',foreground='#9a5800');self.view.tag_configure('ready',foreground='#176b35');self.view.tag_configure('excluded',foreground='#b42318')
        self.view.bind('<<TreeviewSelect>>',self.select_row)
        edits=ttk.Frame(parent);edits.pack(fill='x',pady=10)
        ttk.Button(edits,text='Previous',command=lambda:self.move(-1)).pack(side='left',padx=(0,6));ttk.Button(edits,text='Next',command=lambda:self.move(1)).pack(side='left')
        self.included=tk.BooleanVar(value=True);self.include_box=ttk.Checkbutton(edits,text='Include this label',variable=self.included,command=self.toggle);self.include_box.pack(side='right')
        card=ttk.LabelFrame(parent,text='Selected label',padding=10);card.pack(fill='x')
        self.fields={};self.entries=[]
        for key,label in [('last_name','Family Name'),('address','Address'),('line2','Line 2 (optional)')]:
            row=ttk.Frame(card);row.pack(fill='x',pady=3);ttk.Label(row,text=label,width=17).pack(side='left')
            variable=tk.StringVar();entry=ttk.Entry(row,textvariable=variable,width=1);entry.pack(side='left',fill='x',expand=True);self.fields[key]=variable;self.entries.append(entry)
            variable.trace_add('write',lambda *args:self.edited())
        postal=ttk.Frame(card);postal.pack(fill='x',pady=(8,0));postal.columnconfigure(0,weight=3);postal.columnconfigure(1,weight=1);postal.columnconfigure(2,weight=2)
        for col,(key,label) in enumerate([('city','City'),('state','State'),('zip','ZIP code')]):
            frame=ttk.Frame(postal);frame.grid(row=0,column=col,sticky='ew',padx=(0,8) if col<2 else 0)
            ttk.Label(frame,text=label).pack(anchor='w');variable=tk.StringVar();entry=ttk.Entry(frame,textvariable=variable,width=1);entry.pack(fill='x',pady=(3,0));self.fields[key]=variable;self.entries.append(entry)
            variable.trace_add('write',lambda *args:self.edited())
        notebook.bind('<<NotebookTabChanged>>',lambda e:self.changed())
    def set_busy(self,busy):
        for widget in (*self.entries,self.include_box,self.clear_button):widget.configure(state='disabled' if busy else 'normal')
        self.import_button.configure(state='disabled' if busy or self.loading else 'normal')
        self.mapping_button.configure(state='disabled' if busy or self.loading or not self.source else 'normal')
    def column_options(self):
        if self.loading or self.suite.busy:return
        if not self.source:
            messagebox.showinfo('Match columns','Import a CSV or Excel address file first.',parent=self.suite.root);return
        self.mapping_dialog(*self.source,manual=True)
    def active(self):return self.notebook.select()==str(self.parent)
    def changed(self):
        if self.suite.current=='Mailing Address':self.suite.update_preview()
    def import_file(self,manual=False):
        if self.loading or self.suite.busy:return
        path=filedialog.askopenfilename(parent=self.suite.root,title='Import mailing addresses',filetypes=[('CSV or Excel','*.csv *.xlsx'),('CSV','*.csv'),('Excel workbook','*.xlsx')])
        if not path:return
        self.loading=True;self.import_button.configure(state='disabled');self.status.set('Reading local address file…');self.changed()
        def work():
            try:
                if path.lower().endswith('.xlsx'):
                    book=mail_import.Workbook(path)
                    try:
                        sheets=tuple(book.sheets)
                        if len(sheets)>1:self.results.put(('sheets',(path,sheets,manual)));return
                        table=book.read(sheets[0])
                    finally:book.close()
                else:sheets=();table=mail_import.read_csv(path)
                self.results.put(('loaded',(path,sheets,table,manual)))
            except Exception as exc:self.results.put(('error',str(exc) if isinstance(exc,mail_import.ImportError) else 'Import failed. Check that the file is local, readable, and a supported CSV or .xlsx.'))
        threading.Thread(target=work,daemon=False).start()
    def poll(self):
        try:kind,value=self.results.get_nowait()
        except queue.Empty:return
        self.loading=False;self.import_button.configure(state='normal')
        if kind=='sheets':self.choose_sheet(*value)
        elif kind=='loaded':self.mapping_dialog(*value)
        else:self.status.set(value);messagebox.showwarning('Mailing import',value,parent=self.suite.root);self.changed()
    def choose_sheet(self,path,sheets,manual):
        d=tk.Toplevel(self.suite.root);d.title('Select worksheet');d.transient(self.suite.root);d.grab_set()
        body=ttk.Frame(d,padding=16);body.pack(fill='both',expand=True)
        ttk.Label(body,text='Worksheet').pack(anchor='w');selected=tk.StringVar(value=sheets[0])
        ttk.Combobox(body,textvariable=selected,values=sheets,state='readonly',width=40).pack(fill='x',pady=10)
        def cancel():d.destroy();self.summary();self.changed()
        def apply():
            choice=selected.get()
            if choice not in sheets:return
            d.destroy();self.loading=True;self.import_button.configure(state='disabled');self.changed()
            def work():
                try:self.results.put(('loaded',(path,(choice,)+tuple(s for s in sheets if s!=choice),mail_import.read(path,choice),manual)))
                except Exception as exc:self.results.put(('error',str(exc) if isinstance(exc,mail_import.ImportError) else 'Worksheet could not be imported.'))
            threading.Thread(target=work,daemon=False).start()
        row=ttk.Frame(body);row.pack(fill='x');ttk.Button(row,text='Import',command=apply).pack(side='left');ttk.Button(row,text='Cancel',command=cancel).pack(side='right');d.protocol('WM_DELETE_WINDOW',cancel)

    def accept_records(self,records):
        self.records=records;self.selected=0;self.refresh()
        if records:self.view.selection_set('0');self.view.focus('0');self.show_selected()
        self.changed()

    def mapping_dialog(self,path,sheets,table,manual=False):
        if not manual:
            mapping=mail_import.guess_mapping(table.headers)
            if mapping['last_name'] and mapping['address']:
                try:records=mail_import.labels(table,mapping)
                except ValueError:records=None
                if records is not None:
                    if self.records and not messagebox.askyesno('Replace batch','Replace the current imported batch? Unsaved edits will be discarded.',parent=self.suite.root):self.summary();self.changed();return
                    self.accept_records(records)
                    self.source=(path,sheets,table);self.mapping=dict(mapping);self.mapping_button.configure(state='normal')
                    extra=' Formula cells were ignored; review missing information.' if table.warnings else ''
                    self.status.set(self.status.get()+' Columns matched automatically.'+extra)
                    return
        d=tk.Toplevel(self.suite.root);d.title('Match mailing columns');d.geometry(f'680x{min(740,self.suite.root.winfo_screenheight()-100)}');d.minsize(540,580);d.transient(self.suite.root);d.grab_set()
        box=ttk.Frame(d,padding=16);box.pack(fill='both',expand=True)
        ttk.Label(box,text='Match the address columns',font=('Segoe UI',14,'bold')).pack(anchor='w')
        ttk.Label(box,text='Use the candidate’s surname for The … Family. A multiline Home address is split automatically. Empty Line 2 is omitted.',wraplength=620).pack(anchor='w',pady=8)
        selected_sheet=tk.StringVar(value=sheets[0] if sheets else '')
        if len(sheets)>1:
            ttk.Label(box,text='Worksheet (load another sheet before matching)').pack(anchor='w')
            sheetbox=ttk.Combobox(box,textvariable=selected_sheet,values=sheets,state='readonly');sheetbox.pack(fill='x',pady=5)
            def change_sheet(e=None):
                choice=selected_sheet.get();d.destroy();self.loading=True;self.import_button.configure(state='disabled');self.status.set('Reading selected worksheet…');self.changed()
                def work():
                    try:self.results.put(('loaded',(path,(choice,)+tuple(s for s in sheets if s!=choice),mail_import.read(path,choice),True)))
                    except Exception:self.results.put(('error','Worksheet could not be imported. Check its data and import limits.'))
                threading.Thread(target=work,daemon=False).start()
            sheetbox.bind('<<ComboboxSelected>>',change_sheet)
        mapping=self.mapping if self.source and self.source[2] is table and self.mapping else mail_import.guess_mapping(table.headers);variables={}
        for key,label in [('last_name','Last name / Candidate summary'),('address','Address / Home address'),('line2','Line 2 (optional)'),('city','City (optional for combined address)'),('state','State (optional for combined address)'),('zip','ZIP code (optional for combined address)')]:
            ttk.Label(box,text=label).pack(anchor='w');variable=tk.StringVar(value=mapping[key]);variables[key]=variable
            ttk.Combobox(box,textvariable=variable,values=['']+list(table.headers),state='readonly').pack(fill='x',pady=(3,6))
        full_name=tk.BooleanVar(value=mapping['full_name']);ttk.Checkbutton(box,text='Name column contains a full candidate name — infer the last name',variable=full_name).pack(anchor='w',pady=8)
        if table.warnings:ttk.Label(box,text='Formula cells were ignored. Required fields from formulas must be replaced with values.',wraplength=620).pack(anchor='w',pady=6)
        def apply():
            if not variables['last_name'].get() or not variables['address'].get():messagebox.showwarning('Column mapping','Select a name column and an address column.',parent=d);return
            if self.records and not messagebox.askyesno('Replace batch','Replace the current imported batch? Unsaved edits will be discarded.',parent=d):return
            selected={key:value.get() for key,value in variables.items()};selected['full_name']=full_name.get()
            try:records=mail_import.labels(table,selected)
            except ValueError:messagebox.showwarning('Column mapping','Rows could not be mapped. Review the selected columns.',parent=d);return
            d.destroy();self.accept_records(records);self.source=(path,sheets,table);self.mapping=dict(selected);self.mapping_button.configure(state='normal')
        def cancel():d.destroy();self.summary();self.changed()
        d.protocol('WM_DELETE_WINDOW',cancel)
        bar=ttk.Frame(box);bar.pack(fill='x',pady=12);ttk.Button(bar,text='Create labels',command=apply).pack(side='left');ttk.Button(bar,text='Cancel',command=cancel).pack(side='right')
    def refresh(self):
        for item in self.view.get_children():self.view.delete(item)
        for index,record in enumerate(self.records):self.view.insert('', 'end',iid=str(index),values=self.row_values(record),tags=self.row_tags(record))
        self.summary()
    def row_tags(self,record):return ('excluded' if not record.include else 'needs' if record.issues() else 'ready',)
    def row_color(self,record):
        self.style.map('Mailing.Treeview',foreground=[('selected','#b42318' if not record.include else '#9a5800' if record.issues() else '#176b35')])
    def row_values(self,record):
        address=', '.join(v.strip() for v in (record.address,record.line2,record.city,record.state+' '+record.zip) if v.strip())
        return ('Yes' if record.include else 'No',record.first_name or '—',record.last_name,address,'Excluded' if not record.include else 'Needs info' if record.issues() else 'Ready')
    def summary(self):
        included=[r for r in self.records if r.include];bad=sum(bool(r.issues()) for r in included)
        self.status.set(f'{len(self.records)} labels • {len(included)} included • '+(f'{bad} need correction' if bad else 'Ready'))
    def select_row(self,e=None):
        selected=self.view.selection()
        if selected:self.selected=int(selected[0]);self.show_selected();self.changed()
    def show_selected(self):
        if not self.records:return
        record=self.records[self.selected];self.sync=True
        try:
            for key,variable in self.fields.items():variable.set(getattr(record,key))
            self.included.set(record.include)
        finally:self.sync=False
        self.row_color(record)
    def move(self,delta):
        if not self.records or self.suite.busy:return
        self.selected=max(0,min(len(self.records)-1,self.selected+delta));self.view.selection_set(str(self.selected));self.view.see(str(self.selected));self.show_selected();self.changed()
    def edited(self):
        if self.sync or not self.records or self.suite.busy:return
        record=self.records[self.selected]
        for key,variable in self.fields.items():setattr(record,key,variable.get())
        record.inferred=False;self.view.item(str(self.selected),values=self.row_values(record),tags=self.row_tags(record));self.row_color(record);self.summary();self.changed()
    def toggle(self):
        if not self.records or self.suite.busy:return
        self.records[self.selected].include=self.included.get();self.view.item(str(self.selected),values=self.row_values(self.records[self.selected]),tags=self.row_tags(self.records[self.selected]));self.row_color(self.records[self.selected]);self.summary();self.changed()
    def issues(self):
        if getattr(self,'loading',False):return ['Wait for the address import to finish.']
        included=[r for r in self.records if r.include]
        if not included:return ['Import and include at least one mailing label.']
        bad=[r.row for r in included if r.issues()]
        return ['Correct or exclude source rows '+', '.join(map(str,bad[:15]))+('…' if len(bad)>15 else '')+' before printing.'] if bad else []
    def texts(self):
        errors=self.issues()
        if errors:raise mail_import.ImportError(errors[0])
        return tuple(r.text() for r in self.records if r.include)
    def preview_text(self):
        if not self.records:raise mail_import.ImportError('Import a CSV or Excel file to create mailing labels.')
        return self.records[self.selected].text()
    def clear(self):
        if self.suite.busy:return
        self.records=[];self.source=None;self.mapping=None;self.mapping_button.configure(state='disabled');self.selected=0;self.refresh();self.sync=True
        try:
            for variable in self.fields.values():variable.set('')
        finally:self.sync=False
        self.changed()
