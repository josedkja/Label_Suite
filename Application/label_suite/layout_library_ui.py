"""Named QR layout chooser; imported files are validated as geometry, never code."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from . import saved_layouts
from .ui_helpers import AutoScrollbar

def choose_layout(owner,package,apply):
    dialog=tk.Toplevel(owner);dialog.title('Saved QR layouts');dialog.geometry('600x390');dialog.minsize(480,300);dialog.transient(owner);dialog.grab_set()
    body=ttk.Frame(dialog,padding=16);body.pack(fill='both',expand=True)
    holder=ttk.Frame(body);holder.pack(fill='both',expand=True)
    scroll=AutoScrollbar(holder);scroll.pack(side='right',fill='y')
    view=ttk.Treeview(holder,columns=('name','stock','count'),show='headings',selectmode='browse',yscrollcommand=scroll.set)
    for key,title,width in (('name','Layout',240),('stock','Label size',140),('count','QR codes',70)):
        view.heading(key,text=title);view.column(key,width=width,minwidth=60,stretch=key=='name')
    view.pack(side='left',fill='both',expand=True);scroll.configure(command=view.yview)
    status=tk.StringVar();ttk.Label(body,textvariable=status).pack(anchor='w',pady=8)
    records=[]
    def refresh():
        nonlocal records
        for item in view.get_children():view.delete(item)
        try:records=list(saved_layouts.catalog(package))
        except (OSError,ValueError):records=[];status.set('The saved layout folder could not be read.');load_button.configure(state='disabled');return
        for index,(path,stock,count) in enumerate(records):view.insert('','end',iid=str(index),values=(path.stem,stock,count))
        status.set('' if records else 'No saved layouts yet.');load_button.configure(state='normal' if records else 'disabled')
        if records:view.selection_set('0');view.focus('0')
    def load(event=None):
        selected=view.selection()
        if not selected:return
        path=records[int(selected[0])][0]
        try:stock,count,boxes=saved_layouts.load(path)
        except (ValueError,OSError):messagebox.showerror('Load layout','This saved layout is unavailable or invalid.',parent=dialog);return
        dialog.destroy();apply(path,stock,count,boxes)
    def import_layout():
        path=filedialog.askopenfilename(parent=dialog,title='Import saved QR layout',filetypes=[('QR layout','*.json')])
        if not path:return
        try:
            path=Path(path);stock,count,boxes=saved_layouts.load(path);name=saved_layouts.filename(path.stem)
            target=Path(package)/saved_layouts.RELATIVE/name
            from .security import local
            if local(target).exists() and not messagebox.askyesno('Replace layout','Replace the saved layout with this name?',parent=dialog):return
            saved_layouts.save(package,path.stem,stock,count,boxes)
        except (ValueError,OSError):messagebox.showerror('Import layout','Choose a valid local Label Suite QR layout under 16 KB with a valid layout name.',parent=dialog);return
        refresh()
        for index,(item,_,_) in enumerate(records):
            if item.name==name:view.selection_set(str(index));view.see(str(index));break
    row=ttk.Frame(body);row.pack(fill='x')
    ttk.Button(row,text='Import layout…',command=import_layout).pack(side='left')
    ttk.Button(row,text='Cancel',command=dialog.destroy).pack(side='right')
    load_button=ttk.Button(row,text='Load',command=load);load_button.pack(side='right',padx=6)
    view.bind('<Double-1>',load);view.bind('<Return>',load);refresh()
