"""Current-user Credential Manager + password-derived DPAPI entropy. Windows only."""
import base64
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
import os

TARGET='LabelSuite.Publisher.GitHub.josedkja.Label_Suite'
ROUNDS=600000
class CredentialError(ValueError):pass

class Blob(C.Structure):_fields_=[('size',W.DWORD),('data',C.POINTER(C.c_ubyte))]
class Credential(C.Structure):
    _fields_=[('flags',W.DWORD),('kind',W.DWORD),('target',W.LPWSTR),('comment',W.LPWSTR),('written',W.FILETIME),('size',W.DWORD),('data',C.POINTER(C.c_ubyte)),('persist',W.DWORD),('count',W.DWORD),('attributes',C.c_void_p),('alias',W.LPWSTR),('user',W.LPWSTR)]

def key(password,salt):
    if not isinstance(password,str) or not 12<=len(password)<=256:raise CredentialError('Use a publishing password with 12–256 characters.')
    return hashlib.pbkdf2_hmac('sha256',password.encode('utf-8'),salt,ROUNDS,32)

def token_value(value):
    value=value.strip()
    if not value.startswith('github_pat_') or not 40<=len(value)<=512 or not value.isascii() or any(c.isspace() or ord(c)<33 or ord(c)>126 for c in value):raise CredentialError('Use a fine-grained GitHub token restricted to josedkja/Label_Suite, with Contents read/write.')
    return value

def protect(data,entropy,decrypt=False):
    if os.name!='nt':raise CredentialError('Windows is required.')
    crypt=C.WinDLL('crypt32',use_last_error=True);kernel=C.WinDLL('kernel32',use_last_error=True)
    kernel.LocalFree.argtypes=[C.c_void_p];kernel.LocalFree.restype=C.c_void_p
    raw=C.create_string_buffer(data);extra=C.create_string_buffer(entropy)
    source=Blob(len(data),C.cast(raw,C.POINTER(C.c_ubyte)));salt=Blob(len(entropy),C.cast(extra,C.POINTER(C.c_ubyte)));output=Blob()
    fn=crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    fn.restype=W.BOOL;fn.argtypes=[C.POINTER(Blob),C.c_void_p,C.POINTER(Blob),C.c_void_p,C.c_void_p,W.DWORD,C.POINTER(Blob)]
    if not fn(C.byref(source),None,C.byref(salt),None,None,1,C.byref(output)):raise CredentialError('Password incorrect, or the saved credential is unavailable for this Windows account.')
    try:return C.string_at(output.data,output.size)
    finally:kernel.LocalFree(output.data)

def api():
    if os.name!='nt':raise CredentialError('Windows Credential Manager is required.')
    dll=C.WinDLL('advapi32',use_last_error=True)
    dll.CredWriteW.argtypes=[C.POINTER(Credential),W.DWORD];dll.CredWriteW.restype=W.BOOL
    dll.CredReadW.argtypes=[W.LPCWSTR,W.DWORD,W.DWORD,C.POINTER(C.POINTER(Credential))];dll.CredReadW.restype=W.BOOL
    dll.CredDeleteW.argtypes=[W.LPCWSTR,W.DWORD,W.DWORD];dll.CredDeleteW.restype=W.BOOL
    dll.CredFree.argtypes=[C.c_void_p]
    return dll

def save(password,token):
    token=token_value(token);salt=os.urandom(16);sealed=protect(token.encode('ascii'),key(password,salt))
    payload=json.dumps({'format':1,'rounds':ROUNDS,'salt':base64.b64encode(salt).decode(),'sealed':base64.b64encode(sealed).decode()}).encode()
    if len(payload)>5120:raise CredentialError('Credential payload exceeds the Windows limit.')
    raw=C.create_string_buffer(payload);record=Credential();record.kind=1;record.target=TARGET;record.comment='Password-protected Label Suite publishing credential';record.size=len(payload);record.data=C.cast(raw,C.POINTER(C.c_ubyte));record.persist=2;record.user='josedkja'
    if not api().CredWriteW(C.byref(record),0):raise CredentialError('Windows could not save the publishing credential.')

def unlock(password):
    dll=api();record=C.POINTER(Credential)()
    if not dll.CredReadW(TARGET,1,0,C.byref(record)):raise CredentialError('Set up the publishing credential on this PC first.')
    try:
        if not 0<record.contents.size<=5120:raise CredentialError('Saved credential is invalid.')
        obj=json.loads(C.string_at(record.contents.data,record.contents.size))
        if obj.get('format')!=1 or obj.get('rounds')!=ROUNDS:raise CredentialError('Saved credential format is invalid.')
        salt=base64.b64decode(obj['salt'],validate=True);sealed=base64.b64decode(obj['sealed'],validate=True)
        if len(salt)!=16 or not 0<len(sealed)<4096:raise CredentialError('Saved credential is invalid.')
        return token_value(protect(sealed,key(password,salt),True).decode('ascii'))
    except (KeyError,UnicodeError,ValueError) as exc:
        if isinstance(exc,CredentialError):raise
        raise CredentialError('Saved credential could not be opened.') from None
    finally:dll.CredFree(record)

def forget():
    if not api().CredDeleteW(TARGET,1,0) and C.get_last_error()!=1168:raise CredentialError('Saved credential could not be removed.')
