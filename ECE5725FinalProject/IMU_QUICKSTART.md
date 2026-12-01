# Six-Axis IMU Quick Start (ISM330DHCX)

`collect_imu.py` is a standalone terminal recorder. It does not require the piTFT or modify the existing LIS3DH application, `accel_app.py`. It records three-axis acceleration, three-axis angular velocity, and host timestamps. The physical device model must be verified on the Pi; an ISM330DLC cannot use the DHCX driver.

## 1. Wiring and device checks

Power off before connecting the sensor. Numbers below are **physical pin numbers** on the Raspberry Pi 40-pin header.

| Module | Raspberry Pi | Physical pin |
|---|---|---|
| VIN | 3.3V | 1 |
| GND | Ground | 6 |
| SDA | GPIO2 / SDA | 3 |
| SCL | GPIO3 / SCL | 5 |

Do not confuse VIN with 3Vo. If the piTFT blocks the header, use an appropriate extension. Do not rely on loose jumper wires inserted into unsoldered holes.

Run `sudo raspi-config` on the Pi, then select Interface Options → I2C → Enable. Install tools and scan:

```bash
sudo apt update
sudo apt install -y i2c-tools python3-venv
sudo i2cdetect -y 1
```

The default address is `6a`; `6b` is the alternative. If the scan contains only `--`, check power, wiring, and I2C configuration before recording. The script defaults to 0x6a; add `--address 0x6b` to each script command if that is the detected address. Stop other programs accessing the same IMU before checking or recording.

## 2. Installation

After updating the project branch on the Pi:

```bash
cd ~/ECE5725FinalProject
python3 -m venv --system-site-packages .venv-imu
.venv-imu/bin/python -m pip install -r requirements-imu.txt
.venv-imu/bin/python collect_imu.py --check
```

The script reads WHO_AM_I at register 0x0f. It permits the DHCX driver only when the returned value is `0x6b`. A value of `0x6a` may indicate a DLC device; the script exits rather than configuring it. Do not bypass the identity check. WHO_AM_I is distinct from the I2C bus address, and identity values are not unique across all ST devices; also confirm the module's source and model.

For `/dev/i2c-1` permission errors, check membership in the `i2c` group. If needed, run `sudo usermod -aG i2c pi`, then log out and back in. Prefer running as user pi to avoid creating root-owned recording files.

## 3. Recording

Start with a ten-second stationary recording:

```bash
.venv-imu/bin/python collect_imu.py --seconds 10 --label stationary
```

Record a writing motion, such as A, with automatic stopping after ten seconds:

```bash
.venv-imu/bin/python collect_imu.py --seconds 10 --label A
```

For continuous recording, press **Ctrl+C** to stop and save:

```bash
.venv-imu/bin/python collect_imu.py
```

The terminal prints progress and current six-axis values approximately once per second. The default host polling target is 50 Hz; `--hz 100` requests 100 Hz. Linux scheduling and bus overhead affect the actual rate. Real timestamps are recorded; missed readings are not fabricated. A sensor fault stops recording, retains complete rows, and records `sensor_error` in JSON.

## 4. Output and interpretation

By default, each run creates a uniquely named CSV and matching JSON in `imu_data/` beside the script. CSV columns are:

```text
t_seconds,ax_m_s2,ay_m_s2,az_m_s2,gx_rad_s,gy_rad_s,gz_rad_s
```

- Acceleration is in m/s², includes gravity, and has no bias subtraction. The stationary vector magnitude is normally close to 9.8.
- Angular velocity is in rad/s with no bias subtraction. Stationary readings are normally near zero; multiply by 180/π to obtain deg/s.
- Time is the host monotonic clock at the start of each read, relative to the recording start, not a sensor timestamp.
- Configuration: sensor output rate 104 Hz; acceleration range ±4g; gyroscope range ±500 deg/s. Range units differ from CSV output units.
- Acceleration and gyroscope vectors are read sequentially, not as a synchronized six-axis hardware snapshot. No FIFO/data-ready guarantee is implemented; repeated or missed samples are possible. Host polling frequency is not an independent hardware sample rate.
- JSON stores the label, configuration, completion status, sample count, and observed polling frequency. Power loss or forced termination may leave status `recording` and lose buffered rows; normal Ctrl+C closes the file.
- `imu_data/` is ignored by Git and requires separate backup. Use `--out` to select another directory.

This recorder does not implement orientation fusion, position reconstruction, or six-axis handwriting classification. The existing three-axis DTW application does not automatically consume these files.

## Graphical recorder (PiTFT or desktop)

`imu_app.py` provides a 320 x 240 English interface for the same six-axis sensor.
It displays live acceleration and angular velocity, a selectable label, elapsed
recording time, and sample count. Sensor reads and file writing run on one
background thread so the interface can continue processing touch events.

Install the display dependencies on the Pi (the existing `.venv-imu` must have
been created with `--system-site-packages`):

```bash
sudo apt install -y python3-pygame python3-evdev
cd ~/ECE5725FinalProject
sudo .venv-imu/bin/python imu_app.py
```

This uses the project's existing PiTFT/KMSDRM and `pigame` touch configuration.
The `sudo` invocation matches the existing PiTFT applications; files created this
way will be owned by root. If the display/input permissions already allow user
`pi`, omit `sudo`. For HDMI or VNC, run from a graphical desktop terminal:

```bash
.venv-imu/bin/python imu_app.py --desktop
```

A plain SSH session does not provide a desktop window. The default PiTFT mode
opens the Pi's physical display. If touch is mirrored, try `--touch-flip none`,
`x`, or `y` (default `xy`). For a sensor at 0x6b, add `--address 0x6b`.

1. Use **PREV / NEXT** to select `stationary`, `A`, `B`, `C`, or `other`.
2. Press **START** to set the zero reference immediately from the first valid sample, then perform one motion. There is no two-second wait. The label is locked while recording.
3. Press **STOP** to close and save the CSV and JSON. There is no automatic time limit.
4. Wait for **SAVED** before starting another capture. The terminal prints the full path.
5. **QUIT**, Q, Esc, or closing the window stops and saves an active capture before exit.

Real UI recordings go to `imu_data/real/`. Use `--out` to change the directory,
`--labels A,B,C` to customize labels (maximum 16 characters each), or `--hz 50`
to set the host polling target. This is data collection, not handwriting recognition.
Each START uses a fresh first-sample reference. Before START the display shows
raw readings; afterward **dAccel** and **dGyro** show changes from that reference,
including the live preview after STOP. CSV retains the original seven columns
and appends `delta_ax_m_s2`, `delta_ay_m_s2`, `delta_az_m_s2`, `delta_gx_rad_s`,
`delta_gy_rad_s`, and `delta_gz_rad_s`. The first row of these columns is zero.
JSON records the reference values, units through field names, timestamp, and
`first_valid_sample` method under `zero_reference`. An empty recording has no
reference. The terminal-only recorder retains its original raw output by default.

This is an immediate measurement reference, not a stationary averaged sensor
calibration or a position origin. First-sample noise or motion becomes part of
the reference. Rotating the sensor changes the gravity projection, so relative
acceleration is not gravity-free acceleration. No orientation or position
reconstruction is performed.

For an interface preview without hardware:

```bash
.venv-imu/bin/python imu_app.py --desktop --simulate
```

Simulation is visibly marked and saves under `imu_data/simulated/` with
`simulated: true` in JSON. It does not test real I2C, PiTFT touch, or sensor accuracy.
On sensor or save errors the UI shows **ERROR**; inspect the terminal and restart
after resolving the problem. Complete rows are retained on supported sensor
read failures; filesystem errors are never reported as successful saves.

## Verification scope

Local tests cover identity rejection, CSV units and timestamps, unique filenames, normal completion, Ctrl+C, sensor disconnection, and nonfinite readings. No physical Pi/IMU hardware validation has been performed for this recorder.

Official references: [Wiring and Python](https://learn.adafruit.com/lsm6dsox-and-ism330dhc-6-dof-imu/python-circuitpython) and [DHCX driver](https://github.com/adafruit/Adafruit_CircuitPython_LSM6DS/blob/main/adafruit_lsm6ds/ism330dhcx.py). The driver API uses `Rate.RATE_104_HZ`.

## Hold still after START

After START the screen shows **HOLD STILL** (yellow) for 1 s, then **WRITE NOW**
(green). Keep the pen still during the hold: the viewer uses that second to measure
gravity (which way is up) and the gyro bias. If the pen moves during the hold the
screen shows **Moved during hold - redo** (red) and the terminal prints a warning;
the recording is still saved, but its 2D/3D shape will be unreliable.

## 3D trajectory viewer (on the Mac, after copying recordings)

```bash
python3 imu_viewer.py
```

Reads every CSV in `imu_data/real/` and writes `captures/imu_viewer/index.html`,
an interactive 3D page with a dropdown of all recordings (newest first), a
Play button and a time slider. It needs only numpy. Each recording's result is cached in
`captures/imu_viewer/cache/`, so re-running only processes new or changed CSVs.
Use `--force` to recompute everything (for example after changing the filter
constants at the top of `imu_viewer.py`; bumping `ALGO_VERSION` does the same).
`--data` / `--out` select other folders. The plotted path is an exploratory
estimate, not ground truth: its shape depends strongly on the drift filters.
