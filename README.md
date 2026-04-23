# 🎯 Görüntü İşleme Tabanlı Hassas Lazer Kontrolü ve Hedef Algılama Sistemi

Raspberry Pi CM5 üzerinde çalışan, NCNN formatında YOLOv8 modeli kullanan gerçek zamanlı nesne takip ve servo kontrol sistemi.

## 📁 Proje Yapısı

```
goruntu_deneme/
├── main.py                          # Ana döngü
├── requirements.txt                 # Bağımlılıklar
├── tenis_topu_model.pt              # YOLOv8 orijinal model
├── tenis_topu_model_ncnn_model/     # NCNN'e dönüştürülmüş model (RP'de kullanılan)
│   ├── model.ncnn.bin
│   ├── model.ncnn.param
│   ├── model_ncnn.py
│   └── metadata.yaml
├── src/
│   ├── camera.py                    # Kamera başlatma ve frame alma
│   ├── detection.py                 # YOLO ile nesne tespiti
│   ├── decision.py                  # Servo açı hesaplama
│   └── output.py                    # Arduino'ya seri iletişim
└── arduino_kismi/
    └── arduino_kismi.ino            # Servo kontrol kodu
```

## ⚙️ Sistem Mimarisi

```
Kamera → detection.py (YOLO NCNN) → decision.py (açı hesabı) → output.py → Arduino → Servo
```

**Pipeline:**
1. Kameradan frame alınır
2. Frame 320x320'ye küçültülüp NCNN modeline verilir
3. Tespit varsa merkez koordinatı hesaplanır
4. `decide()` ile piksel konumu servo açısına dönüştürülür
5. Arduino'ya `"x_aci,y_aci\n"` formatında seri port üzerinden gönderilir
6. 3 üst üste tespit sonrası servo hareket eder, 3 kayıp sonrası nötre döner

## 🔧 Kurulum

### Gereksinimler

- Raspberry Pi CM5 (4GB RAM)
- Raspberry Pi Kamera Modülü 1.3
- Arduino (servo kontrolü için)

### Bağımlılıkları Kur

```bash
cd goruntu_deneme
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Arduino Bağlantısı

`main.py` içinde seri port adresini kendi cihazına göre güncelle:

```python
# Linux/RP için genellikle:
arduino = serial.Serial('/dev/ttyUSB0', 9600, timeout=1)
# veya:
arduino = serial.Serial('/dev/ttyACM0', 9600, timeout=1)
```

### Kamera Ayarı

`camera.py` içinde `VideoCapture` indeksini kontrol et:

```python
cap = cv2.VideoCapture(0)  # RP Kamera Modülü için 0 dene
```

## 🚀 Çalıştırma

```bash
source .venv/bin/activate
python main.py
```

Çıkmak için kamera penceresinde `q` tuşuna bas.

## 📐 Servo Açı Aralıkları

| Eksen | Min | Max | Merkez (ölü bölge) |
|-------|-----|-----|---------------------|
| X     | 45° | 135°| ±frame_width/20     |
| Y     | 60° | 120°| ±frame_height/20    |

Hedef ölü bölgedeyse servo hareket etmez, gereksiz titreşim önlenir.

## 📦 requirements.txt

```
ultralytics
opencv-python
pyserial
```

> ⚠️ `serial` değil, `pyserial` kurulmalıdır.

## 🔍 Notlar

- Model NCNN formatında çalışır, `.pt` dosyası yedek olarak tutulur
- Tespit güven eşiği: `conf=0.45`
- Açı değişim eşiği: `5°` (küçük değişiklikler Arduino'ya gönderilmez)
- Arduino bağlı değilse sistem kamera görüntüsünü göstermeye devam eder