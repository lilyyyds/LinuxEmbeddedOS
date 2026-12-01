# IMU reconstruction diagnostic review

All five available recordings are labeled A by the user. These labels are not
recognition results. The current viewer's three 2D views were inspected together.

![All A recordings](all_A_views.png)

## Findings

- Recordings 195841 and 192540 have start-reference warnings. Their cached
  end-gravity consistency errors are 34.53 and 84.59 degrees respectively.
  These checks are diagnostics, not measured ground-truth orientation errors.
- The latest recording, 195853, has no start warning and a 3.41-degree end check,
  yet its projected shape is not a validated reconstruction of A. Therefore
  start calibration alone does not explain or solve all the shape problems.
- Reprocessing the SAME latest CSV at high-pass cutoffs 0.075, 0.15, and 0.3 Hz
  gives XYZ extents of 19.9/16.9/6.5, 4.9/7.4/4.3, and 3.6/5.0/2.4 cm.
  The auto-plane plots also change markedly. Fitting the projection plane can
  change orientation as the estimated path changes. These trials demonstrate
  sensitivity, not an optimized cutoff or a better recovered letter.
- The algorithm estimates a sensor path, without measured pen contact or a
  sensor-to-tip offset. Pen-up motions can be drawn as if they were ink strokes.
- The stillness heuristic uses angular rate and acceleration magnitude. It is
  not an independent observation of zero translational velocity or pen contact.
- High-pass filtering velocity suppresses low-frequency components of both
  error and actual movement. A plausible-sized path alone is not validation.

![Filter sensitivity](filter_sensitivity.png)

## Practical next checks

Validate a stationary trial and a known straight-line motion before letters.
Compare with a camera reference and known displacement; preserve raw readings.
If instant START is required, estimate a stable reference while idle before
START, and show whether that reference is ready. Do not treat one-sample zeroing
as averaged bias calibration. Stroke boundaries require contact information or
explicit per-stroke capture; no letter-shape fitting should be used to conceal
integration errors.

The user's viewer became accessible again during this review. No browser fault
was reproduced: the browser control connection was unavailable. Viewer code,
recording data, cache, and filtering defaults were not modified by this review.
