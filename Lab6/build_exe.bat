@echo off
cd /d "%~dp0"
python -m pip install pyinstaller
if errorlevel 1 goto error
for %%P in (Lab6 Object2 Object3) do (
    python -m PyInstaller --noconfirm --onefile --windowed --name %%P %%P.py
    if errorlevel 1 goto error
)
echo Ready: dist\Lab6.exe, dist\Object2.exe, dist\Object3.exe
pause
exit /b 0
:error
echo Build failed.
pause
exit /b 1
