# Verification — November 10, 2026

Environment: this Apple Silicon Mac, Python 3.9.6, CPU inference. Full package versions are in `requirements-lock.txt`.

Completed checks:

- Installed dependencies in `.venv`; `pip check` reported no broken requirements.
- Downloaded TrOCR Small processor, configuration and safetensors weights into the project cache. Pinned configuration and weights revisions in `ocr.py` for repeatability.
- Compiled the Python modules and checked edit-distance scoring with exact matches, substitutions and insertion-heavy output.
- Streamlit AppTest: initial screen rendered without exceptions.
- Streamlit AppTest with a supplied image and a **stubbed recognizer**: crop preview, prediction display, reference labeling, saving image/JSON records, result table, and invalidation after crop changes passed. Test records were saved in a separate temporary folder, not in your experiment results.
- Actual CPU model inference completed with `HF_HUB_OFFLINE=1` after download. The generated **printed** smoke image is `verification/synthetic-printed-smoke.png`; actual output and timing are in `verification/smoke-result.json`.
- Local server health endpoint returned `ok` at http://127.0.0.1:8501.

The printed smoke image says `HELLO WORLD`; the model returned `Helloworld ...`. Initial measured recognition time was about 0.38 seconds, excluding model initialization. This is a functional smoke test, **not handwriting accuracy evidence or a Raspberry Pi timing estimate**. Subsequent timings can vary.

Still requires a person and actual samples:

- Real paper handwriting quality across writers, lighting, cursive, isolated letters and numbers.
- Browser webcam permission/capture and visual browser inspection. Automated browser access was unavailable (`native pipe is closed`); app logic was tested via Streamlit's testing API instead.
- MPS performance and compatibility; CPU is the verified default.
- Any Raspberry Pi installation or performance testing.

Known library messages: the system Python uses LibreSSL and urllib3 emits a compatibility warning; downloads and inference nevertheless completed here. Transformers also warns about unused encoder pooler weights; the decoder consumes encoder hidden states, not that pooler. No training was performed.

The public IAM example URL linked by the model card had an expired TLS certificate during setup. Certificate verification was not disabled; it was not used as a handwriting test sample.

Re-run the actual model check from this folder:

```sh
HF_HUB_OFFLINE=1 .venv/bin/python ocr.py verification/synthetic-printed-smoke.png --reference 'HELLO WORLD'
.venv/bin/python -m pip check
```
