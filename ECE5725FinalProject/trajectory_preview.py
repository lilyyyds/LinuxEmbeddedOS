"""Exploratory body-frame integration, NOT a recovered pen-tip trajectory.

python trajectory_preview.py --data motion_data/real --out captures/trajectory_preview
Requires numpy and matplotlib. No learned model or letter-shape fitting.
"""
import argparse
import csv
import json
from pathlib import Path

import numpy as np


def integrate(t, values):
    """Trapezoidal integration with actual timestamps and zero initial value."""
    return np.vstack((np.zeros(values.shape[1]),
                      np.cumsum(np.diff(t)[:, None] * (values[1:] + values[:-1]) / 2, axis=0)))


def estimate(rows):
    a = np.asarray(rows, dtype=float)
    if a.ndim != 2 or a.shape[1] != 4 or len(a) < 20 or not np.isfinite(a).all():
        raise ValueError('Need at least 20 finite timestamp/XYZ samples')
    t = a[:, 0] - a[0, 0]
    if np.any(np.diff(t) <= 0) or t[-1] <= 0:
        raise ValueError('Timestamps must increase')
    # ASSUMPTION: the first 150 ms are stationary and orientation stays fixed.
    # This removes a constant baseline, NOT changing gravity during pen rotation.
    baseline = a[t <= .15, 1:].mean(axis=0)
    accel = a[:, 1:] - baseline
    velocity = integrate(t, accel)
    raw = integrate(t, velocity)
    # ASSUMPTION: velocity is zero at both recording endpoints.
    # Remove linear velocity drift; do NOT force the path to close.
    corrected_velocity = velocity - (t / t[-1])[:, None] * velocity[-1]
    corrected = integrate(t, corrected_velocity)
    return t, raw, corrected, baseline


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data', type=Path, required=True)
    p.add_argument('--out', type=Path, default=Path('captures/trajectory_preview'))
    p.add_argument('--three-d', action='store_true', help='Also export 3D PNG and offline interactive HTML (requires plotly)')
    args = p.parse_args()
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    samples, skipped = [], []
    for path in sorted(args.data.glob('*.json')):
        meta = json.loads(path.read_text())
        if meta.get('simulation') is not False or meta.get('status') != 'ok' or meta.get('label') not in ('A', 'B', 'other'):
            skipped.append(path.name)
            continue
        with path.with_suffix('.csv').open() as f:
            rows = [[float(r[k]) for k in ('t_seconds', 'ax_m_s2', 'ay_m_s2', 'az_m_s2')]
                    for r in csv.DictReader(f)]
        t, raw, corrected, baseline = estimate(rows)
        samples.append(dict(file=path.stem, label=meta['label'], t=t,
                            raw=raw*1000, corrected=corrected*1000, baseline=baseline))
    if not samples:
        raise SystemExit('No valid real A/B/other recordings found')
    args.out.mkdir(parents=True, exist_ok=True)

    def draw(ax, s, axes, both=False):
        i, j = axes
        c = s['corrected']
        if both:
            r = s['raw']
            ax.plot(r[:, i], r[:, j], '--', color='0.6', label='Baseline only')
        ax.plot(c[:, i], c[:, j], color='#176baf', label='Endpoint velocity corrected')
        ax.scatter(c[0, i], c[0, j], c='green', s=22, zorder=3)
        ax.scatter(c[-1, i], c[-1, j], c='red', marker='x', s=28, zorder=3)
        ax.set(xlabel='XYZ'[i]+' (estimated mm)', ylabel='XYZ'[j]+' (estimated mm)')
        ax.axis('equal')
        ax.grid(alpha=.25)

    # Show ALL qualifying samples, not a selection of convincing letter shapes.
    ordered = sorted(samples, key=lambda s: (('A','B','other').index(s['label']), s['file']))
    fig, axs = plt.subplots((len(ordered)+4)//5, 5, figsize=(18, 3.5*((len(ordered)+4)//5)))
    for ax, s in zip(axs.flat, ordered):
        draw(ax, s, (0, 1))
        ax.set_title(f"{s['label']} | {s['file'][9:15]} | {s['t'][-1]:.2f}s")
    for ax in list(axs.flat)[len(ordered):]:
        ax.axis('off')
    fig.suptitle('ALL recordings: estimated sensor-frame XY paths, NOT true handwriting\n'
                 'Assumed stationary start/end; fixed orientation. Green=start, red=end. Scales differ.', fontsize=15)
    fig.tight_layout(rect=(0, 0, 1, .95))
    fig.savefig(args.out/'all_xy.png', dpi=150)
    plt.close(fig)

    fig, axs = plt.subplots(3, 3, figsize=(14, 12))
    selected = [next(s for s in samples if s['label']==label) for label in ('A','B','other')]
    for row, s in enumerate(selected):
        for col, axes in enumerate(((0,1),(0,2),(1,2))):
            draw(axs[row,col], s, axes, both=True)
            axs[row,col].set_title(f"{s['label']} | {s['file']}", fontsize=9)
    axs[0,0].legend(fontsize=8)
    fig.suptitle('First valid recording per class: XY / XZ / YZ\n'
                 'Gray=baseline subtraction only; blue=endpoint velocity constraint. Neither is ground truth.')
    fig.tight_layout(rect=(0,0,1,.94))
    fig.savefig(args.out/'comparison.png', dpi=150)
    plt.close(fig)
    report = dict(method='Body-frame double trapezoidal integration; first 150ms baseline; linear velocity drift correction',
                  limitations=['No gyroscope or changing-gravity compensation', 'Stationary endpoints not verified',
                               'Sensor position is not pen-tip position', 'No pen-up detection; all samples connected',
                               'No measured position ground truth; estimated mm are not calibrated travel distances'],
                  skipped=skipped,
                  samples=[dict(file=s['file'], label=s['label'], duration=float(s['t'][-1]),
                                baseline=s['baseline'].tolist(),
                                raw_span_mm=np.ptp(s['raw'],axis=0).tolist(),
                                corrected_span_mm=np.ptp(s['corrected'],axis=0).tolist()) for s in samples])
    (args.out/'report.json').write_text(json.dumps(report, indent=2))
    if args.three_d:
        import plotly.graph_objects as go
        fig = plt.figure(figsize=(18, 3.8*((len(ordered)+4)//5)))
        interactive = go.Figure()
        buttons = []
        for index, s in enumerate(ordered):
            c, r = s['corrected'], s['raw']
            ax = fig.add_subplot((len(ordered)+4)//5, 5, index+1, projection='3d')
            ax.plot(*c.T, color='#176baf', lw=1.4)
            ax.scatter(*c[0], color='green', s=16)
            ax.scatter(*c[-1], color='red', marker='x', s=24)
            center = (c.max(axis=0)+c.min(axis=0))/2
            radius = max(float(np.ptp(c,axis=0).max())/2, .1)
            ax.set_xlim(center[0]-radius, center[0]+radius)
            ax.set_ylim(center[1]-radius, center[1]+radius)
            ax.set_zlim(center[2]-radius, center[2]+radius)
            ax.set_box_aspect((1,1,1))
            ax.set(xlabel='X (mm)', ylabel='Y (mm)', zlabel='Z (mm)',
                   title=f"{s['label']} | {s['file'][9:15]} | {s['t'][-1]:.2f}s")
            ax.tick_params(labelsize=7)
            for values, name, color in ((c, 'Velocity-corrected estimate', '#176baf'),
                                        (r, 'Baseline-only estimate', '#999999')):
                interactive.add_trace(go.Scatter3d(x=values[:,0], y=values[:,1], z=values[:,2],
                    mode='lines', name=name, line=dict(color=color, width=4),
                    visible=(True if index==0 and values is c else 'legendonly' if index==0 else False)))
            interactive.add_trace(go.Scatter3d(x=c[[0,-1],0], y=c[[0,-1],1], z=c[[0,-1],2],
                mode='markers+text', text=['START','END'], name='Endpoints',
                marker=dict(color=['green','red'], size=5), visible=index==0))
            visible = [False]*(len(ordered)*3)
            visible[index*3:index*3+3] = [True, 'legendonly', True]
            buttons.append(dict(label=f"{s['label']} | {s['file']}", method='update',
                                args=[dict(visible=visible)]))
        fig.suptitle('XYZ estimated paths — NOT recovered pen-tip handwriting\n'
                     'Equal XYZ scale within each panel; scales differ between panels. Green=start, red=end.')
        fig.subplots_adjust(left=.04, right=.95, bottom=.04, top=.92, hspace=.55, wspace=.35)
        fig.savefig(args.out/'all_xyz.png', dpi=150, bbox_inches='tight')
        plt.close(fig)
        interactive.update_layout(
            title='Estimated XYZ trajectories — NOT ground truth / drag to rotate',
            updatemenus=[dict(buttons=buttons, x=0, y=1.13, xanchor='left')],
            scene=dict(aspectmode='data', xaxis_title='X (estimated mm)',
                       yaxis_title='Y (estimated mm)', zaxis_title='Z (estimated mm)'),
            margin=dict(t=150),
            annotations=[dict(text='Fixed-orientation and stationary-endpoint assumptions; no pen-up detection.<br>'
                              'Select recording above; click gray legend to compare baseline-only integration.',
                              x=0, y=-.08, xref='paper', yref='paper', showarrow=False, xanchor='left')])
        interactive.write_html(args.out/'interactive_xyz.html', include_plotlyjs=True)
    print(f"Plotted {len(samples)} recordings; skipped {len(skipped)}. Output: {args.out}")


if __name__ == '__main__':
    main()
