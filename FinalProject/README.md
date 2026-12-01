# Laptop handwriting OCR experiment / 电脑手写识别实验

This is a local, experimental TrOCR Small prototype for ECE 5725. Test real paper photos here before deciding what to deploy on Raspberry Pi. It recognizes **one cropped line of English handwriting**, not a whole page. It does not train a model or integrate the IMU.

## Start / 启动

Double-click **Start OCR.command** in this folder. Keep the Terminal window open while using the app. If no browser opens, visit http://localhost:8501. Stop with Control-C in Terminal.

Alternatively, open Terminal in `FinalProject`:

```sh
.venv/bin/python -m streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
```

The isolated `.venv` contains the Python libraries. The model cache is in `.cache/huggingface` (unless you have explicitly configured `HF_HOME`). No API key or paid OCR service is needed. First model loading needs internet; cached inference can work offline. Images stay local; saving a trial explicitly stores the original and cropped PNGs plus metadata under `results/`. This project is in your OneDrive folder, so OneDrive may sync these files, including photos, the environment, and cached weights.

## Try a photo / 测试照片

1. Write `HELLO WORLD` on plain paper with a dark pen. Photograph it straight on in even light. Export phone photos as JPG/PNG rather than HEIC.
2. Upload the image, or choose Camera snapshot and allow browser camera access. Webcam capture has not been assumed to be as sharp as a phone photo.
3. Rotate if needed. Adjust horizontal and vertical ranges until the preview contains **only one text line**, with a small white margin. Remove notebook borders and other lines.
4. Start with CPU and Original preprocessing. Click **Recognize handwriting**. Model loading and inference are timed separately.
5. Enter exactly what is on the paper in Correct text, add an anonymous writer ID and writing style, then click **Save labeled trial locally**.
6. Compare results in the table and download CSV. Each save is a separate trial; repeated saves count again.

The correct text is used only for scoring, never as input to the OCR model. Changing the crop or model device invalidates the displayed prediction until you recognize again. Contrast and thresholding are optional experiments, not guaranteed improvements. Automatic text detection, perspective correction, and deskew are not included; align the camera and crop manually.

## Measure accuracy fairly / 如何评估

Use 2–3 writers and start with 30–50 distinct photos. Include normal words, separated uppercase letters, cursive words, and numbers. Example lines:

| Group | Examples | What to check |
| --- | --- | --- |
| Uppercase words | HELLO WORLD, CAT, CORNELL | Your primary controlled demo |
| Natural handwriting | hello world, embedded systems | Ordinary handwriting |
| Cursive | hello world, camera recognition | Connected strokes |
| Letters | A B C D E, X Y Z | Isolated-letter behavior |
| Numbers | 1234567890, 5725 | Digit substitutions |

Write each line several times. Vary writer, lighting, and capture distance; record conditions in Notes. Keep some fresh photos for the final evaluation after selecting preprocessing. Repeated tuning on the same images overstates performance. Do not mix smoke-test/sample images into your actual evaluation.

- **Exact match:** entire transcription is correct after whitespace normalization; case and punctuation count.
- **Case-insensitive match:** diagnostic view of capitalization errors, reported separately.
- **CER:** character edits / reference characters. Lower is better, zero is perfect. Insertions can make it exceed 100%; it is not an accuracy percentage.
- **WER:** word edits / reference words. Sensitive on short lines.
- **Corpus CER:** sum of character edits / sum of reference characters, not an unweighted mean of individual rates.
- **Latency:** preprocessing by the model plus generation and decoding, excluding initial model load, manual crop, and camera capture. Record first inference separately from later warm runs.

Saved overall scores include all trials. Use the CSV to compare writer, style, preprocessing and device separately. A small classroom dataset cannot establish a universal accuracy rate. TrOCR may invent plausible text on blank or unreadable images. There is no calibrated confidence score or automatic blank detection in this prototype.

## What this tells you about Raspberry Pi

First decide whether image recognition is accurate enough for your handwriting task. Agree on your own acceptable exact-match rate and maximum response time; these are project requirements, not promises from the model. If uppercase words work but cursive or digits fail, narrow the required demonstration accordingly.

Then test the same saved crops on the actual Pi, measuring initialization time, repeated inference time, memory usage, and camera quality. Laptop CPU/MPS times do not predict Pi speed. This dependency set is verified for this Mac, not a Raspberry Pi installation recipe. Pi OS architecture, Python version and available PyTorch wheels must be checked separately. A smaller classifier is a possible later option for isolated characters; PaddleOCR is another later comparison if full-image detection is needed. Neither alternative is implemented here.

## Command-line use

```sh
.venv/bin/python ocr.py path/to/cropped-line.jpg --reference 'HELLO WORLD'
# Optional Apple GPU experiment:
.venv/bin/python ocr.py path/to/cropped-line.jpg --device mps --reference 'HELLO WORLD'
```

## Recreate the environment

This project uses the laptop's Python 3.9.6 and pins a compatible library set. For this Mac:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Use `requirements-lock.txt` (when present) for the full installed dependency versions. Do not copy the `.venv` folder to the Pi or another machine: recreate an environment there. No system Python packages are modified.

If MPS is unavailable or fails, select CPU. A first-run download error usually requires internet access and a retry. If the port is busy, stop the earlier app or add `--server.port 8502`. If the browser denies camera access, upload a photo instead or enable camera permission for localhost. Severe recognition errors should first be checked against the crop preview, focus and lighting before changing models.

## Sources and scope

- [Microsoft TrOCR Small handwritten model card](https://huggingface.co/microsoft/trocr-small-handwritten): IAM-finetuned model, intended for single text-line images.
- [Hugging Face TrOCR documentation](https://huggingface.co/docs/transformers/model_doc/trocr): processor and encoder-decoder inference.

This prototype does not claim the benchmark numbers in the earlier project discussion. Actual quality on your photos remains to be measured. See `VERIFICATION.md` for setup checks and any sample inference results.
