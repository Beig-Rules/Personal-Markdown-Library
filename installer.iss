; Inno Setup script — Personal Markdown Library (v1.0)
; Wraps the PyInstaller one-folder build (dist\PersonalMarkdownLibrary).
; Per-user install, no admin rights. Uninstall keeps user data
; (%LOCALAPPDATA%\PersonalMarkdownLibrary) unless the user explicitly
; chooses to remove it.
; Build: ISCC.exe installer.iss   (or .\build-windows.ps1 -Installer)

#define MyAppName "Personal Markdown Library"
#define MyAppVersion "1.0.3"
#define MyAppPublisher "Personal Markdown Library"
#define MyAppExeName "PersonalMarkdownLibrary.exe"

[Setup]
AppId={{8F3A2C41-6B7D-4E2A-9C51-1D4E8A7B3F60}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
; Windows version resource for the installer exe itself (v1.0.3).
; Metadata only — SmartScreen trust needs a real Authenticode
; certificate; see README "Code signing".
VersionInfoVersion={#MyAppVersion}.0
VersionInfoProductVersion={#MyAppVersion}.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoProductName={#MyAppName}
VersionInfoDescription={#MyAppName} Setup — local-first Markdown library
VersionInfoCopyright=Copyright (c) {#MyAppPublisher}
VersionInfoOriginalFileName=PersonalMarkdownLibrary-Setup-{#MyAppVersion}.exe
DefaultDirName={localappdata}\Programs\PersonalMarkdownLibrary
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=dist\installer
OutputBaseFilename=PersonalMarkdownLibrary-Setup-{#MyAppVersion}
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2
SolidCompression=yes
; v1.0.3: if the app is running during install/upgrade, Windows
; Restart Manager closes it gracefully instead of failing on the
; locked exe; it is not auto-restarted (the user relaunches).
CloseApplications=yes
CloseApplicationsFilter=PersonalMarkdownLibrary.exe
RestartApplications=no
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "chromeicon"; Description: "Desktop shortcut: open in Chrome with the Inject extension active"; GroupDescription: "{cm:AdditionalIcons}"
Name: "autostart"; Description: "Start when I sign in to Windows"; GroupDescription: "Startup:"; Flags: unchecked

[Files]
Source: "dist\PersonalMarkdownLibrary\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon
; One double-click day-to-day: app starts and opens the dashboard in
; the user's Chrome with the companion extension loaded (--chrome).
; Chrome cannot be silently permanently installed into from an exe;
; this is the legitimate automatic route (no policy keys).
Name: "{autodesktop}\{#MyAppName} — Chrome"; Filename: "{app}\{#MyAppExeName}"; Parameters: "--chrome"; IconFilename: "{app}\{#MyAppExeName}"; Tasks: chromeicon
Name: "{group}\{#MyAppName} — Chrome"; Filename: "{app}\{#MyAppExeName}"; Parameters: "--chrome"; IconFilename: "{app}\{#MyAppExeName}"

[Registry]
; Optional autostart, per-user Run key (same entry the in-app toggle manages)
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; \
  ValueType: string; ValueName: "PersonalMarkdownLibrary"; \
  ValueData: """{app}\{#MyAppExeName}"""; Tasks: autostart; Flags: uninsdeletevalue

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; \
  Flags: nowait postinstall skipifsilent

[Code]
var
  RemoveDataPage: TInputOptionWizardPage;

procedure InitializeWizard;
begin
  RemoveDataPage := CreateInputOptionPage(wpSelectTasks,
    'Your library data',
    'Documents are never touched by setup or uninstall.',
    'App data (registry, classification, backups) lives in ' +
    '%LOCALAPPDATA%\PersonalMarkdownLibrary. ' +
    'Uninstalling keeps it unless you choose otherwise at uninstall time.',
    True, False);
  RemoveDataPage.Add('Keep my app data (recommended)');
  RemoveDataPage.Values[0] := True;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
begin
  if CurUninstallStep = usUninstall then
  begin
    DataDir := ExpandConstant('{localappdata}\PersonalMarkdownLibrary');
    if DirExists(DataDir) then
    begin
      if MsgBox('Also remove app data (registry, classification, backups) in ' +
                DataDir + '?' + #13#10 +
                'Your Markdown documents are NOT in there and are never deleted.',
                mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
        DelTree(DataDir, True, True, True);
    end;
  end;
end;
