@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === Cai thu vien ===
python -m pip install --upgrade pyinstaller pywin32 originpro numpy pandas matplotlib openpyxl tkinterdnd2 pywebview || goto loi
echo === Dong goi (chi chua Python + thu vien, ma nguon de ben ngoai) ===
python -m PyInstaller --noconfirm --clean --onedir --name DienHoaOrigin --icon logo.ico ^
  --collect-all originpro --collect-all OriginExt --collect-all tkinterdnd2 --collect-all webview ^
  --hidden-import win32com.client --hidden-import pythoncom --hidden-import openpyxl ^
  --hidden-import matplotlib.backends.backend_pdf --hidden-import matplotlib.backends.backend_svg --hidden-import matplotlib.backends.backend_agg ^
  --hidden-import PIL.TiffImagePlugin --hidden-import matplotlib.backends.backend_tkagg --hidden-import PIL.ImageTk ^
  launcher.py || goto loi
echo === Chep ma nguon vao dist\DienHoaOrigin\ma_nguon ===
set OUT=dist\DienHoaOrigin\ma_nguon
mkdir "%OUT%" 2>nul
for %%F in (*.py *.pyw version.json logo.ico logo_256.png logo_1024.png HUONG_DAN.md) do copy /Y "%%F" "%OUT%\" >nul
xcopy /E /I /Y auron_web "%OUT%\auron_web" >nul
echo.
echo === XONG ===
echo Nen thu muc  %~dp0dist\DienHoaOrigin  thanh .zip de gui dong nghiep,
echo hoac chay build_setup.bat de tao bo cai dat Setup.exe (can Inno Setup 6).
pause
exit /b 0
:loi
echo.
echo *** CO LOI - xem thong bao phia tren ***
pause
exit /b 1
