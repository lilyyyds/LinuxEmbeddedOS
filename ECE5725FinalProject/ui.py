import os
from pathlib import Path

W, H = 320, 240
IMG_H = 180

BLACK, WHITE, GREY = (0, 0, 0), (255, 255, 255), (60, 60, 60)
GREEN, RED, BLUE = (0, 140, 60), (170, 30, 30), (30, 80, 170)

CJK_PATHS = [
    Path(__file__).parent / "fonts" / "wqy-zenhei.ttc",
    Path("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"),
    Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
]


class Display:
    def __init__(self, desktop=False, touch_flip="xy"):
        self.desktop = desktop
        self.touch_flip = touch_flip

        if not desktop:
            os.environ["SDL_VIDEODRIVER"] = "kmsdrm"
            os.putenv("SDL_MOUSEDRV", "dummy")
            os.putenv("SDL_MOUSEDEV", "/dev/null")
            os.putenv("DISPLAY", "")

        import pygame
        self.pg = pygame
        self.pg.init()

        self.pitft = None
        if not desktop:
            try:
                import pigame
                self.pitft = pigame.PiTft()
            except ImportError:
                print("pigame not found: touch disabled")
            self.pg.mouse.set_visible(False)

        self.screen = self.pg.display.set_mode((W, H))
        self.font = self.pg.font.Font(None, 30)
        self.small = self.pg.font.Font(None, 22)
        self.bar = self.pg.Rect(0, IMG_H, W, H - IMG_H)

        self.cjk_font = next((str(p) for p in CJK_PATHS if p.exists()), None)
        self.font_cache = {}

        self.buttons = {
            "LIVE": self._make_buttons([("PHOTO", BLUE), ("QUIT", GREY)]),
            "REVIEW": self._make_buttons([("RETAKE", RED), ("TRANSCRIBE", GREEN)]),
            "RESULT": self._make_buttons([("INCORRECT", RED), ("CORRECT", GREEN)]),
        }

    def _make_buttons(self, specs):
        n, pad = len(specs), 6
        bw = (W - pad * (n + 1)) // n
        return [
            (label, color, self.pg.Rect(pad + i * (bw + pad), IMG_H + pad, bw, self.bar.h - 2 * pad))
            for i, (label, color) in enumerate(specs)
        ]

    def _text_font(self, size):
        if size not in self.font_cache:
            if self.cjk_font:
                self.font_cache[size] = self.pg.font.Font(self.cjk_font, int(size * 0.75))
            else:
                self.font_cache[size] = self.pg.font.Font(None, size)
        return self.font_cache[size]

    def _wrap(self, text, font, width):
        out, cur = [], ""
        for word in text.split(" "):
            trial = f"{cur} {word}" if cur else word
            if font.size(trial)[0] <= width:
                cur = trial
                continue
            if cur:
                out.append(cur)
            cur = ""
            for ch in word:
                if font.size(cur + ch)[0] > width and cur:
                    out.append(cur)
                    cur = ""
                cur += ch
        return out + ([cur] if cur else [])

    def get_events(self, state):
        if self.pitft:
            self.pitft.update()

        quit_req, action = False, None
        for ev in self.pg.event.get():
            if ev.type == self.pg.QUIT or (
                ev.type == self.pg.KEYDOWN and ev.key in (self.pg.K_q, self.pg.K_ESCAPE)
            ):
                quit_req = True
            elif ev.type == self.pg.MOUSEBUTTONUP:
                x, y = self.pg.mouse.get_pos()
                if not self.desktop:
                    if "x" in self.touch_flip:
                        x = W - 1 - x
                    if "y" in self.touch_flip:
                        y = H - 1 - y
                for label, _, rect in self.buttons[state]:
                    if rect.collidepoint((x, y)):
                        action = label
                        break
        return quit_req, action

    def make_surface(self, frame, size, scale=False):
        surf = self.pg.image.frombuffer(frame.tobytes(), size, "RGB")
        return self.pg.transform.smoothscale(surf, (W, IMG_H)) if scale else surf

    def draw_image(self, surf, state):
        self.screen.blit(surf, (0, 0))
        self._draw_buttons(state)

    def draw_result(self, lines, conf, secs, draw_bar=True):
        self.pg.draw.rect(self.screen, (20, 20, 20), (0, 0, W, IMG_H))
        hdr = self.pg.font.Font(None, 20).render(f"conf {conf:.2f}   {secs:.1f}s", True, (160, 160, 160))
        self.screen.blit(hdr, (6, 4))

        body = lines or ["(no text found)"]
        for size in (40, 34, 28, 22, 18):
            f = self._text_font(size)
            rows = [r for ln in body for r in self._wrap(ln, f, W - 12)]
            if len(rows) * f.get_linesize() <= IMG_H - 24:
                break

        y = 24
        for row in rows:
            if y + f.get_linesize() > IMG_H:
                break
            self.screen.blit(f.render(row, True, WHITE), (6, y))
            y += f.get_linesize()

        if draw_bar:
            self._draw_buttons("RESULT")

    def _draw_buttons(self, state):
        self.pg.draw.rect(self.screen, BLACK, self.bar)
        for label, color, rect in self.buttons[state]:
            self.pg.draw.rect(self.screen, color, rect, border_radius=8)
            txt = self.font.render(label, True, WHITE)
            self.screen.blit(txt, txt.get_rect(center=rect.center))

    def banner(self, text, clear=False):
        if clear:
            self.screen.fill(BLACK)
        txt = self.small.render(text, True, WHITE)
        box = txt.get_rect(center=(W // 2, IMG_H // 2)).inflate(16, 10)
        self.pg.draw.rect(self.screen, BLACK, box, border_radius=6)
        self.screen.blit(txt, txt.get_rect(center=box.center))
        self.pg.display.flip()

    def save_screenshot(self, path):
        self.pg.image.save(self.screen, str(path))

    def flip(self):
        self.pg.display.flip()

    def close(self):
        if self.pitft:
            del self.pitft
        self.pg.quit()