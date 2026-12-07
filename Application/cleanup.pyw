"""Label Suite Python entry point. Source is readable; no command evaluation."""
import ctypes
import os
from pathlib import Path
import sys

ROOT=Path(__file__).absolute().parent

def bootstrap():
    if os.name!='nt':raise OSError('Label Suite requires Windows.')
    p=Path(__file__).absolute()
    if len(p.drive)!=2 or p.drive[1]!=':':raise OSError('Extract to a local drive.')
    f=ctypes.WinDLL('kernel32',use_last_error=True).GetDriveTypeW
    f.argtypes=[ctypes.c_wchar_p];f.restype=ctypes.c_uint
    if f(p.anchor) not in (2,3):raise OSError('Network drives are blocked.')
    for part in [*reversed(p.parents),p]:
        if part.lstat().st_file_attributes & 0x400:raise OSError('Linked paths are blocked.')
    pending=[ROOT/'label_suite']
    while pending:
        item=pending.pop();attributes=item.lstat().st_file_attributes
        if attributes & 0x400:raise OSError('Linked modules are blocked.')
        if attributes & 0x10:pending.extend(item.iterdir())
    runtime=Path(sys.executable).absolute().parent
    for variable,relative in [('TCL_LIBRARY','tcl/tcl9.0'),('TK_LIBRARY','tcl/tk9.0')]:
        library=runtime/relative
        if library.is_dir():
            for part in [*reversed(library.parents),library]:
                if part.lstat().st_file_attributes & 0x400:raise OSError('Linked runtime libraries are blocked.')
            os.environ[variable]=str(library)
    sys.path.insert(0,str(ROOT))

def show_error():
    if 'label_suite.security' in sys.modules:
        try:
            from label_suite.security import event,data_path
            event(data_path('Diagnostics'),'startup_failed',error=sys.exc_info()[1])
        except Exception:
            pass
    ctypes.windll.user32.MessageBoxW(None,'Label Suite could not complete this action. Check the local package, runtime, and diagnostic event codes. No raw exception text is logged.','Label Suite',16)

if __name__=='__main__':
    try:
        bootstrap()
        from label_suite.setup import cleanup
        if len(sys.argv)!=3:raise ValueError('Invalid helper invocation.')
        from label_suite.maintenance import cache_lease
        with cache_lease(ROOT):
            cleanup(Path(sys.argv[1]),sys.argv[2],ROOT)
    except Exception:
        show_error()
        raise SystemExit(1)
