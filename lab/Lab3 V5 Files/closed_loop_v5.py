#!/usr/bin/env python3
"""NEW 2026-11-22 — Lab 3 v5 pp.26–28: encoders, calibration, PI, distance.
Self-contained control code; optional piTFT uses the existing week2 drivers.
No GPIO or display activity occurs on import. Run --help before wiring.
"""
import argparse
import csv
import math
import os
from pathlib import Path
import select
import signal
import sys
import threading
import time
from collections import deque

MOTORS = ((5, 6, 4), (20, 21, 16))
BUTTON_PINS = (17, 22, 27, 23, 19, 26)
QUIT_PIN = 22
# Preserve motor, button, SPI/piTFT and I2C pins; select encoder pins explicitly.
RESERVED = {p for group in MOTORS for p in group} | set(BUTTON_PINS) | {2,3,7,8,9,10,11,18,24,25}
PERIOD = .1


def positive(value):
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError('Must be a finite positive number')
    return value


def nonnegative(value):
    value = float(value)
    if not math.isfinite(value) or value < 0:
        raise argparse.ArgumentTypeError('Must be finite and nonnegative')
    return value


def validate_pins(left, right):
    if left == right or any(p not in range(2,28) or p in RESERVED for p in (left,right)):
        raise ValueError('Encoder pins must be distinct, free BCM GPIOs; motor/button/piTFT/I2C pins are reserved')


def rpm(pulses, seconds, ppr):
    if seconds <= 0 or ppr <= 0 or pulses < 0:
        raise ValueError('RPM needs nonnegative pulses, positive seconds and PPR')
    return 60 * pulses / ppr / seconds


def distance_m(pulses, ppr, diameter):
    if ppr <= 0 or diameter <= 0 or pulses < 0:
        raise ValueError('Invalid distance inputs')
    return pulses / ppr * math.pi * diameter


class PIController:
    """Duty is a fraction 0..0.99. Kp: duty/RPM; Ki: duty/(RPM*s)."""
    def __init__(self, kp, ki, max_rpm):
        self.kp, self.ki, self.max_rpm = kp, ki, max_rpm
        self.integral = 0.

    def reset(self):
        self.integral = 0.

    def update(self, target, measured, dt):
        if target <= 0:
            self.reset()
            return 0.
        error = target - measured
        candidate = self.integral + error * dt
        raw = target / self.max_rpm + self.kp * error + self.ki * candidate
        # Conditional integration: do not wind up against either PWM bound.
        if not ((raw > .99 and error > 0) or (raw < .30 and error < 0)):
            self.integral = candidate
        raw = target / self.max_rpm + self.kp * error + self.ki * self.integral
        return min(.99, max(.30, raw))


class Calibration:
    """Measured duty-percent/RPM pairs. Refuse extrapolation or nonmonotonic data."""
    def __init__(self, pairs):
        self.pairs = sorted(pairs)
        if len(self.pairs) < 2 or any(not (math.isfinite(d) and math.isfinite(r) and 0 < d <= 99 and r > 0)
                                      for d,r in self.pairs):
            raise ValueError('Need at least two valid positive calibration points per wheel')
        if any(b[0] <= a[0] or b[1] <= a[1] for a,b in zip(self.pairs,self.pairs[1:])):
            raise ValueError('Calibration must increase in both duty and measured RPM; repeat noisy measurements')

    def duty(self, target):
        if target == 0:
            return 0.
        if not self.pairs[0][1] <= target <= self.pairs[-1][1]:
            raise ValueError(f'Target {target} is outside measured range {self.pairs[0][1]:.1f}..{self.pairs[-1][1]:.1f} RPM')
        for (d1,r1),(d2,r2) in zip(self.pairs,self.pairs[1:]):
            if r1 <= target <= r2:
                return (d1+(d2-d1)*(target-r1)/(r2-r1))/100
        raise ValueError('Invalid calibration target')


def load_calibration(path, directions):
    with open(path,newline='') as f:
        rows=list(csv.DictReader(f))
    results=[]
    for wheel, direction in zip(('left','right'), directions):
        pairs=[(float(r['duty_percent']),float(r['rpm'])) for r in rows
               if r['wheel']==wheel and r['direction']==direction]
        results.append(Calibration(pairs))
    return results


class RunState:
    def __init__(self, ppr, diameter, target_distance):
        self.ppr,self.diameter,self.target_distance=ppr,diameter,target_distance
        self.started=False
        self.active=False
        self.origin=(0,0)
        self.pulses=(0,0)

    def start(self, counts):
        self.origin=counts
        self.pulses=(0,0)
        self.started=self.active=True

    def observe(self, counts):
        if self.started:
            self.pulses=tuple(c-b for c,b in zip(counts,self.origin))

    @property
    def distances(self):
        return tuple(distance_m(p,self.ppr,self.diameter) for p in self.pulses)

    @property
    def distance(self):
        return sum(self.distances)/2

    @property
    def complete(self):
        return self.target_distance is not None and min(self.distances) >= self.target_distance

    def pause(self): self.active=False
    def resume(self): self.active=self.started
    def stop(self): self.active=False


class Encoder:
    def __init__(self, gpio, pin):
        self.gpio,self.pin=gpio,pin
        self.lock=threading.Lock()
        self.count=0
        self.last=None
        gpio.setup(pin,gpio.IN,pull_up_down=gpio.PUD_OFF)
        # One RISING edge per window: 20 windows -> 20 pulses/revolution.
        # Do NOT reuse the mechanical-button 50 ms debounce for an encoder.
        gpio.add_event_detect(pin,gpio.RISING,callback=self.edge)

    def edge(self, channel):
        with self.lock:
            self.count+=1
            self.last=time.monotonic()

    def snapshot(self):
        with self.lock:
            return self.count,self.last

    def close(self): self.gpio.remove_event_detect(self.pin)


class Hardware:
    def __init__(self, gpio, pins, directions):
        self.gpio=gpio
        self.pwms=[]
        self.encoders=[]
        self.directions=directions
        self.duties=[0.,0.]
        self.command_since=[None,None]
        try:
            gpio.setmode(gpio.BCM)
            for in1,in2,pin in MOTORS:
                for p in (in1,in2,pin): gpio.setup(p,gpio.OUT,initial=gpio.LOW)
                pwm=gpio.PWM(pin,50)
                self.pwms.append(pwm)
                pwm.start(0)
            gpio.setup(QUIT_PIN,gpio.IN,pull_up_down=gpio.PUD_UP)
            for pin in pins: self.encoders.append(Encoder(gpio,pin))
            self.set((0.,0.))
        except BaseException:
            self.close()
            raise

    def counts(self): return tuple(e.snapshot()[0] for e in self.encoders)

    def set(self, duties):
        if len(duties)!=2 or any(not math.isfinite(d) or not 0<=d<=.99 for d in duties):
            raise ValueError('Duty fractions must be 0..0.99')
        for i,(duty,pwm) in enumerate(zip(duties,self.pwms)):
            in1,in2,_=MOTORS[i]
            if duty==0:
                pwm.ChangeDutyCycle(0)
                self.gpio.output(in1,0);self.gpio.output(in2,0)
                pwm.ChangeDutyCycle(100)
                self.command_since[i]=None
            else:
                if self.duties[i]==0:
                    pwm.ChangeDutyCycle(0)
                    self.gpio.output(in1,int(self.directions[i]=='CW'))
                    self.gpio.output(in2,int(self.directions[i]=='CCW'))
                    self.command_since[i]=time.monotonic()
                pwm.ChangeDutyCycle(100*duty)
            self.duties[i]=duty

    def check_sensors(self, now, stall_seconds):
        for i,e in enumerate(self.encoders):
            since=self.command_since[i]
            if since is not None:
                last=e.snapshot()[1]
                if now-max(since,last if last is not None else since)>stall_seconds:
                    raise RuntimeError(f'{("Left","Right")[i]} encoder has no pulses: check sensor, wiring, or stalled wheel')

    def close(self):
        for pwm in self.pwms:
            try: pwm.ChangeDutyCycle(0)
            except Exception: pass
        for e in self.encoders:
            try: e.close()
            except Exception: pass
        for pwm in self.pwms:
            try: pwm.stop()
            except Exception: pass
        self.gpio.cleanup()


class Interface:
    """Existing 180-degree touch mapping; pigame must not own motor GPIO cleanup."""
    def __init__(self, no_ui, flip):
        self.pg=None
        self.touch=None
        self.flip=flip
        self.down=False
        if no_ui:
            print('Commands + Enter: start, pause, resume, quit. GPIO 22 always quits.',flush=True)
            return
        os.environ.pop('DISPLAY',None)
        sys.path.insert(0,str(Path(__file__).resolve().parent/'week2'))
        import pygame
        import pigame
        self.pg=pygame
        try:
            pygame.init()
            self.screen=pygame.display.set_mode((320,240))
            self.font=pygame.font.Font(None,21)
            self.small=pygame.font.Font(None,18)
            self.touch=pigame.PiTft(allow_gpio=False)
            pygame.mouse.set_visible(False)
            self.boxes={'start':pygame.Rect(5,190,90,45),
                        'pause':pygame.Rect(100,190,115,45),'quit':pygame.Rect(220,190,95,45)}
        except BaseException:
            self.close()
            raise

    def events(self):
        if self.pg is None:
            if select.select([sys.stdin],[],[],0)[0]:
                line=sys.stdin.readline()
                return [line.strip().lower()] if line else ['quit']
            return []
        pg=self.pg
        self.touch.update()
        actions=[]
        for e in pg.event.get():
            if e.type==pg.QUIT or (e.type==pg.KEYDOWN and e.key==pg.K_ESCAPE):
                actions.append('quit')
            elif e.type==pg.MOUSEBUTTONUP:
                self.down=False
            elif e.type==pg.MOUSEBUTTONDOWN and not self.down:
                self.down=True
                x,y=e.pos
                pos=(319-x,239-y) if self.flip else (x,y)
                actions.extend(name for name,box in self.boxes.items() if box.collidepoint(pos))
        return actions

    def draw(self, mode, state, targets, speeds, duties, status):
        if self.pg is None: return
        pg=self.pg
        self.screen.fill((12,18,25))
        lines=[f'V5 {mode.upper()} | {status}',
               '             LEFT       RIGHT',
               (f'Target RPM  {targets[0]:6.1f}    {targets[1]:6.1f}' if mode in ('open','pi','distance') else 'Open PWM: measuring RPM'),
               f'Actual RPM  {speeds[0]:6.1f}    {speeds[1]:6.1f}',
               f'PWM %       {duties[0]*100:6.1f}    {duties[1]*100:6.1f}',
               f'Counts      {state.pulses[0]:6d}    {state.pulses[1]:6d}',
               f'Distance {state.distance:.3f} m' if state.target_distance else 'GPIO 22 = QUIT']
        for i,line in enumerate(lines):
            self.screen.blit(self.small.render(line,True,(240,240,240)),(6,8+i*24))
        for name,box in self.boxes.items():
            label='RESUME' if name=='pause' and state.started and not state.active else name.upper()
            color=(30,145,60) if label=='RESUME' else ((190,30,35) if name=='pause' else (40,80,130))
            pg.draw.rect(self.screen,color,box)
            self.screen.blit(self.font.render(label,True,(255,255,255)),(box.x+7,box.y+14))
        pg.display.flip()

    def close(self):
        if self.touch is not None:
            del self.touch
            self.touch=None
        if self.pg is not None: self.pg.quit()


def parser():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['measure','calibrate','open','pi','distance'])
    p.add_argument('--left-encoder',type=int,required=True,help='Actual free BCM pin wired to LEFT sensor output')
    p.add_argument('--right-encoder',type=int,required=True,help='Actual free BCM pin wired to RIGHT sensor output')
    p.add_argument('--ppr',type=positive,default=20,help='RISING pulses per revolution; lab disk has 20 windows')
    p.add_argument('--left-rpm',type=nonnegative,default=90)
    p.add_argument('--right-rpm',type=nonnegative,default=90)
    p.add_argument('--left-forward',choices=['CW','CCW'],default='CW')
    p.add_argument('--right-forward',choices=['CW','CCW'],default='CCW')
    p.add_argument('--max-left-rpm',type=positive,default=150)
    p.add_argument('--max-right-rpm',type=positive,default=150)
    for wheel in ('left','right'):
        p.add_argument(f'--kp-{wheel}',type=nonnegative,default=.005)
        p.add_argument(f'--ki-{wheel}',type=nonnegative,default=.005)
    p.add_argument('--diameter-m',type=positive,help='Measured wheel diameter in meters; required for distance mode')
    p.add_argument('--distance-m',type=positive,help='Requested travel in meters; required for distance mode')
    p.add_argument('--sample-revs',type=positive,default=10,help='Minimum revolutions of BOTH wheels for measurement/calibration')
    p.add_argument('--settle',type=positive,default=2,help='Seconds before measuring each calibration point')
    p.add_argument('--duties',default='35,45,55,65,80,99',help='Calibration PWM percentages, increasing and <=99')
    p.add_argument('--calibration',type=Path,help='Measured calibration CSV, required for open mode')
    p.add_argument('--timeout',type=positive,default=180,help='Wall time from launch, including waiting/paused')
    p.add_argument('--stall-seconds',type=positive,default=2,help='Stop if a driven wheel produces no pulses')
    p.add_argument('--output-dir',type=Path,default=Path('v5_results'))
    p.add_argument('--no-ui',action='store_true',help='Terminal commands instead of piTFT; no pygame/pigame dependency')
    p.add_argument('--no-touch-flip',action='store_true',help='Disable existing 180-degree touch correction')
    return p


def main(argv=None):
    p=parser();a=p.parse_args(argv)
    directions=(a.left_forward,a.right_forward)
    targets=(a.left_rpm,a.right_rpm)
    try:
        validate_pins(a.left_encoder,a.right_encoder)
        duties=[float(x) for x in a.duties.split(',')]
        if len(duties)<2 or any(not math.isfinite(d) or not 30<=d<=99 for d in duties) or any(y<=x for x,y in zip(duties,duties[1:])):
            raise ValueError('--duties must be increasing values from 30 to 99')
        if a.mode=='distance' and (a.diameter_m is None or a.distance_m is None or targets[0]<=0 or targets[0]!=targets[1]):
            raise ValueError('Distance mode requires --diameter-m, --distance-m and equal positive left/right RPM')
        if any(t>m for t,m in zip(targets,(a.max_left_rpm,a.max_right_rpm))):
            raise ValueError('Target RPM exceeds configured maximum; measure achievable speeds first')
        if a.mode=='open' and a.calibration is None: raise ValueError('Open mode requires --calibration CSV')
        tables=load_calibration(a.calibration,directions) if a.mode=='open' else None
        open_duties=tuple(t.duty(r) for t,r in zip(tables,targets)) if tables else None
    except (ValueError,KeyError,OSError) as exc:
        p.error(str(exc))
    import RPi.GPIO as GPIO
    hardware=None;ui=None
    state=RunState(a.ppr,a.diameter_m or 1,a.distance_m if a.mode=='distance' else None)
    controls=[PIController(a.kp_left,a.ki_left,a.max_left_rpm),PIController(a.kp_right,a.ki_right,a.max_right_rpm)]
    origin=time.monotonic()
    running=True
    def interrupt(signum,frame):
        nonlocal running
        running=False
    old_handlers={s:signal.signal(s,interrupt) for s in (signal.SIGINT,signal.SIGTERM)}
    a.output_dir.mkdir(parents=True,exist_ok=True)
    stamp=time.strftime('%Y%m%d_%H%M%S')+f'_{os.getpid()}'
    log_path=a.output_dir/f'{a.mode}_{stamp}.csv'
    cal_path=a.output_dir/f'calibration_{stamp}.csv'
    cal_file=None
    try:
        hardware=Hardware(GPIO,(a.left_encoder,a.right_encoder),directions)
        ui=Interface(a.no_ui,not a.no_touch_flip)
        status='READY';speeds=(0.,0.);last_tick=time.monotonic();next_tick=last_tick+PERIOD
        samples=deque([(last_tick,hardware.counts())])
        stage=0;stage_begin=None;sample_begin=None;sample_counts=None
        with open(log_path,'x',newline='') as log:
            writer=csv.writer(log)
            writer.writerow(['elapsed_s','mode','status','left_counts','right_counts','left_rpm','right_rpm',
                             'left_target_rpm','right_target_rpm','left_duty_percent','right_duty_percent','distance_m'])
            if a.mode=='calibrate':
                cal_file=open(cal_path,'x',newline='')
                cal_writer=csv.writer(cal_file)
                cal_writer.writerow(['wheel','direction','duty_percent','rpm','pulses','seconds','ppr'])
            print(f'Log: {log_path}\nReady; press START or type start. GPIO 22 quits.',flush=True)
            while running:
                now=time.monotonic()
                if now-origin>=a.timeout:
                    status='TIMEOUT';break
                if GPIO.input(QUIT_PIN)==GPIO.LOW:
                    status='PHYSICAL QUIT';break
                actions=ui.events()
                if 'quit' in actions:
                    status='QUIT';break
                for action in actions:
                    if action=='start' and not state.started:
                        state.start(hardware.counts());status='RUNNING'
                        stage_begin=now;sample_begin=None
                    elif action=='pause' and state.started:
                        if state.active:
                            state.pause();hardware.set((0,0));status='PAUSED'
                        else:
                            state.resume();status='RUNNING';stage_begin=now;sample_begin=None
                            samples.clear();samples.append((now,hardware.counts()))
                            for c in controls: c.reset()
                    elif action=='resume' and state.started and not state.active:
                        state.resume();status='RUNNING';stage_begin=now;sample_begin=None
                        samples.clear();samples.append((now,hardware.counts()))
                        for c in controls: c.reset()
                state.observe(hardware.counts())
                if now>=next_tick:
                    dt=now-last_tick
                    if state.active and dt>.5:
                        raise RuntimeError('Control loop delayed >0.5 s; stopped instead of applying stale control')
                    counts=hardware.counts()
                    samples.append((now,counts))
                    while len(samples)>2 and samples[1][0]<=now-.5: samples.popleft()
                    elapsed=now-samples[0][0]
                    speeds=tuple(rpm(c-b,elapsed,a.ppr) for c,b in zip(counts,samples[0][1])) if elapsed>0 else (0.,0.)
                    output=(0.,0.)
                    if state.active:
                        if a.mode=='measure':
                            output=(.99,.99)
                            if min(state.pulses)>=a.sample_revs*a.ppr:
                                status='MEASURE COMPLETE';break
                        elif a.mode=='calibrate':
                            output=(duties[stage]/100,)*2
                            if sample_begin is None and now-stage_begin>=a.settle:
                                sample_begin=now;sample_counts=counts
                            if sample_begin is not None:
                                deltas=tuple(c-b for c,b in zip(counts,sample_counts))
                                if min(deltas)>=a.sample_revs*a.ppr:
                                    duration=now-sample_begin
                                    for name,direction,n in zip(('left','right'),directions,deltas):
                                        cal_writer.writerow([name,direction,duties[stage],rpm(n,duration,a.ppr),n,duration,a.ppr])
                                    cal_file.flush()
                                    print(f'Calibration {duties[stage]}% saved',flush=True)
                                    stage+=1;stage_begin=now;sample_begin=None
                                    if stage==len(duties):
                                        status='CALIBRATION COMPLETE';break
                                    output=(duties[stage]/100,)*2
                        elif a.mode=='open': output=open_duties
                        else:
                            local_targets=list(targets)
                            if a.mode=='distance':
                                if state.complete:
                                    status='DISTANCE COMPLETE';break
                                for i,d in enumerate(state.distances):
                                    if d>=a.distance_m: local_targets[i]=0
                            output=tuple(c.update(t,r,dt) for c,t,r in zip(controls,local_targets,speeds))
                        hardware.set(output)
                        hardware.check_sensors(now,a.stall_seconds)
                    writer.writerow([now-origin,a.mode,status,*state.pulses,*speeds,*targets,
                                     *(d*100 for d in hardware.duties),state.distance if a.mode=='distance' else ''])
                    log.flush()
                    print(f'{status}: counts={state.pulses} RPM=({speeds[0]:.1f},{speeds[1]:.1f}) PWM=({hardware.duties[0]*100:.1f},{hardware.duties[1]*100:.1f})',flush=True)
                    last_tick=now;next_tick=now+PERIOD
                ui.draw(a.mode,state,targets,speeds,hardware.duties,status)
                time.sleep(.005)
            hardware.set((0,0));state.stop()
            state.observe(hardware.counts())
            writer.writerow([time.monotonic()-origin,a.mode,status,*state.pulses,*speeds,*targets,0,0,
                             state.distance if a.mode=='distance' else ''])
            print(f'{status}; stopped. Log: {log_path}',flush=True)
            if a.mode=='calibrate': print(f'Measured calibration: {cal_path}',flush=True)
    finally:
        try:
            if hardware is not None: hardware.set((0,0))
        finally:
            try:
                if ui is not None: ui.close()
            finally:
                try:
                    if hardware is not None: hardware.close()
                finally:
                    if cal_file is not None: cal_file.close()
                    for s,h in old_handlers.items(): signal.signal(s,h)


if __name__=='__main__':
    main()
