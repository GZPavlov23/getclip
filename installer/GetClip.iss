; Inno Setup script for GetClip-Setup.exe. Build on Windows after PyInstaller:
;   iscc /DAppVersion=0.5.0 installer\GetClip.iss
; It installs dist\GetClip\ for the current user only, so it never needs an administrator
; password, and GetClip can update itself later by running a newer setup silently.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
; Keep AppId the same forever: Windows uses it to recognise an update of the same app.
AppId={{7BE6106C-E434-4594-A776-64EAA6666E16}
AppName=GetClip
AppVersion={#AppVersion}
AppVerName=GetClip {#AppVersion}
AppPublisher=GetClip
AppPublisherURL=https://github.com/GZPavlov23/getclip
AppSupportURL=https://github.com/GZPavlov23/getclip/issues
AppUpdatesURL=https://github.com/GZPavlov23/getclip/releases
VersionInfoVersion={#AppVersion}
DefaultDirName={autopf}\GetClip
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=GetClip-Setup
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\GetClip.exe
UninstallDisplayName=GetClip
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; Close a running GetClip before replacing its files.
CloseApplications=force
RestartApplications=no

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[InstallDelete]
; Clear out the previous version's libraries so nothing old is left mixed in.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\GetClip\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\GetClip"; Filename: "{app}\GetClip.exe"
Name: "{autodesktop}\GetClip"; Filename: "{app}\GetClip.exe"; Tasks: desktopicon

[Run]
; After a normal install, offer to open GetClip.
Filename: "{app}\GetClip.exe"; Description: "{cm:LaunchProgram,GetClip}"; Flags: nowait postinstall skipifsilent
; After an update started from inside GetClip (silent, with /relaunch=1), open it again.
Filename: "{app}\GetClip.exe"; Flags: nowait; Check: RelaunchAfterUpdate

[Code]
function RelaunchAfterUpdate: Boolean;
begin
  Result := ExpandConstant('{param:relaunch|0}') = '1';
end;
