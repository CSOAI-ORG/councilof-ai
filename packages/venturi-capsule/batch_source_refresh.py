"""Refresh the registered official source snapshot when a new CLI batch is built."""
import contextlib
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import measurement_scope as scope
from regulatory_context import utc_time

ROOT = Path(__file__).resolve().parents[2]


def clock():
    return dt.datetime.now(dt.timezone.utc)


@contextlib.contextmanager
def refresh_lock(directory):
    # The OS releases this per-host lock on exit, including abnormal exits.
    with (directory / 'refresh.lock').open('a+b') as stream:
        if os.name == 'nt':
            import msvcrt
            if stream.tell() == 0:
                stream.write(b'\0'); stream.flush()
            stream.seek(0)
            acquire = lambda: msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            acquire = lambda: fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            acquire()
        except (OSError, BlockingIOError):
            yield False
            return
        yield True


def capture(path):
    command = [sys.executable, str(ROOT / 'scripts/mechanism/capture_frozen_live.py'), '--out', str(path)]
    subprocess.run(command, check=True, timeout=240, stdout=subprocess.DEVNULL)


def load(path, at):
    try:
        raw = path.read_bytes()
        report = json.loads(raw)
        if raw != scope.canonical(report):
            return None
        scope.screen(report, at.isoformat())
        return report
    except (OSError, KeyError, ValueError, TypeError):
        return None


def for_new_batch(cache_dir=None, run_capture=capture, time_now=clock):
    at = time_now()
    base = Path(os.environ.get('LOCALAPPDATA') or os.environ.get('XDG_CACHE_HOME') or Path.home() / '.cache')
    cache = Path(cache_dir) if cache_dir else base / 'csoai' / 'regulatory-observations'
    cached = cache / 'observation.json'
    report = max((r for r in [load(cached, at), load(scope.REPORT, at)] if r), key=lambda r: utc_time(r['observed_at']), default=None)
    def result(state, retained, error=None):
        item = {'mode': state, 'requested_at': at.isoformat(), 'completed_at': time_now().isoformat()}
        if error:
            item['error'] = error
        return retained, item
    def recent(observed):
        return observed is not None and 0 <= (at - utc_time(observed['observed_at'])).total_seconds() <= 60
    if recent(report):
        return result('RECENT_CAPTURE_REUSED', report)
    try:
        cache.mkdir(mode=0o700, parents=True, exist_ok=True)
        with refresh_lock(cache) as acquired:
            if not acquired:
                return result('REFRESH_IN_PROGRESS', report)
            # Another builder may have completed while this process opened the lock.
            newer = load(cached, time_now())
            if newer and (time_now() - utc_time(newer['observed_at'])).total_seconds() <= 60:
                return result('RECENT_CAPTURE_REUSED', newer)
            with tempfile.TemporaryDirectory(dir=cache) as work:
                path = Path(work) / 'fresh.json'
                run_capture(path)
                fresh = load(path, time_now())
                if fresh is None or utc_time(fresh['observed_at']) < at.replace(microsecond=0):
                    raise ValueError('Current acquisition did not return a valid new observation')
                os.replace(path, cached)
                return result('OFFICIAL_ACQUISITION_COMPLETED', fresh)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        return result('OFFICIAL_ACQUISITION_UNAVAILABLE', report, type(exc).__name__)
