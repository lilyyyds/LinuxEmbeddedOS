"""Exploratory six-axis integration; NOT a recovered pen-tip trajectory.

Usage: python imu_reconstruct.py path/to/recording.csv --out captures/imu_preview
Requires numpy and matplotlib. All output labels are English.
"""
import argparse
import csv
import json
from pathlib import Path
import numpy as np


def integrate(t, values):
    return np.vstack([np.zeros(values.shape[1]), np.cumsum(
        np.diff(t)[:, None] * (values[1:] + values[:-1]) / 2, axis=0)])


def rotation_step(vector):
    angle = np.linalg.norm(vector)
    if angle < 1e-12:
        return np.eye(3)
    x, y, z = vector / angle
    cross = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(angle)*cross + (1-np.cos(angle))*(cross @ cross)


def reconstruct(t, acceleration, gyro):
    """Integrate raw gyro in rad/s; start frame is arbitrary, not paper axes.

    Assume zero initial velocity and first acceleration equals gravity. No gyro
    bias estimate is available. Endpoint correction is an alternative hypothesis,
    not an observation. Sensor-to-pen-tip lever arm is unknown.
    """
    t = np.asarray(t, dtype=float)
    acceleration, gyro = np.asarray(acceleration), np.asarray(gyro)
    if len(t) < 2 or acceleration.shape != (len(t), 3) or gyro.shape != (len(t), 3):
        raise ValueError('Need at least two timestamped six-axis samples')
    if not all(np.isfinite(a).all() for a in (t, acceleration, gyro)) or np.any(np.diff(t) <= 0):
        raise ValueError('Require finite values and strictly increasing timestamps')
    t = t - t[0]
    rotation = np.eye(3)
    linear = np.zeros_like(acceleration, dtype=float)
    for i in range(1, len(t)):
        rotation = rotation @ rotation_step((gyro[i-1] + gyro[i]) * .5 * (t[i]-t[i-1]))
        linear[i] = rotation @ acceleration[i] - acceleration[0]
    velocity = integrate(t, linear)
    position = integrate(t, velocity)
    constrained_velocity = velocity - (t/t[-1])[:, None] * velocity[-1]
    constrained = integrate(t, constrained_velocity)
    return linear, velocity, position, constrained



def export_3d(t, position, constrained, out):
    """Save an offline, rotatable comparison using common spatial axis limits."""
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    import matplotlib.pyplot as plt
    paths = [position, constrained]
    titles = ['Unconstrained integration', 'Assumed zero final velocity']
    limits = np.array([np.minimum(position.min(axis=0), constrained.min(axis=0)),
                       np.maximum(position.max(axis=0), constrained.max(axis=0))])
    span = np.maximum(limits[1] - limits[0], 1e-6)
    limits[0] -= .05 * span
    limits[1] += .05 * span
    fig = make_subplots(rows=1, cols=2, specs=[[{'type': 'scene'}, {'type': 'scene'}]],
                        subplot_titles=titles)
    static = plt.figure(figsize=(13, 6))
    for i, (path, title) in enumerate(zip(paths, titles)):
        fig.add_trace(go.Scatter3d(x=path[:,0], y=path[:,1], z=path[:,2],
            mode='lines', line=dict(color=t, colorscale='Viridis', width=5),
            customdata=t, hovertemplate='t=%{customdata:.2f}s<br>X=%{x:.3f}m<br>Y=%{y:.3f}m<br>Z=%{z:.3f}m<extra></extra>',
            name=title, showlegend=False), row=1, col=i+1)
        for index, name, color, symbol in [(0, 'Start', 'green', 'circle'), (-1, 'End', 'red', 'x')]:
            fig.add_trace(go.Scatter3d(x=[path[index,0]], y=[path[index,1]], z=[path[index,2]],
                mode='markers', marker=dict(color=color, size=6, symbol=symbol),
                name=name, showlegend=i==0), row=1, col=i+1)
        ax=static.add_subplot(1,2,i+1,projection='3d')
        ax.plot(*path.T, linewidth=1)
        ax.scatter(*path[0],color='green'); ax.scatter(*path[-1],color='red',marker='x')
        ax.set(title=title, xlabel='X (estimated m)',ylabel='Y (estimated m)',zlabel='Z (estimated m)',
               xlim=limits[:,0],ylim=limits[:,1],zlim=limits[:,2])
        ax.set_box_aspect(span)
    scene=dict(aspectmode='data', **{axis+'axis': dict(title=axis.upper()+' (estimated m)',
               range=limits[:,j].tolist()) for j,axis in enumerate('xyz')})
    fig.update_layout(scene=scene, scene2=scene,
        title='Exploratory 3D IMU integration - NOT recovered handwriting', height=720,
        margin=dict(t=100,b=80),
        annotations=list(fig.layout.annotations)+[dict(x=.5,y=-.08,xref='paper',yref='paper',showarrow=False,
            text='Drag to rotate; scroll to zoom. Common axis limits. Initial sensor frame, not paper coordinates.<br>Large drift remains; neither view is a verified pen-tip path.')])
    fig.write_html(str(out/'interactive_3d.html'), include_plotlyjs=True, full_html=True)
    static.suptitle('Exploratory 3D integration - NOT recovered handwriting\nCommon scales; green=start, red=end; initial sensor frame')
    static.tight_layout()
    static.savefig(out/'trajectory_3d.png',dpi=150)
    plt.close(static)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    parser.add_argument('--out', type=Path, default=Path('captures/imu_preview'))
    parser.add_argument('--three-d', action='store_true', help='Export offline 3D HTML and PNG; requires plotly')
    args = parser.parse_args()
    with args.csv.open() as stream:
        rows = list(csv.DictReader(stream))
    fields = ['t_seconds','ax_m_s2','ay_m_s2','az_m_s2','gx_rad_s','gy_rad_s','gz_rad_s']
    data = np.array([[float(row[k]) for k in fields] for row in rows])
    t = data[:, 0] - data[0, 0]
    accel, gyro = data[:, 1:4], data[:, 4:7]
    linear, velocity, position, constrained = reconstruct(t, accel, gyro)
    args.out.mkdir(parents=True, exist_ok=True)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(3, 1, figsize=(11, 9), sharex=True)
    for ax, vector, title, units in zip(axes, [accel, gyro, linear],
            ['Raw acceleration (includes gravity)', 'Raw angular velocity',
             'Estimated acceleration in initial sensor frame (assumptions apply)'],
            ['m/s^2','rad/s','m/s^2']):
        for j, name in enumerate('XYZ'):
            ax.plot(t, vector[:, j], label=name, linewidth=1)
        ax.set(title=title, ylabel=units)
        ax.grid(alpha=.25)
        ax.legend(loc='upper right')
    axes[-1].set_xlabel('Elapsed time (s)')
    fig.tight_layout()
    fig.savefig(args.out/'signals.png', dpi=140)
    plt.close(fig)
    fig, axes = plt.subplots(2, 3, figsize=(12, 8))
    for row, (path, name) in enumerate([(position, 'Unconstrained integration'),
                                      (constrained, 'Assumed zero final velocity')]):
        for col, (i,j) in enumerate([(0,1),(0,2),(1,2)]):
            ax=axes[row,col]
            ax.plot(path[:,i],path[:,j],linewidth=1)
            ax.scatter(path[0,i],path[0,j],c='green',label='Start',zorder=3)
            ax.scatter(path[-1,i],path[-1,j],c='red',marker='x',label='End',zorder=3)
            ax.set(title=name, xlabel='XYZ'[i]+' (estimated m)',ylabel='XYZ'[j]+' (estimated m)')
            ax.axis('equal'); ax.grid(alpha=.25)
    axes[0,0].legend()
    fig.suptitle('Exploratory IMU integration - NOT recovered handwriting\nInitial sensor frame; unknown paper plane and pen-tip offset; scales differ')
    fig.tight_layout(rect=(0,0,1,.94))
    fig.savefig(args.out/'trajectory.png', dpi=140)
    plt.close(fig)
    with (args.out/'estimated_trajectory.csv').open('w', newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(['t_seconds','raw_x_m','raw_y_m','raw_z_m','constrained_x_m','constrained_y_m','constrained_z_m'])
        writer.writerows(np.column_stack([t,position,constrained]))
    report=dict(source=str(args.csv),samples=len(t),duration_seconds=float(t[-1]),
                observed_poll_hz=float((len(t)-1)/t[-1]),
                initial_accel_norm=float(np.linalg.norm(accel[0])),
                peak_gyro_norm_rad_s=float(np.linalg.norm(gyro,axis=1).max()),
                estimated_final_velocity_m_s=velocity[-1].tolist(),
                unconstrained_extent_m=np.ptp(position,axis=0).tolist(),
                constrained_extent_m=np.ptp(constrained,axis=0).tolist())
    (args.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    (args.out/'README.md').write_text(f'''# Exploratory IMU reconstruction

Source: `{args.csv.name}`. {len(t)} samples over {t[-1]:.3f} seconds.

![Six-axis signals](signals.png)

![Approximate trajectories](trajectory.png)

These are integration diagnostics, not a recovered letter or verified pen-tip path.
The label A is supplied by the user and is not used to shape the result.

Method: integrate RAW gyro (not delta gyro) using rotation matrices, rotate RAW
acceleration to the initial sensor frame, subtract the first acceleration vector
as the gravity reference, then integrate twice with measured time intervals.
The first sample is assumed stationary; this is not established by pressing START.
Initial velocity is assumed zero. Gyro bias is not calibrated. Absolute heading,
paper plane, pen contact, and sensor-to-tip offset are unknown.

Top plots show unconstrained integration. Bottom plots additionally assume zero
final velocity and subtract a linear velocity drift. This constraint can change
the shape and is invalid if recording ends while moving. It does not establish
that the resulting path is accurate. No closure or letter-shape fitting is used.

`estimated_trajectory.csv` stores both estimates in meters; `report.json` records
the data checks and estimated extents. The original CSV and JSON are unchanged.

For reliable written-letter ground truth, compare with a camera image or tracked
pen-tip positions. Repeated labeled IMU recordings can be used for classification
without claiming accurate position reconstruction.

Reference: [Woodman, An introduction to inertial navigation](https://www.cl.cam.ac.uk/techreports/UCAM-CL-TR-696.html).
''')
    if args.three_d:
        export_3d(t, position, constrained, args.out)
        with (args.out/'README.md').open('a') as stream:
            stream.write('\n## 3D views\n\n[Rotate the offline 3D comparison](interactive_3d.html). Drag to rotate; scroll to zoom. Both plots use common axis limits.\n\n![3D comparison](trajectory_3d.png)\n')
    print(json.dumps(report,indent=2))


if __name__ == '__main__':
    main()
