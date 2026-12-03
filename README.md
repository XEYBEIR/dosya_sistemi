<div align="center">

<img src="windows/icon.png" alt="Ağ Dosya Sistemi Logo" width="120" />

# 🌐 AĞ DOSYA SİSTEMİ `v2.0.0`

### ⚡ Yerel Ağda Işık Hızında, Güvenli ve Çapraz Platform Dosya & Klasör Paylaşımı

[![Sürüm](https://img.shields.io/badge/S%C3%BCr%C3%BCm-v2.0.0-0984e3?style=for-the-badge&logo=github)](https://github.com)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![PyQt6](https://img.shields.io/badge/Aray%C3%BCz-PyQt6-41CD52?style=for-the-badge&logo=qt&logoColor=white)](https://www.riverbankcomputing.com/software/pyqt/)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20%7C%20Pardus-00cec9?style=for-the-badge)](https://www.pardus.org.tr/)

---

**LAN / Wi-Fi üzerinden kurulumsuz veya tek tıkla kurulabilen, klasör destekli, kaldığı yerden devam eden akıllı transfer motoru!**

</div>

---

## 🗂️ Klasör Mimarisi

```text
📦 v2.0.0 - Ağ Dosya Sistemi
 ┣ 📂 windows/                  🪟 Windows kaynak kodları, logo & Inno Setup derleyicisi
 ┃  ┣ 📜 main_gui.py            🎨 Ana arayüz & GitHub güncelleme sistemi
 ┃  ┣ 📜 network_manager.py     ⚡ Ağ keşif, toplu aktarım, zip & resume motoru
 ┃  ┣ 🖼️ icon.ico / icon.png    💎 Uygulama logosu
 ┃  ┣ 📜 setup.iss              📦 Inno Setup kurulum sihirbazı betiği
 ┃  ┗ ⚙️ build_windows.bat      🔨 Tek tıkla EXE + Inno Setup derleme betiği
 ┃
 ┣ 📂 linux/                    🐧 Linux & Pardus kaynak kodları & otomatik kurulum
 ┃  ┣ 📜 main_gui.py            🎨 Ana arayüz
 ┃  ┣ 📜 network_manager.py     ⚡ Ağ motoru
 ┃  ┣ 🖼️ icon.png               💎 Masaüstü simgesi
 ┃  ┣ 📜 requirements.txt       📋 Python bağımlılıkları
 ┃  ┗ 🚀 kur_ve_derle.sh        🛠️ Kütüphane kur + derle + .deb paketle + yükle
 ┃
 ┣ 📂 githup/                   🐙 GitHub Releases & Otomatik Derleme Altyapısı
 ┃  ┣ 📂 .github/workflows/     🤖 Windows & Linux otomatik release iş akışı
 ┃  ┣ 📜 version.json           🏷️ Sürüm bilgisi şablonu
 ┃  ┗ 📖 GITHUB_REHBERI.md      📘 Yayınlama & güncelleme rehberi
 ┃
 ┗ 📖 README.md                 ✨ Şu an okuduğunuz renkli dokümantasyon
```

---

## ✨ Öne Çıkan Özellikler

| Özellik | Açıklama |
| :--- | :--- |
| 🔍 **Otomatik Cihaz Keşfi** | Aynı ağdaki tüm cihazları UDP yayını ile anında listeler. |
| 📁 **Sürükle-Bırak Havuzu & Klasör** | Dosya ve klasörleri alana sürükleyip biriktirin, **🚀 DOSYA GÖNDER** ile tek seferde yollayın! Klasörler otomatik sıkıştırılıp karşıda açılır. |
| 📦 **Toplu Onay (Batch Approval)** | Çoklu dosya/klasör gönderimlerinde her öğe için ayrı pencere yerine tek bir toplu onay penceresi açılır. |
| 🔄 **Kaldığı Yerden Devam (Resume)** | Bağlantı kopsa bile `.part` dosyaları korunur; tekrar gönderimde kaldığı bayttan devam eder. |
| 📝 **Çakışma Yönetimi** | Aynı isimde dosya varsa *Yeniden Adlandır (`dosya (1).ext`)*, *Üzerine Yaz* veya *Atla* seçenekleri sunar. |
| ⭐ **Güvenilen Cihazlar** | Cihaz listesinde **sağ tık** ile cihazı güvenilir işaretleyin; gelen dosyalar onay sormadan otomatik kabul edilsin. |
| 💻 **Özel Cihaz Adı** | Ayarlardan ağda görünecek takma adınızı dilediğiniz gibi özelleştirin. |
| 🔔 **GitHub Güncelleme Bildirimi** | Yeni sürüm çıktığında Ayarlar butonunun üzerinde `v2.0.0 → v2.1.0` bildirimi görünür (**İndir** / **3 Gün Ertele**). Ayarlardan her zaman manuel denetlenebilir. |

---

## 🪟 Windows Kurulum & Derleme

### 🔹 Kaynak Koddan Çalıştırma
```powershell
cd windows
pip install PyQt6
python main_gui.py
```

### 🔹 Inno Setup ile Kurulum (.exe) Oluşturma
1. Sisteminizde [Inno Setup 6](https://jrsoftware.org/isinfo.php) kurulu olduğundan emin olun.
2. `windows\build_windows.bat` dosyasına çift tıklayın.
3. Betik önce `PyInstaller` ile `AgDosyaSistemi.exe` dosyasını derler, ardından `setup.iss` üzerinden **`windows\installer_output\AgDosyaSistemi_Kurulum_v2.0.0.exe`** kurulum sihirbazını üretir!

---

## 🐧 Linux & Pardus Kurulum & Derleme

Pardus, Debian veya Ubuntu üzerinde tek komutla tüm kütüphaneleri indirip uygulamayı derleyebilir ve `.deb` paketi olarak sisteme kurabilirsiniz:

```bash
git clone https://github.com/XEYBEIR/dosya_sistemi.git && cd dosya_sistemi/linux && chmod +x kur_ve_derle.sh && ./kur_ve_derle.sh
```

> [!TIP]
> `kur_ve_derle.sh` betiği; `python3-pyqt6`, Qt6 sistem kütüphaneleri ve `pyinstaller` kurulumunu otomatik yapar, çalıştırılabilir dosyayı derler, `.deb` paketini oluşturur ve `dpkg -i` ile sistem uygulama menüsüne ekler!

---

## 🐙 GitHub Güncelleme Sistemi Nasıl Çalışır?

1. Uygulama açıldığında Arka Planda GitHub Releases API kontrol edilir.
2. Yeni bir sürüm (`tag_name`) varsa sol paneldeki **⚙️ AYARLAR** butonunun üzerinde bildirim kartı açılır:
   - **İndir:** Doğrudan yeni sürümün GitHub Release sayfasını açar.
   - **Ertele:** Bildirimi **3 gün** boyunca gizler; süre dolunca tekrar hatırlatır.
3. Bildirimi ertelemiş olsanız bile **⚙️ AYARLAR > GitHub Güncelleme Kontrolü** bölümünden istediğiniz an güncel sürüm kontrolü yapabilirsiniz.

---

<div align="center">

**💎 Ağ Dosya Sistemi `v2.0.0`** — *Hızlı, Modern ve Kurulum Dostu Yerel Ağ Transfer Çözümü*

</div>
