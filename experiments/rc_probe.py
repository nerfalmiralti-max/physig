"""One bounded serial staging rehearsal. Only known generated fixtures leave this machine."""
import argparse
import concurrent.futures
import datetime
import hashlib
import json
import time
from http.client import HTTPSConnection
from pathlib import Path

from experiments.engine_probe import STAGE, ROOT, measure

SITE = "https://physig-git-codex-motion-workspace-nerfalmiralti-5552s-projects.vercel.app"
RC = ROOT / 'artifacts/rc-5-9'


def request(path='/health', method='GET', origin=SITE):
    conn = HTTPSConnection(STAGE, timeout=155)
    start = time.monotonic()
    try:
        conn.request(method, path, b'' if method == 'POST' else None,
                     {'Origin': origin, 'Content-Type': 'video/mp4'})
        res = conn.getresponse()
        raw = res.read()
        return dict(status=res.status, elapsed=round(time.monotonic()-start, 4),
                    origin=res.getheader('Access-Control-Allow-Origin'),
                    retry_after=res.getheader('Retry-After'), request_id=res.getheader('X-Request-ID'),
                    body=json.loads(raw) if res.getheader('content-type','').startswith('application/json') else None)
    finally:
        conn.close()


def run(write, revision, health_only):
    check = request()
    write('health', check)
    assert check['status'] == 200 and check['origin'] == SITE and check['body']['backend_revision'] == revision
    assert not check['body']['busy']
    if health_only:
        write('warm', request())
        return
    route = '/analyze?pivot_x=0.5&pivot_y=0.25'
    write('foreign', request(route, 'POST', 'https://invalid.example'))
    write('invalid', request(route+'&method=unknown', 'POST'))
    write('empty', request(route, 'POST'))
    for index, seconds in enumerate([5, 10, 15, 20, 30, 15, 5, 5]):
        opts = {}
        if seconds == 15:
            opts['source'] = RC / 'p15.mp4'
        if index == 7:
            clip = next(r for r in json.loads((ROOT/'artifacts/codec-probe/manifest.json').read_text())
                        if r['id'] == 'mp4-h264-1080-60')
            source = ROOT/'frontend/test-results/codecs/mp4-h264-1080-60.mp4'
            assert hashlib.sha256(source.read_bytes()).hexdigest() == clip['sha256']
            opts.update(source=source, geometry=[clip[k] for k in ['width','height','x','y']],
                        frames=clip['frames'])
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                pending = pool.submit(measure, True, seconds, browser_origin=SITE, **opts)
                if index == 0:
                    time.sleep(4)
                    busy = request()
                    write('concurrency', busy)
                    if busy['body'] and busy['body']['busy']:
                        write('second', request(route, 'POST'))
                row = pending.result()
        except (TimeoutError, ConnectionError, OSError) as exc:
            write('transport', dict(duration=seconds, error=type(exc).__name__))
            break
        write('analysis', dict(duration=seconds, **row))
        if row['status'] == 200:
            assert row['resources']['backend_revision'] == revision
        elif row['status'] != 504:
            break
        time.sleep(2)
    write('recovery', request())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dest', type=Path)
    parser.add_argument('revision')
    parser.add_argument('--health-only', action='store_true')
    args = parser.parse_args()
    with args.dest.open('x', encoding='utf8') as output:
        def write(label, row):
            print(json.dumps(dict(utc=datetime.datetime.now(datetime.UTC).isoformat(), event=label, **row),
                             allow_nan=False), file=output, flush=True)
            print(label, row.get('status'), row.get('seconds', row.get('elapsed')), flush=True)

        run(write, args.revision, args.health_only)
