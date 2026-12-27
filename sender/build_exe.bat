@echo off
pip install -r requirements.txt
pyinstaller --onefile --noconsole --name NoursoftdzScrCast --paths . --icon ..\assets\icon.ico --add-data "..\assets;assets" --collect-all winrt sender.py
echo Done: dist\NoursoftdzScrCast.exe
pause
