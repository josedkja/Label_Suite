"""Printer Kit starts in its own process. Label Suite remains unelevated."""
from pathlib import Path
import subprocess
import sys
import tkinter as tk
from tkinter import ttk, messagebox
from .security import local, tree

def launch(package,mode):
    if mode not in ('install','export'):raise ValueError('Unsupported printer action')
    kit=local(package/'label_suite'/'printer_kit')
    tree(kit)
    for name in ('PrinterKit.py','archive.py','engine.py','native.py','protected.py'):
        if not local(kit/name).is_file():raise ValueError('Incomplete Printer Kit')
    exe=local(Path(sys.executable).with_name('pythonw.exe'))
    return subprocess.Popen([str(exe),'-I','-B',str(kit/'PrinterKit.py'),'--'+mode],
                            cwd=str(kit),close_fds=True,shell=False)

def printer_panel(page,owner,package,refresh,suite=None):
    box=ttk.LabelFrame(page,text='Printer Kit',padding=16)
    box.pack(fill='x')
    note=tk.StringVar(value='Choose an action to open Printer Kit in a separate window.')
    controls=[]
    def wait(proc):
        if proc.poll() is None:
            owner.after(600,wait,proc)
            return
        for button in controls:button.state(['!disabled'])
        refresh()
        note.set('Printer Kit closed. Review Categories & printers to assign label defaults.' if proc.returncode==0 else 'Printer Kit closed with an error. Reopen it and check the activity window.')
    def start(mode):
        if suite is not None and (kit_running(suite) or getattr(suite,'updating_kit',False)):
            messagebox.showinfo('Printer Kit','Close the existing Printer Kit or wait for the update to finish.',parent=owner)
            return
        try:proc=launch(package,mode)
        except (OSError,ValueError,subprocess.SubprocessError):
            messagebox.showerror('Printer Kit','Could not start Printer Kit. Check that all application files are present and unchanged.',parent=owner)
            return
        if suite is not None:suite.printer_kit_process=proc
        for button in controls:button.state(['disabled'])
        note.set('Printer Kit is open. Close its window to refresh your printer list.')
        owner.after(600,wait,proc)
    for i,(mode,label,detail) in enumerate([
        ('install','Install printers','Open a trusted ZIP. Machine installs require the IT-managed helper; personal preferences do not.'),
        ('export','Export printers','Select printers on this PC. Save settings alone or include readable driver packages.')]):
        b=ttk.Button(box,text=label,style='Primary.TButton',command=lambda action=mode:start(action))
        b.grid(row=i,column=0,sticky='ew',padx=(0,16),pady=10)
        controls.append(b)
        ttk.Label(box,text=detail,wraplength=350,justify='left').grid(row=i,column=1,sticky='w',pady=10)
    box.columnconfigure(1,weight=1)
    ttk.Separator(box).grid(row=2,column=0,columnspan=2,sticky='ew',pady=12)
    ttk.Label(box,textvariable=note,wraplength=490).grid(row=3,column=0,columnspan=2,sticky='w')
    ttk.Label(page,text='Windows asks for administrator permission only when you install checked printers. Printer changes take effect immediately, even if you cancel Settings.',wraplength=510,justify='left').pack(anchor='w',pady=14)

def kit_running(suite):
    process=getattr(suite,'printer_kit_process',None)
    return process is not None and process.poll() is None
