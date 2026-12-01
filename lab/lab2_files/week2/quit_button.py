"""Single on-screen quit button; touch/mouse click to exit."""
from app_support import App, add_options


def main():
    args = add_options(default_timeout=30).parse_args()
    app = App(args)
    quit_rect = app.pg.Rect(100, 197, 120, 37)
    try:
        running = True
        while running and not app.is_finished():
            app.clock.tick(30)
            for event in app.events():
                if event.type == app.pg.QUIT or (event.type == app.pg.KEYDOWN and event.key == app.pg.K_ESCAPE):
                    running = False
                elif event.type == app.pg.MOUSEBUTTONUP:
                    x, y = app.click_pos(event)
                    print(f"Touch at {x}, {y}", flush=True)
                    if quit_rect.collidepoint(x, y):
                        running = False
            app.screen.fill((10, 13, 29))
            app.button("Quit", quit_rect)
            app.pg.display.flip()
    finally:
        app.close()


if __name__ == "__main__":
    main()
