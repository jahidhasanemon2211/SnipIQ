@echo off
setlocal
echo SnipIQ: setting up text reading for many languages (Bangla, Hindi, Arabic, Chinese and more).
echo This needs the internet once. Nothing is uploaded.
echo.
if exist "%ProgramFiles%\Tesseract-OCR\tesseract.exe" goto :languages
if exist "%ProgramFiles(x86)%\Tesseract-OCR\tesseract.exe" goto :languages
if exist "%~dp0tesseract\tesseract.exe" goto :languages
echo Installing the Tesseract text engine (click Yes if Windows asks)...
winget install -e --id UB-Mannheim.TesseractOCR --accept-package-agreements --accept-source-agreements || goto :nowinget
:languages
set "FOLDER=%APPDATA%\SnipIQ\tessdata"
if not exist "%FOLDER%" mkdir "%FOLDER%"
set "LANGS=eng ben hin ara urd chi_sim chi_tra jpn kor rus fra deu spa por ita tur tam tel mar nep tha vie ind ukr ell heb fas asm pan guj kan mal sin mya khm"
if not "%~1"=="" set "LANGS=%*"
for %%L in (%LANGS%) do call :get %%L
echo.
echo DONE. Restart SnipIQ, then open Shortcut Settings to choose your languages.
pause
exit /b 0
:get
if exist "%FOLDER%\%1.traineddata" (echo %1 is already installed & exit /b 0)
echo Downloading %1 ...
powershell -NoProfile -Command "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; try { Invoke-WebRequest -UseBasicParsing https://github.com/tesseract-ocr/tessdata_fast/raw/main/%1.traineddata -OutFile \"%FOLDER%\%1.traineddata\" } catch { exit 1 }" || (echo Could not download %1 & del "%FOLDER%\%1.traineddata" 2>nul)
exit /b 0
:nowinget
echo.
echo Could not install Tesseract automatically. Install it by hand from
echo https://github.com/UB-Mannheim/tesseract/wiki then run this file again.
pause
exit /b 1
