"""Saved complete designer documents, including local text and image content."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from . import designer_files
from .security import local
from .ui_helpers import AutoScrollbar


def choose_design(owner,package,apply):
    dialog=tk.Toplevel(owner);dialog.title('Saved label designs');dialog.geometry('620x400');dialog.minsize(480,300);dialog.transient(owner);dialog.grab_set()
    body=ttk.Frame(dialog,padding=16);body.pack(fill='both',expand=True);holder=ttk.Frame(body);holder.pack(fill='both',expand=True)
    scroll=AutoScrollbar(holder);scroll.pack(side='right',fill='y');view=ttk.Treeview(holder,columns=('name','stock','count'),show='headings',selectmode='browse',yscrollcommand=scroll.set)
    for key,title,width in (('name','Layout',250),('stock','Label size',145),('count','Objects',70)):
        view.heading(key,text=title);view.column(key,width=width,minwidth=60,stretch=key=='name')
    view.pack(side='left',fill='both',expand=True);scroll.configure(command=view.yview);status=tk.StringVar();ttk.Label(body,textvariable=status).pack(anchor='w',pady=8);records=[]
    def refresh():
        nonlocal records
        for uid in view.get_children():view.delete(uid)
        try:records=list(designer_files.catalog(package))
        except (ValueError,OSError):records=[];status.set('The saved design folder could not be read.');load_button.configure(state='disabled');return
        for index,(path,stock,count) in enumerate(records):view.insert('','end',iid=str(index),values=(path.stem,stock,count))
        status.set('' if records else 'No saved designs yet.');load_button.configure(state='normal' if records else 'disabled')
        if records:view.selection_set('0');view.focus('0')
    def load(event=None):
        selected=view.selection()
        if not selected:return
        path=records[int(selected[0])][0]
        try:stock,items=designer_files.read(path)
        except (ValueError,OSError):messagebox.showerror('Load design','This local designer layout is invalid or unavailable.',parent=dialog);return
        dialog.destroy();apply(path,stock,items)
    def import_design():
        source=filedialog.askopenfilename(parent=dialog,title='Import label design',filetypes=[('Designer layout','*.json')])
        if not source:return
        try:
            path=Path(source);stock,items=designer_files.read(path);name=designer_files.filename(path.stem);target=local(Path(package)/designer_files.RELATIVE/name)
            if target.exists() and not messagebox.askyesno('Replace layout','Replace the saved design with this name?',parent=dialog):return
            designer_files.save(package,path.stem,stock,items)
        except (ValueError,OSError):messagebox.showerror('Import design','Choose a valid local Label Suite designer JSON layout under 8 MB.',parent=dialog);return
        refresh()
    row=ttk.Frame(body);row.pack(fill='x');ttk.Button(row,text='Import layout…',command=import_design).pack(side='left');ttk.Button(row,text='Cancel',command=dialog.destroy).pack(side='right');load_button=ttk.Button(row,text='Load',command=load);load_button.pack(side='right',padx=6)
    view.bind('<Double-1>',load);view.bind('<Return>',load);refresh()
