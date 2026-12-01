"""One wall-bouncing ball; on desktop run: python3 bounce.py"""
from app_support import App, add_options
from ball_core import Scene


def main():
    args = add_options().parse_args()
    app = App(args)
    scene = Scene(count=1)
    try:
        running = True
        while running and not app.is_finished():
            dt = app.clock.tick(60) / 1000
            for event in app.events():
                if event.type == app.pg.QUIT or (event.type == app.pg.KEYDOWN and event.key == app.pg.K_ESCAPE):
                    running = False
            scene.step(dt)
            scene.draw(app.screen)
            app.pg.display.flip()
    finally:
        app.close()


if __name__ == "__main__":
    main()
