"""Paired global and hybrid runs with fixed weights, frame geometry and chronological evaluation."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter, process_time

import cv2
import numpy as np

from physiq.analysis import analyze_rows
from physiq.scene_quality import TrackingOptions
from physiq.synthetic import reference
from physiq.vision import track_video


def rms(delta):
    valid = np.isfinite(delta)
    return float(np.sqrt(np.mean(delta[valid]**2))) if valid.any() else None


def period(times, angles):
    rising = np.flatnonzero((angles[:-1] <= 0) & (angles[1:] > 0))
    if len(rising) < 2:
        return None
    events = times[rising] - angles[rising]*np.diff(times)[rising]/np.diff(angles)[rising]
    return float(np.median(np.diff(events)))


def compare(item):
    output = dict(case=item['id'], sha256=item['sha256'])
    path = Path(item['path'])
    assert sha256(path.read_bytes()).hexdigest() == item['sha256']
    pivot = round(item['x']), round(item['y'])
    output['pivot'] = pivot
    for hybrid in (False, True):
        t, c = perf_counter(), process_time()
        meta, rows = track_video(path, pivot, max_width=480, reliability=True,
                                 tracking_options=TrackingOptions(hybrid_search=hybrid))
        wall, cpu = perf_counter()-t, process_time()-c
        rows, fit = analyze_rows(rows, meta)
        times = np.array([r['time_s'] for r in rows])
        theta = np.array([r['theta_rad'] for r in rows], float)
        xy = np.array([[r['x_px'],r['y_px']] for r in rows], float)
        pred = np.array(fit['prediction'], float)
        future = slice(fit['split_indices'][1], None)
        stats = dict(track_wall_s=wall, track_cpu_s=cpu, frames=len(rows),
                     accepted=int(np.isfinite(theta).sum()), search=meta.get('search'),
                     state=fit['scientific_decision']['model_status'], forecast=fit['forecast_model'],
                     parameters=fit['parameters'], interval=fit['reliability']['intervals']['k'],
                     observed_rmse=rms((pred-theta)[future]), period_s=period(times,theta),
                     pairs=int(np.isfinite((pred-theta)[future]).sum()))
        if item['id'] in ('p20', 'p30'):
            truth = reference('ideal', times, 10., 0., .85)
            stats.update(true_angle_rmse=rms(theta-truth), true_forecast_rmse=rms((pred-truth)[future]),
                         truth_period_s=period(times,truth))
        if hybrid:
            assert np.array_equal(times, baseline_t)
            output.update(angular_difference_rms=rms(theta-baseline),
                          position_difference_rms=rms(np.linalg.norm(xy-baseline_xy,axis=1)),
                          future_prediction_difference_rms=rms((pred-baseline_pred)[future]),
                          availability_changed=int(np.sum(np.isfinite(theta)!=np.isfinite(baseline))))
        else:
            baseline_t, baseline, baseline_xy, baseline_pred = times, theta, xy, pred
        output['hybrid' if hybrid else 'global'] = stats
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    args = parser.parse_args()
    cv2.setNumThreads(1)
    suite = json.loads(Path("artifacts/codec-probe/manifest.json").read_text())
    for entry in suite:
        if 'portrait' in entry['id']:
            entry.update(x=361,y=449)
    for name in ('p20','p30'):
        path = Path('artifacts/engine-v3/clips')/(name+'.mp4')
        suite.append(dict(id=name,path=str(path),x=361,y=449,sha256=sha256(path.read_bytes()).hexdigest()))
    with args.out.open('x',encoding='utf8') as f:
        for item in suite:
            record = compare(item)
            print(json.dumps(record,allow_nan=False),file=f,flush=True)
            print(item['id'], record['global']['accepted'], record['hybrid']['accepted'],
                  record['angular_difference_rms'],record['hybrid']['state'],flush=True)
