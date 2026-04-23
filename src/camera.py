import cv2
import time
from picamera2 import Picamera2

picam = Picamera2()
picam.configure(picam.create_video_configuration(main={"size": (640, 480)}))
picam.start()

new_frame_time = 0
prev_frame_time = 0

def get_frame():
    global prev_frame_time, new_frame_time

    frame = picam.capture_array()
    if frame is None:
        return None

    # XBGR8888 → BGR (OpenCV formatı)
    frame = cv2.cvtColor(frame, cv2.COLOR_RGBA2BGR)

    new_frame_time = time.time()
    fps = 0 if prev_frame_time == 0 else int(1 / (new_frame_time - prev_frame_time))
    prev_frame_time = new_frame_time

    cv2.putText(frame, f"FPS: {fps}", (7, 70),
                cv2.FONT_HERSHEY_SIMPLEX, 2, (100, 255, 0), 3, cv2.LINE_AA)

    return frame

def release_camera():
    picam.stop()