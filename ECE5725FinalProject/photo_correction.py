"""Conservative small-angle text deskew; OpenCV is optional until called."""


def rotate_expanded(rgb, angle):
    """Return rotated RGB and its 3x3 input-to-output transform, without clipping."""
    import cv2
    import numpy as np
    h, w = rgb.shape[:2]
    matrix = cv2.getRotationMatrix2D(((w - 1) / 2, (h - 1) / 2), angle, 1)
    c, s = abs(matrix[0, 0]), abs(matrix[0, 1])
    width = int(np.ceil(w * c + h * s))
    height = int(np.ceil(h * c + w * s))
    matrix[:, 2] += [(width - w) / 2, (height - h) / 2]
    result = cv2.warpAffine(rgb, matrix, (width, height),
                            flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255))
    return result, np.vstack([matrix, [0, 0, 1]])


def deskew_text(rgb):
    """Estimate a common text-line slope, not individual letter slant or page orientation.

    Search projection-profile concentration at half-degree intervals in ±20 degrees.
    Reject weak evidence and boundary maxima rather than inventing a correction.
    Thresholds are engineering heuristics, not calibrated confidence probabilities.
    """
    import cv2
    import numpy as np
    h, w = rgb.shape[:2]
    scale = min(1., 800 / max(h, w))
    gray = cv2.cvtColor(cv2.resize(rgb, None, fx=scale, fy=scale), cv2.COLOR_RGB2GRAY)
    meta = dict(status='uncertain', angle_degrees=0.0, matrix=np.eye(3).tolist())
    if gray.std() < 3 or min(gray.shape) < 20:
        meta['reason'] = 'Too little contrast or image too small'
        return rgb, meta
    mask = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)[1]
    # Remove borders, dots, rules and very large regions before scoring text alignment.
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    valid = []
    sh, sw = gray.shape
    for index in range(1, count):
        x, y, cw, ch, area = stats[index]
        if (x > 1 and y > 1 and x + cw < sw - 1 and y + ch < sh - 1
                and 6 <= ch <= sh * .25 and 2 <= cw <= sw * .4
                and .08 <= cw / ch <= 12 and 10 <= area <= sh * sw * .03):
            valid.append(index)
    meta['components'] = len(valid)
    if len(valid) < 10:
        meta['reason'] = 'Too few text-like components'
        return rgb, meta
    clean = np.isin(labels, valid).astype(np.uint8)
    ys, xs = np.nonzero(clean)
    if np.ptp(xs) < sw * .2 or clean.mean() > .25:
        meta['reason'] = 'Insufficient text spread or excessive foreground'
        return rgb, meta
    # Padding keeps foreground inside the analysis canvas at every trial angle.
    pad = int(np.ceil(max(sh, sw) * .4))
    clean = np.pad(clean, pad)
    center = ((clean.shape[1] - 1) / 2, (clean.shape[0] - 1) / 2)
    scores = []
    angles = np.arange(-20., 20.01, .5)
    for angle in angles:
        matrix = cv2.getRotationMatrix2D(center, float(angle), 1)
        turned = cv2.warpAffine(clean, matrix, (clean.shape[1], clean.shape[0]),
                                flags=cv2.INTER_NEAREST)
        projection = turned.sum(axis=1, dtype=np.float64)
        scores.append(float(np.dot(projection, projection)))
    best = int(np.argmax(scores))
    angle = float(angles[best])
    gain = scores[best] / max(scores[40], 1.)
    meta['alignment_gain'] = gain
    if abs(angle) < .75:
        meta.update(status='aligned', reason='Text already approximately horizontal')
        return rgb, meta
    shoulders = [scores[i] for i in (best - 6, best + 6) if 0 <= i < len(scores)]
    if abs(angle) >= 19.5 or gain < 1.15 or scores[best] < max(shoulders) * 1.08:
        meta['reason'] = 'Weak or out-of-range angle estimate'
        return rgb, meta
    corrected, matrix = rotate_expanded(rgb, angle)
    meta.update(status='applied', angle_degrees=angle, matrix=matrix.tolist())
    return corrected, meta
