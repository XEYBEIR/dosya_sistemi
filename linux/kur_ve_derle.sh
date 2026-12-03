#!/usr/bin/env bash
set -e

echo "=================================================="
echo "  AG DOSYA SISTEMI v2.0.0 - LINUX & PARDUS KURULUM"
echo "=================================================="

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if [ "$(id -u)" -eq 0 ]; then
    SUDO=""
else
    if command -v sudo >/dev/null 2>&1; then
        SUDO="sudo"
    else
        echo "HATA: Yonetici yetkisi (root veya sudo) gerekli!"
        exit 1
    fi
fi

echo "[1/5] Sistem kutuphaneleri kontrol ediliyor..."
if command -v apt-get >/dev/null 2>&1; then
    $SUDO apt-get update

    # Temel Python ve derleme paketleri
    $SUDO apt-get install -y python3 python3-pip python3-venv binutils dpkg

    # PyQt6 ve Qt6 calisma zamani kutuphaneleri (Pardus / Debian / Ubuntu uyumlu)
    for pkg in python3-pyqt6 libxcb-cursor0 libegl1 libgl1 libxkbcommon-x11-0; do
        if apt-cache show "$pkg" >/dev/null 2>&1; then
            $SUDO apt-get install -y "$pkg" || true
        fi
    done
else
    echo "UYARI: apt-get bulunamadi. Python3, PyQt6 ve PyInstaller manuel kurulmalidir."
fi

# Python3 kontrolu
if ! command -v python3 >/dev/null 2>&1; then
    echo "HATA: python3 kurulu degil!"
    exit 1
fi

echo "[2/5] Sanal ortam (venv) hazirlaniyor..."
rm -rf .venv
python3 -m venv .venv --system-site-packages
# shellcheck disable=SC1091
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install pyinstaller PyQt6

# PyQt6 ve PyInstaller dogrulamasi
python3 -c "import PyQt6; print('PyQt6 OK')"
python3 -m PyInstaller --version

echo "[3/5] PyInstaller ile calistirilabilir dosya derleniyor..."
python3 -m PyInstaller --noconfirm --onefile --windowed \
    --add-data "icon.png:." \
    --name "agdosyasistemi" \
    main_gui.py

if [ ! -f "dist/agdosyasistemi" ]; then
    echo "HATA: Derleme dosyasi (dist/agdosyasistemi) olusturulamadi!"
    exit 1
fi

echo "[4/5] Kurulum paketi hazirlaniyor (Pardus / Debian / Ubuntu)..."
if command -v dpkg-deb >/dev/null 2>&1; then
    PKG_DIR="pkg_deb"
    rm -rf "$PKG_DIR"
    mkdir -p "$PKG_DIR/DEBIAN"
    mkdir -p "$PKG_DIR/usr/local/bin"
    mkdir -p "$PKG_DIR/usr/share/applications"
    mkdir -p "$PKG_DIR/usr/share/icons/hicolor/256x256/apps"

    cp "dist/agdosyasistemi" "$PKG_DIR/usr/local/bin/agdosyasistemi"
    chmod 755 "$PKG_DIR/usr/local/bin/agdosyasistemi"
    cp "icon.png" "$PKG_DIR/usr/share/icons/hicolor/256x256/apps/agdosyasistemi.png"

    cat > "$PKG_DIR/usr/share/applications/agdosyasistemi.desktop" << 'EOF'
[Desktop Entry]
Name=Ağ Dosya Sistemi
Comment=Yerel Ağda Hızlı Dosya ve Klasör Paylaşımı
Exec=/usr/local/bin/agdosyasistemi
Icon=agdosyasistemi
Terminal=false
Type=Application
Categories=Network;FileTransfer;Utility;
EOF

    ARCH=$(dpkg --print-architecture 2>/dev/null || echo "amd64")
    cat > "$PKG_DIR/DEBIAN/control" << EOF
Package: agdosyasistemi
Version: 2.0.0
Section: net
Priority: optional
Architecture: $ARCH
Maintainer: Ag Dosya Sistemi
Description: Yerel agdaki bilgisayarlar arasinda hizli dosya ve klasor paylasimi.
EOF

    dpkg-deb --build "$PKG_DIR" "agdosyasistemi_2.0.0_${ARCH}.deb"

    echo "[5/5] .deb paketi sisteme kuruluyor..."
    $SUDO dpkg -i "agdosyasistemi_2.0.0_${ARCH}.deb" || $SUDO apt-get install -f -y
else
    echo "[5/5] dpkg-deb bulunamadi, dogrudan sisteme kopyalaniyor..."
    $SUDO cp "dist/agdosyasistemi" /usr/local/bin/agdosyasistemi
    $SUDO chmod 755 /usr/local/bin/agdosyasistemi
    $SUDO mkdir -p /usr/share/icons/hicolor/256x256/apps /usr/share/applications
    $SUDO cp "icon.png" /usr/share/icons/hicolor/256x256/apps/agdosyasistemi.png
    $SUDO bash -c 'cat > /usr/share/applications/agdosyasistemi.desktop << "EOF"
[Desktop Entry]
Name=Ağ Dosya Sistemi
Comment=Yerel Ağda Hızlı Dosya ve Klasör Paylaşımı
Exec=/usr/local/bin/agdosyasistemi
Icon=agdosyasistemi
Terminal=false
Type=Application
Categories=Network;FileTransfer;Utility;
EOF'
fi

echo ""
echo "Kurulum tamamlandi! Uygulama menusunden 'Ag Dosya Sistemi'ni baslatabilirsiniz."
