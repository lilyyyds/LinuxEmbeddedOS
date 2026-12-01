"""Checks for consistent, non-destructive filter comparisons."""
import csv
import tempfile
import unittest
from pathlib import Path
import numpy as np
import imu_viewer as viewer


class FilterComparisonTests(unittest.TestCase):
    def test_presets_preserve_current_result_and_raw_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'trial.csv'
            t = np.arange(250) / 50.
            ax = np.where((t > 1) & (t < 3), np.sin(2*np.pi*(t-1)), 0.)
            with path.open('w', newline='') as stream:
                writer = csv.writer(stream)
                writer.writerow(viewer.FIELDS)
                writer.writerows(zip(t, ax, np.zeros(250), np.full(250,9.81),
                                     np.zeros(250),np.zeros(250),np.where((t>1)&(t<3),.3,0.)))
            before = path.read_bytes()
            expected = viewer.reconstruct(path)
            result = viewer.reconstruct_filters(path)
            self.assertEqual(result['x'], expected['x'])
            self.assertEqual(result['variants']['current']['x'], expected['x'])
            self.assertEqual(set(result['variants']), {'current','light','strong','lowpass_only'})
            for key, rec in result['variants'].items():
                self.assertEqual(rec['t'], expected['t'])
                self.assertEqual(rec['warnings'], expected['warnings'])
                self.assertTrue(np.isfinite(rec['x']).all())
                self.assertEqual(set(rec['views']), {'auto','table','wall'})
            self.assertNotEqual(result['variants']['strong']['x'], expected['x'])
            self.assertEqual(path.read_bytes(), before)

    def test_invalid_filter_is_rejected_before_read(self):
        for value in (-1, float('nan'), 30):
            with self.assertRaises(ValueError):
                viewer.reconstruct(Path('missing.csv'), highpass_hz=value)


if __name__ == '__main__':
    unittest.main()
