"""Build an interactive 3D viewer (with a recording dropdown) for every IMU CSV.

    python3 imu_viewer.py                       # default: imu_data/real -> captures/imu_viewer
    python3 imu_viewer.py --data DIR --out DIR
    python3 imu_viewer.py --force               # recompute every recording

Incremental: each recording's reconstruction is cached in <out>/cache/<name>.json.
A recording is recomputed only if it is new, its CSV changed (size/mtime), or
ALGO_VERSION changed. The HTML page is rebuilt from the cache every run.
Open <out>/index.html in a browser. Requires numpy only.

Method (exploratory, NOT ground truth): detect still periods at start/end,
estimate gyro bias + gravity from the start, integrate gyro for orientation,
rotate acceleration into a gravity-aligned frame (Z up), remove gravity,
low-pass, integrate to velocity, high-pass to remove drift, integrate to position.
The resulting shape depends strongly on the filter settings. The viewer compares
velocity HP cutoffs 0, 0.075, 0.15 (previous), and 0.30 Hz, all with acceleration
LP 4 Hz. Stronger filtering is not a claim of higher reconstruction accuracy.

The page offers 2D views (gravity defines 'up'): auto best-fit plane,
air/wall (vertical plane) and table (seen from above), plus a mirror toggle,
because left/right and heading cannot be observed by the IMU. All of this
needs the pen held still for ~1 s after START so gravity can be measured.
"""
import argparse
import csv
import json
import math
import shutil
import sys
from pathlib import Path

import numpy as np

ALGO_VERSION = 3
LOWPASS_HZ = 4.0
HIGHPASS_HZ = 0.15
GRAVITY = 9.81
ROOT = Path(__file__).resolve().parent
FIELDS = ['t_seconds', 'ax_m_s2', 'ay_m_s2', 'az_m_s2', 'gx_rad_s', 'gy_rad_s', 'gz_rad_s']


# ---------- small numpy-only signal helpers ----------
def butter2(cutoff, fs, kind):
    """2nd-order Butterworth via bilinear transform -> (b, a)."""
    k = math.tan(math.pi * cutoff / fs)
    norm = 1 / (1 + math.sqrt(2) * k + k * k)
    a = np.array([1, 2 * (k * k - 1) * norm, (1 - math.sqrt(2) * k + k * k) * norm])
    if kind == 'low':
        b = np.array([k * k, 2 * k * k, k * k]) * norm
    else:
        b = np.array([1, -2, 1]) * norm
    return b, a


def lfilter(b, a, x, zi):
    y = np.empty_like(x)
    z = zi.copy()
    for i, xi in enumerate(x):
        yi = b[0] * xi + z[0]
        z[0] = b[1] * xi - a[1] * yi + z[1]
        z[1] = b[2] * xi - a[2] * yi
        y[i] = yi
    return y


def filtfilt(b, a, x):
    """Zero-phase filter along axis 0 (same padding/initial state idea as scipy)."""
    x = np.asarray(x, dtype=float)
    pad = min(9, len(x) - 1)
    comp = np.array([[-a[1], 1.0], [-a[2], 0.0]])
    zi = np.linalg.solve(np.eye(2) - comp, b[1:] - a[1:] * b[0])
    out = np.empty_like(x)
    for j in range(x.shape[1]):
        s = x[:, j]
        ext = np.concatenate([2 * s[0] - s[pad:0:-1], s, 2 * s[-1] - s[-2:-pad - 2:-1]])
        y = lfilter(b, a, ext, zi * ext[0])
        y = lfilter(b, a, y[::-1], zi * y[-1])[::-1]
        out[:, j] = y[pad:len(y) - pad]
    return out


def rotvec_to_matrix(v):
    ang = np.linalg.norm(v)
    if ang < 1e-12:
        return np.eye(3)
    x, y, z = v / ang
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + math.sin(ang) * k + (1 - math.cos(ang)) * (k @ k)


def cumtrapz(t, v):
    out = np.zeros_like(v)
    out[1:] = np.cumsum(np.diff(t)[:, None] * (v[1:] + v[:-1]) / 2, axis=0)
    return out


def project_2d(p):
    """2D views of a gravity-aligned path p (cm, Z up). Each view starts at (0, 0).

    table: drop Z (writing on a horizontal surface, seen from above).
    wall:  vertical plane through the main horizontal direction, Z stays up
           (writing in the air or on a wall in front of you).
    auto:  best-fit plane of the path; if it is within 35 deg of horizontal use
           'table', otherwise keep 'up' as gravity projected into that plane.
    Left/right (mirror) and in-plane heading are not observable from the IMU.
    """
    c = p - p.mean(0)
    normal = np.linalg.svd(c, full_matrices=False)[2][2]
    tilt = float(np.degrees(np.arccos(min(1.0, abs(normal[2])))))  # 0 = horizontal plane
    table = p[:, :2]
    h = c[:, :2]
    u = np.linalg.svd(h, full_matrices=False)[2][0] if np.ptp(h) > 0 else np.array([1.0, 0])
    wall = np.c_[p[:, :2] @ u, p[:, 2]]
    if tilt < 35:
        auto = table
    else:
        up = np.array([0, 0, 1.0]) - normal[2] * normal
        up /= np.linalg.norm(up)
        right = np.cross(up, normal)
        auto = np.c_[p @ right, p @ up]
    views = {}
    for name, q in (('auto', auto), ('table', table), ('wall', wall)):
        q = q - q[0]
        views[name] = [np.round(q[:, 0], 3).tolist(), np.round(q[:, 1], 3).tolist()]
    # angle between the best-fit plane and vertical (0 = vertical wall, 90 = table)
    return views, round(90 - tilt, 1)


# ---------- reconstruction ----------
def reconstruct(csv_path, highpass_hz=None):
    highpass_hz = HIGHPASS_HZ if highpass_hz is None else highpass_hz
    if not math.isfinite(highpass_hz) or not 0 <= highpass_hz <= 1:
        raise ValueError('High-pass cutoff must be finite and between 0 and 1 Hz')
    with csv_path.open() as f:
        rows = list(csv.DictReader(f))
    data = np.array([[float(r[k]) for k in FIELDS] for r in rows])
    if len(data) < 30 or not np.isfinite(data).all():
        raise ValueError(f'need >=30 finite samples, got {len(data)}')
    t = data[:, 0] - data[0, 0]
    if np.any(np.diff(t) <= 0):
        raise ValueError('timestamps not strictly increasing')
    acc, gyr = data[:, 1:4], data[:, 4:7]
    fs = 1 / np.median(np.diff(t))
    warnings = []

    gn, an = np.linalg.norm(gyr, axis=1), np.linalg.norm(acc, axis=1)
    w = 7
    ok = ((gn < 0.25) & (np.abs(an - GRAVITY) < 0.8)).astype(float)
    still = np.convolve(np.pad(ok, w // 2, mode='edge'), np.ones(w) / w, 'valid') > 0.99
    s0 = int(np.argmax(~still)) if not still.all() else len(t) // 2
    s1 = len(t) - int(np.argmax(~still[::-1])) if not still.all() else len(t) // 2 + 1
    if s0 < 5:
        warnings.append('No still period at start: gyro bias / gravity taken from first 5 samples.')
        s0 = 5
    if s1 >= len(t):
        warnings.append('No still period at end.')
        s1 = len(t)
    if s1 - s0 < 20:
        raise ValueError('moving segment too short')

    bias, grav = gyr[:s0].mean(0), acc[:s0].mean(0)
    rots = [np.eye(3)]
    for i in range(1, len(t)):
        rots.append(rots[-1] @ rotvec_to_matrix((0.5 * (gyr[i] + gyr[i - 1]) - bias) * (t[i] - t[i - 1])))
    rots = np.array(rots)
    aw = np.einsum('nij,nj->ni', rots, acc) - grav

    end_err = None
    if s1 < len(t):
        pred = rots[-1].T @ grav
        meas = acc[s1:].mean(0)
        end_err = float(np.degrees(np.arccos(np.clip(pred @ meas / np.linalg.norm(pred) / np.linalg.norm(meas), -1, 1))))

    # gravity-aligned world frame, Z up
    z = grav / np.linalg.norm(grav)
    x = np.cross([0, 0, 1.0], z)
    x = x / np.linalg.norm(x) if np.linalg.norm(x) > 1e-6 else np.array([1.0, 0, 0])
    world = np.vstack([x, np.cross(z, x), z])

    lp = min(LOWPASS_HZ, 0.45 * fs)
    v = cumtrapz(t, filtfilt(*butter2(lp, fs, 'low'), aw))
    seg = slice(s0, s1)
    if highpass_hz >= fs / 2:
        raise ValueError('High-pass cutoff must be below Nyquist frequency')
    vh = filtfilt(*butter2(highpass_hz, fs, 'high'), v[seg]) if highpass_hz else v[seg]
    p = cumtrapz(t[seg], vh)
    p = (p - p[0]) @ world.T * 100  # cm
    if s0 == 5 and warnings:
        warnings[0] = ('No still period after START: the vertical direction is unreliable, '
                       'so 3D and 2D shapes are likely wrong. Hold the pen still ~1 s before writing.')
    with np.errstate(all='ignore'):  # spurious matmul warnings from macOS Accelerate
        views, plane_tilt = project_2d(p)
    return dict(
        t=np.round(t[seg], 3).tolist(),
        x=np.round(p[:, 0], 3).tolist(), y=np.round(p[:, 1], 3).tolist(), z=np.round(p[:, 2], 3).tolist(),
        views=views, plane_tilt_deg=plane_tilt,
        info=dict(samples=len(t), duration_s=round(float(t[-1]), 2), rate_hz=round(float(fs), 1),
                  moving_s=[round(float(t[s0]), 2), round(float(t[min(s1, len(t) - 1)]), 2)],
                  end_gravity_err_deg=None if end_err is None else round(end_err, 2),
                  extent_cm=np.round(np.ptp(p, 0), 1).tolist(),
                  peak_gyro_rad_s=round(float(gn.max()), 2),
                  lowpass_hz=lp, highpass_hz=highpass_hz),
        warnings=warnings)


FILTER_PRESETS = {'current': 0.15, 'light': 0.075, 'strong': 0.30, 'lowpass_only': 0.0}


def reconstruct_filters(csv_path):
    """Apply the same presets to every recording, without using its label."""
    variants = {key: reconstruct(csv_path, highpass_hz=hz)
                for key, hz in FILTER_PRESETS.items()}
    return dict(variants['current'], variants=variants)


# ---------- HTML ----------
PAGE = r"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>IMU 3D Viewer</title>
__PLOTLY__
<style>
  html,body{margin:0;height:100%;font-family:system-ui,-apple-system,sans-serif;background:#fff;color:#222}
  body{display:flex;flex-direction:column}
  header{padding:10px 16px 4px}
  .row{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
  h1{font-size:16px;margin:0}
  select{font:inherit;font-size:14px;padding:5px 8px;border:1px solid #ccc;border-radius:6px;background:#fff;max-width:100%}
  .nav{padding:4px 10px}
  .sub{font-size:12px;color:#666;margin-top:4px}
  .info{font-size:12px;color:#444;margin-top:4px;font-variant-numeric:tabular-nums}
  .warn{font-size:12px;color:#b35900;margin-top:2px}
  #p{flex:1;min-height:300px}
  .ctl{display:flex;align-items:center;gap:10px;padding:8px 16px 14px;font-size:13px}
  .ctl input[type=range]{flex:1}
  button{font:inherit;padding:4px 12px;border:1px solid #ccc;border-radius:6px;background:#f6f6f6;cursor:pointer}
  #tl{min-width:64px;text-align:right;font-variant-numeric:tabular-nums}
</style></head>
<body>
<header>
  <div class="row">
    <h1>IMU 3D path</h1>
    <button class="nav" id="prev" title="Previous recording">‹</button>
    <select id="sel"></select>
    <button class="nav" id="next" title="Next recording">›</button>
    <select id="view" title="View">
      <option value="auto">2D · auto plane</option>
      <option value="wall">2D · air / wall (vertical)</option>
      <option value="table">2D · table (from above)</option>
      <option value="3d">3D</option>
    </select>
    <select id="filter" title="Velocity drift filtering">
      <option value="strong" selected>Filter: stronger (HP 0.30 Hz)</option>
      <option value="current">Filter: previous (HP 0.15 Hz)</option>
      <option value="light">Filter: lighter (HP 0.075 Hz)</option>
      <option value="lowpass_only">Filter: LP only (no drift HP)</option>
    </select>
    <button class="nav" id="mirror" title="Mirror left/right (2D)">⇋ Mirror</button>
  </div>
  <div class="sub">All options use acceleration LP 4 Hz. Stronger velocity high-pass reduces drift but can distort strokes. Similarity to a letter is not accuracy.</div>
  <div class="sub" id="sub"></div>
  <div class="info" id="info"></div>
  <div class="warn" id="warn"></div>
</header>
<div id="p"></div>
<div class="ctl">
  <button id="play">▶ Play</button>
  <input id="s" type="range" min="1" value="1">
  <span id="tl"></span>
</div>
<script>
const REC=__DATA__;
const sel=document.getElementById('sel'), s=document.getElementById('s'), tl=document.getElementById('tl'),
      btn=document.getElementById('play'), info=document.getElementById('info'), warn=document.getElementById('warn');
REC.forEach((r,i)=>{const o=document.createElement('option');o.value=i;o.textContent=r.label+' | '+r.id;sel.appendChild(o);});
const viewSel=document.getElementById('view'), mirBtn=document.getElementById('mirror'), sub=document.getElementById('sub');
const filterSel=document.getElementById('filter');
let d,n,timer=null,cur=0,X,Y,Z,is3d,mirror=false;
try{viewSel.value=localStorage.getItem('imuViewerView')||'auto';mirror=localStorage.getItem('imuViewerMirror')==='1';}catch(e){}
if(!['auto','wall','table','3d'].includes(viewSel.value)) viewSel.value='auto';
const pad=a=>{const lo=Math.min(...a),hi=Math.max(...a),m=(hi-lo)*0.05||1;return [lo-m,hi+m];};
const VIEWNOTE={auto:'2D on the best-fit plane of the path, up = gravity',wall:'2D on a vertical plane (air / wall writing), up = gravity',
  table:'2D seen from above (writing on a table); in-plane rotation unknown',"3d":'3D, Z up. Drag to rotate, scroll to zoom'};
function stop(){if(timer){clearInterval(timer);timer=null;}btn.textContent='▶ Play';}
function colorbar(){return {title:{text:'t (s)',side:'right'},orientation:'h',x:0.5,xanchor:'center',y:is3d?-0.02:-0.14,yanchor:'top',len:0.6,thickness:10};}
function render(){
  stop(); const r=d, v=viewSel.value; is3d=v==='3d';
  if(is3d){X=r.x;Y=r.y;Z=r.z;}else{X=r.views[v][0].map(a=>mirror?-a:a);Y=r.views[v][1];Z=null;}
  mirBtn.style.display=is3d?'none':''; mirBtn.style.fontWeight=mirror?'700':'400';
  sub.textContent=`Exploratory reconstruction (NOT ground truth), cm. ${VIEWNOTE[v]}${is3d?'':(mirror?' · mirrored':'')}. Color = time (purple → yellow), green dot = start, red × = pen now.`;
  const t3=is3d?'scatter3d':'scatter', last=n-1;
  const pts=(k)=>is3d?{x:[X[k]],y:[Y[k]],z:[Z[k]]}:{x:[X[k]],y:[Y[k]]};
  const path=Object.assign({type:t3,mode:'lines+markers',name:'path',
     marker:{size:is3d?2.5:4,color:r.t,colorscale:'Viridis',cmin:r.t[0],cmax:r.t[last],colorbar:colorbar()},
     line:{color:'#aaa',width:is3d?2:1},
     hovertemplate:is3d?'t=%{marker.color:.2f}s<br>x=%{x:.1f} y=%{y:.1f} z=%{z:.1f}<extra></extra>':'t=%{marker.color:.2f}s<br>%{x:.1f}, %{y:.1f} cm<extra></extra>'},
     is3d?{x:X,y:Y,z:Z}:{x:X,y:Y});
  const layout=is3d?{margin:{l:0,r:0,t:0,b:40},showlegend:false,uirevision:r.id+filterSel.value+v,
      scene:{aspectmode:'data',xaxis:{title:'X cm',range:pad(X)},yaxis:{title:'Y cm',range:pad(Y)},zaxis:{title:'Z cm',range:pad(Z)},camera:{eye:{x:1.4,y:1.4,z:0.9}}}}
    :{margin:{l:50,r:16,t:8,b:80},showlegend:false,uirevision:r.id+filterSel.value+v+mirror,plot_bgcolor:'#fff',
      xaxis:{title:{text:'cm',standoff:4},range:pad(X),zeroline:false,gridcolor:'#eee'},
      yaxis:{title:'cm',range:pad(Y),scaleanchor:'x',scaleratio:1,zeroline:false,gridcolor:'#eee'}};
  Plotly.react('p',[path,
    Object.assign({type:t3,mode:'markers',name:'start',marker:{size:is3d?6:10,color:'#1a9850'}},pts(0)),
    Object.assign({type:t3,mode:'markers',name:'pen now',marker:{size:is3d?6:12,color:'#d73027',symbol:'x'}},pts(last))
  ],layout,{responsive:true,displaylogo:false});
  requestAnimationFrame(()=>Plotly.Plots.resize('p'));
  s.max=n; s.value=n; tl.textContent=r.t[last].toFixed(2)+' s';
}
function load(i){
  stop(); cur=i; const source=REC[i];
  const r=Object.assign({},source,source.variants[filterSel.value]);
  d=r; n=d.t.length; sel.value=i;
  try{localStorage.setItem('imuViewerSel',r.id);}catch(e){}
  const f=r.info;
  info.textContent=`${f.samples} samples · ${f.duration_s}s @ ${f.rate_hz} Hz · moving ${f.moving_s[0]}–${f.moving_s[1]}s · extent ${f.extent_cm.join(' × ')} cm · path plane ${r.plane_tilt_deg}° from vertical · peak gyro ${f.peak_gyro_rad_s} rad/s`+
    (f.end_gravity_err_deg==null?'':` · gyro end check ${f.end_gravity_err_deg}°`)+` · filters LP ${f.lowpass_hz} / HP ${f.highpass_hz} Hz`;
  warn.textContent=r.warnings.join(' ');
  render();
}
filterSel.onchange=()=>{if(REC.length)load(cur);};
new ResizeObserver(()=>{if(d)Plotly.Plots.resize('p');}).observe(document.getElementById('p'));
viewSel.onchange=()=>{try{localStorage.setItem('imuViewerView',viewSel.value);}catch(e){}render();};
mirBtn.onclick=()=>{mirror=!mirror;try{localStorage.setItem('imuViewerMirror',mirror?'1':'0');}catch(e){}render();};
function show(k){
  const u={x:[X.slice(0,k)],y:[Y.slice(0,k)],'marker.color':[d.t.slice(0,k)]}, w={x:[[X[k-1]]],y:[[Y[k-1]]]};
  if(is3d){u.z=[Z.slice(0,k)];w.z=[[Z[k-1]]];}
  Plotly.restyle('p',u,[0]); Plotly.restyle('p',w,[2]);
  tl.textContent=d.t[k-1].toFixed(2)+' s';
}
s.oninput=()=>show(+s.value);
btn.onclick=()=>{
  if(timer){stop();return;}
  if(+s.value>=n) s.value=1;
  btn.textContent='⏸ Pause';
  timer=setInterval(()=>{const k=Math.min(n,+s.value+1);s.value=k;show(k);if(k>=n)stop();},20);
};
sel.onchange=()=>load(+sel.value);
document.getElementById('prev').onclick=()=>load((+sel.value-1+REC.length)%REC.length);
document.getElementById('next').onclick=()=>load((+sel.value+1)%REC.length);
if(!REC.length){info.textContent='No recordings found.';}
else{let start=0;try{const k=REC.findIndex(r=>r.id===localStorage.getItem('imuViewerSel'));if(k>=0)start=k;}catch(e){}load(start);}
</script></body></html>
"""
CDN_TAG = '<script src="https://cdn.jsdelivr.net/npm/plotly.js-dist-min@2.35.2/plotly.min.js"></script>'


def plotly_tag(out):
    """Prefer a local plotly.min.js next to index.html (works offline); else CDN."""
    local = out / 'plotly.min.js'
    if not local.exists():
        try:
            import plotly  # optional
            src = Path(plotly.__file__).parent / 'package_data' / 'plotly.min.js'
            if src.exists():
                shutil.copy(src, local)
        except ImportError:
            pass
    return '<script src="plotly.min.js"></script>' if local.exists() else CDN_TAG


def recording_id(csv_path):
    # imu_20261130T192551_927197Z_86c94554 -> 20261130T192551_86c94554
    parts = csv_path.stem.split('_')
    if len(parts) >= 4 and parts[0] == 'imu':
        return f'{parts[1]}_{parts[-1]}'
    return csv_path.stem


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data', type=Path, default=ROOT / 'imu_data' / 'real')
    ap.add_argument('--out', type=Path, default=ROOT / 'captures' / 'imu_viewer')
    ap.add_argument('--force', action='store_true', help='recompute all recordings')
    args = ap.parse_args()
    cache_dir = args.out / 'cache'
    cache_dir.mkdir(parents=True, exist_ok=True)

    csvs = sorted(args.data.glob('*.csv'))
    new = cached = failed = 0
    records = []
    for c in csvs:
        st = c.stat()
        key = dict(size=st.st_size, mtime=st.st_mtime, algo=ALGO_VERSION, filters=FILTER_PRESETS)
        cache = cache_dir / (c.stem + '.json')
        rec = None
        if cache.exists() and not args.force:
            try:
                rec = json.loads(cache.read_text())
                if rec.get('key') != key:
                    rec = None
            except (ValueError, OSError):
                rec = None
        if rec is not None:
            cached += 1
        else:
            meta_path = c.with_suffix('.json')
            meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
            try:
                rec = reconstruct_filters(c)
            except Exception as e:  # keep going; retried on next run
                print(f'  FAILED {c.name}: {e}', file=sys.stderr)
                failed += 1
                continue
            rec.update(key=key, id=recording_id(c), source=c.name,
                       label=str(meta.get('label') or '?'), started_utc=meta.get('started_utc'))
            cache.write_text(json.dumps(rec))
            new += 1
            print(f'  new    {c.name}  label={rec["label"]}  extent={rec["info"]["extent_cm"]} cm')
        records.append(rec)

    # drop cache entries whose CSV was deleted
    alive = {c.stem for c in csvs}
    for f in cache_dir.glob('*.json'):
        if f.stem not in alive:
            f.unlink()

    records.sort(key=lambda r: r['id'], reverse=True)  # newest first
    for r in records:
        r.pop('key', None)
    html = PAGE.replace('__PLOTLY__', plotly_tag(args.out)).replace('__DATA__', json.dumps(records, separators=(',', ':')))
    index = args.out / 'index.html'
    index.write_text(html)
    print(f'{len(records)} recordings ({new} new, {cached} cached, {failed} failed) -> {index}')


if __name__ == '__main__':
    main()
