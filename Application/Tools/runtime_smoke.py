"""Optional local Windows runtime/UI smoke check. Does not install or print."""
import os
from pathlib import Path
import sys
runtime=Path(sys.executable).absolute().parent
for key,part in [('TCL_LIBRARY','tcl/tcl9.0'),('TK_LIBRARY','tcl/tk9.0')]:
    os.environ[key]=str(runtime/part)
import tkinter as tk
root=tk.Tk();root.withdraw()
try:
    root.update_idletasks()
    print('Python version:',sys.version.split()[0])
    print('Tcl version:',root.tk.call('info','patchlevel'))
    print('Tk version:',root.tk.call('package','require','Tk'))
    print('Runtime and Tk startup check passed. No print job or installation performed.')
finally:root.destroy()
