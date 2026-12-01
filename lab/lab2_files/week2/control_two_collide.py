"""2-level touch UI; distinct clickable regions avoid one tap triggering 2 actions."""
from app_support import App, add_options
from ball_core import Scene


def main():
    args = add_options(default_timeout=120).parse_args()
    app = App(args)
    start_rect = app.pg.Rect(35, 198, 110, 36)
    quit_rect = app.pg.Rect(175, 198, 110, 36)
    actions = {
        "Pause": app.pg.Rect(2, 199, 77, 35),
        "Faster": app.pg.Rect(82, 199, 77, 35),
        "Slower": app.pg.Rect(162, 199, 77, 35),
        "Back": app.pg.Rect(242, 199, 76, 35),
    }
    level = 1
    scene = None
    paused = False
    speed = 1.0
    tap_text = ""
    try:
        running = True
        while running and not app.is_finished():
            dt = app.clock.tick(60) / 1000
            for event in app.events():
                if event.type == app.pg.QUIT or (event.type == app.pg.KEYDOWN and event.key == app.pg.K_ESCAPE):
                    running = False
                elif event.type == app.pg.MOUSEBUTTONUP:
                    pos = app.click_pos(event)
                    if level == 1:
                        if start_rect.collidepoint(pos):
                            level, paused, speed = 2, False, 1.0
                            scene = Scene(count=2, collision=True, bottom=188)
                            print("Start, level 2", flush=True)
                        elif quit_rect.collidepoint(pos):
                            running = False
                        else:
                            tap_text = f"Touch at {pos[0]}, {pos[1]}"
                            print(tap_text, flush=True)
                    else:
                        # only level-2 rectangles are tested while level 2 is shown
                        hit = next((name for name, rect in actions.items()
                                    if rect.collidepoint(pos)), None)
                        if hit == "Pause":
                            paused = not paused
                        elif hit == "Faster":
                            speed = min(3.0, round(speed + 0.25, 2))
                        elif hit == "Slower":
                            speed = max(0.25, round(speed - 0.25, 2))
                        elif hit == "Back":
                            level, scene, paused, speed = 1, None, False, 1.0
                        else:
                            tap_text = f"Touch at {pos[0]}, {pos[1]}"
                            print(tap_text, flush=True)
                        if hit:
                            print(f"Level 2: {hit}; paused={paused}, speed={speed}x", flush=True)
            if level == 2 and scene is not None:
                if not paused:
                    scene.step(dt * speed)
                scene.draw(app.screen)
                app.text(f"{speed:.2f}x" + (" PAUSED" if paused else ""),
                         (160, 18), small=True)
            else:
                app.screen.fill((10, 13, 29))
                app.text("Two-ball control", (160, 85))
                if tap_text:
                    app.text(tap_text, (160, 156), small=True)
            app.pg.draw.rect(app.screen, (17, 24, 43), (0, 190, 320, 50))
            if level == 1:
                app.button("Start", start_rect)
                app.button("Quit", quit_rect)
            else:
                for label, rect in actions.items():
                    shown = "Resume" if label == "Pause" and paused else label
                    app.button(shown, rect)
            app.pg.display.flip()
    finally:
        app.close()


if __name__ == "__main__":
    main()
