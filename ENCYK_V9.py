from pathlib import Path
import argparse,sys,json
from contextlib import closing
from encyk_v9.store import initialize,connect,ro,counts,meta,tx
from encyk_v9.codec import dumps,loads,atomic,sha
from encyk_v9.references import DEFAULTS,References,seed_humans
from encyk_v9.engine import Engine
from encyk_v9.admin import audit_zip,backup,audit,verify_backup
from encyk_v9.lock import writer_lock
from encyk_v9.server import serve
from encyk_v9 import services,projections,library
ROOT=Path(__file__).resolve().parent

def main():
    p=argparse.ArgumentParser(description='EncyKlopedia V9 — moteur natif expérimental');p.add_argument('--db',default=r'C:\EncyKlopedia_Registry_V9\mesh.sqlite');p.add_argument('--config');sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('init');sub.add_parser('status');sub.add_parser('preflight');sub.add_parser('health')
    s=sub.add_parser('unlock');s.add_argument('--generation',required=True)
    s=sub.add_parser('seed-humans');g=s.add_mutually_exclusive_group(required=True);g.add_argument('--qids');g.add_argument('--human-source-db',help='Lecture unique des clés humaines, aucune autre donnée importée')
    s=sub.add_parser('serve');s.add_argument('--port',type=int,default=0);s.add_argument('--no-browser',action='store_true')
    s=sub.add_parser('audit');s.add_argument('--out',required=True);s.add_argument('--deep',action='store_true')
    s=sub.add_parser('backup');s.add_argument('--dest',required=True)
    s=sub.add_parser('verify-backup');s.add_argument('--dest',required=True)
    s=sub.add_parser('compile-library');s.add_argument('--source-dir')
    s=sub.add_parser('discover');s.add_argument('--branch',required=True)
    s=sub.add_parser('configure');s.add_argument('--mode',choices=['CONCENTRATED','DEDICATED'],required=True);s.add_argument('--branch');s.add_argument('--assignments',nargs=10)
    s=sub.add_parser('operation');s.add_argument('kind',choices=sorted(services.COMMANDS));s.add_argument('--data',required=True)
    s=sub.add_parser('read');s.add_argument('kind',choices=sorted(services.READS));s.add_argument('--data',required=True)
    s=sub.add_parser('projection');s.add_argument('--partner',required=True);s.add_argument('--branch',required=True);s.add_argument('--out',required=True)
    s=sub.add_parser('federation');s.add_argument('paths',nargs='+')
    sub.add_parser('pause');sub.add_parser('refill');s=sub.add_parser('import');s.add_argument('files',nargs='+')
    a=p.parse_args();cfg=DEFAULTS.copy()
    if a.config:
        data=loads(Path(a.config).read_bytes())
        if set(data)-set(cfg)-{'wikidata_dump','wikidata_locator','reader_python'}:raise ValueError('Configuration inconnue')
        cfg.update(data)
    e=Engine(a.db,cfg)
    if a.cmd=='preflight':
        with References(cfg) as ref:
            plans=[list(r) for r in ref.wd.execute('EXPLAIN QUERY PLAN SELECT 1 FROM entity_edge WHERE subject_id=42 AND property_id=31 AND target_id=5 LIMIT 1')];print(dumps({'status':'REFERENCES_ACCESSIBLE','paths':cfg,'source_epoch':ref.signature,'human_plan':plans}));return
    if a.cmd=='init':
        with writer_lock(a.db):print(initialize(a.db,ROOT/'references'/'catalogue.json'));return
    if a.cmd=='read':print(dumps(services.read(e,a.kind,loads(Path(a.data).read_bytes()))));return
    if a.cmd=='projection':atomic(a.out,projections.export(e,a.partner,a.branch));print(a.out);return
    if a.cmd=='federation':print(dumps(projections.federation(a.paths)));return
    if a.cmd=='status':print(dumps(e.state()));return
    if a.cmd=='verify-backup':print(dumps(verify_backup(a.dest)));return
    if a.cmd=='health':print(dumps(e.guard.status()));return
    if a.cmd=='serve':serve(e,a.port,not a.no_browser);return
    if a.cmd=='audit':atomic(a.out,audit_zip(e,a.deep));print(a.out);return
    with writer_lock(a.db):
        if a.cmd=='unlock':
            r=e.guard.release(e,a.generation);e.pause()
        elif a.cmd=='compile-library':r=library.compile_library(e,a.source_dir)
        elif a.cmd=='operation':r=services.command(e,a.kind,loads(Path(a.data).read_bytes()))
        elif a.cmd=='backup':r=backup(e,a.dest)
        elif a.cmd=='seed-humans':
            if a.qids:qids=Path(a.qids).read_text(encoding='utf-8-sig').split()
            else:
                with closing(ro(a.human_source_db)) as c:qids=[x[0][3:] for x in c.execute("SELECT DISTINCT subject_key FROM candidates WHERE state='HUMAN_ROUTED' AND subject_key LIKE 'wd:Q%'")]
            with e.connection() as c:r=seed_humans(c,cfg['wikidata'],qids)
        elif a.cmd=='discover':r=e.discovery(a.branch)
        elif a.cmd=='configure':r=e.configure(a.mode,a.branch,a.assignments)
        elif a.cmd=='pause':e.pause();r={'active':False}
        elif a.cmd=='refill':r=e.refill()
        elif a.cmd=='import':
            for f in a.files:e.deposit(Path(f).read_bytes())
            r={'returns':e.drain(),'new_jobs':e.refill()}
        else:raise ValueError('Commande inconnue')
    print(dumps(r))
if __name__=='__main__':
    try:main()
    except Exception as e:print('ERREUR : '+str(e),file=sys.stderr);sys.exit(1)
