"""
decide.py  —  Hata tabanlı P servo kontrolcüsü ARTIK KULLANILMIYOR
"""

# ── Kontrol Parametreleri ─────────────────────────────────────────────────────
Kp_x = 0.04
Kp_y = 0.04

DEAD_ZONE_PX      = 20
LOCK_THRESHOLD_PX = 25

PAN_MIN,  PAN_MAX  = 45,  135
TILT_MIN, TILT_MAX = 60,  120

# ── Durum Değişkenleri ────────────────────────────────────────────────────────
current_pan  = 90.0
current_tilt = 90.0


def reset():
    global current_pan, current_tilt
    current_pan  = 90.0
    current_tilt = 90.0


def get_current_angles():
    return current_pan, current_tilt


def decide(target_x, target_y, frame_width, frame_height, class_id=None):
    global current_pan, current_tilt

    cx = frame_width  / 2.0
    cy = frame_height / 2.0

    error_x = target_x - cx
    error_y = target_y - cy

    if abs(error_x) < DEAD_ZONE_PX:
        error_x = 0.0
    if abs(error_y) < DEAD_ZONE_PX:
        error_y = 0.0

    delta_pan  = Kp_x * error_x
    delta_tilt = Kp_y * error_y

    current_pan  = _clamp(current_pan  - delta_pan,  PAN_MIN,  PAN_MAX)
    current_tilt = _clamp(current_tilt + delta_tilt, TILT_MIN, TILT_MAX)

    raw_error_x = target_x - cx
    raw_error_y = target_y - cy
    locked   = (abs(raw_error_x) < LOCK_THRESHOLD_PX and
                abs(raw_error_y) < LOCK_THRESHOLD_PX)

    is_enemy = (class_id == 0)

    return int(current_pan), int(current_tilt), locked, is_enemy


def _clamp(value, lo, hi):
    return max(lo, min(hi, value))