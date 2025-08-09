@echo off
REM Build standalone exe using PyInstaller (Windows)
REM Make sure to run inside virtualenv with required packages installed
pyinstaller --noconfirm --onefile --windowed --icon=assets\logo.ico main.py
echo Build complete. Check the dist\main.exe
pause
