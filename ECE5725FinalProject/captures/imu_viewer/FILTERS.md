# Filter comparison controls

Open `index.html` in a browser and refresh after regeneration. The filter menu
applies to 3D, all 2D views, and playback. The same presets are generated for
every recording without using its letter label.

| Menu | Acceleration low-pass | Velocity high-pass |
|---|---:|---:|
| Stronger (default preview) | 4 Hz | 0.30 Hz |
| Previous | 4 Hz | 0.15 Hz |
| Lighter | 4 Hz | 0.075 Hz |
| LP only | 4 Hz | Disabled |

Stronger suppresses more slow velocity variation, including genuine motion.
It is not guaranteed to be more accurate. LP only is not an unprocessed sensor
trace: orientation estimation, gravity subtraction, segmentation, and integration
still apply. Original sensor files are unchanged. The previous reconstruction is
preserved exactly and can be selected for comparison.

Axes automatically fit each result; compare the reported extents as well as shape.
The auto projection plane is fitted separately for each result and can change
orientation. The 3D and table views avoid this best-fit-plane rotation.

![Previous versus stronger filtering](filter_comparison.png)

Regenerate after adding recordings with `python3 imu_viewer.py` (requires NumPy).
The cache includes the preset configuration. This update was checked with Python
tests and JavaScript control-flow tests using a stubbed plotting API; physical
browser/WebGL rendering was not verified in this session.
