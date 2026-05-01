#include <Servo.h>

Servo servoX;   // Pan  (yatay)
Servo servoY;   // Tilt (dikey)

const int LASER_PIN = 10;   // LED veya lazer röle pini

String gelenVeri = "";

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
  if (Serial.available()) {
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

    // Servo acisi: "90,75" formatı
    int commaIndex = gelenVeri.indexOf(',');
    if (commaIndex != -1) {
      int aciX = gelenVeri.substring(0, commaIndex).toInt();
      int aciY = gelenVeri.substring(commaIndex + 1).toInt();

      if (aciX >= 0 && aciX <= 180) servoX.write(aciX);
      if (aciY >= 0 && aciY <= 180) servoY.write(aciY);
    }
  }
}
