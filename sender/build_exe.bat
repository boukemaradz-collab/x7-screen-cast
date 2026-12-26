@echo off
pip install -r requirements.txt
pyinstaller --onefile --noconsole --name X7ScreenCast --icon ..\assets\icon.ico --add-data "..\assets;assets" sender.py
echo Done: dist\X7ScreenCast.exe
pause
