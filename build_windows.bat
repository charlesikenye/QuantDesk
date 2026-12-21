@echo off
setlocal
echo === QuantDesk Windows One-Command Build (.exe + WiX MSI) ===

echo 1. Building React frontend...
pushd frontend
call npm install
call npm run build
popd

echo 2. Installing backend dependencies and PyInstaller...
python -m pip install -r backend\requirements.txt pyinstaller

echo 3. Building standalone QuantDesk.exe via QuantDesk.spec (windowless, bundled assets + tzdata)...
pyinstaller --noconfirm --clean QuantDesk.spec

echo 4. Building QuantDesk.msi via WiX Toolset v4 (C:\Program Files\QuantDesk + silent auto-launch)...
wix extension add WixToolset.UI.wixext
pushd installer
wix build QuantDesk.wxs -ext WixToolset.UI.wixext -arch x64 -o QuantDesk.msi
popd

echo Done!
echo   Standalone EXE: dist\QuantDesk.exe
echo   MSI Installer : installer\QuantDesk.msi
endlocal
