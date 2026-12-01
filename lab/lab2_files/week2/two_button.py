"""Level-1 screen: Start launches in-process 2-ball animation; Quit always works."""
from app_support import App, add_options
from ball_core import Scene


def main():
    args = add_options(default_timeout=120).parse_args()
    app = App(args)
    start_rect = app.pg.Rect(42, 199, 102, 35)
    quit_rect = app.pg.Rect(176, 199, 102, 35)
    scene = None
    last_tap = ""
    try:
        running = True
        while running and not app.is_finished():
            dt = app.clock.tick(60) / 1000
            for event in app.events():
                if event.type == app.pg.QUIT or (event.type == app.pg.KEYDOWN and event.key == app.pg.K_ESCAPE):
                    running = False
                elif event.type == app.pg.MOUSEBUTTONUP:
                    pos = app.click_pos(event)
                    if start_rect.collidepoint(pos):
                        scene = Scene(count=2, collision=True, bottom=188)
                        print("Start animation", flush=True)
                    elif quit_rect.collidepoint(pos):
                        running = False
                    else:
                        last_tap = f"Touch at {pos[0]}, {pos[1]}"
                        print(last_tap, flush=True)
            if scene is not None:
                scene.step(dt)
                scene.draw(app.screen)
            else:
                app.screen.fill((10, 13, 29))
                app.text("Two-ball animation", (160, 85))
            if last_tap:
                app.text(last_tap, (160, 168), small=True)
            app.pg.draw.rect(app.screen, (17, 24, 43), (0, 190, 320, 50))
            app.button("Start", start_rect)
            app.button("Quit", quit_rect)
            app.pg.display.flip()
    finally:
        app.close()


if __name__ == "__main__":
    main()
