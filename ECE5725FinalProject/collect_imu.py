"""Standalone ISM330DHCX six-axis CSV recorder. Run with --help; no piTFT needed."""
import argparse
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys
import time
from uuid import uuid4

FIELDS = ['t_seconds', 'ax_m_s2', 'ay_m_s2', 'az_m_s2',
          'gx_rad_s', 'gy_rad_s', 'gz_rad_s']


def validate_identity(identity):
    if identity != 0x6B:
        hint = 'This may be ISM330DLC; the DHCX driver is not appropriate.' if identity == 0x6A else 'Check wiring and module model.'
        raise ValueError(f'WHO_AM_I=0x{identity:02x}; expected 0x6b for DHCX. {hint}')


def record(read, out, hz=50., seconds=0., metadata=None,
           clock=time.monotonic, sleep=time.sleep, stop_requested=None, on_sample=None,
           zero_at_start=False):
    """Write complete six-axis readings; timestamps are host read-start times.

    A sensor fault ends recording with the completed rows intact. Filesystem errors
    propagate instead of being reported as successful recordings.
    """
    if not math.isfinite(hz) or not 1 <= hz <= 104:
        raise ValueError('Polling rate must be between 1 and 104 Hz')
    if not math.isfinite(seconds) or seconds < 0:
        raise ValueError('Duration must be nonnegative (0 means until Ctrl+C)')
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    name = datetime.now(timezone.utc).strftime('imu_%Y%m%dT%H%M%S_%fZ_') + uuid4().hex[:8]
    path = out / (name + '.csv')
    meta = dict(metadata or {}, started_utc=datetime.now(timezone.utc).isoformat(),
                requested_poll_hz=hz, requested_seconds=seconds, samples=0,
                status='recording', timestamp='host monotonic time at start of sequential reads',
                acceleration_units='m/s^2', gyro_units='rad/s')
    if zero_at_start:
        meta['zero_reference'] = None
    baseline = None
    path.with_suffix('.json').write_text(json.dumps(meta, indent=2), encoding='utf-8')
    start = clock()
    next_sample = start
    last_report = start
    first_t = last_t = None
    print(f'CSV: {path.resolve()}\nRecording; Ctrl+C stops and saves.', flush=True)
    with path.open('x', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(FIELDS + (['delta_' + name for name in FIELDS[1:]] if zero_at_start else []))
        try:
            while not seconds or clock() - start < seconds:
                if stop_requested is not None and stop_requested():
                    meta['status'] = 'stopped'
                    break
                t = clock() - start
                try:
                    values = tuple(read())
                    if len(values) != 6 or not all(math.isfinite(v) for v in values):
                        raise ValueError('Sensor returned an invalid six-axis sample')
                except (OSError, ValueError, RuntimeError) as exc:
                    meta.update(status='sensor_error', error=str(exc))
                    break
                relative = ()
                if zero_at_start:
                    if baseline is None:
                        baseline = values
                        meta['zero_reference'] = dict(method='first_valid_sample',
                                                     values=list(values), fields=FIELDS[1:],
                                                     t_seconds=t)
                        path.with_suffix('.json').write_text(json.dumps(meta, indent=2), encoding='utf-8')
                    relative = tuple(v - b for v, b in zip(values, baseline))
                writer.writerow([f'{t:.9f}', *values, *relative])
                meta['samples'] += 1
                if on_sample is not None:
                    on_sample(t, values, meta['samples'])
                first_t = t if first_t is None else first_t
                last_t = t
                now = clock()
                if now - last_report >= 1:
                    stream.flush()
                    print(f"{meta['samples']} samples | {t:.1f}s | accel={values[:3]} | gyro={values[3:]}", flush=True)
                    last_report = now
                next_sample += 1 / hz
                if next_sample < now:
                    next_sample = now + 1 / hz  # no catch-up burst or invented samples
                sleep(max(0., next_sample - clock()))
            else:
                meta['status'] = 'completed'
        except KeyboardInterrupt:
            meta['status'] = 'stopped'
        stream.flush()
    meta['elapsed_seconds'] = clock() - start
    meta['observed_poll_hz'] = ((meta['samples'] - 1) / (last_t - first_t)
                                 if meta['samples'] > 1 and last_t > first_t else None)
    path.with_suffix('.json').write_text(json.dumps(meta, indent=2), encoding='utf-8')
    return path, meta


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--address', type=lambda x: int(x, 0), choices=[0x6A, 0x6B], default=0x6A)
    parser.add_argument('--check', action='store_true', help='read WHO_AM_I only; do not configure or record')
    parser.add_argument('--seconds', type=float, default=0., help='duration; 0 waits for Ctrl+C')
    parser.add_argument('--hz', type=float, default=50., help='host polling target, 1–104 Hz (default 50)')
    parser.add_argument('--label', default='', help='optional sample label, e.g. A or stationary')
    parser.add_argument('--out', type=Path, default=Path(__file__).resolve().parent / 'imu_data')
    args = parser.parse_args(argv)
    if not math.isfinite(args.hz) or not 1 <= args.hz <= 104:
        parser.error('--hz must be finite and between 1 and 104')
    if not math.isfinite(args.seconds) or args.seconds < 0:
        parser.error('--seconds must be finite and nonnegative')
    bus = None
    try:
        import board
        from adafruit_bus_device.i2c_device import I2CDevice
        bus = board.I2C()
        response = bytearray(1)
        with I2CDevice(bus, args.address) as device:
            device.write_then_readinto(bytes([0x0F]), response)
        identity = response[0]
        print(f'I2C address: 0x{args.address:02x}; WHO_AM_I: 0x{identity:02x}', flush=True)
        validate_identity(identity)
        if args.check:
            print('Identity matches the DHCX driver; also confirm your module model.')
            return 0
        from adafruit_lsm6ds import Rate, AccelRange, GyroRange
        from adafruit_lsm6ds.ism330dhcx import ISM330DHCX
        imu = ISM330DHCX(bus, address=args.address)
        imu.accelerometer_data_rate = Rate.RATE_104_HZ
        imu.gyro_data_rate = Rate.RATE_104_HZ
        imu.accelerometer_range = AccelRange.RANGE_4G
        imu.gyro_range = GyroRange.RANGE_500_DPS
        path, meta = record(lambda: (*imu.acceleration, *imu.gyro), args.out,
                            hz=args.hz, seconds=args.seconds,
                            metadata=dict(driver='ISM330DHCX', who_am_i=identity,
                                          address=args.address, sensor_odr_hz=104,
                                          accel_range_g=4, gyro_range_dps=500, label=args.label))
        print(f"Saved {meta['samples']} samples ({meta['status']}): {path}")
        if meta['status'] == 'sensor_error':
            print(meta['error'], file=sys.stderr)
            return 1
        return 0
    except ImportError as exc:
        print(f'Missing library: {exc}. Install requirements-imu.txt in your Pi environment.', file=sys.stderr)
        return 1
    except (OSError, ValueError, RuntimeError) as exc:
        print(f'IMU error: {exc}', file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    finally:
        if bus is not None:
            bus.deinit()


if __name__ == '__main__':
    sys.exit(main())
