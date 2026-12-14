"""Measure fixed synthetic inputs on loopback or the isolated PHYSIQ staging service."""
import argparse
import hashlib
from http.client import HTTPConnection, HTTPSConnection
import json
from pathlib import Path
import time
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'artifacts/engine-v3'
STAGE = 'physiq-engine-stage.onrender.com'
ORIGIN = 'https://physig-git-preview-pendulum-lab-nerfalmiralti-5552s-projects.vercel.app'


def measure(stage, seconds, *, source=None, geometry=None, frames=None, browser_origin=None):
    connection = HTTPSConnection(STAGE, timeout=220) if stage else HTTPConnection('127.0.0.1', 8000, timeout=150)
    origin = ORIGIN if stage else 'http://127.0.0.1:3000'
    video = DATA / 'clips' / f'p{seconds}.mp4' if seconds else ROOT / 'frontend/public/sample.webm'
    w, h, x, y = (720, 1280, 361, 449) if seconds else (192, 144, 96, 19)
    video = source or video
    w, h, x, y = geometry or (w, h, x, y)
    origin = browser_origin or origin
    payload = video.read_bytes()
    sha = hashlib.sha256(payload).hexdigest()
    query = urlencode(dict(pivot_x=x/(w-1), pivot_y=y/(h-1), expected_width=w, expected_height=h))
    start = time.monotonic()
    try:
        connection.request('POST', '/analyze?'+query, payload,
                           {'Content-Type': 'video/'+video.suffix[1:], 'Origin': origin})
        res = connection.getresponse()
        raw = res.read()
        result = dict(clip=video.name, sha256=sha, status=res.status, bytes=len(payload),
                      seconds=round(time.monotonic()-start, 3), id=res.getheader('X-Request-ID'),
                      cors=res.getheader('Access-Control-Allow-Origin') == origin)
        if res.status != 200:
            result['error'] = raw[:130].decode(errors='replace')
            return result
        data = json.loads(raw)
        report = data['report']
        meta, rows = report['input'], data['trajectory']
        assert result['cors'] and result['id']
        assert meta['sha256'] == sha and meta['method'] == 'learned'
        assert [meta['width'], meta['height']] == [w, h]
        assert all(abs(a-b)<1e-6 for a,b in zip(meta['pivot_px'],(x,y),strict=True))
        assert len(rows) == meta['decoded_frame_count'] == (frames or (30*seconds if seconds else 201))
        assert all(a['time_s'] < b['time_s'] for a,b in zip(rows,rows[1:]))
        result.update(frames=len(rows), observed=sum(r['theta_rad'] is not None for r in rows),
                      times=meta['timing_source'], artifact=report['artifact_sha256']['trajectory.csv'],
                      decision=report['scientific_decision']['model_status'], params=report['parameters'],
                      pairs=report['evaluation']['future_observed_count'],
                      rmse=report['evaluation']['future_observed_rmse_rad'],
                      resources=report['service_measurements'], runtime=report['runtime_s'],
                      search=meta.get('search'))
        return result
    finally:
        connection.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', action='store_true')
    parser.add_argument('--out', type=Path)
    parser.add_argument('durations', type=int, nargs='+', choices=[0,5,10,20,30])
    args = parser.parse_args()
    out = args.out.open('x', encoding='utf8') if args.out else None
    failed = False
    for seconds in args.durations:
        row = measure(args.stage, seconds)
        line = json.dumps(row, allow_nan=False)
        print('MEASURE', line, flush=True)
        if out:
            print(line, file=out, flush=True)
        failed |= row['status'] != 200
    raise SystemExit(int(failed))
