@echo off
pip install -r requirements.txt
pyinstaller --onefile --noconsole --name X7Sender sender.py
echo Done: dist\X7Sender.exe
pause
