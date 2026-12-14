"""Rebuild the competition exhibits from preserved, synthetic observations."""
from pathlib import Path
from xml.sax.saxutils import escape
from statistics import median
import math
import hashlib
import json
import csv

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCES = {}


def read(p):
    data = (ROOT / 'artifacts' / p).read_bytes()
    SOURCES[p] = hashlib.sha256(data).hexdigest()
    return data.decode('utf-8')


def rows(p):
    return list(csv.DictReader(read(p).splitlines()))


def load(p):
    return json.loads(read(p))


def seq(p):
    return [json.loads(x) for x in read(p).splitlines()]


def forecast():
    import matplotlib as mpl
    mpl.use('Agg')
    import matplotlib.pyplot as plt
    mpl.rcParams.update({'font.family': 'DejaVu Sans', 'svg.fonttype': 'none',
                         'svg.hashsalt': 'physiq', 'font.size': 12,
                         'axes.spines.right': False, 'axes.spines.top': False,
                         'axes.spines.left': False, 'axes.spines.bottom': False,
                         'axes.axisbelow': True, 'text.color': '#212237',
                         'axes.labelcolor': '#212237', 'xtick.color': '#494b63',
                         'ytick.color': '#494b63'})
    data = rows('demo-report/trajectory.csv')
    report = load('demo-report/report.json')
    test = [r for r in data if r['segment'] == 'future']
    assert report['split_indices'] == [120, 160] and len(test) == 41
    rmse = math.sqrt(sum(float(r['residual_rad'])**2 for r in test) / len(test))
    assert math.isclose(rmse, report['evaluation']['future_observed_rmse_rad'])
    fig, (a, b) = plt.subplots(2, 1, figsize=(10, 5.0), sharex=True,
                                gridspec_kw={'height_ratios': [2, 1]})
    fig.subplots_adjust(left=.115, right=.972, top=.815, bottom=.14, hspace=.22)
    t, y, h, e = [[float(r[name]) for r in data] for name in
                  ['time_s', 'theta_rad', 'simulation_rad', 'residual_rad']]
    for ax in [a, b]:
        ax.set_xlim(0, 10)
        ax.axvspan(t[160], 10, facecolor='#e8e5ff')
        ax.axvline(t[120], lw=1, color='#686882', ls=':')
        ax.axvline(t[160], lw=1, color='#686882', ls=':')
        ax.grid(axis='y', color='#d9dbe5')
        ax.tick_params(length=0, pad=6)
    a.plot(t, h, color='#5c40ba', lw=2.2, label='Simulated angle')
    a.scatter(t, y, facecolors='#ffffff', edgecolors='#0c7775', s=14, zorder=3,
              label='Tracked angle')
    a.set_ylabel('Angle (rad)')
    a.set_ylim(-1.15, 1.15)
    a.legend(loc='lower left', bbox_to_anchor=(-.02, 1.05), frameon=False, ncol=2)
    b.plot(t, [1000*x for x in e], color='#087675', lw=1.4)
    b.set_ylabel('Error (mrad)')
    b.set_xlabel('Time (s)')
    a.text(9, 1.52, 'Held out', ha='center', color='#5c40ba')
    a.text(7, 1.52, 'Compare', ha='center')
    fig.savefig(HERE/'forecast.svg', metadata={'Date': None})
    plt.close(fig)
    return rmse


def score():
    data = rows('nut-v1/locked/scores.csv')
    trials = {}
    for arm in ['classical', 'learned', 'nut']:
        a = [r for r in data if r['method'] == arm]
        trials[arm] = {f: sum(int(r[f]) for r in a)
                       for f in ['visible', 'accepted_visible', 'correct_within_tolerance',
                                 'false_positive', 'partial_localized', 'partial_visible']}
        assert len(a) == 7 and trials[arm]['visible'] == 558
    assert [x['correct_within_tolerance'] for x in trials.values()] == [0, 32, 413]
    assert [x['false_positive'] for x in trials.values()] == [269, 211, 4]
    assert sum(int(r['correct_within_tolerance']) for r in data
               if r['case'] == 'weak' and r['method'] == 'nut') == 0
    return trials


def figure(trials):
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(9, 3.15))
    fig.subplots_adjust(left=.19, right=.96, top=.78, bottom=.21)
    y, start = [0, 1, 2], [0]*3
    for category, color, field in [('Within 4 px', '#5841bb', 'correct_within_tolerance'),
                                   ('Wrong center', '#bb4c26', 'false_positive'),
                                   ('Missing', '#dee0ed', None)]:
        vals = [r[field] if field else r['visible']-r['accepted_visible']
                for r in trials.values()]
        ax.barh(y, vals, left=start, label=category, color=color, height=.60)
        start = [a+b for a,b in zip(start, vals)]
    assert start == [558]*3
    ax.set_xlim(0, 558)
    ax.set_xticks([0, 100, 200, 300, 400, 500, 558])
    ax.set_yticks(y, ['Classical', 'Disk SVM', 'Hollow SVM'])
    ax.set_xlabel('Visible frames in seven synthetic clips')
    ax.legend(loc='lower left', bbox_to_anchor=(-.02, .99), frameon=False, ncol=3)
    ax.tick_params(length=0, pad=6)
    fig.savefig(HERE/'localization.svg', metadata={'Date': None})
    plt.close(fig)


def evidence():
    perf = seq('engine-v3/stage-after.jsonl')
    assert len(perf) == 7 and all(x['status']==200 for x in perf)
    paired = seq('engine-v3/paired.jsonl')
    assert len(paired) == 11 and all(r['availability_changed']==0 and
         all(r['global'][k] == r['hybrid'][k] for k in ['state','forecast']) for r in paired)
    linux = load('engine-v3/linux.json')['profiles']
    assert [round(x['wall'], 3) for x in linux] == [68.194, 19.887]
    assert [x['frames'] for x in linux] == [300, 300]
    challenge = load('abstention-v1/locked/summary.json')['physical']
    assert [[x[k] for k in ['accept','ambiguous','reject']] for x in
            [challenge['supported'], challenge['unsafe']]] == [[1,4,4], [0,3,9]]
    reliability = load('reliability-v02-locked/summary.json')['categories']['supported']
    assert reliability['future_truth_rmse_rad']['n'] == 128
    online = load('engine-v3/mobile-branch.json')[0]
    assert online['pairs'] == 60 and online['observed'] == 300 and online['exportMatchesResponse']
    med = {s:median(r['seconds'] for r in perf if r['frames']==s*30) for s in [5,10,20,30]}
    assert med == {5:29.988,10:48.688,20:85.5,30:116.593}
    return {'profile_s':[x['wall'] for x in linux], 'stage_median_s':med,
            'physical_interpretation_synthetic':challenge,
            'synthetic_future_truth_rmse_rad':reliability['future_truth_rmse_rad'],
            'online_future_track_rmse_rad':online['rmse']}


if __name__ == '__main__':
    metrics = evidence()
    metrics['archived_demo_track_rmse_rad'] = forecast()
    metrics['synthetic_hollow_bobs'] = score()
    figure(metrics['synthetic_hollow_bobs'])
    (HERE/'sources.json').write_text(json.dumps({'benchmark_snapshot':'42a03d4',
        'sha256_relative_to_artifacts':SOURCES, 'metrics':metrics}, indent=2)+'\n', encoding='utf8')
