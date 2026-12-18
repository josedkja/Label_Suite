"""Filesystem transaction. Setup locks are held by the Windows caller throughout."""
from pathlib import Path
import shutil
import time
import uuid
from .security import local, tree

class RollbackUncertain(OSError):
    """A file or metadata rollback did not finish; retain every recovery copy."""

def rename_directory(source, target, notify=lambda text:None):
    """Wait briefly for Windows sharing locks, never bypass access controls."""
    for attempt in range(61):
        try:
            source.rename(target)
            return
        except OSError as exc:
            if getattr(exc,'winerror',None) not in (32,33) or attempt==60:raise
            if attempt in (0,20,40):notify('Windows is still releasing application files. Retrying the folder replacement…')
            time.sleep(.25)

def deploy(stage, destination, apply_metadata, rollback_metadata, notify=lambda text:None):
    stage=tree(stage);destination=local(destination)
    backup=local(str(destination)+'.previous-'+uuid.uuid4().hex)
    had_previous=destination.exists();swapped=False;metadata_started=False
    if had_previous:
        tree(destination);notify('Releasing the current installation folder…');rename_directory(destination,backup,notify)
    try:
        notify('Activating the verified application files…')
        rename_directory(stage,destination,notify);swapped=True
        metadata_started=True
        apply_metadata()
    except BaseException:
        failures=[]
        try:
            if metadata_started:rollback_metadata()
        except BaseException as exc:failures.append(exc)
        try:
            notify('Restoring the previous installation…')
            if swapped and destination.exists():tree(destination);shutil.rmtree(destination)
            if had_previous and backup.exists():rename_directory(backup,destination,notify)
        except BaseException as exc:failures.append(exc)
        if failures:raise RollbackUncertain('Recovery is incomplete. Keep the offline installer and recovery copy; retry Repair/Update.') from failures[0]
        raise
    if backup.exists():
        try:tree(backup);shutil.rmtree(backup)
        except OSError:return False
    return True
