# SnipIQ

A lightweight screenshot and annotation app for Windows, inspired by the
Windows 11 Snipping Tool. It runs quietly in the system tray and opens with
a global shortcut.

## Features
- Global shortcuts: `Win + Shift + S` and `PrtSc` (customizable)
- Floating dark capture bar with Rectangle, Window, Full screen and Freeform modes
- Color picker: click any pixel to copy its HEX code
- Text extractor: drag over text to copy it (offline, uses Windows OCR)
- Screenshots are copied to the clipboard automatically
- Dark editor with Pen, Highlighter, Line, Arrow, Box, color presets, Undo/Redo, Copy and Save
- Works fully offline, with no network or upload code

## Run from source
    py -3.13 -m venv venv
    venv\Scripts\python.exe -m pip install -r requirements.txt
    venv\Scripts\python.exe main.py

## Build the .exe
    .\build.bat

The app is created at `dist\SnipIQ.exe`.

## Requirements
Windows 10/11 (64-bit) and Python 3.13.

Handcrafted with ❤️ by Md Jahid Hasan Emon
