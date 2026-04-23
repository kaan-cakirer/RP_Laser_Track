#include <Servo.h>

Servo servoX;
Servo servoY;

String gelenVeri = "";

void setup() {
  Serial.begin(9600);
  servoX.attach(8);   // X ekseni servo pin
  servoY.attach(9);   // Y ekseni servo pin
  servoX.write(90);   // Başlangıç nötr
  servoY.write(90);
}

void loop() {

  if (Serial.available()) {

    gelenVeri = Serial.readStringUntil('\n');  // "90,45" gibi gelir

    int commaIndex = gelenVeri.indexOf(',');   // virgülün yerini bul

    if (commaIndex != -1) {                   // virgül varsa parse et
      int aciX = gelenVeri.substring(0, commaIndex).toInt();
      int aciY = gelenVeri.substring(commaIndex + 1).toInt();

      if (aciX >= 0 && aciX <= 180) servoX.write(aciX);
      if (aciY >= 0 && aciY <= 180) servoY.write(aciY);
    }
  }
}