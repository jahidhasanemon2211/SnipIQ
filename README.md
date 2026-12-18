<div align="center">

<img src="logo.png" alt="SnipIQ logo" width="120">

# SnipIQ

**A fast, lightweight screenshot tool for Windows with a live editor right on the screen.**
Snip, mark up, hide sensitive details, extract text in many languages and pick colors, all from the system tray and fully offline.

![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078d4)
![Python](https://img.shields.io/badge/python-3.13-3776ab)
![GUI](https://img.shields.io/badge/GUI-PyQt6-41cd52)
![Offline](https://img.shields.io/badge/works-100%25%20offline-4cc2ff)
![Version](https://img.shields.io/badge/version-2.1-8e44ad)
![License](https://img.shields.io/badge/license-MIT-green)
![Stars](https://img.shields.io/github/stars/jahidhasanemon2211/snipiq?style=social)

<a href="../../releases/latest"><img src="https://img.shields.io/badge/⬇%20Download%20for%20Windows-SnipIQ--Setup.exe-0078d4?style=for-the-badge" alt="Download SnipIQ"></a>

[Get started](#-get-started-in-1-minute) · [Features](#-features) · [Shortcuts](#-keyboard-shortcuts) · [Other languages](#-text-in-other-languages-bangla-hindi-arabic-chinese-and-more) · [Help](#-troubleshooting) · [For developers](#-for-developers)

</div>

---

## ⚡ Get started in 1 minute

### Option 1: Installer (easiest)
1. Open the [**Releases**](../../releases/latest) page and download **`SnipIQ-Setup.exe`**.
2. Run it and click **Next**. No Python and no administrator rights are needed.
3. Press **`Win + Shift + S`** and start snipping.

> **Windows SmartScreen:** the app is not digitally signed, so Windows may show *"Windows protected your PC"*. Click **More info → Run anyway**.

### Option 2: Run without the installer
1. Install [Python 3.13](https://www.python.org/downloads/) and tick **Add python.exe to PATH**.
2. Click **Code → Download ZIP** at the top of this page and extract it.
3. Double-click **`run.bat`**. The first run sets everything up, which takes a few minutes. After that it starts instantly.

SnipIQ then lives in the **system tray** (bottom-right, near the clock). Right-click its icon for **New Snip**, **Extract Text**, **Shortcut Settings** and **Exit**.

---

## 🤔 Why SnipIQ?

A free, open-source **Snipping Tool alternative for Windows** (a lightweight **Lightshot / Greenshot / ShareX alternative**) with a few things the built-in tool does not have:

| | Windows Snipping Tool | **SnipIQ** |
|---|---|---|
| Edit live, right on the screen | ❌ separate window | ✅ |
| Resize the snip area after selecting | ❌ | ✅ |
| Blur / pixelate sensitive info | ❌ | ✅ |
| Copy text from images in **Bangla, Hindi, Arabic, Chinese and 100+ languages** | limited | ✅ offline |
| Color picker that copies HEX | ❌ | ✅ |
| Move marks and text after drawing | ❌ | ✅ |
| Works offline, no account, no telemetry | ✅ | ✅ |
| Free and open source | ❌ | ✅ MIT |

---

## 🚀 How it works

1. Press **`Win + Shift + S`** or **`PrtSc`**. The screen freezes and a small dark bar appears at the top.
2. Drag over the area you want. It is **copied to the clipboard immediately**.
3. The **editing tools appear next to your selection**. Draw, add text, blur secrets, or resize the area with its handles, all on the same screen.
4. Press **Copy** (or `Enter`) when you are done, **Save** to keep a file, or `Esc` to close. The clipboard always holds your latest edit.

No extra editor window, no extra steps.

---

## ✨ Features

### Capture
- **Global shortcuts:** `Win + Shift + S` and `PrtSc` for snips, `Win + T` for the text extractor, all customizable from the tray menu
- **Four snip modes:** Rectangle, Window, Full screen and Freeform
- **Floating dark capture bar** inspired by the Windows 11 Snipping Tool
- **Multi-monitor support:** the screen under your cursor gets the bar
- **Auto-copy:** every snip goes to the clipboard the moment you choose the area

### Tools on the capture bar
- **Color picker:** click any pixel on screen to copy its HEX code, with a zoom loupe
- **QR code and barcode reader:** drag over a code and its text or link is copied (also available in the editor with the **QR** button)
- **Scrolling capture:** drag over a scrolling window or web page. SnipIQ scrolls it for you and joins the pieces into one long picture. Keep the mouse still and press `Esc` to stop. The result is copied and also saved in `Pictures\SnipIQ`
- **Text extractor (OCR):** drag over any text to copy it. Reads **Bangla, Hindi, Arabic, Chinese, Japanese and 100+ other languages** offline using Tesseract, with the OCR built into Windows as a fallback

### Live editor (right on the screen)
- **Resize live:** drag the handles to make the area smaller or bigger, or drag inside it (Select tool) to move it. Marks you already drew stay in place
- **Pen**, **Highlighter**, **Line**, **Arrow**, **Box**, **Circle / ellipse**, **Rounded box** and **Text**
- **Numbered steps:** click to drop 1, 2, 3 markers (great for tutorials)
- **Emoji stickers:** pick an emoji and click to place it
- **Eraser:** click any mark to remove it (Undo brings it back)
- **Auto-blur:** one click finds **emails, phone numbers and card numbers** and blurs them. Each blur can still be moved (Move tool) or removed (Eraser)
- **Share:** copies the picture and opens **WhatsApp, Messenger or Telegram**, then press `Ctrl + V` in a chat
- **Blur** and **Pixelate** to hide passwords, numbers, faces and other sensitive details
- **Move tool:** drag any mark or text to a new place
- Color presets and an adjustable size / strength
- **Undo / Redo** (including moves), **Save** (PNG or JPEG at best quality) and **Copy**
- Screenshots keep the **full resolution** of your screen

### Everything else
- Runs quietly in the **system tray** (New Snip, Extract Text, Shortcut Settings, Exit)
- Optional **start with Windows**
- Single instance: launching it again simply starts a new snip
- No account, no telemetry, no network code in the app

---

## ⌨️ Keyboard shortcuts

### Anywhere
| Keys | Action |
|---|---|
| `Win + Shift + S` or `PrtSc` | Start a snip (changeable in **Shortcut Settings**) |
| `Win + T` | Start the text extractor directly (drag over text to copy it; changeable in **Shortcut Settings**) |

### On the capture screen
| Keys | Action |
|---|---|
| `C` | Color picker |
| `Q` | QR code / barcode reader |
| `R` | Scrolling capture |
| `T` | Text extractor |
| `Esc` or right-click | Cancel |

### After you pick an area (live editor)
| Keys | Action |
|---|---|
| `S` | Select / adjust the area |
| `P` `H` `L` `A` `B` `T` | Pen, Highlighter, Line, Arrow, Box, Text |
| `E` / `D` / `N` / `J` | Ellipse / Rounded box / Numbered step / Emoji sticker |
| `U` / `X` | Blur / Pixelate |
| `Z` | Eraser |
| `V` | Move tool |
| `Ctrl + Z` / `Ctrl + Y` | Undo / Redo |
| `Enter` or `Ctrl + C` | Copy and close |
| `Ctrl + S` | Save |
| `Esc` | Close (your latest edit is already on the clipboard) |

---

## 🌍 Text in other languages (Bangla, Hindi, Arabic, Chinese and more)

The Windows OCR engine only reads a few languages. To read any language, run **`install_ocr.bat`** once (double-click it, or run it in a terminal). It installs the free [Tesseract](https://github.com/UB-Mannheim/tesseract) engine and downloads about 35 language packs.

```bat
install_ocr.bat
```

Only some languages? Add their [Tesseract codes](https://github.com/tesseract-ocr/tessdata_fast), for example `install_ocr.bat eng ben hin`.

Then restart SnipIQ, open **Shortcut Settings** from the tray menu and tick the languages you read (for example **Bangla** and **English**). Ticking fewer languages is faster and more accurate.

To add a language later, put its `.traineddata` file in `%APPDATA%\SnipIQ\tessdata`.

---

## 🧑‍💻 For developers

### Run from source

**Requirements:** Windows 10 or 11 (64-bit) and [Python 3.13](https://www.python.org/downloads/).

```bat
git clone https://github.com/jahidhasanemon2211/SnipIQ.git
cd SnipIQ
py -3.13 -m venv venv
venv\Scripts\python.exe -m pip install --upgrade pip
venv\Scripts\python.exe -m pip install -r requirements.txt
venv\Scripts\python.exe main.py
```

When it starts, a small message in the corner shows the running version.

To check that text extraction works on your PC:

```bat
venv\Scripts\python.exe test_ocr.py
```

---

### Build the .exe and installer

**Single `.exe`:**

```bat
.\build.bat
```

The app is created at `dist\SnipIQ.exe`. Close the running app first (tray icon → Exit), otherwise Windows will not let you replace the file.

**Installer (`SnipIQ-Setup.exe`):**

Publishing a [GitHub Release](../../releases/new) with a tag such as `v2.0.0` starts a workflow that builds the app and attaches `SnipIQ-Setup.exe` to the release automatically. To build it by hand, install [Inno Setup](https://jrsoftware.org/isinfo.php), run `build.bat`, then compile `installer.iss`.

---

### Project structure

| File | Purpose |
|---|---|
| `run.bat` | One-click setup and start (no installer needed) |
| `main.py` | Starts the app, tray icon, notifications and single-instance logic |
| `capture.py` | Frozen screen, floating bar, the four snip modes and the live editor |
| `annotate.py` | The marks (pen, text, blur and more), moving them and undo / redo |
| `hotkeys.py` | Global shortcuts using a low-level keyboard hook |
| `sensitive.py` | Finds emails, phone and card numbers for Auto-blur |
| `scancode.py` | QR code and barcode reading |
| `scrollcap.py` | Scrolling capture and stitching |
| `ocr.py` | Offline text extraction (Tesseract with Windows OCR as a fallback) |
| `install_ocr.bat` | One-time setup of Tesseract and language packs |
| `settings.py` | Saved settings, start with Windows and the Shortcut Settings window |
| `icons.py` | Toolbar icons (drawn by code) and the app logo |
| `build.bat` | Builds the single `.exe` |
| `installer.iss` | Inno Setup script for the installer |
| `.github/workflows/release.yml` | Builds the installer when a release is published |

---

## 🔒 Privacy and security

- The app works **fully offline**. It has no upload, analytics or network code. Only the optional `install_ocr.bat` uses the internet, once, to download language packs.
- Screenshots go to the **clipboard**. A file is only created when you press **Save** (scrolling captures are also saved in `Pictures\SnipIQ`).
- **Auto-blur** and the text extractor read the picture on your PC. Nothing is sent anywhere.
- **Blur** and **Pixelate** are applied to the saved and copied image itself, so hidden details cannot be recovered.
- The keyboard hook only recognizes your chosen shortcuts. Typed keys are **never stored or sent anywhere**.
- Settings are stored in `%APPDATA%\SnipIQ\settings.json`.
- Some antivirus tools may flag an unsigned app that watches for shortcuts. The full source code is in this repository so you can review it.

---

## ❓ Troubleshooting

| Problem | Fix |
|---|---|
| An old version keeps running after an update | Quit every SnipIQ from the tray icon (and Task Manager → Details), then start the new one. A second launch only hands over to the copy that is already running |
| `PrtSc` opens Windows' own snipping tool | **Settings → Accessibility → Keyboard**, then turn off the Print screen option |
| Text extractor says *No text found* | Select a larger area with some space around the text. For Bangla or other languages, run `install_ocr.bat` and tick the language in **Shortcut Settings** |
| Text is read in the wrong script | Untick languages you do not need in **Shortcut Settings** |
| Shortcuts do nothing in some windows | Windows blocks them while an app running as administrator is in front |
| `pip install` fails inside OneDrive | Pause OneDrive sync, or move the project to a folder outside OneDrive |

---

## 🧰 Built with

[Python](https://www.python.org/) · [PyQt6](https://pypi.org/project/PyQt6/) · [Tesseract](https://github.com/tesseract-ocr/tesseract) · [PyWinRT](https://github.com/pywinrt/pywinrt) (Windows OCR) · [PyInstaller](https://pyinstaller.org/) · [Inno Setup](https://jrsoftware.org/isinfo.php)

---

<div align="center">

Released under the [MIT License](LICENSE).

**Keywords:** screenshot tool, snipping tool alternative, screen capture, screenshot annotation, blur screenshot, OCR, Bangla OCR, image to text, color picker, Windows 11, PyQt6.

Handcrafted with ❤️ by **Md Jahid Hasan Emon**

If SnipIQ helps you, please give it a ⭐

</div>
