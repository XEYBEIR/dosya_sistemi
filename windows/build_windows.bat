@echo off
pushd "%~dp0"
echo ============================================
echo   AG DOSYA SISTEMI v2.0.0 - WINDOWS DERLEME
echo ============================================
echo.

echo [1/3] Gerekli Python paketleri kontrol ediliyor...
python -m pip install --upgrade pip pyinstaller PyQt6

echo.
echo [2/3] PyInstaller ile EXE derleniyor...
python -m PyInstaller --noconfirm --onefile --windowed --icon=icon.ico --add-data "icon.png;." --name "AgDosyaSistemi" main_gui.py
if %errorlevel% neq 0 (
    echo HATA: PyInstaller derlemesi basarisiz oldu!
    pause
    exit /b 1
)

echo.
echo [3/3] Inno Setup ile Kurulum Sihirbazi hazirlaniyor...
set "ISCC_PATH="
where iscc >nul 2>&1 && set "ISCC_PATH=iscc"
if not defined ISCC_PATH if exist "C:\Program Files (x86)\Inno Setup 7\ISCC.exe" set "ISCC_PATH=C:\Program Files (x86)\Inno Setup 7\ISCC.exe"
if not defined ISCC_PATH if exist "C:\Program Files\Inno Setup 7\ISCC.exe" set "ISCC_PATH=C:\Program Files\Inno Setup 7\ISCC.exe"
if not defined ISCC_PATH if exist "%LOCALAPPDATA%\Programs\Inno Setup 7\ISCC.exe" set "ISCC_PATH=%LOCALAPPDATA%\Programs\Inno Setup 7\ISCC.exe"
if not defined ISCC_PATH if exist "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" set "ISCC_PATH=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
if not defined ISCC_PATH if exist "C:\Program Files\Inno Setup 6\ISCC.exe" set "ISCC_PATH=C:\Program Files\Inno Setup 6\ISCC.exe"

if defined ISCC_PATH (
    "%ISCC_PATH%" setup.iss
    echo.
    echo BASARILI! Kurulum dosyasi: installer_output\AgDosyaSistemi_Kurulum_v2.0.0.exe
) else (
    echo UYARI: Inno Setup 7 / 6 (ISCC.exe) bulunamadi.
    echo EXE dosyasi hazir: dist\AgDosyaSistemi.exe
)

popd
pause
