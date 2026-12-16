; Inno Setup script: builds SnipIQ-Setup.exe from dist\SnipIQ.exe
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{7B1F5E2A-3C4D-4E8A-9A6B-5C0D1E2F3A4B}
AppName=SnipIQ
AppVersion={#AppVersion}
AppPublisher=Md Jahid Hasan Emon
DefaultDirName={autopf}\SnipIQ
DefaultGroupName=SnipIQ
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=installer_output
OutputBaseFilename=SnipIQ-Setup
SetupIconFile=app.ico
UninstallDisplayIcon={app}\SnipIQ.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "startup"; Description: "Start SnipIQ automatically when I sign in to Windows"; GroupDescription: "Options:"

[Files]
Source: "dist\SnipIQ.exe"; DestDir: "{app}"; Flags: ignoreversion

#if DirExists("tesseract")
[Files]
Source: "tesseract\*"; DestDir: "{app}\tesseract"; Flags: ignoreversion recursesubdirs createallsubdirs
#endif

[Icons]
Name: "{autoprograms}\SnipIQ"; Filename: "{app}\SnipIQ.exe"
Name: "{autodesktop}\SnipIQ"; Filename: "{app}\SnipIQ.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "SnipIQ"; ValueData: """{app}\SnipIQ.exe"""; Flags: uninsdeletevalue; Tasks: startup

[Run]
Filename: "{app}\SnipIQ.exe"; Description: "Start SnipIQ now"; Flags: nowait postinstall skipifsilent
