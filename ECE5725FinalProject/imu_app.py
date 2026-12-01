"""PiTFT six-axis IMU recorder with an optional desktop simulation."""
import argparse
import math
from pathlib import Path
import queue
import sys
import threading
import time

from collect_imu import record, validate_identity

HOLD_SECONDS = 1.0       # pen must stay still this long after START (gravity reference)
HOLD_GYRO_RAD_S = 0.3    # change from the START sample that counts as moving
HOLD_ACCEL_M_S2 = 1.0


class CaptureWorker(threading.Thread):
    """Own all sensor reads on one thread; keep disk and I2C work off the UI."""
    def __init__(self, read, out, hz=50., metadata=None, hold=HOLD_SECONDS):
        super().__init__(name='imu-capture')
        self.read, self.out, self.hz, self.hold = read, out, hz, hold
        self.metadata = dict(metadata or {})
        self.commands = queue.Queue()
        self.stop_event = threading.Event()
        self.shutdown = threading.Event()
        self.lock = threading.Lock()
        self.data = dict(state='ready', values=None, samples=0, elapsed=0.,
                         path=None, error='', label='', baseline=None, relative_values=None,
                         hold_moved=False)

    def snapshot(self):
        with self.lock:
            return dict(self.data)

    def update(self, **values):
        with self.lock:
            self.data.update(values)

    def begin(self, label):
        with self.lock:
            if self.data['state'] not in ('ready', 'saved') or self.shutdown.is_set():
                return False
            self.stop_event.clear()
            self.data.update(state='recording', samples=0, elapsed=0., path=None,
                             error='', label=label, baseline=None, relative_values=None, values=None,
                             hold_moved=False)
            self.commands.put(label)
        return True

    def stop_capture(self):
        self.stop_event.set()

    def close(self):
        self.shutdown.set()
        self.stop_capture()
        self.join()  # Finish files before releasing the sensor or exiting.

    def sample(self, t, values, count):
        with self.lock:
            baseline = values if count == 1 else self.data['baseline']
            relative = tuple(v - b for v, b in zip(values, baseline))
            moved = self.data['hold_moved'] or (t < self.hold and (
                math.hypot(*relative[3:]) > HOLD_GYRO_RAD_S or
                math.hypot(*relative[:3]) > HOLD_ACCEL_M_S2))
            self.data.update(values=values, baseline=baseline, relative_values=relative,
                             samples=count, elapsed=t, hold_moved=moved)

    def run(self):
        while not self.shutdown.is_set() or not self.commands.empty():
            try:
                label = self.commands.get_nowait()
            except queue.Empty:
                if self.snapshot()['state'] != 'error' and not self.shutdown.is_set():
                    try:
                        values = tuple(self.read())
                        if len(values) != 6 or not all(math.isfinite(v) for v in values):
                            raise ValueError('Invalid six-axis reading')
                        with self.lock:
                            baseline = self.data['baseline']
                            self.data.update(values=values, relative_values=(
                                tuple(v - b for v, b in zip(values, baseline))
                                if baseline is not None else None))
                    except Exception as exc:
                        self.update(state='error', error=str(exc))
                self.shutdown.wait(1 / self.hz)
                continue
            try:
                path, meta = record(self.read, self.out, hz=self.hz,
                                    metadata=dict(self.metadata, label=label),
                                    stop_requested=self.stop_event.is_set,
                                    on_sample=self.sample, zero_at_start=True)
                self.update(state='error' if meta['status'] == 'sensor_error' else 'saved',
                            path=path, error=meta.get('error', ''),
                            samples=meta['samples'], elapsed=meta['elapsed_seconds'])
            except Exception as exc:
                self.update(state='error', error=f'Save/read failed: {exc}')


def open_sensor(address):
    import board
    from adafruit_bus_device.i2c_device import I2CDevice
    from adafruit_lsm6ds import Rate, AccelRange, GyroRange
    from adafruit_lsm6ds.ism330dhcx import ISM330DHCX
    bus = board.I2C()
    try:
        response = bytearray(1)
        with I2CDevice(bus, address) as device:
            device.write_then_readinto(bytes([0x0F]), response)
        validate_identity(response[0])
        imu = ISM330DHCX(bus, address=address)
        imu.accelerometer_data_rate = Rate.RATE_104_HZ
        imu.gyro_data_rate = Rate.RATE_104_HZ
        imu.accelerometer_range = AccelRange.RANGE_4G
        imu.gyro_range = GyroRange.RANGE_500_DPS
        return bus, lambda: (*imu.acceleration, *imu.gyro)
    except BaseException:
        bus.deinit()
        raise


class IMUView:
    def __init__(self, desktop=False, touch_flip='xy'):
        from ui import Display
        self.display = Display(desktop=desktop, touch_flip=touch_flip)
        self.pg = self.display.pg
        self.font = self.pg.font.Font(None, 21)
        self.buttons = {}

    def draw(self, snap, label, simulated=False, hold=HOLD_SECONDS):
        pg, screen = self.pg, self.display.screen
        screen.fill((16, 22, 30))
        def text(value, y, color=(235, 240, 245)):
            screen.blit(self.font.render(value, True, color), (8, y))
        text('IMU RECORDER' + ('  [SIMULATED]' if simulated else ''), 5)
        holding = snap['state'] == 'recording' and snap['elapsed'] < hold
        state = f"HOLD STILL {hold - snap['elapsed']:.1f}s" if holding else snap['state'].upper()
        text(f"{state}   {snap['elapsed']:.1f}s   {snap['samples']} samples", 29,
             (255, 220, 80) if holding else (235, 240, 245))
        relative = snap.get('relative_values')
        values = relative if relative is not None else snap['values']
        for title, title_y, value_y, vector in (
                (('dAccel' if relative is not None else 'Accel') + ' (m/s^2)', 54, 75, values[:3] if values else None),
                (('dGyro' if relative is not None else 'Gyro') + ' (rad/s)', 98, 119, values[3:] if values else None)):
            text(title, title_y, (120, 190, 240))
            if vector is None:
                text('Waiting for sensor...', value_y)
            for axis, x, index in [('X', 174, 0), ('Y', 234, 1), ('Z', 294, 2)]:
                surface = self.font.render(axis, True, (120, 190, 240))
                screen.blit(surface, surface.get_rect(center=(x, title_y + 7)))
                if vector is not None:
                    value = f'{vector[index]:.2f}' if title_y == 54 else f'{vector[index]:.3f}'
                    surface = self.font.render(value, True, (235, 240, 245))
                    screen.blit(surface, surface.get_rect(center=(x - 7, value_y + 7)))
        message, color = 'START, then hold still 1s', (255, 190, 90)
        if snap['state'] == 'recording':
            if holding:
                message, color = 'HOLD STILL - measuring gravity', (255, 220, 80)
            else:
                message, color = 'WRITE NOW | STOP saves', (110, 220, 120)
            if snap.get('hold_moved'):
                message, color = 'Moved during hold - redo', (255, 90, 80)
        elif snap['state'] == 'saved':
            message = ('Saved, but moved during hold' if snap.get('hold_moved')
                       else 'Relative readings | Data saved')
            if snap.get('hold_moved'): color = (255, 90, 80)
        elif snap['state'] == 'error': message = 'ERROR - see terminal; restart app'
        text(message, 143, color)
        busy = snap['state'] == 'recording'
        specs = [('PREV', (6, 166, 53, 31), not busy),
                 ('NEXT', (261, 166, 53, 31), not busy),
                 ('STOP' if busy else 'START', (6, 202, 200, 32),
                  busy or snap['state'] in ('ready', 'saved')),
                 ('QUIT', (212, 202, 102, 32), True)]
        self.buttons = {}
        for name, box, enabled in specs:
            rect = pg.Rect(box)
            color = (40, 95, 145) if enabled else (50, 55, 60)
            if name == 'STOP': color = (160, 55, 50)
            pg.draw.rect(screen, color, rect, border_radius=5)
            surface = self.font.render(name, True, (255, 255, 255))
            screen.blit(surface, surface.get_rect(center=rect.center))
            if enabled: self.buttons[name] = rect
        surface = self.font.render('Label: ' + label, True, (255, 255, 255))
        screen.blit(surface, surface.get_rect(center=(160, 182)))
        self.display.flip()

    def events(self):
        if self.display.pitft:
            self.display.pitft.update()
        actions = []
        for ev in self.pg.event.get():
            if ev.type == self.pg.QUIT or (ev.type == self.pg.KEYDOWN and
                    ev.key in (self.pg.K_ESCAPE, self.pg.K_q)):
                actions.append('QUIT')
            elif ev.type == self.pg.MOUSEBUTTONUP and ev.button == 1:
                x, y = ev.pos
                if not self.display.desktop:
                    if 'x' in self.display.touch_flip: x = 319 - x
                    if 'y' in self.display.touch_flip: y = 239 - y
                actions.extend(name for name, rect in self.buttons.items() if rect.collidepoint(x, y))
        return actions


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--desktop', action='store_true', help='window on HDMI/VNC/laptop')
    parser.add_argument('--simulate', action='store_true', help='synthetic readings; no sensor required')
    parser.add_argument('--address', type=lambda x: int(x, 0), choices=[0x6a, 0x6b], default=0x6a)
    parser.add_argument('--touch-flip', choices=['xy', 'x', 'y', 'none'], default='xy')
    parser.add_argument('--labels', default='stationary,A,B,C,other')
    parser.add_argument('--hz', type=float, default=50.)
    parser.add_argument('--out', type=Path, default=None)
    args = parser.parse_args(argv)
    labels = [s.strip() for s in args.labels.split(',') if s.strip()]
    if not labels or any(len(s) > 16 for s in labels):
        parser.error('Provide comma-separated labels of 1 to 16 characters')
    if not math.isfinite(args.hz) or not 1 <= args.hz <= 104:
        parser.error('--hz must be between 1 and 104')
    out = args.out or Path(__file__).resolve().parent / 'imu_data' / ('simulated' if args.simulate else 'real')
    bus = worker = view = None
    try:
        view = IMUView(args.desktop, args.touch_flip)
        if args.simulate:
            read = lambda: (math.sin(time.monotonic()), 0., 9.81, 0., .02, 0.)
            metadata = dict(simulated=True, driver='simulation')
        else:
            bus, read = open_sensor(args.address)
            metadata = dict(simulated=False, driver='ISM330DHCX', who_am_i=0x6b,
                            address=args.address, sensor_odr_hz=104, accel_range_g=4,
                            gyro_range_dps=500)
        worker = CaptureWorker(read, out, args.hz, metadata)
        worker.start()
        selected, running, last_result = 0, True, None
        clock = view.pg.time.Clock()
        while running:
            snap = worker.snapshot()
            for action in view.events():
                if action == 'QUIT': running = False
                elif action == 'START': worker.begin(labels[selected])
                elif action == 'STOP': worker.stop_capture()
                elif action in ('NEXT', 'PREV') and worker.snapshot()['state'] != 'recording':
                    selected = (selected + (1 if action == 'NEXT' else -1)) % len(labels)
            result = (snap['state'], snap['path'], snap['error'])
            if result != last_result and snap['state'] in ('saved', 'error'):
                print(f"{snap['state'].upper()}: {snap['path'] or ''} {snap['error']}"
                      + ('  WARNING: pen moved during the 1 s hold; gravity reference unreliable'
                         if snap.get('hold_moved') else ''), flush=True)
                last_result = result
            view.draw(snap, labels[selected], args.simulate)
            clock.tick(30)
        return 0
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        print(f'IMU UI error: {exc}', file=sys.stderr)
        return 1
    finally:
        if worker is not None and worker.ident is not None: worker.close()
        if bus is not None: bus.deinit()
        if view is not None: view.display.close()


if __name__ == '__main__':
    sys.exit(main())
