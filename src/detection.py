from ultralytics import YOLO
import cv2

model = YOLO("tenis_topu_model_ncnn_model", task='detect')  # WARNING'i de düzeltir

def detect_tennis_ball(frame):
    center_x = None
    center_y = None

    org_height, org_width = frame.shape[:2]
    input_size = 640
    frame_resized = cv2.resize(frame, (input_size, input_size))

    results = model(frame_resized, conf=0.3, verbose=False)

    for result in results:
        if len(result.boxes) > 0:

            boxes = sorted(result.boxes, key=lambda b: b.conf, reverse=True)
            box = boxes[0]
            conf = float(box.conf[0])

            x1_small, y1_small, x2_small, y2_small = box.xyxy[0].tolist()  # ✅ düzeltme burada
            
            x1 = int(x1_small / input_size * org_width)
            x2 = int(x2_small / input_size * org_width)
            y1 = int(y1_small / input_size * org_height)
            y2 = int(y2_small / input_size * org_height)

            center_x = int((x1 + x2) / 2)
            center_y = int((y1 + y2) / 2)

            label = f"Tenis Topu: %{conf*100:.1f}"
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
            cv2.putText(frame, label, (x1, y1 - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            cv2.putText(frame, f"X:{center_x} Y:{center_y}", (x1, y2 + 20),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 0), 2)
            break

    return center_x, center_y