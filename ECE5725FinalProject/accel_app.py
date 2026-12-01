"""LIS3DH capture and DTW templates. Use --desktop --simulate without Pi hardware."""
import argparse
import os
from concurrent.futures import ThreadPoolExecutor

import csv
import json
import math
import threading
import time
import uuid
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

VERSION = 1
FIELDS = ('t_seconds', 'ax_m_s2', 'ay_m_s2', 'az_m_s2')


class Recorder:
    def __init__(self, read, hz=100):
        if not math.isfinite(hz) or not 1 <= hz <= 100:
            raise ValueError('Polling rate must be 1..100 Hz')
        self.read, self.hz = read, hz
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.history = deque(maxlen=300)
        self.rows = []
        self.error = None
        self.active = False
        self.thread = None

    def start(self):
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def _loop(self):
        deadline = time.monotonic()
        while not self.stop.is_set():
            try:
                xyz = tuple(float(v) for v in self.read())
                if len(xyz) != 3 or not all(math.isfinite(v) for v in xyz):
                    raise ValueError('Invalid sensor reading')
                now = time.monotonic()
                with self.lock:
                    self.history.append((now, *xyz))
                    if self.active:
                        self.rows.append((now - self.started, *xyz))
            except Exception as exc:
                with self.lock:
                    self.error = str(exc)
                    self.active = False
                return
            deadline += 1 / self.hz
            if deadline < time.monotonic():
                deadline = time.monotonic()  # no catch-up burst of duplicate reads
            self.stop.wait(max(0, deadline - time.monotonic()))

    def begin(self):
        with self.lock:
            if self.error or self.stop.is_set():
                raise RuntimeError(self.error or 'Recorder closed')
            self.rows = []
            self.started = time.monotonic()
            self.active = True

    def finish(self):
        with self.lock:
            self.active = False
            return list(self.rows)

    def recorded(self):
        with self.lock:
            return list(self.rows)

    def recent(self):
        with self.lock:
            return list(self.history)

    def close(self):
        self.stop.set()
        if self.thread:
            self.thread.join(timeout=2)
            if self.thread.is_alive():
                raise RuntimeError('Sensor read did not stop; restart process')


def quality(rows):
    duration = rows[-1][0] - rows[0][0] if len(rows) > 1 else 0
    gaps = np.diff([r[0] for r in rows])
    return dict(sample_count=len(rows), duration_seconds=duration,
                actual_read_hz=(len(rows) - 1) / duration if duration > 0 else 0,
                max_gap_seconds=float(max(gaps)) if len(gaps) else 0)


def write_metadata(path, metadata):
    path = Path(path).with_suffix('.json')
    temp = path.with_suffix('.json.tmp')
    temp.write_text(json.dumps(metadata, indent=2, allow_nan=False), encoding='utf-8')
    temp.replace(path)


def save_recording(folder, rows, metadata):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    identifier = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S') + '_' + uuid.uuid4().hex[:12]
    path = folder / (identifier + '.csv')
    with path.open('x', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(FIELDS)
        writer.writerows(rows)
    info = dict(metadata, sample_id=identifier, format_version=VERSION,
                created_utc=datetime.now(timezone.utc).isoformat(), **quality(rows))
    write_metadata(path, info)
    return path


def read_recording(path):
    with Path(path).open(newline='', encoding='utf-8') as stream:
        return [tuple(float(row[k]) for k in FIELDS) for row in csv.DictReader(stream)]


def features(rows, points=64):
    a = np.asarray(rows, dtype=float)
    if a.ndim != 2 or a.shape[1] != 4 or len(a) < 20 or not np.isfinite(a).all():
        raise ValueError('Need at least 20 finite samples')
    t, xyz = a[:, 0], a[:, 1:]
    if np.any(np.diff(t) <= 0) or t[-1] - t[0] < .25:
        raise ValueError('Invalid timestamps or recording too short')
    if np.max(np.diff(t)) > .1:
        raise ValueError('Sampling gap over 100 ms')
    if np.max(np.abs(xyz)) >= 4 * 9.80665 * .98:
        raise ValueError('Sensor near 4g saturation')
    centered = xyz - np.mean(xyz, axis=0)
    if np.sqrt(np.mean(centered ** 2)) < .08:
        raise ValueError('Too little motion')
    # Baseline removal is NOT rotation compensation or true gravity removal.
    grid = np.linspace(t[0], t[-1], points)
    return np.stack([np.interp(grid, t, centered[:, k]) for k in range(3)], axis=1)


def dtw(a, b):
    previous = np.full(len(b) + 1, np.inf)
    previous[0] = 0.
    for row in a:
        current = np.full(len(b) + 1, np.inf)
        for j, other in enumerate(b, 1):
            current[j] = np.linalg.norm(row - other) + min(previous[j], current[j-1], previous[j-1])
        previous = current
    return float(previous[-1] / (len(a) + len(b)))


def classify(sample, templates, threshold=None):
    if threshold is not None and (not math.isfinite(threshold) or threshold < 0):
        raise ValueError('Threshold must be finite and nonnegative')
    if not templates:
        return dict(status='no_templates', label=None)
    distance, nearest = min((dtw(sample, values), label) for label, values in templates)
    return dict(status='uncalibrated' if threshold is None else 'matched',
                label=None if threshold is None else (nearest if distance <= threshold else 'unknown'),
                nearest=nearest, distance=distance, threshold=threshold)


def load_templates(folder, simulation=False):
    bank, warnings = [], []
    for path in sorted(Path(folder).glob('*.json')):
        try:
            meta = json.loads(path.read_text(encoding='utf-8'))
            if not meta.get('template') or meta.get('simulation') != simulation:
                continue
            if meta.get('status') not in (None, 'ok'):
                continue
            bank.append((meta['label'], features(read_recording(path.with_suffix('.csv')))))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            warnings.append(f'{path.name}: {exc}')
    return bank, warnings


def arguments(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--desktop', action='store_true')
    p.add_argument('--simulate', action='store_true')
    p.add_argument('--headless', action='store_true', help='Record once without a screen')
    p.add_argument('--seconds', type=float, default=3, help='Headless recording duration')
    p.add_argument('--out', type=Path, default=Path(__file__).parent / 'motion_data')
    p.add_argument('--address', type=lambda x: int(x, 0), default=0x18)
    p.add_argument('--writer', default='writer01')
    p.add_argument('--session', default=time.strftime('%Y%m%d_%H%M%S'))
    p.add_argument('--labels', default='A,B,C,other')
    p.add_argument('--threshold', type=float, help='DTW rejection threshold from held-out validation data')
    p.add_argument('--max-seconds', type=float, default=10)
    p.add_argument('--countdown', type=float, default=2)
    p.add_argument('--touch-flip', choices=('xy', 'x', 'y', 'none'), default='xy')
    p.add_argument('--touch-debug', action='store_true', help='Show touch coordinates without activating buttons; Ctrl+C to exit')
    args = p.parse_args(argv)
    args.labels = [s.strip() for s in args.labels.split(',') if s.strip()]
    if not args.labels or any(len(s) > 16 for s in args.labels):
        p.error('Provide labels of 1..16 characters')
    if args.address not in (0x18, 0x19):
        p.error('LIS3DH address must be 0x18 or 0x19')
    for name in ('seconds', 'max_seconds'):
        if not math.isfinite(getattr(args, name)) or not .3 <= getattr(args, name) <= 60:
            p.error(name + ' must be .3..60')
    if not math.isfinite(args.countdown) or not 0 <= args.countdown <= 10:
        p.error('countdown must be 0..10')
    if args.threshold is not None and (not math.isfinite(args.threshold) or args.threshold < 0):
        p.error('threshold must be finite and nonnegative')
    return args


def source(args):
    if args.simulate:
        start = time.monotonic()
        def read():
            t = time.monotonic() - start
            return math.sin(5*t), .6*math.cos(3*t), 9.81 + .2*math.sin(7*t)
        return read, lambda: None
    import board
    import adafruit_lis3dh
    bus = board.I2C()
    try:
        sensor = adafruit_lis3dh.LIS3DH_I2C(bus, address=args.address)
        sensor.range = adafruit_lis3dh.RANGE_4_G
        sensor.data_rate = adafruit_lis3dh.DATARATE_100_HZ
    except Exception:
        bus.deinit()
        raise
    return lambda: sensor.acceleration, bus.deinit


def process(args, rows, label, error=None):
    metadata = dict(label=label, writer_id=args.writer, session_id=args.session,
                    simulation=args.simulate, sensor='simulation' if args.simulate else 'LIS3DH',
                    address=hex(args.address), range_g=4, sensor_odr_hz=100,
                    target_read_hz=100, units='m/s^2', template=False,
                    status='sensor_error' if error else 'saved', error=error)
    path = save_recording(args.out, rows, metadata)  # raw data comes first
    metadata = json.loads(path.with_suffix('.json').read_text())
    try:
        if error:
            raise ValueError(error)
        values = features(rows)
        templates, warnings = load_templates(args.out, args.simulate)
        result = classify(values, templates, args.threshold)
        metadata.update(status='ok', result=result, template_warnings=warnings)
    except ValueError as exc:
        metadata.update(status='invalid' if not error else 'sensor_error', error=str(exc))
        result = dict(status='invalid', message=str(exc))
    write_metadata(path, metadata)
    return path, result, metadata


class App:
    def __init__(self, args, recorder):
        import pygame
        self.pg, self.args, self.recorder = pygame, args, recorder
        pygame.init()
        self.screen = pygame.display.set_mode((320, 240))
        pygame.display.set_caption('LIS3DH motion capture')
        self.font = pygame.font.Font(None, 22)
        self.small = pygame.font.Font(None, 18)
        self.pitft = None
        if not args.desktop:
            import pigame
            self.pitft = pigame.PiTft()
            pygame.mouse.set_visible(False)
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.state, self.running = 'READY', True
        self.mode, self.label_index = 'TEST', 0
        self.message, self.saved = '', None
        self.future = None
        self.buttons = []
        self.touch_position = None
        self.touch_raw = None
        self.touch_until = 0

    def begin(self):
        self.saved = None
        self.message = ''
        self.deadline = time.monotonic() + self.args.countdown
        self.state = 'COUNTDOWN'

    def finish(self):
        rows = self.recorder.finish()
        label = self.args.labels[self.label_index] if self.mode == 'TRAIN' else None
        self.future = self.pool.submit(process, self.args, rows, label, self.recorder.error)
        self.state = 'SAVING'

    def action(self, name):
        allowed = {
            'START': ('READY',), 'STOP': ('RECORDING',),
            'CANCEL': ('COUNTDOWN',), 'MODE': ('READY',), 'LABEL': ('READY',),
            'NEXT': ('RESULT',), 'ADD TEMPLATE': ('RESULT',),
        }
        if name in allowed and self.state not in allowed[name]:
            return  # Ignore stale queued touches after a state transition.
        if name == 'QUIT':
            if self.state == 'RECORDING':
                self.finish()
            self.running = False
        elif name == 'START' and not self.recorder.error:
            self.begin()
        elif name == 'STOP':
            self.finish()
        elif name == 'CANCEL':
            self.state = 'READY'
        elif name == 'MODE':
            self.mode = 'TRAIN' if self.mode == 'TEST' else 'TEST'
        elif name == 'LABEL':
            self.label_index = (self.label_index + 1) % len(self.args.labels)
        elif name == 'NEXT':
            self.state, self.message = 'READY', ''
        elif name == 'ADD TEMPLATE' and self.saved and self.mode == 'TRAIN':
            path, result, meta = self.saved
            if meta['status'] == 'ok':
                try:
                    meta = dict(meta, template=True)
                    write_metadata(path, meta)
                    self.saved = path, result, meta
                    self.message = 'Template added'
                except OSError as exc:
                    self.message = 'Save failed: ' + str(exc)

    def update(self):
        if self.pitft:
            self.pitft.update()
        for event in self.pg.event.get():
            if event.type == self.pg.QUIT or (event.type == self.pg.KEYDOWN and event.key in (self.pg.K_q, self.pg.K_ESCAPE)):
                self.action('QUIT')
            elif event.type in (self.pg.MOUSEBUTTONDOWN, self.pg.MOUSEBUTTONUP, self.pg.MOUSEMOTION):
                if event.type == self.pg.MOUSEMOTION and not any(event.buttons):
                    continue
                x, y = event.pos
                if not self.args.desktop:
                    if 'x' in self.args.touch_flip:
                        x = 319-x
                    if 'y' in self.args.touch_flip:
                        y = 239-y
                self.touch_raw = event.pos
                self.touch_position = (x, y)
                self.touch_until = time.monotonic() + 2
                if event.type != self.pg.MOUSEBUTTONUP or self.args.touch_debug:
                    continue
                for name, rect in self.buttons:
                    if rect.collidepoint((x, y)):
                        self.action(name)
                        break
        if self.state == 'COUNTDOWN' and time.monotonic() >= self.deadline:
            try:
                self.recorder.begin()
                self.started = time.monotonic()
                self.state = 'RECORDING'
            except RuntimeError as exc:
                self.state, self.message = 'READY', str(exc)
        if self.state == 'RECORDING' and (self.recorder.error or time.monotonic()-self.started >= self.args.max_seconds):
            self.finish()
        if self.state == 'SAVING' and self.future.done():
            try:
                self.saved = self.future.result()
                self.message = 'Raw CSV saved'
                print(self.saved[0], self.saved[1], flush=True)
            except Exception as exc:
                self.message = 'Save failed: ' + str(exc)
            self.state = 'RESULT'

    def text(self, text, x, y, color=(235, 240, 245), small=False):
        font = self.small if small else self.font
        self.screen.blit(font.render(str(text), True, color), (x, y))

    def button(self, name, label, rect, color=(30, 90, 140)):
        rect = self.pg.Rect(rect)
        self.pg.draw.rect(self.screen, color, rect, border_radius=5)
        font = self.small if len(label) > 10 else self.font
        txt = font.render(label, True, (255, 255, 255))
        self.screen.blit(txt, txt.get_rect(center=rect.center))
        self.buttons.append((name, rect))

    def draw(self):
        self.screen.fill((14, 20, 29))
        self.buttons = []
        self.text('SIMULATION' if self.args.simulate else 'LIS3DH / m/s2', 6, 4, (255, 190, 70))
        self.text(self.state, 210, 4, small=True)
        if self.state == 'READY':
            self.button('MODE', self.mode, (5, 27, 100, 27))
            if self.mode == 'TRAIN':
                self.button('LABEL', self.args.labels[self.label_index], (110, 27, 90, 27))
        else:
            self.text(self.mode + (' / '+self.args.labels[self.label_index] if self.mode == 'TRAIN' else ''), 6, 30)
        history = self.recorder.recent()
        if history:
            xyz = history[-1][1:]
            self.text('X %.2f  Y %.2f  Z %.2f' % xyz, 6, 58, small=True)
        if self.state == 'RESULT':
            if self.saved:
                _, result, meta = self.saved
                self.text('%d pts / %.1f Hz' % (meta['sample_count'], meta['actual_read_hz']), 6, 86)
                status = result['status']
                if status == 'no_templates':
                    self.text('No templates: use TRAIN', 6, 111)
                elif status == 'invalid':
                    self.text('Invalid: '+result['message'][:35], 6, 111, small=True)
                else:
                    self.text('Nearest: '+result['nearest']+'  d=%.3f' % result['distance'], 6, 111)
                    self.text('Set threshold to classify' if status == 'uncalibrated' else 'Result: '+result['label'], 6, 136)
            self.text(self.message[:48], 6, 164, small=True)
        else:
            # Three centered strips; latest baseline is for display only.
            colors = ((240, 90, 80), (60, 210, 140), (80, 160, 255))
            for axis, color in enumerate(colors):
                center = 91 + axis*29
                self.pg.draw.line(self.screen, (45, 55, 65), (6, center), (314, center))
                if len(history) > 1:
                    baseline = sum(r[axis+1] for r in history)/len(history)
                    pts = [(6+i*308/(len(history)-1), center-max(-12, min(12, (r[axis+1]-baseline)*6))) for i, r in enumerate(history)]
                    self.pg.draw.lines(self.screen, color, False, pts)
            if self.state == 'COUNTDOWN':
                self.text('Hold still: %.1f' % max(0, self.deadline-time.monotonic()), 6, 170)
            elif self.state == 'RECORDING':
                rows = self.recorder.recorded()
                self.text('%.1fs  %d pts  %.1f Hz' % (time.monotonic()-self.started, len(rows), quality(rows)['actual_read_hz']), 6, 170)
            else:
                self.text((self.recorder.error or self.message or 'Other hand operates screen')[:47], 6, 170, small=True)
        if self.state == 'READY':
            self.button('START', 'START', (5, 198, 150, 37), (0, 120, 75))
            self.button('QUIT', 'QUIT', (165, 198, 150, 37))
        elif self.state == 'RECORDING':
            self.button('STOP', 'STOP', (5, 198, 310, 37), (165, 45, 45))
        elif self.state == 'COUNTDOWN':
            self.button('CANCEL', 'CANCEL', (5, 198, 310, 37))
        elif self.state == 'RESULT':
            self.button('NEXT', 'NEXT', (5, 198, 100, 37))
            if self.saved and self.mode == 'TRAIN' and self.saved[2]['status'] == 'ok' and not self.saved[2].get('template'):
                self.button('ADD TEMPLATE', 'ADD TEMPLATE', (110, 198, 205, 37), (0, 120, 75))
            else:
                self.button('QUIT', 'QUIT', (110, 198, 205, 37))
        if self.args.touch_debug:
            self.pg.draw.rect(self.screen, (14, 20, 29), (0, 154, 320, 21))
            self.text('TOUCH DEBUG: buttons off / Ctrl+C', 5, 155, small=True)
        if self.touch_position is not None and time.monotonic() < self.touch_until:
            x, y = self.touch_position
            self.pg.draw.rect(self.screen, (14, 20, 29), (0, 177, 320, 20))
            rx, ry = self.touch_raw
            self.text(f'Raw {rx},{ry} -> Screen {x},{y}', 5, 178, small=True)
            # Use exactly the hit-test position, not the untransformed mouse cursor.
            color = (255, 220, 0)
            self.pg.draw.circle(self.screen, color, (x, y), 8, 2)
            self.pg.draw.line(self.screen, color, (x-11, y), (x+11, y), 2)
            self.pg.draw.line(self.screen, color, (x, y-11), (x, y+11), 2)
        self.pg.display.flip()

    def close(self):
        self.pool.shutdown(wait=True)
        if self.future and self.saved is None:
            try:
                print('Final recording:', self.future.result()[0])
            except Exception as exc:
                print('Final recording failed:', exc)
        if self.pitft:
            del self.pitft
        self.pg.quit()


def main(argv=None):
    args = arguments(argv)
    # Simulated recordings and template banks never mix with real ones.
    args.out = args.out / ('simulation' if args.simulate else 'real')
    if not args.desktop and not args.headless:
        os.environ['SDL_VIDEODRIVER'] = 'kmsdrm'
        os.environ['DISPLAY'] = ''
    read, cleanup = source(args)
    recorder = Recorder(read)
    app = None
    recorder.start()
    try:
        if args.headless:
            recorder.begin()
            end = time.monotonic() + args.seconds
            while time.monotonic() < end and not recorder.error:
                time.sleep(.01)
            print(process(args, recorder.finish(), None, recorder.error))
        else:
            app = App(args, recorder)
            clock = app.pg.time.Clock()
            while app.running:
                app.update()
                app.draw()
                clock.tick(30)
    except KeyboardInterrupt:
        if recorder.active:
            print(process(args, recorder.finish(), None, 'interrupted'))
    finally:
        try:
            recorder.close()
        finally:
            if app:
                app.close()
            cleanup()


if __name__ == '__main__':
    main()
