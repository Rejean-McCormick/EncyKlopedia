"""Durable local Station job runner; the existing CLI owns all production writes."""
from pathlib import Path
import sys,time
from datetime import datetime, timezone
from .production import main, safe, write, load
from encyk_v9.lock import writer_lock


def run(root, job_id, args):
    from .station import ID, string
    root = Path(root).resolve()
    folder = safe(root/'station/jobs', string(job_id, ID))
    if not (folder/'action.json').is_file() or (folder/'exit.json').exists():
        raise ValueError('Unknown or already completed job')
    code = 2
    try:
        # A Station worker can outlive its HTTP server. The OS lock prevents
        # another Station worker from running concurrently after a restart.
        with writer_lock(root/'station/runner/lease'):
            write(root/'station/runner/current.json', {'job_id': job_id})
            started=time.monotonic()
            started_at=datetime.now(timezone.utc).isoformat()
            try:
                code = main(['--collection', str(root), *args]) or 0
            except KeyboardInterrupt:
                code = 130
                print('Station job interrupted; inspect durable production receipts before resuming.', flush=True)
            finally:
                write(folder/'exit.json', {'exit_code': code,'started_at':started_at,'finished_at':datetime.now(timezone.utc).isoformat(),'elapsed_seconds':round(time.monotonic()-started,6)})
    except Exception as exc:
        print(f'Station worker: {type(exc).__name__}: {exc}', file=sys.stderr, flush=True)
        if not (folder/'exit.json').exists():
            write(folder/'exit.json', {'exit_code': code})
    return code


if __name__ == '__main__':
    sys.exit(run(sys.argv[1], sys.argv[2], sys.argv[3:]))
