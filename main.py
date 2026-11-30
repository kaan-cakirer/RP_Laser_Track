import cv2
import time
import threading
import serial
from flask import Flask, Response

from src.camera import get_frame, release_camera
from src.detection import detect_objects          # ← güncellendi
from src.output import execute

# ── Flask ──────────────────────────────────────────────────────────────────────
app = Flask(__name__)
output_frame = None
frame_lock   = threading.Lock()

def generate_frames():
    global output_frame
    while True:
        with frame_lock:
            if output_frame is None:
                continue
            ret, buffer = cv2.imencode('.jpg', output_frame,
                                       [cv2.IMWRITE_JPEG_QUALITY, 70])
            if not ret:
                continue
            frame_bytes = buffer.tobytes()
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
        time.sleep(0.03)

@app.route('/video')
def video_feed():
    return Response(generate_frames(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/')
def index():
    return '''<html><head><title>Takip Sistemi</title>
    <style>body{background:#111;display:flex;flex-direction:column;
    justify-content:center;align-items:center;height:100vh;margin:0;
    font-family:monospace;color:#0f0;}img{max-width:100%;border:2px solid #0f0;}
    </style></head><body><img src="/video"></body></html>'''

def start_flask():
    app.run(host='0.0.0.0', port=5000, threaded=True, use_reloader=False)

# ── Arduino ────────────────────────────────────────────────────────────────────
try:
    arduino = serial.Serial('/dev/ttyUSB0', 115200, timeout=1)
    time.sleep(2)
    print("✅ Arduino bağlantısı başarılı!")
    arduino.write(b"LASER_OFF\n")
except Exception as e:
    print(f"⚠️  Arduino bağlanamadı: {e}")
    arduino = None

# ── Parametreler ───────────────────────────────────────────────────────────────
DETECTION_CONFIRM = 2
LOSS_LIMIT        = 15
ANGLE_THRESHOLD   = 2

# ── Sayaçlar & Durum ───────────────────────────────────────────────────────────
detection_counter = 0
loss_counter      = 0
last_sent         = (320, 240)
laser_active      = False

# ── Flask thread ───────────────────────────────────────────────────────────────
flask_thread = threading.Thread(target=start_flask, daemon=True)
flask_thread.start()
print("🌐 Yayın başladı → http://192.168.1.34:5000")

# ── HUD çizimi ─────────────────────────────────────────────────────────────────
def draw_hud(frame, locked, pan, tilt, is_enemy=False, tx=None, ty=None):
    h, w = frame.shape[:2]
    color = (0, 0, 255) if (locked and is_enemy) else (0, 255, 0) if locked else (0, 165, 255)
    cv2.line(frame, (w//2-20, h//2), (w//2+20, h//2), (255,255,255), 1)
    cv2.line(frame, (w//2, h//2-20), (w//2, h//2+20), (255,255,255), 1)
    if tx is not None:
        cv2.line(frame, (w//2, h//2), (tx, ty), color, 1)
        cv2.circle(frame, (tx, ty), 8, color, 2)
    if locked and is_enemy:
        durum = "DUSMAN - LAZER AKTIF"
    elif locked:
        durum = "DOST - LAZER PASIF"
    else:
        durum = "TAKIP EDIYOR"
    cv2.putText(frame, durum,          (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
    cv2.putText(frame, f"Pan:{pan}",   (10, 55), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200,200,200), 1)
    cv2.putText(frame, f"Tilt:{tilt}", (10, 75), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200,200,200), 1)
    fps = int(1 / (time.time() - getattr(draw_hud, '_prev_t', time.time()) + 1e-6))
    draw_hud._prev_t = time.time()
    cv2.putText(frame, f"FPS: {fps}", (7, 110),
                cv2.FONT_HERSHEY_SIMPLEX, 2, (100, 255, 0), 3, cv2.LINE_AA)

# ── Ana döngü ──────────────────────────────────────────────────────────────────
while True:
    frame = get_frame()
    if frame is None:
        break

    frame_h, frame_w = frame.shape[:2]
    center_x, center_y, class_id = detect_objects(frame)   # ← güncellendi

    if center_x is not None:
        detection_counter += 1
        loss_counter       = 0

        if detection_counter >= DETECTION_CONFIRM:
            OFFSET_X = 50  # arduino ile aynı değer
            OFFSET_Y = -40

            locked = (abs(center_x - (frame_w/2 + OFFSET_X)) < 25 and 
                    abs(center_y - (frame_h/2 + OFFSET_Y)) < 25)
            is_enemy = (class_id == 0)
            pan, tilt = center_x, center_y  # HUD için

            # Lazer kontrolü — sadece düşmansa tetikle
            if locked and is_enemy and not laser_active:
                if arduino:
                    arduino.write(b"LASER_ON\n")
                laser_active = True
                print("🔴 DUSMAN ALGILANDI — LAZER AÇILDI")
            elif locked and not is_enemy and laser_active:
                if arduino:
                    arduino.write(b"LASER_OFF\n")
                laser_active = False
                print("🟢 DOST ALGILANDI — Lazer kapatıldı")
            elif not locked and laser_active:
                if arduino:
                    arduino.write(b"LASER_OFF\n")
                laser_active = False
                print("⭕ Lazer kapatıldı — hizalanıyor")

            # Servo komutu
            if (abs(center_x - last_sent[0]) >= 5 or
                abs(center_y - last_sent[1]) >= 5):
                if arduino:
                    execute(center_x, center_y, arduino)
                last_sent = (center_x, center_y)
                tag = "DUSMAN" if is_enemy else "DOST"
                print(f"🎯 Pan:{pan}°  Tilt:{tilt}°  [{tag}]  {'🔴KİLİTLİ' if locked else '↻'}")

            draw_hud(frame, locked, pan, tilt, is_enemy, center_x, center_y)

    else:
        loss_counter      += 1
        detection_counter  = 0

        if laser_active:
            if arduino:
                arduino.write(b"LASER_OFF\n")
            laser_active = False
            print("⭕ Hedef kayboldu — Lazer kapatıldı")

        if loss_counter >= LOSS_LIMIT:
            print("🔍 Hedef yok — bekliyor")
            pass

        draw_hud(frame, False, *last_sent)

    with frame_lock:
        output_frame = frame.copy()

# ── Temizlik ───────────────────────────────────────────────────────────────────
if arduino:
    arduino.write(b"LASER_OFF\n")
    arduino.write(b"90,90\n")
    arduino.close()
release_camera()