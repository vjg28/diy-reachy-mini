; Inno Setup script for Reachy on Windows (Inno Setup 6). Built by build.ps1, which passes:
;   /DAppVersion=0.1.0  /DStageDir=<folder with Reachy.ps1, Reachy.vbs, Reachy.ico, uv.exe, payload\>
;   /DOutDir=<where the setup .exe goes>
; Installs for the current user only (no admin prompt) into %LOCALAPPDATA%\Reachy.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef StageDir
  #define StageDir "..\build\windows\app"
#endif
#ifndef OutDir
  #define OutDir "..\dist"
#endif

[Setup]
AppId={{6C7B1F2E-3D0A-4B8E-9C61-5A2F7E4D9B10}
AppName=Reachy
AppVersion={#AppVersion}
AppPublisher=Reachy Mini hobby build
DefaultDirName={localappdata}\Reachy
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#OutDir}
OutputBaseFilename=Reachy-Setup-{#AppVersion}
SetupIconFile={#StageDir}\Reachy.ico
UninstallDisplayIcon={app}\app\Reachy.ico
UninstallDisplayName=Reachy
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=no

[Tasks]
Name: "desktopicon"; Description: "Put a Reachy icon on the desktop"; GroupDescription: "Shortcuts:"

[Files]
Source: "{#StageDir}\*"; DestDir: "{app}\app"; Flags: recursesubdirs createallsubdirs ignoreversion

[InstallDelete]
; an update replaces the app folder whole, so no file of an older version is left behind
Type: filesandordirs; Name: "{app}\app"

[Icons]
Name: "{userprograms}\Reachy"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\app\Reachy.vbs"""; WorkingDir: "{app}\app"; IconFilename: "{app}\app\Reachy.ico"; Comment: "Start Reachy"
Name: "{userdesktop}\Reachy"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\app\Reachy.vbs"""; WorkingDir: "{app}\app"; IconFilename: "{app}\app\Reachy.ico"; Comment: "Start Reachy"; Tasks: desktopicon

[Run]
Filename: "{sys}\wscript.exe"; Parameters: """{app}\app\Reachy.vbs"""; Description: "Start Reachy now"; Flags: postinstall nowait skipifsilent

[UninstallRun]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\app\Reachy.ps1"" -Stop"; Flags: runhidden waituntilterminated; RunOnceId: "StopReachy"

[UninstallDelete]
; Python, the dependencies, the moves and the logs. The owner's settings and calibration
; (%USERPROFILE%\.reachy) are kept.
Type: filesandordirs; Name: "{app}\runtime"
Type: filesandordirs; Name: "{app}\logs"
Type: dirifempty; Name: "{app}"

[Code]
// Before installing over a running Reachy (an update), ask it to quit: the robot goes to sleep
// and the files are free to replace.
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Launcher: String;
  ResultCode: Integer;
begin
  Result := '';
  Launcher := ExpandConstant('{app}\app\Reachy.ps1');
  if FileExists(Launcher) then
    Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
         '-NoProfile -ExecutionPolicy Bypass -File "' + Launcher + '" -Stop',
         '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
end;
