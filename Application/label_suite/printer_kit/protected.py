"""Locate and verify the separately provisioned, machine-wide helper."""
import ctypes as C
from ctypes import wintypes as W
import os
from contextlib import contextmanager
from pathlib import Path
import re
import stat
import uuid

HELPER_VERSION = '3.0.55'
FOLDER = 'DKJA Label Suite Printer Helper'
SYSTEM_WRITERS = {
    'S-1-5-18', 'S-1-5-32-544',
    'S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464',
}
# Generic write/all, delete, write DACL/owner, and file/directory mutation.
MUTATE = 0x500D0156
MAX_INPUT = 2_000_000_000
ERROR = ('The protected Printer Kit helper is missing or does not have safe permissions. '
         'Ask IT to provision the matching helper in Program Files. No UAC prompt was opened.')


def dll(name):
    return C.WinDLL(name, use_last_error=True, winmode=0x800)


def program_files():
    get = dll('shell32').SHGetKnownFolderPath
    get.argtypes = [C.c_void_p, W.DWORD, W.HANDLE, C.POINTER(C.c_void_p)]
    get.restype = C.c_long
    folder_id = C.create_string_buffer(uuid.UUID('6d809377-6af0-444b-8957-a3773f02200e').bytes_le)
    out = C.c_void_p()
    if get(folder_id, 0, None, C.byref(out)) or not out.value:
        raise OSError('Windows Program Files folder could not be resolved')
    free = dll('ole32').CoTaskMemFree
    free.argtypes = [C.c_void_p]
    try:
        return Path(C.wstring_at(out))
    finally:
        free(out)


def system_directory():
    get = dll('kernel32').GetSystemDirectoryW
    get.argtypes = [W.LPWSTR, W.UINT]
    get.restype = W.UINT
    buffer = C.create_unicode_buffer(32768)
    n = get(buffer, len(buffer))
    if not 0 < n < len(buffer):
        raise OSError('Windows system directory could not be resolved')
    return Path(buffer.value)


def plain(path, directory=None):
    st = path.lstat()
    if path.is_symlink() or getattr(st, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError('Linked paths are not allowed')
    if not (stat.S_ISDIR(st.st_mode) or stat.S_ISREG(st.st_mode)):
        raise ValueError('Only normal directories and files are allowed')
    if directory is not None and stat.S_ISDIR(st.st_mode) != directory:
        raise ValueError('Unexpected file type')
    return st


class Access:
    """Reject writable or unrecognized helper ACLs instead of trying to repair them."""
    class Header(C.Structure):
        _fields_ = [('kind', C.c_ubyte), ('flags', C.c_ubyte), ('size', W.WORD)]

    def __init__(self):
        security, kernel = dll('advapi32'), dll('kernel32')
        ptr = C.c_void_p
        self.free = kernel.LocalFree
        self.free.argtypes = [ptr]
        self.free.restype = ptr
        self.read = security.GetNamedSecurityInfoW
        self.read.argtypes = [W.LPWSTR, W.DWORD, W.DWORD, C.POINTER(ptr), ptr,
                              C.POINTER(ptr), ptr, C.POINTER(ptr)]
        self.read.restype = W.DWORD
        self.sid = security.ConvertSidToStringSidW
        self.sid.argtypes = [ptr, C.POINTER(ptr)]
        self.sid.restype = W.BOOL
        self.ace = security.GetAce
        self.ace.argtypes = [ptr, W.DWORD, C.POINTER(ptr)]
        self.ace.restype = W.BOOL

    def sid_text(self, data):
        out = C.c_void_p()
        if not self.sid(data, C.byref(out)):
            raise ValueError('Unrecognized Windows security identifier')
        try:
            return C.wstring_at(out)
        finally:
            self.free(out)

    def check(self, path, private=False, volume=False):
        owner, dacl, descriptor = (C.c_void_p() for _ in range(3))
        status = self.read(str(path), 1, 5, C.byref(owner), None, C.byref(dacl), None, C.byref(descriptor))
        if status:
            raise OSError('Windows helper permissions could not be read')
        try:
            if not owner.value or not dacl.value or self.sid_text(owner) not in SYSTEM_WRITERS:
                raise ValueError('The helper must be owned by Windows or administrators')
            count = W.WORD.from_address(dacl.value + 4).value
            for index in range(count):
                entry = C.c_void_p()
                if not self.ace(dacl, index, C.byref(entry)) or not entry.value:
                    raise ValueError('Could not read helper access rules')
                header = self.Header.from_address(entry.value)
                # Deny entries can only narrow access; inherit-only doesn't apply here.
                if header.flags & 0x08 or header.kind in (1, 6, 10, 12):
                    continue
                if header.kind != 0 or header.size < 16:
                    raise ValueError('Unsupported helper access rule')
                rights = W.DWORD.from_address(entry.value + 4).value
                # Volume root may allow making a new sibling directory, not deleting
                # the installed Program Files directory or taking over the root.
                mask = 0xffffffff if private else (0x100D0040 if volume else MUTATE)
                if rights & mask and self.sid_text(entry.value + 8) not in SYSTEM_WRITERS:
                    raise ValueError('Non-administrators can change the protected helper or access its private work area')
        finally:
            self.free(descriptor)


def helper_paths():
    program = program_files()
    home = program / FOLDER
    stage = home / HELPER_VERSION
    exe = stage / 'Runtime' / 'pythonw.exe'
    script = stage / 'label_suite' / 'printer_kit' / 'PrinterKit.py'
    return program,home,stage,exe,script


def verified_helper():
    try:
        program,home,stage,exe,script = helper_paths()
        access = Access()
        volume = Path(program.anchor)
        plain(volume,True)
        access.check(volume,volume=True)
        cursor = volume
        for part in (*program.parts[1:], FOLDER, HELPER_VERSION):
            cursor = cursor / part
            plain(cursor, True)
            access.check(cursor)
        for branch in (stage/'Runtime',stage/'label_suite'):
            plain(branch, True)
            for directory,names,files in os.walk(branch,followlinks=False,onerror=_walk_error):
                current=Path(directory)
                for path in [current, *(current/n for n in names), *(current/n for n in files)]:
                    plain(path)
                    access.check(path)
        plain(exe,False)
        plain(script,False)
        return stage,exe,script
    except (OSError,ValueError) as exc:
        raise ValueError(ERROR) from exc


def _walk_error(error):
    raise error


def readiness():
    try:
        verified_helper()
        return True,'Protected Printer Kit helper is ready.'
    except (OSError,ValueError):
        return False,'Machine installs need the IT-managed helper '+HELPER_VERSION+'. Follow the protected-helper setup guide. Export and your own preferences still work without it.'


def private_jobs(stage):
    jobs=stage/'Jobs'
    plain(jobs,True)
    Access().check(jobs,private=True)
    return jobs


def input_zip(value):
    path=Path(value)
    if (not path.is_absolute() or not re.fullmatch(r'[A-Za-z]:',path.drive)
        or any(part in ('.','..') or ':' in part or part.endswith(('.', ' ')) for part in path.parts[1:])
        or path.suffix.lower()!='.zip'):
        raise ValueError('Use a local printer export ZIP')
    drive_type=dll('kernel32').GetDriveTypeW
    drive_type.argtypes=[W.LPCWSTR]
    drive_type.restype=W.UINT
    if drive_type(path.anchor)!=3:
        raise ValueError('Printer installation input must be on a local fixed drive')
    for part in reversed(path.parents):plain(part,True)
    if not 0 < plain(path,False).st_size <= MAX_INPUT:
        raise ValueError('Printer export ZIP exceeds limits')
    return path


@contextmanager
def open_input(value):
    import msvcrt
    path=input_zip(value)
    with path.open('rb') as source:
        # Validate the opened handle, not just the name checked before the open.
        get=dll('kernel32').GetFinalPathNameByHandleW
        get.argtypes=[W.HANDLE,W.LPWSTR,W.DWORD,W.DWORD]
        get.restype=W.DWORD
        final=C.create_unicode_buffer(32768)
        n=get(msvcrt.get_osfhandle(source.fileno()),final,len(final),0)
        extended=chr(92)*2+'?'+chr(92)
        if not 0<n<len(final) or not final.value.startswith(extended) or Path(final.value[len(extended):])!=path:
            raise ValueError('The printer export does not resolve to the selected local ZIP')
        yield source
