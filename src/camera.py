import cv2
import time
from picamera2 import Picamera2

picam = Picamera2()
picam.configure(picam.create_video_configuration(main={"size": (640, 480)}))
picam.start()


def get_frame():
    global prev_frame_time, new_frame_time

    frame = picam.capture_array()
    if frame is None:
        return None

    frame = cv2.cvtColor(frame, cv2.COLOR_RGBA2BGR)
    frame = cv2.flip(frame, -1)  # ← X eksenine göre yansıma (dikey flip)
    return frame

def release_camera():
    picam.stop()