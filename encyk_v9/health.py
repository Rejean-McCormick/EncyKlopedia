"""Persistent, fail-closed local write protection. No database substitution.
Recovery is an explicit CLI operation, under the process writer lock.
"""
from pathlib import Path
import sqlite3
from .codec import atomic,dumps,loads
from .store import utc,connect,meta
from contextlib import closing

class WriteLocked(RuntimeError): pass

FATAL_CODES={getattr(sqlite3,k) for k in ('SQLITE_CORRUPT','SQLITE_NOTADB','SQLITE_FULL','SQLITE_IOERR','SQLITE_READONLY','SQLITE_CANTOPEN')}

def fatal_sqlite(error):
    code=getattr(error,'sqlite_errorcode',None)
    return isinstance(error,sqlite3.Error) and isinstance(code,int) and (code&255) in FATAL_CODES

class WriteGuard:
    def __init__(self,db):
        self.db=Path(db).resolve();self.marker=self.db.with_name(self.db.name+'.write-locked.json');self.local=None
    def status(self):
        if self.local:return self.local
        if self.marker.exists():
            try:return loads(self.marker.read_bytes())
            except Exception:return {'locked':True,'reason':'MARQUEUR_ILLISIBLE'}
        return {'locked':False}
    def check(self):
        state=self.status()
        if state.get('locked') is not False:raise WriteLocked('WRITE_LOCKED: '+str(state.get('reason','marqueur invalide')))
    def trip(self,reason):
        if self.status().get('locked'):return
        self.local={'locked':True,'reason':str(reason)[:2000],'utc':utc(),'db':str(self.db)}
        # In-memory latch stays engaged even if disk full prevents writing marker.
        if self.db.parent.is_dir():
            try:atomic(self.marker,dumps(self.local).encode())
            except OSError:pass
    def release(self,engine,expected_generation):
        from .admin import audit
        with closing(connect(self.db,True)) as c:
            if meta(c,'generation')!=expected_generation:raise ValueError('Génération de reprise différente')
        report=audit(engine,True)
        if report['integrity']!=['ok'] or report['foreign_keys'] or report['anomalies']:
            raise WriteLocked('Reprise refusée : anomalies présentes')
        # Do not create a DB or modify any business data; clear only the latch.
        self.marker.unlink(missing_ok=True);self.local=None
        return {'locked':False,'generation_id':expected_generation,'production':'ACTIVATION_EXPLICITE_REQUISE'}
