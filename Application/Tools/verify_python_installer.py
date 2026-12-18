"""Verify the exact official Windows x64 3.14.11 installer. Does not execute it."""
from pathlib import Path
import hashlib
import sys
EXPECTED='6151191bc5710e215e92edd214056313415330105e563c8028b78054539dabae'
if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('Usage: python verify_python_installer.py PATH_TO_OFFICIAL_INSTALLER')
    path=Path(sys.argv[1])
    if not 0<path.stat().st_size<=64*1024*1024:raise SystemExit('Unexpected official installer size.')
    with path.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
    if digest!=EXPECTED:raise SystemExit('Installer does not match the published Python 3.14.11 x64 SHA-256. Do not execute it.')
    print('Installer matches the Python.org release SHA-256. No file was executed.')
