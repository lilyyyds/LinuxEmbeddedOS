"""Local regression tests: python -m pytest test_project.py -q"""
import csv
import json
import math
import tempfile
import time
import unittest
from pathlib import Path

from accel_app import Recorder, save_recording, features, dtw, classify, load_templates


def signal(axis=0):
    return [(i / 100, math.sin(i / 10) if axis == 0 else 0,
             math.sin(i / 10) if axis == 1 else 0, 9.81) for i in range(100)]


class TouchDriverTests(unittest.TestCase):
    def test_missing_release_axes_keep_position_and_zero_is_valid(self):
        import importlib.util
        import sys
        from types import SimpleNamespace
        from unittest.mock import patch
        import pygame

        # Load the real adapter without opening Raspberry Pi input devices.
        spec = importlib.util.spec_from_file_location('touch_adapter_test', Path(__file__).with_name('pigame.py'))
        module = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {'pitft_touchscreen': SimpleNamespace()}):
            spec.loader.exec_module(module)
        for release, expected in [
            ({'x': None, 'y': None, 'touch': 0}, (73, 105)),
            ({'x': None, 'y': 80, 'touch': 0}, (80, 105)),
            ({'x': 0, 'y': 0, 'touch': 0}, (0, 240)),
        ]:
            with self.subTest(release=release):
                reports = [{'x': 135, 'y': 73, 'touch': 1}, release]
                driver = SimpleNamespace(
                    button_down=False, pigamerotr=90,
                    queue_empty=lambda: not reports,
                    get_event=lambda: [reports.pop(0)], stop=lambda: None)
                adapter = module.PiTft.__new__(module.PiTft)
                adapter.pitft = driver
                adapter.use_gpio = False
                adapter.cachedpos = [0, 0]
                adapter.invertx = adapter.inverty = adapter.swapxy = False
                with patch.object(pygame.event, 'post') as post, patch.object(pygame.mouse, 'set_pos'):
                    adapter.update()
                events = [call.args[0] for call in post.call_args_list]
                self.assertEqual(events[0].pos, (73, 105))
                self.assertEqual(events[1].type, pygame.MOUSEBUTTONUP)
                self.assertEqual(events[1].pos, expected)


class CaptureTests(unittest.TestCase):
    def test_stop_freezes_and_save_preserves_raw(self):
        recorder = Recorder(lambda: (1., 2., 9.81), hz=100)
        recorder.start()
        try:
            recorder.begin()
            time.sleep(.08)
            rows = recorder.finish()
            time.sleep(.03)
            self.assertGreater(len(rows), 2)
            self.assertEqual(rows, recorder.recorded())
            with tempfile.TemporaryDirectory() as folder:
                path = save_recording(folder, rows, {'label': 'A', 'simulation': False})
                with path.open() as stream:
                    saved = list(csv.DictReader(stream))
                self.assertEqual(len(saved), len(rows))
                self.assertEqual(float(saved[0]['az_m_s2']), 9.81)
                meta = json.loads(path.with_suffix('.json').read_text())
                self.assertEqual(meta['sample_count'], len(rows))
        finally:
            recorder.close()

    def test_sensor_error_does_not_fabricate_samples(self):
        def broken():
            raise OSError('disconnected')
        recorder = Recorder(broken)
        recorder.start()
        time.sleep(.03)
        recorder.close()
        self.assertIn('disconnected', recorder.error)
        self.assertEqual(recorder.recorded(), [])

    def test_invalid_and_static_signals_rejected(self):
        for rows in ([], [(i / 100, 0, 0, 9.81) for i in range(100)],
                     [(0, 0, 0, 9), (0, 1, 0, 9)],
                     [(0, float('nan'), 0, 9)]):
            with self.assertRaises(ValueError):
                features(rows)

    def test_dtw_and_unknown(self):
        a, b = features(signal()), features(signal(1))
        self.assertAlmostEqual(dtw(a, a), 0)
        self.assertGreater(dtw(a, b), .1)
        templates = [('A', a)]
        self.assertEqual(classify(b, templates, .01)['label'], 'unknown')
        self.assertEqual(classify(a, templates, .01)['label'], 'A')
        self.assertEqual(classify(a, templates, None)['status'], 'uncalibrated')
        self.assertEqual(classify(a, [], .1)['status'], 'no_templates')

    def test_simulation_and_test_data_not_loaded_as_templates(self):
        with tempfile.TemporaryDirectory() as folder:
            save_recording(folder, signal(), {'label': 'A', 'simulation': True, 'template': True})
            save_recording(folder, signal(), {'label': 'B', 'simulation': False, 'template': False})
            save_recording(folder, signal(), {'label': 'C', 'simulation': False, 'template': True})
            bank, warnings = load_templates(Path(folder), simulation=False)
            self.assertEqual([item[0] for item in bank], ['C'])
            self.assertEqual(warnings, [])


import unittest
import numpy as np
import cv2
from camera_app import rectify, detect_page


class RectifyTests(unittest.TestCase):
    def test_identity_preserves_corner_orientation(self):
        img = np.zeros((60, 80, 3), dtype=np.uint8)
        img[:10, :10] = [255, 0, 0]
        img[-10:, -10:] = [0, 255, 0]
        out, matrix = rectify(img, [[79, 59], [0, 0], [0, 59], [79, 0]])
        np.testing.assert_array_equal(out[4, 4], [255, 0, 0])
        np.testing.assert_array_equal(out[-4, -4], [0, 255, 0])
        self.assertEqual(matrix.shape, (3, 3))

    def test_bad_corners_rejected(self):
        img = np.zeros((60, 80, 3), dtype=np.uint8)
        for pts in ([[0, 0]] * 4, [[0, 0], [20, 0], [40, 0], [60, 0]],
                    [[-1, 0], [79, 0], [79, 59], [0, 59]]):
            with self.assertRaises(ValueError):
                rectify(img, pts)

    def test_blank_image_has_no_page(self):
        self.assertIsNone(detect_page(np.zeros((240, 320, 3), dtype=np.uint8)))

    def test_trapezoid_detected_and_warped_to_filled_rectangle(self):
        img = np.zeros((240, 320, 3), dtype=np.uint8)
        corners = np.int32([[70, 25], [255, 45], [280, 210], [35, 210]])
        cv2.fillConvexPoly(img, corners, (255, 255, 255))
        detected = detect_page(img)
        self.assertIsNotNone(detected)
        out, _ = rectify(img, detected)
        self.assertGreater(out[5:-5, 5:-5].mean(), 250)
        self.assertGreater(out.shape[1], out.shape[0])


import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'

import json
import tempfile
import time
import unittest
from pathlib import Path
from accel_app import App, arguments, source
from accel_app import Recorder


class CameraIntegrationTests(unittest.TestCase):
    def test_teammate_outputs_survive_with_and_without_correction(self):
        import sys
        import types
        from unittest.mock import patch
        import pygame
        import camera_app

        class Camera:
            def create_preview_configuration(self, **kwargs): return {}
            def create_still_configuration(self, **kwargs): return {}
            def configure(self, *args): pass
            def start(self): pass
            def stop(self): pass
            def close(self): pass
            def set_controls(self, *args): pass
            def switch_mode_and_capture_array(self, *args):
                img = np.zeros((1296, 2304, 3), dtype=np.uint8)
                img[100:1200, 200:2100] = 255
                return img
            def capture_array(self, *args):
                return np.zeros((180, 320, 3), dtype=np.uint8)

        from contextlib import nullcontext
        for correction in (False, True, 'undo', 'auto', 'auto_undo', 'auto_manual',
                           'manual_deskew_failure', 'missing', 'disabled'):
            with self.subTest(correction=correction), tempfile.TemporaryDirectory() as folder:
                ocr_inputs = []
                def engine(path):
                    ocr_inputs.append(path)
                    return types.SimpleNamespace(txts=['test'], scores=[.9],
                        boxes=np.array([[[0,0],[30,0],[30,20],[0,20]]]))
                modules = {
                    'picamera2': types.SimpleNamespace(Picamera2=Camera),
                    'libcamera': types.SimpleNamespace(controls=types.SimpleNamespace(
                        AfModeEnum=types.SimpleNamespace(Continuous=1))),
                    'rapidocr': types.SimpleNamespace(RapidOCR=lambda **kw: engine),
                }
                taps = [(40, 210)]
                taps += [(160, 210), (260, 210), (280, 210)] if correction else [(250, 210)]
                if correction == 'undo':
                    taps = [(40, 210), (160, 210), (260, 210), (120, 210), (260, 210)]
                if correction in ('auto', 'missing', 'disabled'):
                    taps = [(40, 210), (280, 210)]
                if correction == 'auto_undo':
                    taps = [(40, 210), (120, 210), (260, 210)]
                if correction in ('auto_manual', 'manual_deskew_failure'):
                    taps = [(40, 210), (200, 210), (260, 210), (280, 210)]
                taps += [(250, 210)]
                events = [[pygame.event.Event(pygame.MOUSEBUTTONUP, pos=p, button=1)] for p in taps]
                events.append([pygame.event.Event(pygame.QUIT)])
                argv = ['camera_app.py', '--desktop', '--out', folder]
                if correction in (False, True, 'undo'):
                    argv.append('--manual-correction')
                if correction == 'disabled':
                    argv.append('--no-rectify')
                if correction == 'missing':
                    modules['cv2'] = None
                fault = patch('photo_correction.deskew_text', side_effect=cv2.error('estimator failed')) \
                    if correction == 'manual_deskew_failure' else nullcontext()
                with fault, patch.dict(sys.modules, modules), patch.object(sys, 'argv', argv), \
                     patch.object(pygame.event, 'get', side_effect=events):
                    camera_app.main()
                with (Path(folder)/'results.csv').open() as stream:
                    rows = list(csv.DictReader(stream))
                self.assertEqual(len(rows), 1)
                capture = Path(folder)/rows[0]['folder']
                self.assertEqual((capture/'text.txt').read_text(), 'test\n')
                self.assertTrue((capture/'photo.jpg').is_file())
                self.assertTrue((capture/'screen.png').is_file())
                expected = 'photo_rectified.jpg' if correction is True or correction in ('auto', 'auto_manual', 'manual_deskew_failure') else 'photo.jpg'
                self.assertEqual(Path(ocr_inputs[0]).name, expected)
                meta = json.loads((capture/'photo.json').read_text())
                self.assertEqual(meta['ocr_image'], expected)
                if correction == 'auto':
                    self.assertEqual(meta['processing']['page']['status'], 'applied')
                if correction == 'missing':
                    self.assertEqual(meta['processing']['page']['status'], 'unavailable')
                if correction == 'auto_manual':
                    self.assertEqual(meta['selected_correction']['mode'], 'manual')
                if correction == 'manual_deskew_failure':
                    self.assertEqual(meta['selected_correction']['deskew']['status'], 'failed')
                from PIL import Image
                self.assertEqual(Image.open(capture/'photo.jpg').size, (2304, 1296))
                if expected == 'photo_rectified.jpg':
                    self.assertNotEqual(Image.open(capture/expected).size, (2304, 1296))


class AppTests(unittest.TestCase):
    def test_touch_marker_matches_button_coordinates_and_debug_blocks_actions(self):
        args = arguments(['--desktop', '--simulate'])
        app = App(args, Recorder(lambda: (0, 0, 9.81)))
        try:
            args.desktop = False  # Exercise Pi coordinate conversion without Pi hardware.
            app.draw()
            app.pg.event.clear()
            app.pg.event.post(app.pg.event.Event(app.pg.MOUSEBUTTONDOWN, pos=(269,199), button=1))
            app.update()
            app.draw()
            self.assertEqual(app.touch_position, (50,40))
            self.assertEqual(app.mode, 'TEST')
            self.assertEqual(tuple(app.screen.get_at((50,40)))[:3], (255,220,0))
            app.pg.event.post(app.pg.event.Event(app.pg.MOUSEBUTTONUP, pos=(269,199), button=1))
            app.update()
            self.assertEqual(app.mode, 'TRAIN')
            args.touch_debug = True
            app.draw()
            app.pg.event.post(app.pg.event.Event(app.pg.MOUSEBUTTONUP, pos=(69,24), button=1))
            app.update()
            self.assertTrue(app.running)
            self.assertEqual(app.touch_position, (250,215))
        finally:
            app.close()

    def test_queued_stop_clicks_save_once(self):
        with tempfile.TemporaryDirectory() as folder:
            args = arguments(['--desktop', '--simulate', '--countdown', '0', '--out', folder])
            read, cleanup = source(args)
            recorder = Recorder(read)
            app = App(args, recorder)
            app.draw()  # Warm up pygame/font initialization before timed capture.
            recorder.start()
            try:
                app.action('START')
                app.update()
                time.sleep(.4)
                app.draw()
                for _ in range(2):
                    app.pg.event.post(app.pg.event.Event(app.pg.MOUSEBUTTONUP, pos=(50, 215), button=1))
                app.update()
                app.pool.shutdown(wait=True)
                self.assertEqual(len(list(Path(folder).glob('*.csv'))), 1)
            finally:
                recorder.close()
                app.close()
                cleanup()

    def test_capture_save_explicit_enrollment_and_next(self):
        with tempfile.TemporaryDirectory() as folder:
            args = arguments(['--desktop', '--simulate', '--countdown', '0', '--out', folder])
            read, cleanup = source(args)
            recorder = Recorder(read)
            app = App(args, recorder)
            app.draw()  # Warm up pygame/font initialization before timed capture.
            recorder.start()
            try:
                app.action('MODE')
                app.action('START')
                app.update()
                self.assertEqual(app.state, 'RECORDING')
                end = time.monotonic() + .6
                while time.monotonic() < end:
                    app.update()
                    app.draw()
                    time.sleep(.02)
                app.pg.image.save(app.screen, '/tmp/ece5725-motion-live.png')
                app.action('STOP')
                limit = time.monotonic() + 3
                while app.state == 'SAVING' and time.monotonic() < limit:
                    app.update()
                    time.sleep(.01)
                self.assertEqual(app.state, 'RESULT')
                self.assertEqual(app.saved[2]['status'], 'ok')
                app.draw()
                app.pg.image.save(app.screen, '/tmp/ece5725-motion-result.png')
                meta_path = app.saved[0].with_suffix('.json')
                self.assertFalse(json.loads(meta_path.read_text())['template'])
                app.action('ADD TEMPLATE')
                self.assertTrue(json.loads(meta_path.read_text())['template'])
                app.action('NEXT')
                self.assertEqual(app.state, 'READY')
                self.assertEqual(len(list(Path(folder).glob('*.csv'))), 1)
            finally:
                recorder.close()
                app.close()
                cleanup()
