#include <Servo.h>

Servo servoX;  // Pan  (yatay)
Servo servoY;  // Tilt (dikey)

const int LASER_PIN = 10;

const float Kp_x = 0.04;
const float Kp_y = 0.04;

const int OFFSET_X = 50;   // bunu ayarla (+/-)
const int OFFSET_Y = -40;  // bunu ayarla (+/-)

const int DEAD_ZONE_PX      = 20;
const int LOCK_THRESHOLD_PX = 25;

const int PAN_MIN  = 45,  PAN_MAX  = 135;
const int TILT_MIN = 60,  TILT_MAX = 180;  // ← güncellendi

const int FRAME_W = 640;
const int FRAME_H = 480;

float currentPan  = 90.0;
float currentTilt = 90.0;

String gelenVeri = "";

float clamp(float val, float lo, float hi) {
  return max(lo, min(hi, val));
}

void setup() {
  Serial.begin(115200);
  pinMode(LASER_PIN, OUTPUT);
  digitalWrite(LASER_PIN, LOW);  // Başlangıçta kapalı

  servoX.attach(8);
  servoY.attach(9);
  servoX.write(90);
  servoY.write(90);
  
  // Arduino hazır sinyali
  delay(100);
  Serial.println("READY");
}

void loop() {
  if (!Serial.available()) return;

  gelenVeri = Serial.readStringUntil('\n');
  gelenVeri.trim();

  if (gelenVeri == "LASER_ON") {
    digitalWrite(LASER_PIN, HIGH);
    return;
  }
  if (gelenVeri == "LASER_OFF") {
    digitalWrite(LASER_PIN, LOW);
    return;
  }
  if (gelenVeri == "RESET") {
    digitalWrite(LASER_PIN, LOW);
    currentPan  = 90.0;
    currentTilt = 90.0;
    servoX.write(90);
    servoY.write(90);
    return;
  }

  int commaIndex = gelenVeri.indexOf(',');
  if (commaIndex == -1) return;

  int target_x = gelenVeri.substring(0, commaIndex).toInt();
  int target_y = gelenVeri.substring(commaIndex + 1).toInt();

  float cx = FRAME_W / 2.0 + OFFSET_X;
  float cy = FRAME_H / 2.0 + OFFSET_Y;

  float error_x = target_x - cx;
  float error_y = target_y - cy;

  if (abs(error_x) < DEAD_ZONE_PX) error_x = 0.0;
  if (abs(error_y) < DEAD_ZONE_PX) error_y = 0.0;

  currentPan  = clamp(currentPan  - Kp_x * error_x, PAN_MIN,  PAN_MAX);
  currentTilt = clamp(currentTilt + Kp_y * error_y, TILT_MIN, TILT_MAX);

  servoX.write((int)currentPan);
  servoY.write((int)currentTilt);
}