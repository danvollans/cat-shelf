; Inno Setup's recipe for the Windows installer. It installs for one user, so it needs no administrator.
[Setup]
AppId={{6B0E1C52-93C4-4B7B-9C39-2F0C6C1D7A11}
AppName=Cat Shelf
AppVersion={#Version}
AppPublisher=danvollans
AppPublisherURL=https://github.com/danvollans/cat-shelf
DefaultDirName={localappdata}\Programs\Cat Shelf
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\build
OutputBaseFilename=Cat-Shelf-Windows
SetupIconFile=..\build\cat.ico
UninstallDisplayIcon={app}\Cat Shelf.exe
Compression=lzma2/fast
WizardStyle=modern
CloseApplications=force

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\Cat Shelf\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{userprograms}\Cat Shelf"; Filename: "{app}\Cat Shelf.exe"

[Run]
Filename: "{app}\Cat Shelf.exe"; Description: "Show the cat now"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "taskkill"; Parameters: "/F /IM ""Cat Shelf.exe"""; Flags: runhidden; RunOnceId: "stop"

[UninstallDelete]
Type: files; Name: "{userstartup}\Cat Shelf.lnk"
