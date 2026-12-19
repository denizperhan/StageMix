#define MyAppName "StageMix Offline Editor"
#define MyAppVersion "0.3.1"
#define MyAppPublisher "StageMix"

[Setup]
AppId={{A7C2D79A-6D62-4C9C-94D3-7A1A6C3F2B11}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\StageMix Offline Editor
DefaultGroupName=StageMix Offline Editor
OutputDir=..\dist-installer
OutputBaseFilename=StageMix-Setup
ArchitecturesInstallIn64BitMode=x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\StageMix.exe

[Files]
Source: "..\dist\StageMix.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\StageMix Offline Editor"; Filename: "{app}\StageMix.exe"
Name: "{autodesktop}\StageMix Offline Editor"; Filename: "{app}\StageMix.exe"

[Run]
Filename: "{app}\StageMix.exe"; Description: "StageMix'i başlat"; Flags: nowait postinstall skipifsilent
