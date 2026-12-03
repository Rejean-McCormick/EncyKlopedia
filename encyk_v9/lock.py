"""OS file lock released by process exit; never removes a foreign lock."""
from pathlib import Path
from contextlib import contextmanager
import os
@contextmanager
def writer_lock(db):
    p=Path(db).parent/'writer.lock';p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('a+b') as f:
        if f.tell()==0:f.write(b'0');f.flush()
        f.seek(0)
        if os.name=='nt':
            import msvcrt
            try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            except OSError as e:raise RuntimeError('Writer déjà actif') from e
            try:yield
            finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
        else:
            import fcntl
            try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except OSError as e:raise RuntimeError('Writer déjà actif') from e
            try:yield
            finally:fcntl.flock(f,fcntl.LOCK_UN)
