"""Verify the exact official Windows x64 3.14.10 installer. Does not execute it."""
from pathlib import Path
import hashlib
import sys
EXPECTED='92480239264744fe0386a1bd8275786fefa126e3129e56a68e22b52c73329965'
if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('Usage: python verify_python_installer.py PATH_TO_OFFICIAL_INSTALLER')
    path=Path(sys.argv[1]);digest=hashlib.sha256(path.read_bytes()).hexdigest()
    if digest!=EXPECTED:raise SystemExit('Installer does not match the published Python 3.14.10 x64 SHA-256. Do not execute it.')
    print('Installer matches the Python.org release SHA-256. No file was executed.')
