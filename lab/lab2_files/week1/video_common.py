"""MPlayer FIFO helper: write is nonblocking so controller can start first."""
import errno
import os
from pathlib import Path

FIFO = Path(os.environ.get("VIDEO_FIFO", "/tmp/ece5725_video_fifo"))


def send_mplayer(command):
    try:
        fd = os.open(str(FIFO), os.O_WRONLY | os.O_NONBLOCK)
    except OSError as exc:
        if exc.errno in (errno.ENOENT, errno.ENXIO):
            # MPlayer has not opened the FIFO yet, or already exited.
            print(f"MPlayer not ready ({exc}); command skipped", flush=True)
            return False
        raise
    try:
        os.write(fd, (command + "\n").encode("ascii"))
        return True
    finally:
        os.close(fd)
