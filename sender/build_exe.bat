@echo off
setlocal
pip install -r requirements.txt
set "VER="
for /f "delims=" %%i in ('python -c "import x7core; print(x7core.APP_VERSION)"') do set "VER=%%i"
if "%VER%"=="" set "VER=3.4"
pyinstaller --onefile --noconsole --name "NoursoftdzScrCast V%VER%" --paths . --icon ..\assets\icon.ico --add-data "..\assets;assets" --collect-all winrt sender.py
echo Done: dist\NoursoftdzScrCast V%VER%.exe
pause
