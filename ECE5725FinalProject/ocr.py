import time
from rapidocr import RapidOCR


class OCR:
    def __init__(self):
        self.engine = RapidOCR(params={"Global.use_cls": False})

    def run(self, path):
        t0 = time.time()
        res = self.engine(str(path))
        dt = time.time() - t0
        if not res.txts:
            return [], 0.0, dt

        dets = sorted(zip(res.boxes, res.txts, res.scores), key=lambda d: d[0][:, 1].mean())
        rows = []
        for box, txt, _ in dets:
            cy = box[:, 1].mean()
            h = box[:, 1].max() - box[:, 1].min()
            if rows and abs(cy - rows[-1][0]) < 0.5 * h:
                rows[-1][1].append((box[:, 0].min(), txt))
            else:
                rows.append([cy, [(box[:, 0].min(), txt)]])

        lines = [" ".join(t for _, t in sorted(words)) for _, words in rows]
        conf = sum(s for *_, s in dets) / len(dets)
        return lines, conf, dt