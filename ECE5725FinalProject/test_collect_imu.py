import csv
import json
import tempfile
import unittest
from pathlib import Path


class IMUCaptureTests(unittest.TestCase):
    def api(self):
        import importlib.util
        self.assertIsNotNone(importlib.util.find_spec('collect_imu'), 'Collector is missing')
        import collect_imu
        return collect_imu

    def test_wrong_identity_is_rejected(self):
        api = self.api()
        for identity in (0x6a, 0, 0xff):
            with self.assertRaises(ValueError):
                api.validate_identity(identity)
        api.validate_identity(0x6b)

    def test_csv_units_timestamp_and_unique_files(self):
        api = self.api()
        class Clock:
            now = 0.
            def time(self): return self.now
            def sleep(self, seconds): self.now += seconds
        with tempfile.TemporaryDirectory() as folder:
            paths = []
            for _ in range(2):
                clock = Clock()
                path, meta = api.record(lambda: (1., 2., 9.81, .1, .2, .3),
                    Path(folder), hz=50, seconds=.1, clock=clock.time, sleep=clock.sleep)
                paths.append(path)
                with path.open() as f:
                    rows = list(csv.DictReader(f))
                self.assertEqual(len(rows), 5)
                self.assertEqual(float(rows[0]['az_m_s2']), 9.81)
                self.assertEqual(float(rows[0]['gz_rad_s']), .3)
                self.assertGreater(float(rows[-1]['t_seconds']), 0)
                self.assertEqual(meta['status'], 'completed')
                self.assertEqual(json.loads(path.with_suffix('.json').read_text())['samples'], 5)
            self.assertNotEqual(*paths)

    def test_disconnect_and_interrupt_preserve_complete_rows(self):
        api = self.api()
        for failure, status in [(OSError('disconnected'), 'sensor_error'),
                                (KeyboardInterrupt(), 'stopped')]:
            reads = iter([(0., 0., 9.81, 0., 0., 0.), failure])
            def read():
                value = next(reads)
                if isinstance(value, BaseException): raise value
                return value
            with tempfile.TemporaryDirectory() as folder:
                path, meta = api.record(read, Path(folder), hz=100, seconds=1)
                self.assertEqual(meta['status'], status)
                self.assertEqual(meta['samples'], 1)
                self.assertEqual(len(path.read_text().splitlines()), 2)

    def test_bad_sample_is_not_saved(self):
        api = self.api()
        with tempfile.TemporaryDirectory() as folder:
            _, meta = api.record(lambda: (float('nan'),) * 6, Path(folder), seconds=1)
            self.assertEqual(meta['status'], 'sensor_error')
            self.assertEqual(meta['samples'], 0)


if __name__ == '__main__':
    unittest.main()
