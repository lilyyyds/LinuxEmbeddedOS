"""NEW 2026-11-22: hardware-free checks for Lab 3 v5."""
import importlib.util
import math
from pathlib import Path
import unittest

SPEC = importlib.util.spec_from_file_location('v5', Path(__file__).parents[1] / 'closed_loop_v5.py')
v5 = importlib.util.module_from_spec(SPEC) if SPEC and SPEC.loader else None
if Path(SPEC.origin).exists():
    SPEC.loader.exec_module(v5)

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(hasattr(v5, 'PIController'), 'v5 controller implementation is missing')

    def test_rpm_and_distance(self):
        self.assertAlmostEqual(v5.rpm(200, 4, 20), 150)
        self.assertAlmostEqual(v5.distance_m(200, 20, .065), math.pi * .065 * 10)
        with self.assertRaises(ValueError): v5.rpm(1, 0, 20)

    def test_pi_stop_bounds_and_antiwindup(self):
        c = v5.PIController(.005, .005, 150)
        self.assertEqual(c.update(0, 100, .1), 0)
        for _ in range(100):
            self.assertLessEqual(c.update(150, 0, .1), .99)
        self.assertEqual(c.integral, 0)
        self.assertAlmostEqual(c.update(1, 100, .1), .30)
        self.assertEqual(c.update(0, 0, .1), 0)

    def test_pi_reduces_error(self):
        c = v5.PIController(.005, .005, 150)
        speed = 0
        for _ in range(100):
            duty=c.update(90,speed,.1)
            speed += .2*(150*duty-speed)
        self.assertLess(abs(speed-90),2)

    def test_calibration_interpolation_and_rejection(self):
        table=v5.Calibration([(30,40),(50,80),(99,150)])
        self.assertAlmostEqual(table.duty(60),.40)
        self.assertEqual(table.duty(0),0)
        with self.assertRaises(ValueError): table.duty(160)
        with self.assertRaises(ValueError): table.duty(20)
        with self.assertRaises(ValueError): v5.Calibration([(30,50),(50,40)])

    def test_independent_wheel_targets(self):
        left=v5.PIController(.005,0,150);right=v5.PIController(.005,0,150)
        self.assertGreater(left.update(90,60,.1),right.update(90,100,.1))

    def test_reserved_gpio_and_invalid_sizes(self):
        v5.validate_pins(12,13)
        for pins in [(4,13),(12,12),(8,13),(24,13),(22,13)]:
            with self.assertRaises(ValueError): v5.validate_pins(*pins)

    def test_run_pause_resume_counts_and_completion(self):
        r=v5.RunState(20,.065,1)
        r.start((100,100))
        r.observe((120,120))
        self.assertAlmostEqual(r.distance,math.pi*.065)
        r.pause();self.assertFalse(r.active)
        r.observe((125,125))
        r.resume();self.assertTrue(r.active)
        self.assertAlmostEqual(r.distance,25/20*math.pi*.065)
        r.observe((200,200));self.assertTrue(r.complete)
        r.stop();self.assertFalse(r.active)

    def test_one_dead_encoder_does_not_fake_distance_success(self):
        r=v5.RunState(20,.065,1);r.start((0,0));r.observe((200,0))
        self.assertFalse(r.complete)


# Integration tests exercise the real main loop / GPIO adapter with a simulated plant.
import tempfile
import types
import sys
from unittest.mock import patch

class FakePWM:
    def __init__(self,pin): self.pin=pin;self.duty=0;self.stopped=False
    def start(self,d): self.duty=d
    def ChangeDutyCycle(self,d): self.duty=d
    def stop(self): self.stopped=True

class FakeGPIO:
    BCM=11;IN=1;OUT=0;LOW=0;PUD_UP=2;PUD_OFF=0;RISING=1
    def __init__(self,fail_pin=None):
        self.pins={};self.pwms={};self.callbacks={};self.cleaned=False;self.fail_pin=fail_pin
    def setmode(self,m): pass
    def setup(self,p,m,initial=None,pull_up_down=None): self.pins[p]=initial if initial is not None else 1
    def output(self,p,v): self.pins[p]=v
    def input(self,p): return self.pins[p]
    def PWM(self,p,f):
        x=FakePWM(p);self.pwms[p]=x;return x
    def add_event_detect(self,p,edge,callback):
        if p==self.fail_pin: raise RuntimeError('encoder setup failed')
        self.callbacks[p]=callback
    def remove_event_detect(self,p): self.callbacks.pop(p,None)
    def cleanup(self): self.cleaned=True

class IntegrationTests(unittest.TestCase):
    def test_partial_setup_stops_both_motors(self):
        g=FakeGPIO(fail_pin=13)
        with self.assertRaisesRegex(RuntimeError,'encoder setup'):
            v5.Hardware(g,(12,13),('CW','CCW'))
        self.assertTrue(g.cleaned)
        self.assertFalse(g.callbacks)
        self.assertTrue(all(p.stopped for p in g.pwms.values()))

    def run_mode(self,mode,extra=(),actions=((.02,'start'),),stalled=False,fail_ui=False):
        now=[0.];g=FakeGPIO();pending=list(actions);observed=[];fractions=[0.,0.];closed=[]
        def sleep(dt):
            now[0]+=dt
            for i,(pwm_pin,enc) in enumerate(((4,12),(16,13))):
                motor=v5.MOTORS[i]
                active=g.pins.get(motor[0],0)!=g.pins.get(motor[1],0)
                p=g.pwms.get(pwm_pin)
                if active and p and not stalled and enc in g.callbacks:
                    fractions[i]+=50*p.duty/100*dt
                    while fractions[i]>=1:
                        g.callbacks[enc](enc);fractions[i]-=1
        class View:
            def __init__(self,*args):
                if fail_ui: raise RuntimeError('touch failed')
            def events(self):
                result=[]
                while pending and now[0]>=pending[0][0]: result.append(pending.pop(0)[1])
                if 'physical' in result: g.pins[22]=0
                return result
            def draw(self,mode,state,targets,speeds,duties,status):
                observed.append((now[0],state.started,state.active,tuple(duties),status))
            def close(self): closed.append(True)
        with tempfile.TemporaryDirectory() as d:
            args=[mode,'--left-encoder','12','--right-encoder','13','--no-ui',
                  '--timeout','1.4','--output-dir',d,*extra]
            modules={'RPi':types.ModuleType('RPi'),'RPi.GPIO':g}
            with patch.dict(sys.modules,modules),patch.object(v5,'Interface',View),\
                 patch.object(v5.time,'monotonic',lambda:now[0]),patch.object(v5.time,'sleep',sleep),\
                 patch('builtins.print'):
                error=None
                try: v5.main(args)
                except RuntimeError as exc: error=exc
            logs=list(Path(d).glob('*.csv'))
            data=[x.read_text() for x in logs]
        self.assertTrue(g.cleaned)
        self.assertTrue(all(p.stopped for p in g.pwms.values()))
        return observed,data,error

    def test_start_gate_and_timeout(self):
        rows,logs,error=self.run_mode('pi',actions=())
        self.assertIsNone(error)
        self.assertTrue(all(r[3]==(0.,0.) for r in rows))
        self.assertIn('TIMEOUT',''.join(logs))

    def test_pause_and_resume(self):
        rows,logs,error=self.run_mode('pi',actions=((.02,'start'),(.4,'pause'),(.8,'resume'),(1.2,'quit')))
        self.assertIsNone(error)
        self.assertTrue(any(sum(r[3])>0 for r in rows if .2<r[0]<.4))
        self.assertTrue(all(r[3]==(0.,0.) for r in rows if .45<r[0]<.75))
        self.assertTrue(any(sum(r[3])>0 for r in rows if 1<r[0]<1.2))

    def test_sensor_loss_stops_with_error(self):
        _,_,error=self.run_mode('pi',extra=('--stall-seconds','.3'),stalled=True)
        self.assertIn('no pulses',str(error))

    def test_measurement_completes(self):
        _,logs,error=self.run_mode('measure',extra=('--sample-revs','.1'))
        self.assertIsNone(error)
        self.assertIn('MEASURE COMPLETE',''.join(logs))

    def test_distance_stops(self):
        _,logs,error=self.run_mode('distance',extra=('--diameter-m','.065','--distance-m','.025'))
        self.assertIsNone(error)
        self.assertIn('DISTANCE COMPLETE',''.join(logs))

    def test_calibration_produces_real_measurement_rows(self):
        _,logs,error=self.run_mode('calibrate',extra=('--duties','50,99','--sample-revs','.1','--settle','.05'))
        self.assertIsNone(error)
        cal=next(x for x in logs if x.startswith('wheel,'))
        self.assertEqual(len(cal.splitlines()),5)
        self.assertIn('CALIBRATION COMPLETE',''.join(logs))

    def test_touch_failure_cleans_up(self):
        _,_,error=self.run_mode('pi',fail_ui=True)
        self.assertIn('touch failed',str(error))

class AdditionalTests(unittest.TestCase):
    run_mode = IntegrationTests.run_mode
    def test_physical_quit(self):
        _,logs,error=self.run_mode('pi',actions=((.02,'start'),(.4,'physical')))
        self.assertIsNone(error)
        self.assertIn('PHYSICAL QUIT',''.join(logs))

    def test_zero_targets_never_move(self):
        rows,_,error=self.run_mode('pi',extra=('--left-rpm','0','--right-rpm','0'))
        self.assertIsNone(error)
        self.assertTrue(all(r[3]==(0.,0.) for r in rows))

    def test_open_loop_uses_measured_calibration(self):
        with tempfile.TemporaryDirectory() as d:
            table=Path(d)/'measured.csv'
            table.write_text('wheel,direction,duty_percent,rpm\nleft,CW,30,40\nleft,CW,99,150\nright,CCW,30,40\nright,CCW,99,150\n')
            rows,_,error=self.run_mode('open',extra=('--calibration',str(table)))
        self.assertIsNone(error)
        moving=[r[3] for r in rows if sum(r[3])>0]
        self.assertTrue(moving)
        self.assertAlmostEqual(moving[0][0],(30+69*50/110)/100)
        self.assertTrue(all(d==moving[0] for d in moving))

if __name__ == '__main__': unittest.main()
