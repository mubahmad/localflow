; Inno Setup script for LocalFlow — per-user install, no admin required.
; Build:  ISCC.exe installer.iss /DVersion=1.0.0
; (build.bat passes /DVersion from the VERSION file.)

#ifndef Version
  #define Version "1.0.0"
#endif

[Setup]
AppId={{B7E5B1C2-9B3A-4F2E-9A1D-7C4A0F2E1D55}
AppName=LocalFlow
AppVersion={#Version}
AppPublisher=Mubaidin
DefaultDirName={localappdata}\Programs\LocalFlow
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputBaseFilename=LocalFlow-Setup-{#Version}
OutputDir=Output
SetupIconFile=..\assets\icon.ico
Compression=lzma2/ultra
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\LocalFlow.exe

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked
Name: "runatstartup"; Description: "Start LocalFlow when I log in"; Flags: unchecked

[Files]
Source: "..\build_dist\LocalFlow\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\LocalFlow"; Filename: "{app}\LocalFlow.exe"
Name: "{autodesktop}\LocalFlow"; Filename: "{app}\LocalFlow.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; \
  ValueType: string; ValueName: "LocalFlow"; ValueData: """{app}\LocalFlow.exe"""; \
  Flags: uninsdeletevalue; Tasks: runatstartup

[Run]
Filename: "{app}\LocalFlow.exe"; Description: "Launch LocalFlow"; \
  Flags: nowait postinstall skipifsilent

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  AppData, LocalData: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    if MsgBox('Also remove your settings, history, and downloaded models?',
              mbConfirmation, MB_YESNO) = IDYES then
    begin
      AppData := ExpandConstant('{userappdata}\LocalFlow');
      LocalData := ExpandConstant('{localappdata}\LocalFlow');
      DelTree(AppData, True, True, True);
      DelTree(LocalData, True, True, True);
    end;
  end;
end;
