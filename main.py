import cv2
from src.camera import get_frame, release_camera
from src.detection import detect_tennis_ball
from src.decision import decide
from src.output import execute
import serial
import time
import threading
from flask import Flask, Response

# ── Flask ──────────────────────────────────────────────────────────────────────
app = Flask(__name__)
output_frame = None
frame_lock = threading.Lock()

def generate_frames():
    global output_frame
    while True:
        with frame_lock:
            if output_frame is None:
                continue
            ret, buffer = cv2.imencode('.jpg', output_frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
            if not ret:
                continue
            frame_bytes = buffer.tobytes()

        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
        time.sleep(0.03)  # ~30fps üst sınır

@app.route('/video')
def video_feed():
    return Response(generate_frames(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/')
def index():
    return '''
    <html>
    <head>
        <title>Takip Sistemi</title>
        <style>
            body { background: #111; display: flex; justify-content: center;
                   align-items: center; height: 100vh; margin: 0; }
            img  { max-width: 100%; border: 2px solid #0f0; }
        </style>
    </head>
    <body>
        <img src="/video">
    </body>
    </html>
    '''

def start_flask():
    app.run(host='0.0.0.0', port=5000, threaded=True, use_reloader=False)

# ── Arduino ────────────────────────────────────────────────────────────────────
try:
    arduino = serial.Serial('/dev/ttyUSB0', 9600, timeout=1)
    time.sleep(2)
    print("✅ Arduino bağlantısı başarılı!")
except Exception as e:
    print(f"⚠️  Arduino bağlanamadı: {e}")
    arduino = None

# ── Sayaçlar ───────────────────────────────────────────────────────────────────
detection_counter = 0
loss_counter      = 0
last_sent_angle   = None
angle_threshold   = 5          # derece — daha küçük değişiklik gönderilmez

# ── Flask'ı ayrı thread'de başlat ─────────────────────────────────────────────
flask_thread = threading.Thread(target=start_flask, daemon=True)
flask_thread.start()
print("🌐 Yayın başladı → http://192.168.1.34:5000")

# ── Ana döngü ──────────────────────────────────────────────────────────────────
while True:
    frame = get_frame()
    if frame is None:
        break

    frame_height, frame_width = frame.shape[:2]

    center_x, center_y = detect_tennis_ball(frame)

    if center_x is not None:
        detection_counter += 1
        loss_counter = 0

        if detection_counter >= 1:
            aci_x, aci_y = decide(center_x, center_y, frame_width, frame_height)

            # None gelirse son bilinen açıyı koru, hiç yoksa merkez (90)
            x_to_send = aci_x if aci_x is not None else (last_sent_angle[0] if last_sent_angle else 90)
            y_to_send = aci_y if aci_y is not None else (last_sent_angle[1] if last_sent_angle else 90)

            # Yeterince büyük değişiklik varsa gönder
            if (last_sent_angle is None
                    or abs(x_to_send - last_sent_angle[0]) >= angle_threshold
                    or abs(y_to_send - last_sent_angle[1]) >= angle_threshold):

                if arduino is not None:
                    execute(x_to_send, y_to_send, arduino)
                last_sent_angle = (x_to_send, y_to_send)
                print(f"🎯 X: {x_to_send}°  |  Y: {y_to_send}°")
            else:
                print("⚠️  Açı değişimi eşiğin altında, gönderilmedi.")

    else:
        loss_counter += 1
        detection_counter = 0

        if loss_counter >= 10:
            print("🎾 Top kadrajda değil...")
            if arduino is not None and last_sent_angle != (90, 90):
                arduino.write(b"90,90\n")
                last_sent_angle = (90, 90)
                print("↩️  Servo nötr pozisyona döndü.")

    # Frame'i Flask'a aktar
    with frame_lock:
        output_frame = frame.copy()

# ── Temizlik ───────────────────────────────────────────────────────────────────
if arduino is not None:
    arduino.close()

release_camera()