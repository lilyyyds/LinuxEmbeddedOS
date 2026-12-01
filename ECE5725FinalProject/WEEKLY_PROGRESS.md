# Weekly Progress: Camera Capture and OCR

**Course:** ECE 5725 — Embedded Operating Systems  
**Week ending:** November 15, 2026  
**Repository milestone:** `eb7b990` — camera capture and OCR prototype

## Overview

This week, we implemented and tested a camera-based text recognition workflow on the Raspberry Pi with a piTFT touchscreen. The prototype lets a user view the camera feed, capture an image, review it, run OCR, and evaluate the recognized text directly on the device. We also uploaded sample images and recognition results to the project repository.

## Completed Work

### Camera capture and touchscreen interface

We implemented live camera preview using Picamera2 and built the interface with pygame. The 320 × 240 display contains a 320 × 180 image area and a bottom button bar. The preview and the 2304 × 1296 captured image use matching 16:9 camera configurations to maintain a consistent field of view.

The interface follows this workflow:

```text
Live Preview → PHOTO → Image Review → TRANSCRIBE → OCR Result
                            ↓                         ↓
                          RETAKE              CORRECT / INCORRECT
                            ↓                         ↓
                       Live Preview              Live Preview
```

We added the piTFT touch helper files and coordinate-flip handling to align touchscreen input with the displayed buttons. A desktop-window option is also available for debugging the interface on the Raspberry Pi.

### OCR integration and result display

We integrated RapidOCR to extract text from captured images. The OCR engine loads once at startup and is reused for subsequent captures. Detected text boxes are grouped into lines and ordered for display.

The result screen shows the recognized text, mean OCR confidence, and recognition time. Users can mark each result as correct or incorrect before returning to the live preview.

We also added Chinese font support and character-level wrapping for text without spaces. The interface reduces the font size when needed to fit more text into the small display area; very long results may still exceed the available space.

### Saving experiment results

Each transcription is saved in a timestamped folder. The latest version saves the original photo, recognized text, and a screenshot of the result screen:

```text
captures/
├── YYYYmmdd_HHMMSS/
│   ├── photo.jpg
│   ├── text.txt
│   └── screen.png
└── results.csv
```

The CSV records the folder name, recognized text, confidence, OCR processing time, and user verdict. Earlier captures do not all contain screenshots because screenshot saving was added later in the week.

## Initial Testing

The uploaded [results log](captures/results.csv) contains **nine evaluated captures**:

| Observation | Recorded result |
|---|---:|
| Captures marked correct | 6 |
| Captures marked incorrect | 3 |
| Captures with no detected text | 2 |
| OCR processing time | 6.09–9.04 seconds |
| Mean OCR processing time | 7.13 seconds |

Examples include:

| Recognized text | OCR confidence | OCR time | Recorded verdict |
|---|---:|---:|---|
| HELLO WORLD! | 0.996 | 6.57 s | Correct |
| Happy Birthday | 0.981 | 6.65 s | Correct |
| Hello everyone. The weather is very nice today. (English translation) | 0.980 | 6.09 s | Correct |
| HELLO WORLD! / Happy Birthday | 0.993 | 6.71 s | Correct |

These are preliminary user judgments, not a controlled character-level accuracy benchmark. OCR confidence is the model's reported score and should not be interpreted as measured recognition accuracy. The timing values cover the OCR call rather than the full capture-to-result interaction.

### Original Handwriting Photos and OCR Results

The following examples pair the original camera inputs with their saved OCR outputs. The photos are shown as captured, including their original framing and viewing angle.

**Example 1 — English handwriting: two lines**

![Original handwritten HELLO WORLD and Happy Birthday captured by the camera](captures/20261115_165841/photo.jpg)

*Original input: “HELLO WORLD!” and “Happy Birthday” written on paper.*

The corresponding piTFT result screen:

![English OCR result on the piTFT](captures/20261115_165841/screen.png)

*Saved OCR output: “HELLO WORLD!” and “Happy Birthday.” Reported confidence: 0.993; OCR time: 6.71 seconds.*

**Example 2 — Chinese handwriting**

![Original Chinese handwriting captured by the camera](captures/20261115_165800/photo.jpg)

*Original input: multiple handwritten Chinese phrases, with varied spacing and crossed-out text.*

The corresponding piTFT result screen:

![Chinese OCR result on the piTFT](captures/20261115_165800/screen.png)

*Reported confidence: 0.840; OCR time: 8.20 seconds. Although this capture was marked correct in the log, the saved transcription contains character differences from the handwriting. This illustrates why the preliminary user verdict should not be treated as exact transcription accuracy.*

**Example 3 — Close-up English handwriting**

![Original close-up photograph of handwritten Happy Birthday](captures/20261115_163801/photo.jpg)

*Saved OCR output: “Happy Birthday.” Reported confidence: 0.981; OCR time: 6.65 seconds. This earlier capture has a [saved text result](captures/20261115_163801/text.txt) but no result-screen screenshot.*

## Challenges and Next Steps

The prototype completes the capture-to-recognition workflow, but some inputs produce incorrect text or no text. Recognition also takes several seconds per image. The current test set is too small to determine how reliably the system handles different handwriting styles, text sizes, lighting conditions, and camera angles.

Our next step is to collect a more systematic set of images with reference transcriptions, inspect failed cases, and compare recognition quality and processing time across capture conditions. We will also continue checking text readability and the touchscreen workflow on the piTFT.

## Supporting Repository Files

- Camera/OCR implementation at the reported milestone: [camera_app.py at eb7b990](https://github.com/benro49/ECE5725FinalProject/blob/eb7b990/camera_app.py).
- Camera preview utility: [preview.py](preview.py).
- Touchscreen support: [pigame.py](pigame.py) and [pitft_touchscreen.py](pitft_touchscreen.py).
- Uploaded experiment artifacts: [captures/](captures/).

This report describes the camera/OCR milestone uploaded on November 15. Later local additions are outside this reporting scope.
