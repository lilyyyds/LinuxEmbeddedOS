# ECE5725 Final Project

Raspberry Pi handwriting experiments with camera-based OCR, automatic page correction, and inertial sensor recording.

| Entry point | Purpose |
|---|---|
| `camera_app.py` | Camera capture, page correction, text deskew, OCR, and result review |
| `accel_app.py` | LIS3DH recording, waveform display, and DTW template matching |
| `collect_imu.py` | Standalone ISM330DHCX six-axis CSV recording |
| `preview.py` | Camera preview utility |

See [ACC_EXPERIMENT_GUIDE.md](ACC_EXPERIMENT_GUIDE.md) for the LIS3DH experiment protocol and [IMU_QUICKSTART.md](IMU_QUICKSTART.md) for six-axis IMU wiring, device identification, installation, and recording. The IMU recorder requires a device confirmed to be compatible with the DHCX driver; it does not replace the LIS3DH application.

The camera integration builds on repository milestone `eb7b990`, retaining CJK font support, result screenshots, touchscreen helpers, and existing captures. The inertial experiment uses the available hardware; it is **not a reproduction of the nine-channel model in the Sensors 7840 paper**.

For the six-axis IMU touchscreen recorder, run `sudo .venv-imu/bin/python imu_app.py` after following the [IMU setup guide](IMU_QUICKSTART.md#graphical-recorder-pitft-or-desktop). It provides live readings, label selection, and START/STOP recording controls. Each START immediately sets a fresh first-sample zero reference; recordings retain both raw and relative values.

## 1. Desktop simulation

Run from the repository directory:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python accel_app.py --desktop --simulate
```

SIMULATION identifies generated signals, not actual handwriting data. These signals cannot be used to evaluate recognition accuracy. Simulated CSV files are stored in `motion_data/simulation/`; real recordings are stored in `motion_data/real/`.

`--desktop` changes the display mode only. `--simulate` replaces the hardware source.

## 2. Raspberry Pi setup for LIS3DH

Power off before wiring. Connect VIN to 3.3V (physical pin 1), GND to ground (6), SDA to GPIO2 (3), and SCL to GPIO3 (5). If the piTFT occupies the header, use an appropriate header extension and verify the physical pin numbers.

Enable I2C in `raspi-config`, install dependencies, and scan for the device:

```bash
sudo raspi-config
sudo apt update
sudo apt install python3-venv python3-pygame python3-numpy python3-opencv i2c-tools
sudo i2cdetect -y 1
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install adafruit-blinka adafruit-circuitpython-lis3dh
```

If an existing environment does not expose system packages, create `.venv-pi` and substitute that path in the commands below rather than deleting the existing environment. The LIS3DH should appear at `18` or `19`; for the latter, add `--address 0x19`.

Keep `pigame.py` and `pitft_touchscreen.py` in this directory and retain the course touchscreen dependencies.

```bash
sudo .venv/bin/python accel_app.py --writer person01 --session day01 --labels A,B,C,other
```

The piTFT mode uses the existing camera application's SDL2 `kmsdrm` configuration and requires a working display-driver setup. If output appears on HDMI instead, select the appropriate DRM device using the course configuration. Touch coordinates default to `xy` mirroring; try `--touch-flip none`, `x`, or `y` if necessary. Add `--desktop` for an HDMI/VNC window while still reading the real LIS3DH.

To check touch coordinates independently:

```bash
sudo .venv/bin/python accel_app.py --simulate --touch-debug
```

A yellow cross and the coordinates before and after conversion appear for each touch and remain visible for two seconds after release. This mode disables button actions to prevent accidental activation. Compare `--touch-flip none`, `x`, `y`, and `xy`; the cross should coincide with the touched location. Press Ctrl+C in the terminal to exit.

A headless recording is also available; it does not automatically become a template:

```bash
.venv/bin/python accel_app.py --headless --seconds 3 --writer person01 --session day01
```

If I2C access is denied, use the existing course group-permission configuration or the `sudo` invocation above.

## 3. Recording procedure

1. Fix the sensor orientation, leave slack in the cable, and operate the screen with the other hand.
2. The application starts in TEST mode. Tap TEST to switch to TRAIN, then cycle the label button through A/B/C/other.
3. Tap START and wait for the two-second countdown. Remain still for approximately half a second, write one character, and remain still for another half second.
4. Tap STOP. The application saves CSV data before checking validity and calculating matches. The default recording limit is 10 seconds; `--max-seconds` changes it, up to 60 seconds.
5. For a valid TRAIN recording, tap ADD TEMPLATE to add it to the reference set. Saving a recording alone does not add it. Tap NEXT to continue.
6. Return to TEST for independent trials. TEST recordings have no preassigned label and do not automatically become templates.
7. Press Q/Esc or close the desktop window to exit. READY and RESULT screens also provide QUIT.

Start with five pilot recordings to inspect waveforms, then collect 20–30 examples of A plus other letters or strokes as controls. Keep sensor placement and stroke order consistent. Use separate sessions for validation and testing; do not use the same recording as both a template and a test sample. START/STOP defines each trial; automatic pen-contact detection is not implemented.

## 4. Interpreting template matches

By default, the application reports the nearest template label and distance, **not a probability or a claim of correct recognition**. It displays No templates if the reference set is empty, and Invalid for stationary, short, irregularly timed, or near-saturated recordings.

Matching removes each axis's recording mean, resamples in time, and compares three-axis sequences with DTW. This does not compensate for a different pen orientation or reconstruct handwriting trajectories.

Use independent validation data to compare same-letter and different-letter distances, then choose a rejection threshold. Run with `--threshold YOUR_VALIDATED_VALUE`: distances above the threshold produce unknown; otherwise, the nearest label is returned. No universal threshold applies across sensor placements, writers, and recording protocols. When only A templates exist, include non-A controls to avoid treating every motion as A.

Templates are valid recordings explicitly marked `template: true` in JSON. Do not relabel test recordings as templates and then report their test performance. To remove template membership while preserving raw data, set the corresponding JSON field to false.

## 5. Files and measurement limitations

Each recording produces uniquely named CSV and JSON files. CSV columns are:

```text
t_seconds,ax_m_s2,ay_m_s2,az_m_s2
```

CSV stores raw readings without filtering or gravity subtraction, using monotonic timestamps. JSON records the writer, session, label, range, sampling settings, sample count, duration, observed read frequency, maximum gap, status, and matching result.

On a sensor error, available readings are retained with status `sensor_error`; repair the hardware before restarting. Save failed indicates a storage error, not a successfully recorded result.

The range is fixed at ±4g. Sensor output rate and host polling target are both 100 Hz, but Linux polling is not hardware-synchronized sampling: repeated or missed samples are possible. Reported frequency describes host reads. The driver's axis-read behavior also affects timing. Rigorous acquisition requires evaluating data-ready/FIFO handling and bus timing.

Matching rejects gaps above 100 ms, fewer than 20 samples, durations below 0.25 seconds, near-saturation, and very small motion. Raw recordings are still saved.

## 6. Camera capture and automatic correction

Use the Pi environment in which `camera_app.py` already runs. Install OpenCV if needed; the apt command above includes it.

```bash
sudo .venv/bin/python camera_app.py
```

The default flow is:

**PHOTO → automatic paper-boundary detection and perspective correction → small-angle text deskew → preview → OCR**

Automatic processing does not require corner taps or APPLY. The top status line reports the page and text stages. For example, `Page fixed / Tilt -6.0 deg` indicates page correction and text rotation; `No page found / Tilt uncertain` means no reliable correction was found and the original image was retained.

If page detection fails, text deskew is still attempted. Blank images, short words, large connected ink regions, noisy inputs, and uncertain angle estimates may be left unchanged. Place the full sheet against a darker background with all four edges visible to improve page detection.

After inspecting the preview, tap OCR. ORIGINAL restores the raw image; RETAKE captures another image. Corrected previews preserve aspect ratio.

For manual adjustment, tap FIX PAGE, inspect the proposed corners, and use CLEAR followed by four corner taps if necessary; then tap APPLY. Corner order does not matter. Manual selection always uses the original image to avoid repeated warping. By default, APPLY also attempts text deskew. BACK cancels the current corner selection.

To use the previous manual confirmation flow:

```bash
sudo .venv/bin/python camera_app.py --manual-correction
```

To disable image correction entirely:

```bash
sudo .venv/bin/python camera_app.py --no-rectify
```

Each OCR operation saves the following under `captures/<timestamp>/`:

- `photo.jpg`: original image.
- `text.txt`: recognized text.
- `screen.png`: result-screen screenshot, including CJK text when present.
- `photo_rectified.jpg`: corrected OCR input, when correction is selected.
- `photo.json`: original and actual OCR filenames, processing stages, corners, transforms, deskew angle, and reasons for skipped stages.

After ORIGINAL, `selected_correction` is null. The text rotation matrix maps from the perspective-corrected image, or from the original if perspective correction was skipped. `results.csv` retains the existing `folder` column. Previous captures and original photos are not overwritten.

Correction controls are enabled by default. `--rectify` remains supported; `--no-rectify` hides these controls. Without OpenCV, the application displays Install OpenCV and still supports raw capture and OCR. Install it in the Pi environment with:

```bash
.venv/bin/python -m pip install 'opencv-python-headless>=4.8,<5'
```

Inspect the output: geometric correction does not guarantee better recognition. Paper should be approximately planar; four-corner warping does not remove page curvature, defocus, or glare.

Deskew estimates a common text-line angle, not the slant of individual handwritten letters. It supports approximately ±20 degrees and does not infer 90-degree or 180-degree orientation. It uses dark-stroke projection profiles on a reduced-size image, not an additional neural model. Grid paper, rules, strong shadows, curved text, or faint strokes can cause failure; restore the original when needed.

Automatic processing time is recorded in `photo.json` as `processing.seconds`, separately from OCR time. Real Pi speed and paper-photo performance still require hardware testing.

## 7. Local verification

```bash
.venv/bin/python -m pip install pytest pillow 'opencv-python-headless<5'
.venv/bin/python -m pytest -q
.venv/bin/python accel_app.py --simulate --headless --seconds 1 --out /tmp/motion-check
```

Automated tests use simulated sources for recording, storage, and pygame workflows, and synthetic images for geometric processing. They do not validate real LIS3DH bus performance, piTFT touch orientation, Raspberry Pi camera behavior, or handwriting recognition accuracy.

## Git status indicators

U (Untracked) indicates a new local file not yet tracked by Git. M (Modified) indicates a tracked file changed since the latest commit. Colors vary by editor theme; these indicators are not errors and do not imply that files have been uploaded. `git add` stages changes, `git commit` records a local revision, and `git push` uploads commits.
