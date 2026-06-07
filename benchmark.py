"""
LaseTrackCM5 - Performans & Sınıflandırma Test Betiği
Tarayıcıdan izlemek için: http://LaseTrackCM5.local:5000
"""

import time
import threading
import cv2
import psutil
import numpy as np
from flask import Flask, Response
from picamera2 import Picamera2
from ultralytics import YOLO
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

# ── Ayarlar ───────────────────────────────────────────────────────────────────
MODEL_PATH  = "YOLOv8_Egitim/nncn/best_ncnn_model"
CONF_THRESH = 0.5
INPUT_SIZE  = 640
OUTPUT_FILE = "test_sonuclari.xlsx"

CLASS_NAMES = {
    0: "Tenis Topu",
    1: "Kutu Kola",
}
CLASS_COLORS = {
    0: (0, 0, 255),    # kırmızı — düşman
    1: (0, 255, 0),    # yeşil   — dost
}

# ── Flask ─────────────────────────────────────────────────────────────────────
app = Flask(__name__)
latest_frame = None
frame_lock   = threading.Lock()

def set_frame(bgr):
    global latest_frame
    _, jpeg = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, 80])
    with frame_lock:
        latest_frame = jpeg.tobytes()

def generate():
    while True:
        with frame_lock:
            frame = latest_frame
        if frame is None:
            time.sleep(0.05)
            continue
        yield (b"--frame\r\n"
               b"Content-Type: image/jpeg\r\n\r\n" + frame + b"\r\n")

@app.route("/")
def index():
    return """
    <html><body style="margin:0;background:#111;display:flex;justify-content:center;align-items:center;height:100vh;">
    <img src="/video" style="max-width:100%;border:2px solid #333;">
    </body></html>
    """

@app.route("/video")
def video():
    return Response(generate(), mimetype="multipart/x-mixed-replace; boundary=frame")

def start_flask():
    import logging
    log = logging.getLogger("werkzeug")
    log.setLevel(logging.ERROR)
    app.run(host="0.0.0.0", port=5000, threaded=True)

# ── Kamera & Model ────────────────────────────────────────────────────────────
def init_camera():
    cam = Picamera2()
    config = cam.create_preview_configuration(
        main={"size": (640, 480), "format": "RGB888"}
    )
    cam.configure(config)
    cam.start()
    time.sleep(1)
    return cam

def init_model():
    return YOLO(MODEL_PATH, task="detect")

# ── Tek Frame İşle ────────────────────────────────────────────────────────────
def process_frame(model, frame):
    resized = cv2.resize(frame, (INPUT_SIZE, INPUT_SIZE))
    results = model(resized, conf=CONF_THRESH, verbose=False)

    detected_class = None
    confidence     = None
    box_coords     = None

    org_h, org_w = frame.shape[:2]

    for result in results:
        if len(result.boxes) > 0:
            boxes = sorted(result.boxes, key=lambda b: b.conf, reverse=True)
            box   = boxes[0]
            detected_class = int(box.cls[0])
            confidence     = float(box.conf[0])

            x1s, y1s, x2s, y2s = box.xyxy[0].tolist()
            x1 = int(x1s / INPUT_SIZE * org_w)
            y1 = int(y1s / INPUT_SIZE * org_h)
            x2 = int(x2s / INPUT_SIZE * org_w)
            y2 = int(y2s / INPUT_SIZE * org_h)
            box_coords = (x1, y1, x2, y2)
            break

    return detected_class, confidence, box_coords

# ── Frame Üzerine Çiz ─────────────────────────────────────────────────────────
def draw(bgr, det_class, conf, box_coords, fps, scenario_name):
    out = bgr.copy()

    if box_coords and det_class is not None:
        x1, y1, x2, y2 = box_coords
        color      = CLASS_COLORS.get(det_class, (200, 200, 200))
        class_name = CLASS_NAMES.get(det_class, "?")

        # Kutu
        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)

        # Sol üst köşeye confidence
        conf_label = f"%{conf*100:.1f}"
        cv2.putText(out, conf_label, (x1 + 4, y1 + 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, color, 2)

        # Sınıf adı kutunun altında
        cv2.putText(out, class_name, (x1 + 4, y2 + 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)
    else:
        cv2.putText(out, "Tespit Yok", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (180, 180, 180), 2)

    # FPS — sağ üst
    cv2.putText(out, f"FPS: {fps:.1f}", (out.shape[1] - 110, 25),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)

    # Senaryo adı — alt orta
    text_size = cv2.getTextSize(scenario_name, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)[0]
    tx = (out.shape[1] - text_size[0]) // 2
    cv2.putText(out, scenario_name, (tx, out.shape[0] - 8),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)

    return out

# ── Senaryo Kaydı ─────────────────────────────────────────────────────────────
def run_scenario(cam, model, scenario_name):
    print(f"\n[KAYIT] '{scenario_name}' başladı. Durdurmak için CTRL+C.")
    records   = []
    process   = psutil.Process()
    prev_time = time.time()

    try:
        while True:
            frame = cam.capture_array()

            t0 = time.time()
            det_class, conf, box_coords = process_frame(model, frame)
            t1 = time.time()

            now       = time.time()
            fps       = 1.0 / max(now - prev_time, 1e-6)
            prev_time = now

            cpu_pct = process.cpu_percent(interval=None)
            ram_mb  = process.memory_info().rss / (1024 * 1024)

            class_name = CLASS_NAMES.get(det_class, "Yok") if det_class is not None else "Yok"

            records.append({
                "senaryo":    scenario_name,
                "frame":      len(records) + 1,
                "sinif":      class_name,
                "confidence": round(conf, 4) if conf is not None else None,
                "fps":        round(fps, 2),
                "inf_ms":     round((t1 - t0) * 1000, 2),
                "cpu_pct":    round(cpu_pct, 1),
                "ram_mb":     round(ram_mb, 1),
            })

            # Stream için çizilmiş frame'i gönder
            annotated = draw(frame, det_class, conf, box_coords, fps, scenario_name)
            set_frame(annotated)

            if len(records) % 10 == 0:
                conf_str = f"%{conf*100:.1f}" if conf else "Yok"
                print(f"  Frame {len(records):4d} | {class_name:12s} | conf: {conf_str} | FPS: {fps:.1f}")

    except KeyboardInterrupt:
        pass

    print(f"[BİTTİ] {len(records)} frame kaydedildi.")
    return records

# ── Excel Oluştur ─────────────────────────────────────────────────────────────
def save_excel(all_records, filepath):
    wb = Workbook()

    header_font  = Font(name="Arial", bold=True, color="FFFFFF", size=10)
    header_fill  = PatternFill("solid", start_color="1F4E79")
    center_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    thin_border  = Border(
        left=Side(style="thin"), right=Side(style="thin"),
        top=Side(style="thin"),  bottom=Side(style="thin"),
    )
    detect_fill = PatternFill("solid", start_color="E2EFDA")
    miss_fill   = PatternFill("solid", start_color="FCE4D6")

    def style_header_row(sheet, row, cols):
        for col in range(1, cols + 1):
            c = sheet.cell(row=row, column=col)
            c.font = header_font; c.fill = header_fill
            c.alignment = center_align; c.border = thin_border

    def style_data_cell(cell, detected=True):
        cell.alignment = center_align; cell.border = thin_border
        cell.fill = detect_fill if detected else miss_fill

    # Sayfa 1 — Ham Veriler
    ws1 = wb.active
    ws1.title = "Ham Veriler"
    headers1 = ["Senaryo", "Frame", "Tespit Edilen Sınıf", "Güven (%)",
                "FPS", "Inference (ms)", "CPU (%)", "RAM (MB)"]
    ws1.append(headers1)
    style_header_row(ws1, 1, len(headers1))
    ws1.row_dimensions[1].height = 28

    for r in all_records:
        detected = r["sinif"] != "Yok"
        ws1.append([
            r["senaryo"], r["frame"], r["sinif"],
            round(r["confidence"] * 100, 1) if r["confidence"] else "",
            r["fps"], r["inf_ms"], r["cpu_pct"], r["ram_mb"],
        ])
        row_idx = ws1.max_row
        for col in range(1, len(headers1) + 1):
            style_data_cell(ws1.cell(row=row_idx, column=col), detected)

    for i, w in enumerate([28, 8, 20, 12, 10, 16, 10, 12], 1):
        ws1.column_dimensions[get_column_letter(i)].width = w

    # Sayfa 2 — Senaryo Özeti
    ws2 = wb.create_sheet("Senaryo Özeti")
    headers2 = ["Senaryo", "Toplam Frame", "Tespit Sayısı", "Tespit Oranı (%)",
                "Ort. Güven (%)", "Min FPS", "Maks FPS", "Ort. FPS",
                "Ort. Inference (ms)", "Ort. CPU (%)", "Ort. RAM (MB)"]
    ws2.append(headers2)
    style_header_row(ws2, 1, len(headers2))
    ws2.row_dimensions[1].height = 28

    from collections import defaultdict
    groups = defaultdict(list)
    for r in all_records:
        groups[r["senaryo"]].append(r)

    for scenario, rows in groups.items():
        total    = len(rows)
        det_rows = [r for r in rows if r["sinif"] != "Yok"]
        det_cnt  = len(det_rows)
        det_rate = round(det_cnt / total * 100, 1) if total else 0
        confs    = [r["confidence"] for r in det_rows if r["confidence"] is not None]
        avg_conf = round(np.mean(confs) * 100, 1) if confs else ""
        fpss     = [r["fps"] for r in rows]
        infs     = [r["inf_ms"] for r in rows]
        cpus     = [r["cpu_pct"] for r in rows]
        rams     = [r["ram_mb"] for r in rows]

        ws2.append([scenario, total, det_cnt, det_rate, avg_conf,
                    round(min(fpss), 1), round(max(fpss), 1), round(float(np.mean(fpss)), 1),
                    round(float(np.mean(infs)), 1), round(float(np.mean(cpus)), 1),
                    round(float(np.mean(rams)), 1)])

        row_idx = ws2.max_row
        good = det_rate >= 70
        for col in range(1, len(headers2) + 1):
            style_data_cell(ws2.cell(row=row_idx, column=col), good)

    for i, w in enumerate([28, 14, 14, 16, 16, 10, 10, 10, 18, 12, 14], 1):
        ws2.column_dimensions[get_column_letter(i)].width = w

    wb.save(filepath)
    print(f"\n✅ Excel kaydedildi: {filepath}")

# ── Ana Akış ──────────────────────────────────────────────────────────────────
def main():
    print("=" * 55)
    print("  LaseTrackCM5 — Performans & Sınıflandırma Testi")
    print("=" * 55)
    print("Model yükleniyor...")
    model = init_model()
    print("Kamera başlatılıyor...")
    cam = init_camera()

    print("Stream başlatılıyor → http://LaseTrackCM5.local:5000")
    t = threading.Thread(target=start_flask, daemon=True)
    t.start()

    all_records = []

    while True:
        print("\n" + "-" * 45)
        print("Yeni senaryo eklemek için senaryo adını gir.")
        print("Tüm testleri bitirmek için boş bırak ve ENTER'a bas.")
        name = input("Senaryo adı: ").strip()

        if not name:
            if not all_records:
                print("Hiç kayıt yok, çıkılıyor.")
                break
            print("Test tamamlandı, Excel oluşturuluyor...")
            save_excel(all_records, OUTPUT_FILE)
            break

        input(f"  '{name}' için hazır olduğunda ENTER'a bas...")
        records = run_scenario(cam, model, name)
        all_records.extend(records)
        print(f"  Toplam kayıt şu an: {len(all_records)} frame")

    cam.stop()

if __name__ == "__main__":
    main()
