from ultralytics import YOLO
import cv2

# Yeni birleşik model
model = YOLO("YOLOv8_Egitim/nncn/best_ncnn_model", task='detect')

# Sınıf tanımları
CLASS_INFO = {
    0: {"name": "Tenis Topu", "tag": "DUSMAN", "color": (0, 0, 255)},   # Kırmızı
    1: {"name": "Kutu Kola",  "tag": "DOST",   "color": (0, 255, 0)},   # Yeşil
}

def detect_objects(frame):
    """
    Döndürür:
        center_x, center_y : En yüksek güvenlikli tespitin merkezi
        class_id           : 0=tenis(düşman), 1=KutuKola(dost), None=yok
    """
    center_x = None
    center_y = None
    class_id = None

    org_height, org_width = frame.shape[:2]
    input_size = 640
    frame_resized = cv2.resize(frame, (input_size, input_size))

    results = model(frame_resized, conf=0.5, verbose=False)

    for result in results:
        if len(result.boxes) > 0:
            # En yüksek confidence'lı kutuyu al
            boxes = sorted(result.boxes, key=lambda b: b.conf, reverse=True)
            box = boxes[0]
            conf     = float(box.conf[0])
            class_id = int(box.cls[0])
            info     = CLASS_INFO.get(class_id, {"name": "Bilinmeyen", "tag": "?", "color": (255, 255, 0)})

            # Koordinatları orijinal boyuta çevir
            x1_s, y1_s, x2_s, y2_s = box.xyxy[0].tolist()
            x1 = int(x1_s / input_size * org_width)
            x2 = int(x2_s / input_size * org_width)
            y1 = int(y1_s / input_size * org_height)
            y2 = int(y2_s / input_size * org_height)

            center_x = int((x1 + x2) / 2)
            center_y = int((y1 + y2) / 2)

            color = info["color"]
            label = f"{info['name']} [{info['tag']}]: %{conf*100:.1f}"

            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.putText(frame, label, (x1, y1 - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
            cv2.putText(frame, f"X:{center_x} Y:{center_y}", (x1, y2 + 20),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 0), 2)

            # Tag'i ekrana yaz (büyük)
            tag_color = (0, 0, 255) if info["tag"] == "DUSMAN" else (0, 255, 0)
            cv2.putText(frame, info["tag"], (10, 40),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.2, tag_color, 3)
            break

    return center_x, center_y, class_id


# Geriye dönük uyumluluk (main.py'de detect_tennis_ball çağrısı varsa)
def detect_tennis_ball(frame):
    cx, cy, _ = detect_objects(frame)
    return cx, cy