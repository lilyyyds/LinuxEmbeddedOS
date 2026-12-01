# Automatic page correction and text deskew

## Requested behavior

The user wants both automatic whole-page straightening and automatic correction of tilted text in the Raspberry Pi camera application. Reuse the existing camera, RapidOCR and piTFT workflow.

## Proposed flow

PHOTO → automatically find the paper boundary → apply perspective correction when a usable quadrilateral is found → estimate text-line tilt → rotate when the estimate has sufficient supporting evidence → display the resulting image → OCR on user request.

The builder's default is to run correction immediately after PHOTO, without requiring four corner taps or APPLY. Recognition still starts with OCR so the user can inspect the corrected image. Retain the untouched capture in memory and on disk when saving. Provide ORIGINAL to undo processing and retain FIX PAGE as a manual fallback. Show a short status explaining which automatic steps were applied or skipped.

## Approach and tradeoffs

Reuse OpenCV page detection and perspective warping, and add a lightweight text-line skew estimator on a reduced-size image. Rotate the full-resolution image with an expanded canvas so letters are not clipped. This avoids adding another model or multiple full OCR passes on the resource-limited Pi. Parameters and evidence thresholds will be selected using tests, not presented as universally reliable.

An alternative is to run OCR on multiple rotated versions and select an orientation from recognition scores. That increases latency and can choose a confident but incorrect transcription; it is not the proposed first implementation.

Text deskew here covers small in-plane tilt (proposed initial range ±20 degrees). It does not determine whether sideways or upside-down writing should be turned 90 or 180 degrees. Direction classification would be a separate extension.

## Fallbacks and saved evidence

If page detection fails, attempt conservative text deskew on the original image. If text tilt cannot be estimated reliably, leave that stage unchanged. Missing optional OpenCV support must leave raw capture/OCR available with a visible status. Never replace a failed estimate with arbitrary corners or an angle.

Keep photo.jpg as the original; save the actual corrected OCR input separately. Record detected corners, perspective transform, applied deskew rotation, stage statuses and the OCR input filename in metadata. Preserve existing captures and result CSV behavior.

## Verification

Test trapezoid correction, known positive/negative text-line tilt, already-horizontal text, blank/weak inputs, canvas expansion, failed detection, missing optional dependencies, ORIGINAL and manual fallback, and saved OCR input consistency. Use the existing mocked camera integration tests. Laptop tests do not establish real Pi latency, paper detection success or actual handwriting OCR improvement; those need fresh Pi photos after deployment.

## Files

Modify camera_app.py and its regression tests; add a focused image-processing module only if needed to keep the camera event loop readable. Update README.md with the automatic flow and limitations. Do not modify accelerometer behavior or collected data.
