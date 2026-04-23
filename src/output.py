import serial

def execute(action_x, action_y, arduino):
    """
    Bu fonksiyon, hesaplanan açıyı Arduino'ya güvenli bir şekilde gönderir.
    """
    
    # 1. Kontrol: Eğer top tespit edilemediyse action 'None' gelecektir.
    if action_x is None or action_y is None:
        return

    try:
        # 2. Tam Sayıya Çevirme: Servo sadece tam sayı (integer) açılarla çalışır.
        # Örneğin 90.56 dereceyi 90 dereceye yuvarlıyoruz.
        angle_to_send_x = int(action_x)
        angle_to_send_y = int(action_y)

        # 3. Paketleme: Sayıyı metne çevirip sonuna '\n' (yeni satır) ekliyoruz.
        # Arduino 'readStringUntil('\n')' komutuyla bu sayede verinin bittiğini anlar.
        message = f"{angle_to_send_x},{angle_to_send_y}\n"

        # 4. Gönderme: Metni byte formatına çevirip (encode) gönderiyoruz.
        arduino.write(message.encode('utf-8'))
        
        # Debug: Nereye ne gönderdiğimizi terminalde görelim
        print(f"📡 Gönderilen Açı X: {angle_to_send_x} Gönderilen Açı Y: {angle_to_send_y}")

    except Exception as e:
        print(f"❌ Veri gönderilirken hata oluştu: {e}")