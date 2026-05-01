"""
decide.py  —  Hata tabanlı (incremental) PD servo kontrolcüsü
─────────────────────────────────────────────────────────────
Sabit kamera mantığından (piksel → mutlak açı) vazgeçildi.
Yeni mantık: görüntü merkezinden sapma (error) → açı değişimi (delta).
Bu sayede kamera nerede olursa olsun doğru hareket eder.

Lazer kilitleme:
  Her iki eksende hata LOCK_THRESHOLD_PX pikselin altına düşerse
  'locked=True' döner → main.py lazeri açar.
"""

import time

# ── Kontrol Parametreleri ─────────────────────────────────────────────────────

# Orantı kazancı: 1 piksel hata → kaç derece hareket?
# Büyütürsen hızlı ama sallantılı; küçültürsen yavaş ama pürüzsüz.
# 640x480 çözünürlük + standart servo için başlangıç değerleri:
Kp_x = 0.04   # pan  (yatay)
Kp_y = 0.04   # tilt (dikey) — genelde biraz daha yavaş tutulur

# Türev kazancı: sallanmayı (oscillation) bastırır.
# Sallantı yoksa 0 bırak, varsa yavaş yavaş artır.
Kd_x = 0.002
Kd_y = 0.002

# Dead zone: bu kadar pikselin altındaki hata için servo hareket etmez.
# Çok küçük → servo sürekli titrer. Çok büyük → hizalama kaba olur.
DEAD_ZONE_PX = 20

# Kilit eşiği: merkeze bu kadar yakınsa lazer açılabilir.
LOCK_THRESHOLD_PX = 25

# Servo açı limitleri (donanımınıza göre ayarlayın)
PAN_MIN,  PAN_MAX  = 45,  135   # X ekseni
TILT_MIN, TILT_MAX = 60,  120   # Y ekseni

# ── Durum Değişkenleri ────────────────────────────────────────────────────────
current_pan  = 90.0   # Başlangıç: nötr
current_tilt = 90.0

prev_error_x = 0.0
prev_error_y = 0.0
prev_time    = time.time()


def reset():
    """Sistemi nötr pozisyona sıfırla (hedef kaybolduğunda çağrılır)."""
    global current_pan, current_tilt, prev_error_x, prev_error_y
    current_pan  = 90.0
    current_tilt = 90.0
    prev_error_x = 0.0
    prev_error_y = 0.0


def get_current_angles():
    """Anlık servo açılarını döndür (main.py'nin izleme için kullanabileceği)."""
    return current_pan, current_tilt


def decide(target_x, target_y, frame_width, frame_height):
    """
    Parametreler:
        target_x, target_y  : YOLO'dan gelen bounding box merkezi (piksel)
        frame_width/height  : Kamera çözünürlüğü

    Döndürür:
        (pan_angle, tilt_angle, locked)
        pan_angle / tilt_angle : Arduino'ya gönderilecek tam servo açısı (int)
        locked                 : bool — True ise hedef kilitlendi, lazeri aç
    """
    global current_pan, current_tilt, prev_error_x, prev_error_y, prev_time

    now = time.time()
    dt  = max(now - prev_time, 1e-6)   # sıfıra bölmeyi önle
    prev_time = now

    # Görüntü merkezi
    cx = frame_width  / 2.0
    cy = frame_height / 2.0

    # Hata: hedef merkeze göre ne kadar saptı?
    # Pozitif error_x → hedef sağda → pan artmalı (veya azalmalı, servoya göre)
    error_x = target_x - cx
    error_y = target_y - cy

    # ── Dead zone ─────────────────────────────────────────────────────────────
    if abs(error_x) < DEAD_ZONE_PX:
        error_x = 0.0
    if abs(error_y) < DEAD_ZONE_PX:
        error_y = 0.0

    # ── PD Kontrol ────────────────────────────────────────────────────────────
    delta_pan  = Kp_x * error_x + Kd_x * (error_x - prev_error_x) / dt
    delta_tilt = Kp_y * error_y + Kd_y * (error_y - prev_error_y) / dt

    prev_error_x = error_x
    prev_error_y = error_y

    # ── Açıları güncelle ve sınırla ───────────────────────────────────────────
    # Pan yönü: kamera sağa bakarken sol taraftan hedef gelirse pan artmalı.
    # Servo monte yönüne göre işareti tersleyebilirsiniz (+/-).
    current_pan  = _clamp(current_pan  - delta_pan,  PAN_MIN,  PAN_MAX)
    current_tilt = _clamp(current_tilt + delta_tilt, TILT_MIN, TILT_MAX)

    # ── Kilit kontrolü ────────────────────────────────────────────────────────
    raw_error_x = target_x - cx
    raw_error_y = target_y - cy
    locked = (abs(raw_error_x) < LOCK_THRESHOLD_PX and
              abs(raw_error_y) < LOCK_THRESHOLD_PX)

    return int(current_pan), int(current_tilt), locked


def _clamp(value, lo, hi):
    return max(lo, min(hi, value))
