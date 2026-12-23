; installer.iss: Inno Setup script for Pixie Free
;
; Copies the WHOLE dist\PixieFree folder (built by PyInstaller in --onedir mode), makes the shortcuts.
; A plain folder with a plain exe is far less often falsely flagged by antivirus/SmartScreen than a
; single self-extracting exe. config.json is created by the app on the first run, so it is not here.
; Pixie Free has its own name, folder and AppId: it lives next to the main Pixie without touching it.
;
; Build main.py into an exe BEFORE running Inno Setup (PyInstaller, --onedir):
;   cd agent
;   pyinstaller --noconfirm --onedir --windowed --name PixieFree ^
;       --collect-all google.genai --collect-all customtkinter ^
;       --hidden-import=onboarding --hidden-import=app_shell ^
;       --hidden-import=ui_theme --hidden-import=presets ^
;       --icon=icon.ico main.py
;
; Then compile this file with the Inno Setup Compiler (ISCC.exe):
;   ISCC.exe installer.iss
;   (CI passes the release version via /DMyAppVersion="1.2.0")
;
; Requires Inno Setup 6+: https://jrsoftware.org/isinfo.php

#define MyAppName "Pixie Free"
#ifndef MyAppVersion
  #define MyAppVersion "1.0.1"
#endif
#define MyAppPublisher "Pixie Assistant"
#define MyAppURL "https://github.com/PixieAiAssistant/pixie-voice-cursor"
#define MyAppExeName "PixieFree.exe"

; Paths are relative to this .iss file: adjust them to your layout
; if main.py is built into a different directory.
#define SourceDist "..\agent\dist"

[Setup]
AppId={{7D0C2C55-8E1F-4B7A-A7C3-5F1D2E9B6A41}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
; We have no EV Code Signing at launch: the installer and exe are unsigned.
; Windows SmartScreen may show an "Unknown publisher" warning on
; first run until reputation builds up or an Authenticode certificate
; is bought. This is expected and stated in the GitHub release notes.
OutputDir=output
; The file name is FIXED (no version) so the website can give a
; permanent direct download link to the latest release:
;   https://github.com/<org>/<repo>/releases/latest/download/PixieFreeSetup.exe
; The version is still visible to the user in the installer itself (AppVersion) and
; in the GitHub Release title.
OutputBaseFilename=PixieFreeSetup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
; lowest: install into %LOCALAPPDATA%\Programs without admin rights and without UAC
; (simpler for users, no UAC confirmation prompt).
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\{#MyAppName}
UsePreviousAppDir=yes
; An update started from the app closes whatever still holds the old files (Restart Manager).
CloseApplications=force
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
; The whole PyInstaller --onedir folder (Pixie.exe + all DLLs/dependencies next to it).
; That is why Source points to "\PixieFree\*" and not to a single exe file.
Source: "{#SourceDist}\PixieFree\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent
; One-click update from the app (updates.installer_command): PixieFreeSetup.exe /SILENT /RELAUNCH ...;
; the installer starts Pixie again by itself once the new files are in place.
Filename: "{app}\{#MyAppExeName}"; Flags: nowait; Check: IsRelaunch

[UninstallDelete]
Type: files; Name: "{app}\config.json"
; A damaged settings file kept for the user, and an unfinished save: both hold the API keys.
Type: files; Name: "{app}\config.json.*"
; Logs and other files the app writes next to itself.
Type: files; Name: "{app}\pixie_agent.log"
Type: files; Name: "{app}\pixie_agent.log.*"
Type: files; Name: "{app}\pixie_debug.log"
Type: files; Name: "{app}\openrouter_models.json"
Type: files; Name: "{app}\pixie_mcp_console.json"
Type: files; Name: "{app}\*.log"
; v1.9.5: Pixie's long-term memory lives next to the exe; a full uninstall removes it so a fresh install
; does not inherit conversations from an old installation. Normal in-app updates do not run this section.
Type: filesandordirs; Name: "{app}\memory"
Type: files; Name: "{app}\_internal\*"
Type: dirifempty; Name: "{app}\_internal"
; Cursor control: the icon model and its runtime, downloaded when the user switched it on.
Type: filesandordirs; Name: "{app}\cursor"
Type: dirifempty; Name: "{app}"

[Code]
// True for the silent update started from the app (updates.installer_command passes /RELAUNCH).
// A normal install keeps the usual "Launch Pixie Free" checkbox on the last page instead.
function IsRelaunch: Boolean;
begin
  Result := WizardSilent and (Pos('/RELAUNCH', UpperCase(GetCmdTail)) > 0);
end;
