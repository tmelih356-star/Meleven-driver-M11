<p align="center">
  <img src="desktop/web/icon-192.png" width="96" height="96" alt="Meleven driver (M11)" />
</p>

<h1 align="center">Meleven driver (M11)</h1>

<p align="center">
  <strong>Hepsi Bir Arada Windows Donanım Sürücü Merkezi, Oyun Araçları, Sistem Kontrolü &amp; Android Telefon Kumandası</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Windows-10%20%2F%2011-00E664?style=flat-square&logo=windows" alt="Windows" />
  <img src="https://img.shields.io/badge/Python-3.10%2B-00E664?style=flat-square&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/Android-APK%20Live%20Companion-00E664?style=flat-square&logo=android&logoColor=white" alt="Android APK" />
  <img src="https://img.shields.io/badge/Versiyon-v5.9-0b130f?style=flat-square" alt="Version" />
</p>

---

## Neler Yapabilir?

### Donanım & Çevre Birimleri
- **Otomatik Donanım Algılama:** PC'ye takılı fare, dokunmatik yüzey, klavye, kulaklık, mikrofon ve kameraları otomatik sınıflandırır.
- **Fare Stüdyosu & Seri Tıklama (F8):** DPI/hız, ivme, kaydırma, canlı yoklama hızı grafiği, makro motoru ve sol/sağ tuş basılı tutunca **Seri Tıklama (Rapid Fire)** (dokunmatik yüzeyden tamamen ayrılmış).
- **Klavye & Gerçek USB HID RGB:** Harici `%60` klavye (**Blic T60 / Hyrax HCK61**) canlı RAM-stream RGB kontrolü + fabrika sıfırlama + oyun tuş kilidi (Win / Alt+Tab / Alt+F4).
- **Monster Notebook Kontrolü:** Dahili laptop klavye RGB rengi/parlaklığı, EC Fan Modları (`Sessiz` / `Oto` / `Oyun` / `Turbo`), güç profili, `60Hz / 144Hz` geçişi ve canlı NVIDIA GPU sıcaklık/RPM takibi.
- **Bağımsız Sol/Sağ Kulaklık Ses & Kamera Stüdyosu:** Hoparlör + mikrofon birleşik kontrol, Bluetooth kulaklıklarda bile bağımsız Sol/Sağ kanal dengesi, canlı kamera filtresi & fotoğraf çekimi.

### Sistem, Oyun & Medya Merkezi
- **🎮 Ortak Oto Maç Kabul (LoL & CS2):**
  - **League of Legends:** Resmi yerel Client (LCU) üzerinden maç bulunca sessizce kabul eder (Vanguard uyumlu).
  - **Counter-Strike 2:** Yalnızca menüde ve imleç görünürken yeşil **Kabul Et** butonunu ekran üzerinden algılar (belleğe dokunmaz, VAC güvenli).
- **⏱ Pro Zamanlayıcı & Kronometre (10 Saate Kadar):** Şifreli + telefondan biyometrik iptalli Ekran Kilidi sayacı, kronometre (tur kayıtlı) ve alarm sayacı.
- **🔍 Anında Uygulama Arama & Kapatma:** Bilgisayardaki tüm uygulamaları (Win32, Store, Steam) ilk harften anında bulup açma, açık pencereleri kapatma ve Günlük/Haftalık/Aylık ekran süresi takibi.
- **🎵 Yüzen Spotify Kontrolcüsü:** Köşelere manyetik yapışan, boyutlandırılabilir ve kilitlenebilir mini Spotify kontrolü.
- **🎬 Sosyal Medya & 📧 Maillerim Özel Kutusu:** Google OAuth 2.0 veya IMAP ile özel gelen kutusu, takip edilen YouTube kanalları (arama + **★ Favori** sistemi + favori videolar en üstte) ve dizi fragman takibi.
- **🌐 Offline Çalışır:** Yerel sunucu mimarisi sayesinde internet yokken de tüm donanım, sistem araçları ve aynı Wi-Fi'daki telefon kumandası sorunsuz çalışır.

### 📱 Android Mobil Uygulama (`Meleven-M11.apk`)
- Kendi **Hilal + M11** ikonuyla tam ekran gerçek Android uygulaması (`android/`).
- **Tek Tık Wi-Fi Otomatik Tarama:** İlk açılışta bilgisayarını Wi-Fi ağında otomatik bulur.
- **Canlı Kabuk Mimarisi:** PC'de eklenen yeni özellikler **APK'yı yeniden kurmana gerek kalmadan** anında telefon uygulamasına yansır.
- PC'deki **Telefon Kontrol Merkezi** üzerinden mobildeki alt sekmelerin sırası ve tüm modüller açılıp kapatılabilir.

---

## Kurulum & Çalıştırma

### PC (Windows 10 / 11)
1. **Python 3.10+** kurulu olduğundan emin ol (ekstra `pip` paketi gerekmez — saf Python standart kütüphanesi + native Win32 API!).
2. Projeyi indir ve klasördeki **`MelevenDriver-Admin.vbs`** (veya `run-m11-driver.bat`) dosyasına çift tıkla.
3. İlk açılışta **⚙️ Ayarlar → Kilit Şifresi** bölümünden kendi ekran kilidi şifreni belirleyebilirsin *(varsayılan başlangıç şifresi: `1234`)*.

### Android Telefon (`.apk`)
1. Bu GitHub reposunun sağ tarafındaki **Releases → `Meleven-M11.apk`** dosyasını telefonuna indir ve kur.
2. Telefon ve PC aynı Wi-Fi ağındayken uygulamayı aç ve **"PC'yi Wi-Fi'da Otomatik Bul"** butonuna dokun!

> **Not:** Tüm kişisel verilerin (Google OAuth oturumu, mail ayarları, favori kanallar, kilit şifresi) yalnızca senin bilgisayarında `%AppData%\M11.driver\` altında saklanır; proje klasörüne veya GitHub'a asla yazılmaz.
