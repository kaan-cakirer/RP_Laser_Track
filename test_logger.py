"""
LaseTrackCM5 — Performans Test Scripti (Arduino destekli)
"""

import cv2
import time
import math
import json
import os
import sys
import serial

# ── Konfigürasyon ──────────────────────────────────────────────────────────────
FRAME_W        = 640
FRAME_H        = 480
FRAME_CX       = FRAME_W // 2
FRAME_CY       = FRAME_H // 2

LOCK_THRESHOLD = 25
DEAD_ZONE      = 20
LOCK_CONFIRM_FRAMES = 3
MAX_SETTLE_TIME = 8.0
NUM_TARGETS = 20

# ── Bağımlılık kontrolü ────────────────────────────────────────────────────────
try:
    import openpyxl
    HAS_EXCEL = True
except ImportError:
    HAS_EXCEL = False
    print("⚠️  openpyxl yok — sadece JSON çıktısı alınacak.")

# ── Import'lar ────────────────────────────────────────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.camera import get_frame, release_camera
from src.detection import detect_objects
from src.output import execute

print("✅ Modüller yüklendi.")

# ── Kamera wrapper ────────────────────────────────────────────────────────────
def open_camera():
    return None, "src_camera"

def read_frame(cam, cam_type):
    return True, get_frame()

def close_camera(cam, cam_type):
    release_camera()

# ── Arduino ───────────────────────────────────────────────────────────────────
try:
    arduino = serial.Serial('/dev/ttyUSB0', 115200, timeout=1)
    time.sleep(2)
    print("✅ Arduino bağlı.")
except Exception as e:
    print(f"⚠️  Arduino bağlanamadı: {e}")
    arduino = None

# ── Yardımcılar ───────────────────────────────────────────────────────────────
def pixel_error(cx, cy):
    return math.sqrt((cx - FRAME_CX)**2 + (cy - FRAME_CY)**2)

def is_locked(cx, cy):
    return pixel_error(cx, cy) <= LOCK_THRESHOLD

# ── Ana test döngüsü ──────────────────────────────────────────────────────────
def run_tests():
    cam, cam_type = open_camera()
    print(f"\n🎯 {NUM_TARGETS} hedef testi başlıyor...\n")
    print("Hazır olunca ENTER'a bas.")
    input()

    results = []

    for i in range(NUM_TARGETS):
        print(f"\n── Hedef {i+1}/{NUM_TARGETS} ──────────────────────────")
        print("Hedefi kameraya göster, ardından ENTER'a bas...")
        input()

        t_start          = None
        t_lock           = None
        lock_frames      = 0
        locked_once      = False
        timeout          = False
        post_lock_errors = []
        stability_errors = []
        frame_log        = []
        last_sent        = (FRAME_CX, FRAME_CY)

        deadline = time.time() + MAX_SETTLE_TIME + 3

        while time.time() < deadline:
            ret, frame = read_frame(cam, cam_type)
            if not ret or frame is None:
                continue

            cx, cy, class_id = detect_objects(frame)
            now = time.time()

            if cx is None:
                continue

            # Servo'ya gönder
            if abs(cx - last_sent[0]) >= 5 or abs(cy - last_sent[1]) >= 5:
                execute(cx, cy, arduino)
                last_sent = (cx, cy)

            err = pixel_error(cx, cy)
            lck = is_locked(cx, cy)
            frame_log.append((now, cx, cy, err, lck))

            if t_start is None:
                t_start = now
                print(f"  🔍 Algılandı — ({cx},{cy})")

            if lck:
                lock_frames += 1
                if lock_frames >= LOCK_CONFIRM_FRAMES and not locked_once:
                    t_lock = now
                    locked_once = True
                    print(f"  🔒 KİLİTLENDİ — hata={err:.1f}px  süre={t_lock-t_start:.2f}s")
                if locked_once:
                    stability_errors.append(err)
            else:
                if not locked_once:
                    lock_frames = 0
                elif locked_once:
                    post_lock_errors.append(err)

            if locked_once and (now - t_lock) > 2.0:
                break

            if t_start and not locked_once and (now - t_start) > MAX_SETTLE_TIME:
                timeout = True
                print(f"  ⏱️  TIMEOUT — {MAX_SETTLE_TIME}s içinde kilitlenmedi")
                break

        if not frame_log:
            print("  ❌ Hiç algılama yok, atlanıyor.")
            continue

        errors = [r[3] for r in frame_log]
        avg_err = sum(errors) / len(errors)
        max_err = max(errors)
        settle_time = (t_lock - t_start) if (t_start and t_lock) else None

        if locked_once and stability_errors and post_lock_errors:
            lock_err_at_moment = stability_errors[0]
            max_post = max(post_lock_errors)
            overshoot_pct = max(0, (max_post - lock_err_at_moment) / max(lock_err_at_moment, 1) * 100)
        else:
            overshoot_pct = 0.0

        if stability_errors and len(stability_errors) > 1:
            mean_s = sum(stability_errors) / len(stability_errors)
            variance = sum((e - mean_s)**2 for e in stability_errors) / len(stability_errors)
            stability_std = math.sqrt(variance)
        else:
            stability_std = 0.0

        result = {
            "hedef_no":      i + 1,
            "ort_hata_px":   round(avg_err, 2),
            "maks_hata_px":  round(max_err, 2),
            "kilitlendi":    locked_once and not timeout,
            "yerlesme_s":    round(settle_time, 3) if settle_time else None,
            "overshoot_pct": round(overshoot_pct, 1),
            "stabilite_std": round(stability_std, 2),
            "toplam_frame":  len(frame_log),
        }
        results.append(result)
        settle_str = f"{settle_time:.2f}s" if settle_time is not None else "TIMEOUT"
        print(f"  📊 ort_hata={avg_err:.1f}px  yerleşme={settle_str}  "
              f"overshoot=%{overshoot_pct:.1f}  stabilite=±{stability_std:.1f}px")

    close_camera(cam, cam_type)
    if arduino:
        arduino.write(b"LASER_OFF\n")
        arduino.write(b"90,90\n")
        arduino.close()
    return results

# ── Özet hesaplama ─────────────────────────────────────────────────────────────
def summarize(results):
    if not results:
        return {}

    locked = [r for r in results if r["kilitlendi"]]
    basari_orani = len(locked) / len(results) * 100
    avg_hata = sum(r["ort_hata_px"] for r in results) / len(results)
    maks_hata = max(r["maks_hata_px"] for r in results)

    settle_times = [r["yerlesme_s"] for r in locked if r["yerlesme_s"]]
    ort_yerlesme = sum(settle_times) / len(settle_times) if settle_times else None

    overshoots = [r["overshoot_pct"] for r in locked]
    ort_overshoot = sum(overshoots) / len(overshoots) if overshoots else 0

    stabs = [r["stabilite_std"] for r in locked]
    ort_stabilite = sum(stabs) / len(stabs) if stabs else 0

    return {
        "toplam_hedef":       len(results),
        "basari_orani_pct":   round(basari_orani, 1),
        "ort_hata_px":        round(avg_hata, 2),
        "maks_hata_px":       round(maks_hata, 2),
        "ort_yerlesme_s":     round(ort_yerlesme, 3) if ort_yerlesme else None,
        "ort_overshoot_pct":  round(ort_overshoot, 1),
        "ort_stabilite_std":  round(ort_stabilite, 2),
    }

# ── Excel & JSON kayıt ────────────────────────────────────────────────────────
def save_excel(results, summary, path="test_sonuclari.xlsx"):
    if not HAS_EXCEL:
        return
    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "Ham Veriler"
    ws1.append(["Hedef No", "Ort Hata (px)", "Maks Hata (px)",
                "Kilitlendi", "Yerleşme (s)", "Overshoot (%)", "Stabilite Std (px)", "Frame Sayısı"])
    for r in results:
        ws1.append([r["hedef_no"], r["ort_hata_px"], r["maks_hata_px"],
                    "Evet" if r["kilitlendi"] else "Hayır",
                    r["yerlesme_s"], r["overshoot_pct"], r["stabilite_std"], r["toplam_frame"]])
    ws2 = wb.create_sheet("Özet")
    ws2.append(["Metrik", "Değer"])
    for k, v in summary.items():
        ws2.append([k, v])
    wb.save(path)
    print(f"\n💾 Excel kaydedildi: {path}")

def save_json(results, summary, path="test_sonuclari.json"):
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"ozet": summary, "ham_veriler": results}, f, ensure_ascii=False, indent=2)
    print(f"💾 JSON kaydedildi: {path}")

# ── Main ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    results = run_tests()
    summary = summarize(results)

    print("\n" + "="*50)
    print("📋 ÖZET SONUÇLAR")
    print("="*50)
    print(f"  Toplam hedef          : {summary.get('toplam_hedef')}")
    print(f"  Başarı oranı          : %{summary.get('basari_orani_pct')}")
    print(f"  Ort. merkezleme hatası: {summary.get('ort_hata_px')} px")
    print(f"  Maks. hata            : {summary.get('maks_hata_px')} px")
    print(f"  Ort. yerleşme süresi  : {summary.get('ort_yerlesme_s')} s")
    print(f"  Ort. overshoot        : %{summary.get('ort_overshoot_pct')}")
    print(f"  Ort. stabilite (std)  : ±{summary.get('ort_stabilite_std')} px")
    print("="*50)

    save_json(results, summary)
    save_excel(results, summary)
    