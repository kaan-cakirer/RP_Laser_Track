# LaseTrackCM5

Raspberry Pi CM5 üzerinde çalışan, YOLOv8 tabanlı gerçek zamanlı nesne takip ve lazer hedefleme sistemi. Hedef sınıfına göre lazer aktif/pasif kararı verir; P-kontrol algoritmasıyla pan-tilt servo mekanizmasını yönlendirir.

> ⚠️ **Proje tamamlanma aşamasındadır.** Bazı modüller hâlâ geliştirme sürecindedir.

---

## Donanım

| Bileşen | Detay |
|---|---|
| Ana bilgisayar | Raspberry Pi CM5 – 4 GB RAM, 32 GB eMMC |
| Kamera | Raspberry Pi Camera Module 1.3 (CSI) |
| Mikrodenetleyici | Arduino Uno |
| Servo (Pan) | Pin 8 – 45°–135° arası |
| Servo (Tilt) | Pin 9 – 60°–180° arası |
| Lazer | Pin 10 (dijital çıkış) |
| Seri bağlantı | `/dev/ttyUSB0` – 115200 baud |

---

## Sınıf Haritası

| Class ID | Nesne | Karar |
|---|---|---|
| 0 | Tenis Topu | **DÜŞMAN** → Lazer AÇIK 🔴 |
| 1 | Kutu Kola *(henüz kesinleşmedi)* | **DOST** → Lazer KAPALI 🟢 |

---

## Proje Yapısı

```
LaseTrackCM5/
├── main.py                  # Ana döngü, Flask yayını, Arduino iletişimi
├── src/
│   ├── camera.py            # picamera2 ile kare okuma
│   ├── detection.py         # YOLOv8 NCNN inference, sınıf kararı
│   └── output.py            # Arduino'ya seri veri gönderme
├── arduino_kismi/
│   └── arduino_kismi.ino    # P-kontrol + servo + lazer (Arduino tarafı)
└── YOLOv8_Egitim/
    └── nncn/
        └── best_ncnn_model/ # .param + .bin model dosyaları
```

---

## Kurulum

### Raspberry Pi (CM5)

```bash
pip install ultralytics picamera2 opencv-python pyserial flask
```

NCNN modelini aşağıdaki dizine yerleştir:

```
YOLOv8_Egitim/nncn/best_ncnn_model/
```

### Arduino

`arduino_kismi.ino` dosyasını Arduino IDE ile Uno'ya yükle.  
Gerekli kütüphane: `Servo.h` (IDE ile birlikte gelir).

---

## Çalıştırma

```bash
python main.py
```

Sistem ayağa kalktıktan sonra canlı görüntüye tarayıcıdan erişilebilir:

```
http://<raspberry_pi_ip>:5000
```

---

## Sistem Akışı

```
Kamera → detection.py (YOLOv8 NCNN)
              ↓
         class_id + merkez koordinat
              ↓
         main.py → P-kontrol kararı
              ↓
    ┌─────────┴──────────┐
    │                    │
output.py            Arduino
(serial koordinat)   (servo hareket + lazer)
```

---

## P-Kontrol Parametreleri (Arduino)

| Parametre | Değer | Açıklama |
|---|---|---|
| `Kp_x`, `Kp_y` | `0.04` | Orantısal kazanç (deneysel) |
| `DEAD_ZONE_PX` | `20 px` | Bu aralıkta hata sıfırlanır |
| `LOCK_THRESHOLD_PX` | `25 px` | Kilitlenme mesafesi |
| `OFFSET_X` | `50 px` | Nişan noktasının görüntü merkezinden yatay kayması (+ sağa) |
| `OFFSET_Y` | `-40 px` | Nişan noktasının görüntü merkezinden dikey kayması (+ aşağı) |

### Lazer – Kamera Hizalama (OFFSET)

Lazer kameranın optik ekseninde değil, onun yanında/üstünde durduğu için hedef görüntü merkezindeyken lazer hedefin biraz dışına düşer. Sistem hedefi tam merkeze değil `(320 + OFFSET_X, 240 + OFFSET_Y)` noktasına getirir.

- Lazer hedefin **üstüne** vuruyorsa → `OFFSET_Y`'yi **negatif** yönde artır (örn. `-20`, `-40`)
- Lazer hedefin **altına** vuruyorsa → `OFFSET_Y`'yi **pozitif** yap
- Lazer hedefin **sağına** vuruyorsa → `OFFSET_X`'i **azalt**, soluna vuruyorsa **artır**

> ⚠️ `OFFSET_X` / `OFFSET_Y` hem `arduino_kismi.ino` hem `main.py` içinde **aynı değerde** olmalıdır (biri servo hedefini, diğeri kilitlenme/lazer kararını belirler).
> Paralaks nedeniyle sabit offset yalnızca kalibre edildiği mesafede tam doğrudur; sistemi kullanacağın tipik mesafede ayarla.

Kontrol hesabı Arduino tarafında yapılır. Pi sadece ham piksel koordinatını (`target_x,target_y`) seri port üzerinden gönderir.

---

## Seri Protokol (Pi → Arduino)

| Mesaj | Açıklama |
|---|---|
| `"320,240\n"` | Hedef piksel koordinatı |
| `"LASER_ON\n"` | Lazeri aç |
| `"LASER_OFF\n"` | Lazeri kapat |

---

## Ana Döngü Parametreleri (main.py)

| Parametre | Değer | Açıklama |
|---|---|---|
| `DETECTION_CONFIRM` | `2` | Kaç frame sonra kilitlenme onaylanır |
| `LOSS_LIMIT` | `15` | Hedef kaç frame görünmezse kayıp sayılır |
| `ANGLE_THRESHOLD` | `2°` | Gereksiz servo titremesini önler |

---

## Lazer Mantığı

- Hedef **kilitlendi** (`locked=True`) **ve** sınıf `DÜŞMAN` → `LASER_ON`
- Hedef **dost** veya **kilitli değil** → `LASER_OFF`
- Hedef **kaybedildi** → `LASER_OFF`, servolar son pozisyonda bekler

---

## Bilinen Sorunlar / Geliştirme Notları

- [ ] Dost sınıfı (Class 1) henüz kesinleşmemiş — Kutu Kola adayı
- [ ] Model yolu `detection.py` içinde hardcoded, yapılandırılabilir hale getirilebilir
- [ ] IP adresi `main.py` içinde sabit (`192.168.1.34`), otomatik algılanabilir
