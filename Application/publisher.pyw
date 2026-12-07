"""Guarded Windows entry point for the standalone maintainer publisher."""
import ctypes as C
import os
from pathlib import Path
import sys

ROOT=Path(__file__).absolute().parent

def bootstrap():
    if os.name!='nt':raise OSError('Windows is required.')
    drive=ROOT.drive
    if len(drive)!=2 or drive[1]!=':':raise OSError('Local drive required.')
    fn=C.WinDLL('kernel32',use_last_error=True).GetDriveTypeW;fn.argtypes=[C.c_wchar_p];fn.restype=C.c_uint
    if fn(ROOT.anchor) not in (2,3):raise OSError('Network drives are blocked.')
    for p in [*reversed(ROOT.parents),ROOT,Path(__file__).absolute()]:
        if p.lstat().st_file_attributes&0x400:raise OSError('Linked paths are blocked.')
    pending=[ROOT/'label_suite',ROOT/'Maintainer/publisher_app']
    while pending:
        p=pending.pop();attributes=p.lstat().st_file_attributes
        if attributes&0x400:raise OSError('Linked modules are blocked.')
        if attributes&0x10:pending.extend(p.iterdir())
    runtime=Path(sys.executable).absolute().parent
    for name,relative in [('TCL_LIBRARY','tcl/tcl9.0'),('TK_LIBRARY','tcl/tk9.0')]:
        folder=runtime/relative
        for p in [*reversed(folder.parents),folder]:
            if p.lstat().st_file_attributes&0x400:raise OSError('Linked runtime libraries are blocked.')
        os.environ[name]=str(folder)
    sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'Maintainer'))

if __name__=='__main__':
    try:
        bootstrap()
        import tkinter as tk
        from publisher_app.ui import Publisher
        root=tk.Tk();Publisher(root);root.mainloop()
    except Exception:
        C.windll.user32.MessageBoxW(None,'The publisher could not start. Extract the complete package to a local folder. No password or token is logged.','Label Suite Publisher',16)
        raise SystemExit(1)
