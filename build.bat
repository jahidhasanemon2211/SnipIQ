@echo off
cd /d "%~dp0"
echo Building SnipIQ.exe (this takes a few minutes)...
venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --name SnipIQ --icon app.ico --add-data "logo.png;." --collect-all winrt --collect-all zxingcpp main.py || goto :failed
echo.
echo DONE. Your app is here: dist\SnipIQ.exe
pause
exit /b 0
:failed
echo.
echo BUILD FAILED. Copy the red or error text above and send it to your assistant.
pause
exit /b 1
