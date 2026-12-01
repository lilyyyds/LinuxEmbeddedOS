"""UI recording lifecycle tests without physical hardware."""
import csv
import json
import time


def wait_for(predicate):
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(.01)
    raise AssertionError('Worker did not reach expected state')


def test_button_stop_preserves_samples(tmp_path):
    from collect_imu import record
    samples = []
    path, meta = record(lambda: (0, 0, 9.8, 0, 0, 0), tmp_path,
                        stop_requested=lambda: len(samples) == 3,
                        on_sample=lambda t, v, n: samples.append((t, v, n)))
    assert meta['status'] == 'stopped'
    assert meta['samples'] == 3
    assert len(list(csv.DictReader(path.open()))) == 3


def test_worker_stop_restart_and_exit_save(tmp_path):
    from imu_app import CaptureWorker
    worker = CaptureWorker(lambda: (0, 0, 9.8, 0, 0, 0), tmp_path,
                           metadata={'simulated': True})
    worker.start()
    try:
        assert worker.begin('A')
        assert not worker.begin('B')
        wait_for(lambda: worker.snapshot()['samples'] >= 3)
        worker.stop_capture()
        wait_for(lambda: worker.snapshot()['state'] == 'saved')
        first = worker.snapshot()['path']
        assert json.loads(first.with_suffix('.json').read_text())['label'] == 'A'
        assert worker.begin('B')
        wait_for(lambda: worker.snapshot()['samples'] >= 2)
    finally:
        worker.close()
    assert not worker.is_alive()
    second = worker.snapshot()['path']
    assert first != second
    meta = json.loads(second.with_suffix('.json').read_text())
    assert meta['label'] == 'B' and meta['status'] == 'stopped'


def test_worker_sensor_error_keeps_partial_capture(tmp_path):
    from imu_app import CaptureWorker
    calls = []
    def read():
        calls.append(1)
        if len(calls) > 4:
            raise OSError('Sensor disconnected')
        return (0, 0, 9.8, 0, 0, 0)
    worker = CaptureWorker(read, tmp_path)
    assert worker.begin('A')
    worker.start()
    try:
        wait_for(lambda: worker.snapshot()['state'] == 'error')
        snap = worker.snapshot()
        assert 'disconnected' in snap['error']
        meta = json.loads(snap['path'].with_suffix('.json').read_text())
        assert meta['status'] == 'sensor_error' and meta['samples'] == 4
    finally:
        worker.close()


def test_view_buttons_and_recording_label_lock(monkeypatch):
    monkeypatch.setenv('SDL_VIDEODRIVER', 'dummy')
    from imu_app import IMUView
    view = IMUView(desktop=True)
    try:
        snap = dict(state='ready', values=(0, 0, 9.8, 0, 0, 0), elapsed=0,
                    samples=0, error='', path=None)
        view.draw(snap, 'stationary', True)
        pg = view.pg
        pg.event.post(pg.event.Event(pg.MOUSEBUTTONUP, button=1, pos=(90, 217)))
        assert view.events() == ['START']
        snap.update(state='recording', samples=150, elapsed=3.)
        view.draw(snap, 'A', True)
        assert 'PREV' not in view.buttons and 'NEXT' not in view.buttons
        pg.event.post(pg.event.Event(pg.MOUSEBUTTONUP, button=1, pos=(90, 217)))
        assert view.events() == ['STOP']
        pg.event.post(pg.event.Event(pg.QUIT))
        assert view.events() == ['QUIT']
    finally:
        view.display.close()


def test_save_failure_is_not_reported_as_saved(tmp_path):
    from imu_app import CaptureWorker
    target = tmp_path / 'not_a_directory'
    target.write_text('occupied')
    worker = CaptureWorker(lambda: (0, 0, 9.8, 0, 0, 0), target)
    worker.begin('A')
    worker.start()
    try:
        wait_for(lambda: worker.snapshot()['state'] == 'error')
        assert worker.snapshot()['path'] is None
        assert 'failed' in worker.snapshot()['error']
    finally:
        worker.close()


def test_instant_zero_keeps_raw_and_resets_each_capture(tmp_path):
    import pytest
    from collect_imu import record
    for offset in (1., 5.):
        values = iter([(offset, 2., 9., .1, .2, .3),
                       (offset + .5, 3., 8., .2, .4, .6)])
        seen = []
        path, meta = record(lambda: next(values), tmp_path,
                            zero_at_start=True,
                            stop_requested=lambda: len(seen) == 2,
                            on_sample=lambda *args: seen.append(args))
        rows = list(csv.DictReader(path.open()))
        assert float(rows[0]['ax_m_s2']) == offset
        assert float(rows[0]['delta_ax_m_s2']) == 0
        assert float(rows[1]['delta_ax_m_s2']) == .5
        assert float(rows[1]['delta_gz_rad_s']) == pytest.approx(.3)
        assert meta['zero_reference']['values'][0] == offset
        assert meta['zero_reference']['method'] == 'first_valid_sample'
        assert meta['samples'] == 2


def test_ui_zeros_first_sample_without_waiting(tmp_path):
    from imu_app import CaptureWorker
    worker = CaptureWorker(lambda: (), tmp_path)
    assert worker.begin('A')
    worker.sample(0, (1., 2., 9., .1, .2, .3), 1)
    assert worker.snapshot()['relative_values'] == (0.,) * 6
    worker.sample(.02, (2., 2., 9., .1, .2, .3), 2)
    assert worker.snapshot()['relative_values'][0] == 1.
    worker.update(state='saved')
    assert worker.begin('B')
    assert worker.snapshot()['baseline'] is None
    worker.sample(0, (4., 2., 9., .1, .2, .3), 1)
    assert worker.snapshot()['relative_values'] == (0.,) * 6


def test_hold_flags_motion_only_during_hold(tmp_path):
    from imu_app import CaptureWorker
    worker = CaptureWorker(lambda: (), tmp_path, hold=1.0)
    assert worker.begin('A')
    worker.sample(0, (0., 0., 9.8, 0., 0., 0.), 1)
    worker.sample(.5, (.2, 0., 9.8, .05, 0., 0.), 2)   # small jitter: still OK
    assert not worker.snapshot()['hold_moved']
    worker.sample(1.2, (5., 0., 9.8, 3., 0., 0.), 3)   # writing after the hold
    assert not worker.snapshot()['hold_moved']
    worker.update(state='saved')
    assert worker.begin('B')
    worker.sample(0, (0., 0., 9.8, 0., 0., 0.), 1)
    worker.sample(.3, (0., 0., 9.8, 0., .8, 0.), 2)    # rotated during the hold
    assert worker.snapshot()['hold_moved']
    worker.sample(1.5, (0., 0., 9.8, 0., 0., 0.), 3)   # stays flagged
    assert worker.snapshot()['hold_moved']
    worker.update(state='saved')
    assert worker.begin('C')
    assert not worker.snapshot()['hold_moved']


def test_view_shows_hold_then_write(monkeypatch):
    monkeypatch.setenv('SDL_VIDEODRIVER', 'dummy')
    from imu_app import IMUView
    view = IMUView(desktop=True)
    rendered = []
    class Recorder:
        def __init__(self, font): self.font = font
        def render(self, value, *a):
            rendered.append(value)
            return self.font.render(value, *a)
    view.font = Recorder(view.font)
    try:
        snap = dict(state='recording', values=(0, 0, 9.8, 0, 0, 0), elapsed=.4,
                    samples=20, error='', path=None, hold_moved=False)
        view.draw(snap, 'A', True)
        assert any(r.startswith('HOLD STILL') for r in rendered)
        rendered.clear(); snap.update(elapsed=1.5)
        view.draw(snap, 'A', True)
        assert 'WRITE NOW | STOP saves' in rendered
        rendered.clear(); snap.update(hold_moved=True)
        view.draw(snap, 'A', True)
        assert 'Moved during hold - redo' in rendered
    finally:
        view.display.close()
