from libcamera import controls
from picamera2 import Picamera2


class Camera:
    def __init__(self, preview_size, still_size):
        self.preview_size = preview_size
        self.still_size = still_size
        self.cam = Picamera2()

        raw = {"size": still_size}
        self.preview_cfg = self.cam.create_preview_configuration(
            main={"size": preview_size, "format": "BGR888"}, raw=raw
        )
        self.still_cfg = self.cam.create_still_configuration(
            main={"size": still_size, "format": "BGR888"}, raw=raw
        )

        self.cam.configure(self.preview_cfg)
        self.cam.start()
        try:
            self.cam.set_controls({"AfMode": controls.AfModeEnum.Continuous})
        except Exception:
            pass

    def get_preview(self):
        return self.cam.capture_array("main")

    def capture_still(self):
        return self.cam.switch_mode_and_capture_array(self.still_cfg, "main")

    def close(self):
        self.cam.stop()
        self.cam.close()