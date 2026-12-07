"""Request graceful closure of windows owned by this installed private runtime.

No taskkill, broad Python termination, elevation, command shell or network calls.
Process handles are retained so PID reuse cannot change the wait target.
"""
import ctypes as C
from ctypes import wintypes as W
import os
import time
from .security import local

class ShutdownBlocked(ValueError):pass


def installed_runtime(executable,destination):
    candidate=os.path.normcase(os.path.normpath(str(executable)))
    return candidate in {os.path.normcase(os.path.normpath(str(destination/'Runtime'/name))) for name in ('python.exe','pythonw.exe')}

class ClosingWindows:
    def __init__(self,destination):
        self.destination=local(destination);self.handles={};self.error=False
        self.kernel=C.WinDLL('kernel32',use_last_error=True);self.user=C.WinDLL('user32',use_last_error=True)
        self.callback_type=C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
        signatures=[(self.kernel,'OpenProcess',W.HANDLE,[W.DWORD,W.BOOL,W.DWORD]),(self.kernel,'QueryFullProcessImageNameW',W.BOOL,[W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD)]),(self.kernel,'CloseHandle',W.BOOL,[W.HANDLE]),(self.kernel,'WaitForSingleObject',W.DWORD,[W.HANDLE,W.DWORD]),(self.user,'GetWindowThreadProcessId',W.DWORD,[W.HWND,C.POINTER(W.DWORD)]),(self.user,'PostMessageW',W.BOOL,[W.HWND,W.UINT,W.WPARAM,W.LPARAM]),(self.user,'EnumWindows',W.BOOL,[self.callback_type,W.LPARAM])]
        for dll,name,result,args in signatures:
            fn=getattr(dll,name);fn.restype=result;fn.argtypes=args
    def request(self,close=True):
        def visit(hwnd,unused):
            handle=None
            try:
                pid=W.DWORD();self.user.GetWindowThreadProcessId(hwnd,C.byref(pid))
                if not pid.value or pid.value==os.getpid():return True
                handle=self.kernel.OpenProcess(0x1000|0x100000,False,pid.value)
                if not handle:return True  # Other applications may disallow inspection.
                size=W.DWORD(32768);name=C.create_unicode_buffer(size.value)
                if not self.kernel.QueryFullProcessImageNameW(handle,0,name,C.byref(size)):return True
                if not installed_runtime(name.value,self.destination):return True
                if pid.value not in self.handles:self.handles[pid.value]=handle;handle=None
                if close and not self.user.PostMessageW(hwnd,0x10,0,0):self.error=True  # WM_CLOSE
            except Exception:
                self.error=True
            finally:
                if handle:self.kernel.CloseHandle(handle)
            return True
        callback=self.callback_type(visit)
        if not self.user.EnumWindows(callback,0):raise ShutdownBlocked('Windows could not inspect Label Suite windows. Close Label Suite and retry Repair/Update.')
        if self.error:raise ShutdownBlocked('Windows could not request Label Suite to close. Close it manually and retry Repair/Update.')
        return len(self.handles)
    def wait(self,seconds=30):
        deadline=time.monotonic()+seconds
        for handle in self.handles.values():
            timeout=max(0,int((deadline-time.monotonic())*1000))
            result=self.kernel.WaitForSingleObject(handle,timeout)
            if result==0x102:raise ShutdownBlocked('Label Suite is still open or printing. No application files were replaced. Close it and retry Repair/Update.')
            if result!=0:raise ShutdownBlocked('Windows could not confirm Label Suite exited. No application files were replaced. Close it and retry Repair/Update.')
    def close(self):
        for handle in self.handles.values():self.kernel.CloseHandle(handle)
        self.handles.clear()
