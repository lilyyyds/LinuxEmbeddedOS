# Automatic Photo Correction Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans to implement this approved change inline.

**Goal:** Automatically rectify the page and deskew text after PHOTO, retaining raw/manual fallbacks.
**Architecture:** Existing geometry stays in camera_app.py; bounded OpenCV text analysis lives in photo_correction.py and returns image plus JSON-safe stage metadata. Camera state keeps correction metadata independent of the selected OCR image.
**Tech Stack:** Python, OpenCV, NumPy, pygame, existing RapidOCR.
**Spec:** ../specs/2026-11-23-auto-photo-correction-design.md

## Global Constraints
- Small-angle deskew only, ±20 degrees; no 90/180 orientation inference.
- Original capture remains unchanged. Expanded-canvas rotation avoids clipped strokes.
- Missing OpenCV or uncertain estimates retain usable raw capture/OCR.
- Existing accelerometer code and capture data are untouched.

## Review Focus
- Blank/noisy images: no arbitrary rotation.
- Paper border missing: text estimation can still proceed.
- Already-horizontal input: no resampling.
- Manual correction/undo: OCR and saved images agree with preview.
- Disabled correction/missing dependency: raw flow remains usable.

## Tasks
- [x] 1. Add failing tests for known ±tilt, horizontal/blank/noisy inputs, expanded canvas and combined correction; implement image processing and pass them.
- [x] 2. Add camera integration tests for automatic, manual, undo and dependency fallback paths; integrate into PHOTO and metadata saves; pass full suite.
- [x] 3. Update README; generate a synthetic visual check; get an independent review, resolve findings, run final verification.

## Execution ledger
- User approved the design. Inline execution in the existing lily/accelerometer checkout keeps edits in the IDE's project; no new worktree or branch change is needed for this small isolated feature.
- Baseline test environment was empty (missing NumPy/OpenCV/pytest); restoring temporary test dependencies before baseline verification.
- No push is included; report local status clearly so the user does not expect git pull to receive unpushed changes.
- Baseline: 14 tests passed. New image tests failed on missing auto_correct; integration failed on missing automatic-flow controls before implementation.
- Independent review found manual APPLY could mutate OCR input before preview on deskew failure. Added cv2.error fault injection (failed before fix), then introduced safe_deskew and atomic candidate assignment. Reviewer confirmed resolution, no remaining important findings.
- Final verification: `python3 -m pytest -q`: 22 passed; `git diff --check` clean. Synthetic perspective + text-tilt preview inspected in docs/verification/auto-photo-synthetic.jpg. Real Pi/camera not tested.
- Environment deviation: old /tmp/ece5725-test-venv lacked pyvenv.cfg, so pip installed test packages in the user's Python 3.9 package directory. This was reported to the user; tests used python3 thereafter. Pi environment unchanged.
