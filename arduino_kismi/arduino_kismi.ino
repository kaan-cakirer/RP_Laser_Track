#include <Servo.h>

Servo servoX;  // Pan  (yatay)
Servo servoY;  // Tilt (dikey)

const int LASER_PIN = 10;

// ── P Kontrol Parametreleri ───────────────────────────────────────────────────
const float Kp_x = 0.04;
const float Kp_y = 0.04;

const int DEAD_ZONE_PX      = 20;
const int LOCK_THRESHOLD_PX = 25;

const int PAN_MIN  = 45,  PAN_MAX  = 135;
const int TILT_MIN = 60,  TILT_MAX = 120;

const int FRAME_W = 640;
const int FRAME_H = 480;

// ── Durum ─────────────────────────────────────────────────────────────────────
float currentPan  = 90.0;
float currentTilt = 90.0;

String gelenVeri = "";

// ── Yardımcı ──────────────────────────────────────────────────────────────────
float clamp(float val, float lo, float hi) {
  return max(lo, min(hi, val));
}

void setup() {
  Serial.begin(115200);
  pinMode(LASER_PIN, OUTPUT);
  digitalWrite(LASER_PIN, LOW);

  servoX.attach(8);
  servoY.attach(9);
  servoX.write(90);
  servoY.write(90);
}

void loop() {
  if (!Serial.available()) return;

  gelenVeri = Serial.readStringUntil('\n');
  gelenVeri.trim();

  // Lazer komutları
  if (gelenVeri == "LASER_ON") {
    digitalWrite(LASER_PIN, HIGH);
    return;
  }
  if (gelenVeri == "LASER_OFF") {
    digitalWrite(LASER_PIN, LOW);
    return;
  }

  // Pi'den gelen format: "target_x,target_y"  örn: "320,240"
  int commaIndex = gelenVeri.indexOf(',');
  if (commaIndex == -1) return;

  int target_x = gelenVeri.substring(0, commaIndex).toInt();
  int target_y = gelenVeri.substring(commaIndex + 1).toInt();

  // ── P Kontrol ──────────────────────────────────────────────────────────────
  float cx = FRAME_W / 2.0;
  float cy = FRAME_H / 2.0;

  float error_x = target_x - cx;
  float error_y = target_y - cy;

  if (abs(error_x) < DEAD_ZONE_PX) error_x = 0.0;
  if (abs(error_y) < DEAD_ZONE_PX) error_y = 0.0;

  currentPan  = clamp(currentPan  - Kp_x * error_x, PAN_MIN,  PAN_MAX);
  currentTilt = clamp(currentTilt + Kp_y * error_y, TILT_MIN, TILT_MAX);

  servoX.write((int)currentPan);
  servoY.write((int)currentTilt);
}
