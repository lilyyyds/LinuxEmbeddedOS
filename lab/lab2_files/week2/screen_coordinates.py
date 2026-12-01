"""Display every tap + write CSV for 20-tap lab report.
Usage: python3 screen_coordinates.py --touch --log ../data/touch_log.csv
"""
import argparse
import csv
from pathlib import Path
from app_support import App, add_options


def main():
    parser = add_options(default_timeout=120)
    parser.add_argument("--log", default="../data/touch_log.csv")
    args = parser.parse_args()
    app = App(args)
    quit_rect = app.pg.Rect(104, 197, 112, 37)
    logpath = Path(args.log)
    logpath.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    last_text = "Touch anywhere"
    try:
        with logpath.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["tap_number", "x", "y"])
            running = True
            while running and not app.is_finished():
                app.clock.tick(30)
                for event in app.events():
                    if event.type == app.pg.QUIT or (event.type == app.pg.KEYDOWN and event.key == app.pg.K_ESCAPE):
                        running = False
                    elif event.type == app.pg.MOUSEBUTTONUP:
                        x, y = app.click_pos(event)
                        count += 1
                        last_text = f"Touch at {x}, {y}"
                        writer.writerow([count, x, y])
                        handle.flush()
                        print(f"Tap {count:02d}: {last_text}", flush=True)
                        if quit_rect.collidepoint(x, y):
                            running = False
                app.screen.fill((10, 13, 29))
                app.text(last_text, (160, 96))
                app.button("Quit", quit_rect)
                app.pg.display.flip()
    finally:
        app.close()
    print(f"Saved {count} taps to {logpath}")


if __name__ == "__main__":
    main()
