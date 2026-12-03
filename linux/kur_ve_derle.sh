#!/usr/bin/env bash
set -e

echo "=================================================="
echo "  AĞ DOSYA SİSTEMİ v2.0.0 - LINUX & PARDUS KURULUM"
echo "=================================================="

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "[1/5] Sistem kütüphaneleri indiriliyor (apt)..."
if command -v apt-get >/dev/null 2>&1; then
    sudo apt-get update
    sudo apt-get install -y python3 python3-pip python3-venv python3-pyqt6 \
        libxcb-cursor0 libegl1 libgl1 libxkbcommon-x11-0 dpkg-deb
else
    echo "UYARI: apt-get bulunamadı. Python3, PyQt6 ve PyInstaller manuel kurulmalıdır."
fi

echo "[2/5] Sanal ortam (venv) hazırlanıyor..."
python3 -m venv .venv --system-site-packages
source .venv/bin/activate
pip install --upgrade pip
pip install pyinstaller PyQt6

echo "[3/5] PyInstaller ile çalıştırılabilir dosya derleniyor..."
pyinstaller --noconfirm --onefile --windowed \
    --add-data "icon.png:." \
    --name "agdosyasistemi" \
    main_gui.py

echo "[4/5] .deb paketi oluşturuluyor (Pardus / Debian / Ubuntu)..."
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
Description: Yerel ağdaki bilgisayarlar arasında hızlı dosya ve klasör paylaşımı.
EOF

dpkg-deb --build "$PKG_DIR" "agdosyasistemi_2.0.0_${ARCH}.deb"

echo "[5/5] Sistem kurulumu yapılıyor..."
sudo dpkg -i "agdosyasistemi_2.0.0_${ARCH}.deb" || sudo apt-get install -f -y

echo ""
echo "✅ Kurulum tamamlandı! Uygulama menüsünden 'Ağ Dosya Sistemi'ni başlatabilirsiniz."
