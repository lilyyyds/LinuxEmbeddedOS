import sys, json, numpy as np
from pathlib import Path
from scipy.spatial.transform import Rotation as Rot
from scipy.signal import butter, filtfilt
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
f = Path(sys.argv[1]); out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
d = np.genfromtxt(f, delimiter=',', names=True); fs = 50.0
t = d['t_seconds']-d['t_seconds'][0]
a = np.c_[d['ax_m_s2'], d['ay_m_s2'], d['az_m_s2']]; g = np.c_[d['gx_rad_s'], d['gy_rad_s'], d['gz_rad_s']]
gn, an = np.linalg.norm(g, axis=1), np.linalg.norm(a, axis=1)
w = 7; m = ((gn < .25) & (abs(an-9.81) < .8)).astype(float)
still = np.convolve(np.pad(m, w//2, mode='edge'), np.ones(w)/w, 'valid') > .99
s0 = int(np.argmax(~still)); s1 = len(still)-int(np.argmax(~still[::-1]))
bias = g[:s0].mean(0); grav = a[:s0].mean(0)
R = [Rot.identity()]
for i in range(1, len(t)):
    R.append(R[-1]*Rot.from_rotvec((.5*(g[i]+g[i-1])-bias)*(t[i]-t[i-1])))
aw = np.array([R[i].apply(a[i]) for i in range(len(t))]) - grav
# world frame: z up (opposite gravity)
z = grav/np.linalg.norm(grav); x = np.cross([0, 0, 1.], z); x = x/np.linalg.norm(x) if np.linalg.norm(x) > 1e-6 else np.array([1., 0, 0]); y = np.cross(z, x)
W = np.vstack([x, y, z])
def recon(lp, hp):
    bl, al = butter(2, lp/(fs/2), 'low'); bh, ah = butter(2, hp/(fs/2), 'high')
    v = np.cumsum(filtfilt(bl, al, aw, axis=0), 0)/fs
    vh = filtfilt(bh, ah, v[s0:s1], axis=0)
    p = np.cumsum(vh, 0)/fs; p -= p[0]
    return p @ W.T
end_err = np.degrees(np.arccos(np.clip(np.dot(R[-1].inv().apply(grav), a[s1:].mean(0))/np.linalg.norm(grav)/np.linalg.norm(a[s1:].mean(0)), -1, 1)))
LP, HP = 4.0, 0.15
p = recon(LP, HP)*100; tt = t[s0:s1]
fig = plt.figure(figsize=(15, 10))
ax = fig.add_subplot(2, 2, 1, projection='3d'); sc = ax.scatter(*p.T, c=tt, s=5, cmap='viridis'); ax.plot(*p.T, c='gray', lw=.4)
ax.scatter(*p[0], c='green', s=60, label='start'); ax.scatter(*p[-1], c='red', marker='x', s=60, label='end')
ax.set(xlabel='X (cm)', ylabel='Y (cm)', zlabel='Z up (cm)', title='3D path (gravity-aligned, Z up)'); ax.legend()
for k, (i, j, nm) in enumerate([(0, 1, 'top view X-Y'), (0, 2, 'side view X-Z'), (1, 2, 'side view Y-Z')]):
    ax = fig.add_subplot(2, 3, 4+k); ax.scatter(p[:, i], p[:, j], c=tt, s=4, cmap='viridis'); ax.plot(p[:, i], p[:, j], c='gray', lw=.4)
    ax.plot(*p[0, [i, j]], 'go'); ax.plot(*p[-1, [i, j]], 'rx'); ax.axis('equal'); ax.grid(alpha=.3); ax.set_title(nm+' (cm)')
fig.colorbar(sc, ax=fig.axes[0], shrink=.6, label='time (s)')
fig.suptitle(f'{f.name}  label=A  | LP {LP} Hz, HP {HP} Hz | gyro end-gravity check {end_err:.1f} deg\nExploratory: shape depends strongly on filter choice (see sensitivity.png)')
fig.tight_layout(); fig.savefig(out/'trajectory_3d.png', dpi=110); plt.close(fig)
fig, axs = plt.subplots(2, 3, figsize=(15, 9))
for ax, (lp, hp) in zip(axs.flat, [(4, .15), (4, .3), (4, .5), (2, .3), (8, .3), (4, .8)]):
    q = recon(lp, hp)*100; ax.scatter(q[:, 0], q[:, 1], c=tt, s=4); ax.plot(q[:, 0], q[:, 1], c='gray', lw=.4); ax.axis('equal'); ax.set_title(f'top view, LP {lp} Hz HP {hp} Hz (cm)')
fig.suptitle('Sensitivity: same data, different drift filters -> different shapes'); fig.tight_layout(); fig.savefig(out/'sensitivity.png', dpi=90); plt.close(fig)
np.savetxt(out/'trajectory_cm.csv', np.c_[tt, p], delimiter=',', header='t_seconds,x_cm,y_cm,z_up_cm', comments='')
html = open(Path(__file__).parent/'viewer.html').read()
if len(sys.argv) > 3: html = html.replace('<script src="https://cdn.jsdelivr.net/npm/plotly.js-dist-min@2.35.2/plotly.min.js"></script>', '<script>'+Path(sys.argv[3]).read_text()+'</script>')
html = html.replace('__DATA__', json.dumps({'t': tt.round(3).tolist(), 'x': p[:, 0].round(3).tolist(), 'y': p[:, 1].round(3).tolist(), 'z': p[:, 2].round(3).tolist()}))
(out/'trajectory_3d.html').write_text(html)
print(json.dumps(dict(moving_window_s=[float(t[s0]), float(t[min(s1, len(t)-1)])], gyro_bias=bias.round(4).tolist(), end_gravity_err_deg=round(end_err, 2), extent_cm=np.ptp(p, 0).round(2).tolist())))
