"""piTFT camera/OCR with automatic page correction and small-angle text deskew."""

def order_corners(points):
    import cv2
    import numpy as np
    p = np.asarray(points, dtype=np.float32)
    if p.shape != (4, 2) or not np.isfinite(p).all():
        raise ValueError('Need four finite (x,y) corners')
    hull = cv2.convexHull(p).reshape(-1, 2)
    if len(hull) != 4 or cv2.contourArea(hull) < 100:
        raise ValueError('Corners must form a non-degenerate convex quadrilateral')
    center = hull.mean(axis=0)
    hull = hull[np.argsort(np.arctan2(hull[:, 1] - center[1], hull[:, 0] - center[0]))]
    return np.roll(hull, -np.argmin(hull.sum(axis=1)), axis=0)

def rectify(rgb, corners):
    import cv2
    import numpy as np
    p = order_corners(corners)
    h, w = rgb.shape[:2]
    if np.any(p < 0) or np.any(p[:, 0] >= w) or np.any(p[:, 1] >= h):
        raise ValueError('Corners outside image')
    tl, tr, br, bl = p
    width = int(round(max(np.linalg.norm(tr-tl), np.linalg.norm(br-bl)))) + 1
    height = int(round(max(np.linalg.norm(bl-tl), np.linalg.norm(br-tr)))) + 1
    if min(width, height) < 10:
        raise ValueError('Selected page too small')
    target = np.float32([[0, 0], [width-1, 0], [width-1, height-1], [0, height-1]])
    matrix = cv2.getPerspectiveTransform(p, target)
    return cv2.warpPerspective(rgb, matrix, (width, height)), matrix

def detect_page(rgb):
    import cv2
    import numpy as np
    h, w = rgb.shape[:2]
    scale = min(1., 800 / max(h, w))
    small = cv2.resize(rgb, None, fx=scale, fy=scale)
    gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
    edge = cv2.Canny(cv2.GaussianBlur(gray, (5, 5), 0), 50, 150)
    edge = cv2.morphologyEx(edge, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    contours, _ = cv2.findContours(edge, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    for contour in sorted(contours, key=cv2.contourArea, reverse=True):
        area = cv2.contourArea(contour) / (small.shape[0] * small.shape[1])
        if not .2 <= area <= .98:
            continue
        approx = cv2.approxPolyDP(contour, .02 * cv2.arcLength(contour, True), True)
        if len(approx) == 4 and cv2.isContourConvex(approx):
            candidate = approx.reshape(4, 2).astype(np.float32) / scale
            candidate[:, 0] = np.clip(candidate[:, 0], 0, w-1)
            candidate[:, 1] = np.clip(candidate[:, 1], 0, h-1)
            return order_corners(candidate)
    return None

def safe_deskew(rgb):
    """Retain the input on optional dependency or estimator failures."""
    try:
        import cv2
        from photo_correction import deskew_text
    except ImportError as exc:
        return rgb, dict(status='unavailable', angle_degrees=0.0, reason=str(exc))
    try:
        return deskew_text(rgb)
    except (ValueError, ImportError, cv2.error) as exc:
        return rgb, dict(status='failed', angle_degrees=0.0, reason=str(exc))


def auto_correct(rgb):
    """Page geometry then text deskew. Failure never replaces the original capture."""
    import time
    start = time.perf_counter()
    meta = dict(mode='auto', applied=False, page={'status': 'not_found'},
                deskew={'status': 'not_run', 'angle_degrees': 0.0})
    output = rgb
    try:
        import cv2
    except ImportError:
        meta['page'] = dict(status='unavailable', reason='OpenCV not installed')
        meta['deskew']['status'] = 'unavailable'
        meta['seconds'] = time.perf_counter() - start
        return rgb, meta
    try:
        corners = detect_page(rgb)
        if corners is not None:
            output, matrix = rectify(rgb, corners)
            meta['page'] = dict(status='applied', corners=corners.tolist(), matrix=matrix.tolist())
            meta['applied'] = True
    except (ValueError, cv2.error) as exc:
        meta['page'] = dict(status='failed', reason=str(exc))
    output, meta['deskew'] = safe_deskew(output)
    meta['applied'] = meta['applied'] or meta['deskew']['status'] == 'applied'
    meta['seconds'] = time.perf_counter() - start
    return output, meta

def main():
    """piTFT camera app: live preview -> photo -> review -> transcribe (OCR) -> mark correct/incorrect.

        sudo python3 camera_app.py            # on the piTFT
        python3 camera_app.py --desktop       # in a desktop window, for debugging

    Nothing is saved until TRANSCRIBE. Each transcription gets its own folder:
        captures/<YYYYmmdd_HHMMSS>/photo.jpg + text.txt + screen.png (results screen)
    and one row is appended to captures/results.csv (folder, text, confidence, seconds, verdict).

    Screen layout (320x240): 320x180 image on top (16:9, same field of view as the
    saved photo), 60 px button bar at the bottom.
    """
    import argparse
    import os
    import time
    import json
    import uuid
    from pathlib import Path

    p = argparse.ArgumentParser()
    p.add_argument("--desktop", action="store_true", help="desktop window instead of piTFT")
    p.add_argument("--out", default=str(Path(__file__).parent / "captures"))
    p.add_argument("--rectify", action="store_true", default=True, help="enable page correction (default)")
    p.add_argument("--no-rectify", dest="rectify", action="store_false", help="hide page correction controls")
    p.add_argument("--manual-correction", action="store_true",
                   help="keep the previous FIX PAGE / APPLY workflow; disable automatic processing")
    p.add_argument("--touch-flip", default="xy", choices=["xy", "x", "y", "none"],
                   help="mirror touch axes to match the display (piTFT reports rotated 180 deg)")
    args = p.parse_args()

    if not args.desktop:
        os.environ["SDL_VIDEODRIVER"] = "kmsdrm"  # Trixie/SDL2 piTFT (see Lab 2)
        os.putenv("SDL_MOUSEDRV", "dummy")
        os.putenv("SDL_MOUSEDEV", "/dev/null")
        os.putenv("DISPLAY", "")

    import pygame
    from libcamera import controls
    from picamera2 import Picamera2
    from PIL import Image
    from rapidocr import RapidOCR
    import csv

    SCREEN_W, SCREEN_H = 320, 240
    IMG_H = 180                    # 320x180 = 16:9 preview area
    BAR = pygame.Rect(0, IMG_H, SCREEN_W, SCREEN_H - IMG_H)
    STILL_SIZE = (2304, 1296)      # imx708 full-FOV binned mode, 16:9
    BLACK, WHITE, GREY = (0, 0, 0), (255, 255, 255), (60, 60, 60)
    GREEN, RED, BLUE = (0, 140, 60), (170, 30, 30), (30, 80, 170)

    # ---------- buttons ----------
    def make_buttons(specs):
        """specs: list of (label, color); laid out evenly across the bottom bar."""
        n, pad = len(specs), 6
        w = (SCREEN_W - pad * (n + 1)) // n
        return [(label, color, pygame.Rect(pad + i * (w + pad), IMG_H + pad, w, BAR.h - 2 * pad))
                for i, (label, color) in enumerate(specs)]

    LIVE_BUTTONS = make_buttons([("PHOTO", BLUE), ("QUIT", GREY)])
    REVIEW_BUTTONS = make_buttons([("RETAKE", RED), ("TRANSCRIBE", GREEN)])
    if args.rectify:
        REVIEW_BUTTONS = make_buttons([("RETAKE", RED), ("FIX PAGE", BLUE), ("OCR", GREEN)])
    CROP_BUTTONS = make_buttons([("BACK", GREY), ("CLEAR", RED), ("APPLY", GREEN)])
    CORRECTED_BUTTONS = make_buttons([("RETAKE", RED), ("ORIGINAL", BLUE),
                                     ("FIX PAGE", BLUE), ("OCR", GREEN)])
    RESULT_BUTTONS = make_buttons([("INCORRECT", RED), ("CORRECT", GREEN)])


    def run_ocr(engine, path):
        """OCR an image file -> (lines of text top-to-bottom, mean confidence, seconds)."""
        t0 = time.time()
        r = engine(str(path))
        dt = time.time() - t0
        if not r.txts:
            return [], 0.0, dt
        dets = sorted(zip(r.boxes, r.txts, r.scores), key=lambda d: d[0][:, 1].mean())
        # group boxes into text lines: same line if vertical centres are within half a box height
        rows = []
        for box, txt, _ in dets:
            cy, h = box[:, 1].mean(), box[:, 1].max() - box[:, 1].min()
            if rows and abs(cy - rows[-1][0]) < 0.5 * h:
                rows[-1][1].append((box[:, 0].min(), txt))
            else:
                rows.append([cy, [(box[:, 0].min(), txt)]])
        lines = [" ".join(t for _, t in sorted(words)) for _, words in rows]
        return lines, sum(s for *_, s in dets) / len(dets), dt


    # Fonts with Chinese glyphs: project-local copy first, then system packages
    # (sudo apt install fonts-wqy-zenhei). Falls back to pygame's default (ASCII only).
    CJK_FONTS = [
        Path(__file__).parent / "fonts" / "wqy-zenhei.ttc",
        Path("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
    ]
    CJK_FONT = next((str(p) for p in CJK_FONTS if p.exists()), None)
    _font_cache = {}


    def text_font(size):
        """Font for OCR output. TTF sizes run larger than pygame's default font, so scale down."""
        key = (CJK_FONT, size)
        if key not in _font_cache:
            _font_cache[key] = (pygame.font.Font(CJK_FONT, int(size * 0.75)) if CJK_FONT
                                else pygame.font.Font(None, size))
        return _font_cache[key]


    def wrap(text, font, width):
        """Wrap on spaces; break inside a word (or a run of Chinese with no spaces) if needed."""
        out, cur = [], ""
        for word in text.split(" "):
            trial = f"{cur} {word}" if cur else word
            if font.size(trial)[0] <= width:
                cur = trial
                continue
            if cur:
                out.append(cur)
            cur = ""
            for ch in word:                      # character-level fallback
                if font.size(cur + ch)[0] > width and cur:
                    out.append(cur)
                    cur = ""
                cur += ch
        return out + ([cur] if cur else [])


    def draw_result(screen, lines, conf, secs):
        """OCR text in the top 320x180 area, shrinking the font until it fits."""
        pygame.draw.rect(screen, (20, 20, 20), (0, 0, SCREEN_W, IMG_H))
        hdr = pygame.font.Font(None, 20).render(f"conf {conf:.2f}   {secs:.1f}s", True, (160, 160, 160))
        screen.blit(hdr, (6, 4))
        body = lines or ["(no text found)"]
        for size in (40, 34, 28, 22, 18):
            f = text_font(size)
            rows = [r for ln in body for r in wrap(ln, f, SCREEN_W - 12)]
            if len(rows) * f.get_linesize() <= IMG_H - 24:
                break
        y = 24
        for row in rows:
            if y + f.get_linesize() > IMG_H:
                break
            screen.blit(f.render(row, True, WHITE), (6, y))
            y += f.get_linesize()


    def draw_buttons(screen, font, buttons):
        pygame.draw.rect(screen, BLACK, BAR)
        for label, color, rect in buttons:
            pygame.draw.rect(screen, color, rect, border_radius=8)
            button_font = font if font.size(label)[0] <= rect.w - 4 else pygame.font.Font(None, 20)
            txt = button_font.render(label, True, WHITE)
            screen.blit(txt, txt.get_rect(center=rect.center))


    def hit(buttons, pos):
        for label, _, rect in buttons:
            if rect.collidepoint(pos):
                return label
        return None

    def preview_image(rgb):
        # Letterbox the corrected page instead of stretching its letters to 16:9.
        size = (rgb.shape[1], rgb.shape[0])
        surface = pygame.image.frombuffer(rgb.tobytes(), size, "RGB")
        ratio = min(SCREEN_W / size[0], IMG_H / size[1])
        fitted = pygame.transform.smoothscale(surface,
            (max(1, round(size[0]*ratio)), max(1, round(size[1]*ratio))))
        canvas = pygame.Surface((SCREEN_W, IMG_H))
        canvas.fill(BLACK)
        canvas.blit(fitted, fitted.get_rect(center=(SCREEN_W//2, IMG_H//2)))
        return canvas


    def banner(screen, font, text):
        txt = font.render(text, True, WHITE)
        box = txt.get_rect(center=(SCREEN_W // 2, IMG_H // 2)).inflate(16, 10)
        pygame.draw.rect(screen, BLACK, box, border_radius=6)
        screen.blit(txt, txt.get_rect(center=box.center))
        pygame.display.flip()


    # ---------- setup ----------
    pygame.init()
    pitft = None
    if not args.desktop:
        try:
            import pigame
            pitft = pigame.PiTft()
        except ImportError:
            print("pigame not found: touch disabled")
        pygame.mouse.set_visible(False)
    screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
    font = pygame.font.Font(None, 30)
    small = pygame.font.Font(None, 22)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    results_csv = out_dir / "results.csv"

    # load OCR models once at startup (a few seconds), not on every TRANSCRIBE
    screen.fill(BLACK)
    banner(screen, small, "loading OCR...")
    ocr = RapidOCR(params={"Global.use_cls": False})  # no 90/180-degree orientation inference

    cam = Picamera2()
    # Both configs use the same 16:9 sensor mode, so preview FOV == saved photo FOV.
    # libcamera "BGR888" = R,G,B byte order, which both pygame and PIL expect.
    raw = {"size": STILL_SIZE}
    preview_cfg = cam.create_preview_configuration(main={"size": (SCREEN_W, IMG_H), "format": "BGR888"}, raw=raw)
    still_cfg = cam.create_still_configuration(main={"size": STILL_SIZE, "format": "BGR888"}, raw=raw)
    cam.configure(preview_cfg)
    cam.start()
    try:
        cam.set_controls({"AfMode": controls.AfModeEnum.Continuous})  # Camera Module 3 autofocus
    except Exception:
        pass

    state = "LIVE"        # LIVE -> REVIEW -> RESULT -> LIVE   (RETAKE: REVIEW -> LIVE)
    photo = None          # full-res numpy array of the last capture
    ocr_photo = None
    correction = None
    processing = {'mode': 'disabled'}
    review_status = ''
    corners = []
    crop_message = ''
    result = None         # (path, lines, conf, secs) of the last transcription
    running = True

    try:
        while running:
            if pitft:
                pitft.update()

            tap = None
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    running = False
                elif ev.type == pygame.KEYDOWN and ev.key in (pygame.K_q, pygame.K_ESCAPE):
                    running = False
                elif ev.type == pygame.MOUSEBUTTONUP:
                    x, y = ev.pos
                    if not args.desktop:  # mouse clicks on a desktop window are already correct
                        if "x" in args.touch_flip:
                            x = SCREEN_W - 1 - x
                        if "y" in args.touch_flip:
                            y = SCREEN_H - 1 - y
                    tap = (x, y)

            if state == "LIVE":
                action = hit(LIVE_BUTTONS, tap) if tap else None
                if action == "QUIT":
                    running = False
                elif action == "PHOTO":
                    banner(screen, small, "capturing...")
                    photo = cam.switch_mode_and_capture_array(still_cfg, "main")  # returns to preview after
                    ocr_photo, correction = photo, None
                    processing = {'mode': 'disabled'}
                    review_status = 'Original image'
                    if args.rectify and not args.manual_correction:
                        banner(screen, small, "straightening...")
                        ocr_photo, processing = auto_correct(photo)
                        correction = processing if processing['applied'] else None
                        page_status = processing['page']['status']
                        skew_status = processing['deskew']['status']
                        page_label = {'applied': 'Page fixed', 'not_found': 'No page found',
                                      'unavailable': 'Install OpenCV', 'failed': 'Page skipped'}[page_status]
                        skew_label = {'applied': f"Tilt {processing['deskew']['angle_degrees']:+.1f} deg",
                                      'aligned': 'Text level', 'uncertain': 'Tilt uncertain',
                                      'failed': 'Tilt failed', 'unavailable': 'Raw image',
                                      'not_run': 'Tilt skipped'}[skew_status]
                        review_status = page_label + ' / ' + skew_label
                    review = preview_image(ocr_photo)
                    state = "REVIEW"
                else:
                    frame = cam.capture_array("main")  # (180, 320, 3)
                    screen.blit(pygame.image.frombuffer(frame.tobytes(), (SCREEN_W, IMG_H), "RGB"), (0, 0))
                    draw_buttons(screen, font, LIVE_BUTTONS)

            elif state == "REVIEW":  # elif: the PHOTO tap must not also count as a RETAKE tap
                buttons = CORRECTED_BUTTONS if correction is not None else REVIEW_BUTTONS
                action = hit(buttons, tap) if tap else None
                if action == "RETAKE":
                    photo, ocr_photo, state = None, None, "LIVE"
                    continue
                if action == "FIX PAGE":
                    try:
                        candidate = detect_page(photo)
                    except ImportError:
                        review_status = 'Install OpenCV; raw OCR available'
                        continue
                    corners = candidate.tolist() if candidate is not None else []
                    crop_message = 'Check corners / tap to replace' if corners else 'Tap four paper corners'
                    state = "CROP"
                    continue
                if action == "ORIGINAL":
                    ocr_photo, correction = photo, None
                    review_status = 'Original image restored'
                    review = preview_image(photo)
                    continue
                if action in ("TRANSCRIBE", "OCR"):
                    folder = out_dir / time.strftime("%Y%m%d_%H%M%S")
                    if folder.exists():
                        folder = folder.with_name(folder.name + '_' + uuid.uuid4().hex[:8])
                    folder.mkdir()
                    path = folder / "photo.jpg"
                    Image.fromarray(photo).save(path, quality=95)
                    ocr_path = path
                    if correction is not None:
                        ocr_path = path.with_name(path.stem + '_rectified.jpg')
                        Image.fromarray(ocr_photo).save(ocr_path, quality=95)
                    path.with_suffix('.json').write_text(json.dumps(dict(
                        original=path.name, ocr_image=ocr_path.name,
                        processing=processing, selected_correction=correction), indent=2))
                    banner(screen, small, "transcribing...")
                    lines, conf, secs = run_ocr(ocr, ocr_path)
                    (folder / "text.txt").write_text("\n".join(lines) + "\n")
                    # screenshot of the results screen (text box + buttons) as shown on the piTFT
                    draw_result(screen, lines, conf, secs)
                    draw_buttons(screen, font, RESULT_BUTTONS)
                    pygame.image.save(screen, str(folder / "screen.png"))
                    print(f"{folder.name}: {lines}  conf={conf:.2f}  {secs:.1f}s")
                    result, photo, state = (path, lines, conf, secs), None, "RESULT"
                    continue
                screen.blit(review, (0, 0))   # frozen photo stays on screen
                if review_status:
                    pygame.draw.rect(screen, BLACK, (0, 0, SCREEN_W, 20))
                    status_font = pygame.font.Font(None, 17)
                    screen.blit(status_font.render(review_status, True, WHITE), (3, 3))
                draw_buttons(screen, font, buttons)
                time.sleep(0.03)              # nothing changes; don't spin the CPU

            elif state == "CROP":
                action = hit(CROP_BUTTONS, tap) if tap else None
                if action == 'BACK':
                    state = 'REVIEW'
                    continue
                if action == 'CLEAR':
                    corners = []
                    crop_message = 'Tap four paper corners'
                elif action == 'APPLY':
                    try:
                        candidate_photo, matrix = rectify(photo, corners)
                        candidate_meta = dict(mode='manual', applied=True,
                                              corners=corners, matrix=matrix.tolist())
                        if not args.manual_correction:
                            candidate_photo, candidate_meta['deskew'] = safe_deskew(candidate_photo)
                        candidate_preview = preview_image(candidate_photo)
                        ocr_photo, correction, review = candidate_photo, candidate_meta, candidate_preview
                        processing = correction
                        review_status = 'Manual page fixed'
                        if not args.manual_correction:
                            review_status += ' / tilt ' + correction['deskew']['status']
                        state = 'REVIEW'
                        continue
                    except (ValueError, ImportError) as exc:
                        crop_message = str(exc)
                elif tap and 0 <= tap[1] < IMG_H:
                    if len(corners) == 4:
                        corners = []
                    corners.append([tap[0] * (STILL_SIZE[0]-1)/(SCREEN_W-1),
                                    tap[1] * (STILL_SIZE[1]-1)/(IMG_H-1)])
                    crop_message = f'{len(corners)}/4 corners; APPLY when ready'
                original_preview = pygame.transform.smoothscale(
                    pygame.image.frombuffer(photo.tobytes(), STILL_SIZE, 'RGB'), (SCREEN_W, IMG_H))
                screen.blit(original_preview, (0, 0))
                for i, (x, y) in enumerate(corners):
                    pos = (round(x*(SCREEN_W-1)/(STILL_SIZE[0]-1)), round(y*(IMG_H-1)/(STILL_SIZE[1]-1)))
                    pygame.draw.circle(screen, GREEN, pos, 5)
                    screen.blit(small.render(str(i+1), True, WHITE), pos)
                pygame.draw.rect(screen, BLACK, (0, 0, SCREEN_W, 22))
                screen.blit(pygame.font.Font(None, 18).render(crop_message, True, WHITE), (3, 3))
                draw_buttons(screen, font, CROP_BUTTONS)
                time.sleep(.03)

            elif state == "RESULT":
                path, lines, conf, secs = result
                action = hit(RESULT_BUTTONS, tap) if tap else None
                if action in ("CORRECT", "INCORRECT"):
                    new = not results_csv.exists()
                    with results_csv.open("a", newline="") as fh:
                        w = csv.writer(fh)
                        if new:
                            w.writerow(["folder", "text", "confidence", "ocr_seconds", "verdict"])
                        w.writerow([path.parent.name, " | ".join(lines), f"{conf:.3f}", f"{secs:.2f}", action.lower()])
                    print("marked", action.lower())
                    result, state = None, "LIVE"
                    continue
                draw_result(screen, lines, conf, secs)
                draw_buttons(screen, font, RESULT_BUTTONS)
                time.sleep(0.03)

            pygame.display.flip()
    except KeyboardInterrupt:
        pass
    finally:
        cam.stop()
        cam.close()
        if pitft:
            del pitft
        pygame.quit()


if __name__ == "__main__":
    main()
