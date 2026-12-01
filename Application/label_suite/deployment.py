"""Filesystem transaction. Setup locks are held by the Windows caller throughout."""
from pathlib import Path
import shutil
import uuid
from .security import local, tree

def deploy(stage, destination, apply_metadata, rollback_metadata):
    stage=tree(stage);destination=local(destination)
    backup=local(str(destination)+'.previous-'+uuid.uuid4().hex)
    had_previous=destination.exists();swapped=False
    if had_previous:tree(destination);destination.rename(backup)
    try:
        stage.rename(destination);swapped=True
        apply_metadata()
    except BaseException:
        try:
            rollback_metadata()
        finally:
            if swapped and destination.exists():tree(destination);shutil.rmtree(destination)
            if had_previous and backup.exists():backup.rename(destination)
        raise
    if backup.exists():
        try:tree(backup);shutil.rmtree(backup)
        except OSError:return False
    return True
