"""Run with: .venv/bin/python -m streamlit run app.py"""
import csv
import hashlib
import io
import json
from datetime import datetime, timezone
from uuid import uuid4

import streamlit as st
from PIL import Image, ImageOps

from ocr import ROOT, MODEL, Recognizer, prepare, score

st.set_page_config(page_title="Handwriting OCR Lab", page_icon="✍️", layout="wide")
st.title("Handwriting OCR Lab")
st.write("Test one line of handwritten English on your laptop before planning Raspberry Pi deployment.")
st.caption("Local inference · TrOCR Small · Experimental prototype · No training required")


@st.cache_resource
def get_model(device):
    return Recognizer(device)


with st.sidebar:
    st.header("Experiment settings")
    device = st.selectbox("Compute device", ["cpu", "mps"],
                          help="Start with CPU. MPS uses the Apple GPU; compare measured times.")
    source_kind = st.radio("Image source", ["Upload photo", "Camera snapshot"])
    st.info("Write ONE line in dark ink on plain paper. Use even lighting and crop out the paper edges and background.")
    st.caption("The first recognition downloads model files. After caching, inference can run offline. Photos are not sent to an OCR service.")

if source_kind == "Upload photo":
    source = st.file_uploader("Choose a paper photo", type=["jpg", "jpeg", "png"])
else:
    source = st.camera_input("Hold your paper steady, then take a snapshot")
    st.caption("Your browser may ask for camera permission. A phone photo often gives a sharper result than a laptop webcam.")

if source is None:
    st.write("Start with **HELLO WORLD**, **hello world**, **A B C D E**, or **1234567890**. Test each on a separate line.")
    st.warning("TrOCR is a line recognizer. Whole pages, isolated characters, and digit strings may perform differently from ordinary words. Blank images can also produce invented text.")
    st.stop()

try:
    original = ImageOps.exif_transpose(Image.open(source)).convert("RGB")
except Exception as exc:
    st.error(f"Could not read this image: {exc}")
    st.stop()

rotation = st.selectbox("Rotate photo counterclockwise", [0, 90, 180, 270])
rotated = prepare(original, rotation=rotation)
left_col, right_col = st.columns(2)
with left_col:
    st.subheader("1. Crop one line")
    st.image(rotated, caption=f"Original: {rotated.width} × {rotated.height}", width="stretch")
    x = st.slider("Keep horizontal range (%)", 0, 100, (0, 100))
    y = st.slider("Keep vertical range (%)", 0, 100, (0, 100))
    mode = st.selectbox("Preprocessing", ["Original", "Grayscale + contrast", "Black / white"])
    box = (round(x[0] * rotated.width / 100), round(y[0] * rotated.height / 100),
           round(x[1] * rotated.width / 100), round(y[1] * rotated.height / 100))
    try:
        cropped = prepare(rotated, box=box, mode=mode)
    except ValueError as exc:
        st.error(str(exc))
        st.stop()
    st.caption("Leave a small margin around all strokes. Start with Original; thresholding can erase faint pen strokes.")

buffer = io.BytesIO()
cropped.save(buffer, format="PNG")
crop_bytes = buffer.getvalue()
key = hashlib.sha256(crop_bytes + device.encode()).hexdigest()
with right_col:
    st.subheader("2. Recognize")
    st.image(cropped, caption="Exactly what the model will see", width="stretch")
    if st.button("Recognize handwriting", type="primary"):
        try:
            with st.spinner("Loading model and recognizing (first run downloads weights)…"):
                model = get_model(device)
                result = model.recognize(cropped)
                result["model_load_seconds"] = model.load_seconds
                st.session_state["last_result"] = (key, result)
        except Exception as exc:
            st.error(f"Recognition failed: {exc}")
            st.info("Check the internet for the first download. If MPS fails, choose CPU and retry.")
    saved_result = st.session_state.get("last_result")
    if saved_result and saved_result[0] == key:
        result = saved_result[1]
        st.code(result["prediction"] or "(empty result)", language=None)
        st.metric("Recognition time", f"{result['seconds']:.2f} s")
        st.caption(f"Model initialization: {result['model_load_seconds']:.2f} s (cached separately). First inference can include warm-up overhead.")
        if result["token_limit_reached"]:
            st.warning("Generation reached the length limit. The output may be incomplete; crop a shorter line.")
        reference = st.text_input("Correct text (type what is actually written)")
        writer = st.text_input("Writer ID", value="writer01", help="Use an anonymous ID.")
        category = st.selectbox("Writing style", ["Separated words", "Cursive", "Isolated letters", "Digits", "Other"])
        notes = st.text_input("Notes", placeholder="e.g. dim light, blue pen, webcam")
        if reference.strip():
            metrics = score(reference, result["prediction"])
            st.metric("Character error rate (lower is better)", f"{metrics['cer']:.1%}")
            st.write(f"Exact match: {'Yes' if metrics['exact_match'] else 'No'} · Case-insensitive match: {'Yes' if metrics['case_insensitive_match'] else 'No'}")
            st.caption("Primary scores preserve case and punctuation, and normalize whitespace. Error rate can exceed 100% when extra characters are inserted.")
            if st.button("Save labeled trial locally"):
                trial_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "_" + uuid4().hex[:8]
                directory = ROOT / "results" / trial_id
                directory.mkdir(parents=True)
                original.save(directory / "original.png")
                (directory / "crop.png").write_bytes(crop_bytes)
                record = dict(result, **metrics, trial_id=trial_id, writer=writer,
                              category=category, notes=notes, crop_box=box,
                              rotation=rotation, preprocessing=mode,
                              timestamp=datetime.now(timezone.utc).isoformat())
                (directory / "result.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
                st.success(f"Saved under results/{trial_id}")
    elif saved_result:
        st.info("The image or settings changed. Click Recognize again for the current crop.")

st.divider()
st.subheader("Saved experiment results")
records = []
for path in sorted((ROOT / "results").glob("*/result.json")):
    try:
        records.append(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        st.warning(f"Skipped unreadable record: {path.parent.name}")
if records:
    st.write(f"{len(records)} saved trials · Exact matches: {sum(r['exact_match'] for r in records) / len(records):.1%} · Corpus CER: {sum(r['character_errors'] for r in records) / sum(r['reference_characters'] for r in records):.1%}")
    st.caption("Totals include every saved trial, including repeated images. They describe this collection, not general model accuracy.")
    fields = ["trial_id", "writer", "category", "reference", "prediction", "exact_match", "case_insensitive_match", "cer", "wer", "seconds", "device", "preprocessing", "notes"]
    rows = [{k: r.get(k) for k in fields} for r in records]
    st.dataframe(rows, hide_index=True)
    output = io.StringIO()
    csv_writer = csv.DictWriter(output, fieldnames=fields)
    csv_writer.writeheader()
    csv_writer.writerows(rows)
    st.download_button("Download results CSV", output.getvalue(), "ocr_results.csv", "text/csv")
else:
    st.caption("Enter the correct text after recognition and save a trial to start your evaluation.")
