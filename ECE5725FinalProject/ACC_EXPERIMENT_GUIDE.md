# LIS3DH Letter Recognition: Recording, Templates, and Evaluation

## Current capabilities

`accel_app.py` implements real three-axis recording, piTFT waveforms, CSV/JSON storage, and DTW template matching. It does not implement CNN/LSTM training, automatic threshold selection, or automated accuracy reports.

In this baseline, “training” means saving labeled reference motions. A new motion is compared with those templates; no neural-network weights are updated and no GPU is required.

The initial question is whether one writer, with a fixed sensor mounting, can distinguish A from non-A motions. This is not yet an all-letter recognizer or a pen-tip trajectory reconstruction system. Sample counts below are an initial experiment budget, not an accuracy guarantee.

## 1. Mounting and pilot recordings

Secure the sensor to the pen. Record its position, axis orientation, and grip location, and photograph the setup. Leave cable slack so the cable does not pull on the pen. Use the same writer, paper orientation, approximate letter size, and stroke order for the first experiment.

Check readings while stationary, slowly tilting, and moving. Stationary acceleration includes gravity; individual axes need not read zero. The configured range is ±4g, with a sensor output rate and host polling target of 100 Hz. Actual read intervals vary, and each read is not guaranteed to represent a new hardware sample.

Start from the project directory on the Pi:

```bash
cd ~/ECE5725FinalProject
sudo .venv/bin/python accel_app.py --writer person01 --session pilot01 --labels A,other
```

Collect five pilot recordings without adding templates. Check that files are saved, waveforms respond to motion, and recordings are not repeatedly marked Invalid. Exclude session pilot01 from the formal experiment.

## 2. Recording one sample

One sample is a complete START-to-STOP recording, normally containing one complete character.

1. On READY, tap TEST to switch to TRAIN and select the intended letter with the label button.
2. Tap START with the other hand and wait for the default two-second countdown.
3. Remain still for approximately half a second after recording starts, then write A.
4. Remain still for another half second, then tap STOP with the other hand. Keep the procedure consistent and avoid unrelated pen movement.
5. The application saves raw data before checking quality and calculating matches.
6. For a valid, correctly labeled training sample, tap ADD TEMPLATE. For validation, test, or failed samples, skip that button and tap NEXT.

Pen lifts within A remain part of the same sample; do not stop after each stroke. There is no pressure sensor or automatic pen-contact detection. Recording stops automatically after ten seconds by default.

The displayed waveform subtracts each axis's mean over the current display window. CSV values remain raw. A zero-centered display does not imply that gravity has been removed from the measurements.

## 3. Initial experiment: A versus non-A

Use separate sessions with short breaks between them. Keep the output directory the same: the application loads templates only from that directory.

| Session | Content | Count | ADD TEMPLATE |
|---|---|---:|---|
| train01 | A | 20 | Use for valid, correctly labeled samples |
| val01 | A | 10 | Do not use |
| val01 | Non-A: B, circles, straight strokes, etc. | 10 total | Do not use |
| test01 | Newly written A | 10 | Do not use |
| test01 | New non-A motions | 10 total | Do not use |

Initially, add only A to the template set. Non-A samples test rejection. Stationary recordings are useful controls, but the current validity checks reject them for insufficient motion; they do not replace actual non-A writing controls.

### Build reference templates

```bash
sudo .venv/bin/python accel_app.py --writer person01 --session train01 --labels A,other
```

The application starts in TEST. Switch to TRAIN and select A. Record, tap STOP, then ADD TEMPLATE. Repeat approximately twenty times.

No templates is expected on the first recording because the reference set is empty. Once a template is added, subsequent recordings can be compared against it.

### Collect validation samples with ground-truth labels

Exit and restart with a new session name:

```bash
sudo .venv/bin/python accel_app.py --writer person01 --session val01 --labels A,other
```

**TRAIN mode stores the ground-truth label; ADD TEMPLATE determines whether the sample enters the template set.**

To retain labels for later evaluation, use TRAIN mode to select A or other, but never tap ADD TEMPLATE for validation samples. JSON will contain the label while `template` stays false. Predictions still use existing templates; the ground-truth label is not an input to matching.

TEST mode saves `label: null`. It is suitable for demonstrations, but formal evaluation then requires a separate ground-truth record for each sample_id. Never infer ground truth from the predicted label.

## 4. Stored data and metadata

Default layout:

```text
ECE5725FinalProject/motion_data/real/
  timestamp_unique-id.csv
  timestamp_unique-id.json
```

Each CSV row is one host reading:

```text
t_seconds,ax_m_s2,ay_m_s2,az_m_s2
```

Important JSON fields:

| Field | Meaning |
|---|---|
| sample_id | Unique recording identifier |
| writer_id / session_id | Writer / recording session |
| label | Ground-truth class selected during recording; null in TEST mode |
| template | Whether the sample was explicitly added to the reference set |
| simulation | Whether signals are simulated; must be false for real experiments |
| status / error | Validity and failure reason |
| sample_count / actual_read_hz | Sample count / observed host read frequency |
| max_gap_seconds | Largest interval between adjacent reads |
| result.nearest / result.distance | Nearest template label / DTW distance |

Distance is not a probability, confidence score, or accuracy. `status: ok` means the recording passed current validity checks, not that its letter was recognized correctly. Likewise, `result.status: matched` does not imply correctness; the final class may be unknown.

Preserve original recordings. Document incorrect labels and failed samples, and report exclusion counts. If a template was mislabeled, set its JSON `template` field to false and collect a replacement.

`motion_data/` is listed in `.gitignore`, so new recordings are not automatically included by a normal `git add`. To back up data to a Mac, replace the example hostname and run:

```bash
scp -r pi@YOUR_PI_HOSTNAME:~/ECE5725FinalProject/motion_data ./motion_data_backup
```

Copy each CSV together with its JSON to preserve labels and session information.

## 5. Template matching pipeline

```text
Raw three-axis CSV sequence
    → Check timestamps, gaps, duration, sample count, and motion amplitude
    → Subtract each axis's mean over the recording
    → Interpolate using timestamps to 64 time points × 3 axes
    → Calculate DTW distance to each valid template
    → Select the nearest template
    → If a threshold is configured: accept the label or return unknown
```

DTW permits temporal alignment between sequences. The current algorithm does not automatically remove leading/trailing stationary segments or compensate for changes in sensor mounting. Consistent motions and pauses matter. Mean subtraction cannot fully remove changing gravity during pen rotation and does not reconstruct position.

Matching rejects recordings with fewer than 20 samples, duration below 0.25 seconds, nonfinite values, non-increasing timestamps, adjacent gaps above 100 ms, near-±4g saturation, or insufficient motion. Data is still saved. If natural handwriting is repeatedly rejected as Too little motion, inspect actual waveforms and stationary noise before changing thresholds rather than relaxing every check.

## 6. Selecting a rejection threshold

No automatic threshold-selection tool is provided. First collect ground-truth labels and `result.distance` from val01.

| sample_id | Ground truth | Nearest template | Distance | Decision at candidate threshold |
|---|---|---|---|---|
| Actual identifier | A / other | A | Measured value | A / unknown |

For each candidate threshold T, calculate:

- A acceptance rate = number of valid A samples with distance ≤ T / number of valid A samples.
- Non-A false acceptance rate = number of valid non-A samples with distance ≤ T / number of valid non-A samples.

A larger threshold accepts more incorrect motions; a smaller threshold rejects more genuine A samples. Substantial overlap between the two distance distributions indicates that the current features and data do not separate the classes reliably. Choosing a different number alone does not solve that problem.

Use the following command **only if validation supports T = 0.20**. This value illustrates command syntax, not a recommended threshold:

```bash
sudo .venv/bin/python accel_app.py --writer person01 --session test01 --labels A,other --threshold 0.20
```

Freeze templates and threshold before collecting test01. To retain ground-truth labels, use TRAIN mode without adding templates, as for val01. Do not change the threshold or add templates during testing.

Report the invalid-recording fraction separately from acceptance and false acceptance rates. Invalid recordings caused by stationary input or disconnection differ from valid recordings classified as unknown. If final test data guides further algorithm changes, collect a new final test set.

## 7. Extending to A/B/C

Once the A experiment produces repeatable results, build roughly balanced template sets for A, B, and C. An initial budget is approximately twenty training samples per class, plus ten validation and ten test samples per class collected in separate sessions. Include motions outside the template classes.

Multiple selectable labels are already supported:

```bash
sudo .venv/bin/python accel_app.py --writer person01 --session abc_train01 --labels A,B,C,other
```

`--labels` changes available interface labels; it does not delete existing templates. Avoid unintentionally mixing the original A experiment with the new one. For a separate experiment, use `--out motion_data_abc` consistently for training, validation, and testing; the application creates a real subdirectory there.

Record predictions against ground truth to construct a confusion matrix and report per-class performance. A study with one writer supports conclusions about that writer only, not general handwriting recognition.

## 8. Future supervised learning

The following is a possible extension, not an implemented training pipeline. Establish the template baseline first, then use the collected evidence to decide whether a more complex model is justified.

1. Load finite, valid, real, labeled complete recordings from CSV and JSON.
2. Split by session for training/validation/test; split by writer when evaluating unseen writers. Ensure class coverage and do not place adjacent fragments from one continuous recording on opposite sides of a split.
3. Fix preprocessing, for example resampling to 64×3. Flatten to 192 features for a simple classifier or retain the time dimension for a 1D CNN. Duration may be added as a feature, but training and real-time inference must use the same processing.
4. A simple baseline is StandardScaler plus SVM. Fit scaling only on training data, select hyperparameters on validation data, and evaluate the final model once on test data.
5. Compare a small 1D CNN only when data volume and diversity justify it. Model complexity does not compensate for missing data; use validation curves and experimental results to guide collection needs.
6. Save the model, preprocessing parameters, label order, input dimensions, dataset split, random seed, and software version.
7. Train on the Mac, transfer the model to the Pi, and implement model loading and inference after STOP. This inference path is not currently implemented.

Multiclass models typically select a known class even for unfamiliar motions. Supporting unknown requires a separately designed and validated rejection rule; the maximum softmax score is not inherently a reliable unknown-motion detector.

Official scikit-learn references on leakage and grouped splits:

- [Common pitfalls](https://scikit-learn.org/stable/common_pitfalls.html)
- [StratifiedGroupKFold](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.StratifiedGroupKFold.html)

## Minimum initial experiment

1. Fix the sensor mounting and inspect five pilot recordings in CSV/JSON.
2. Collect twenty A recordings and add valid, correctly labeled samples as templates.
3. Collect ten additional A and ten non-A recordings without adding templates; retain ground-truth labels.
4. Compare the two distance distributions to assess separation.
5. Select a threshold using validation data, then collect a new final test session.

This experiment evaluates whether the available sensor can distinguish the intended writing motions using real data, rather than merely demonstrating changing waveforms.
