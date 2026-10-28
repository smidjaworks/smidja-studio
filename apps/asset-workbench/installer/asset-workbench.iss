; The setup exe: installs build.ps1's stage for the current user, no admin needed.
; build.ps1 compiles it with /DAppVersion=<pyproject version> /DStage=<build\stage>.

#ifndef AppVersion
  #error Compile through build.ps1, which passes AppVersion and Stage
#endif

[Setup]
; Never change the AppId: upgrades and the uninstaller find the installed copy by it.
AppId={{6F1D7C2E-4B8A-4E8B-9A57-3C1E0B2D9F41}
AppName=Smidja Studio
AppVersion={#AppVersion}
AppVerName=Smidja Studio {#AppVersion}
AppPublisher=ppincak
DefaultDirName={autopf}\Smidja Studio
DefaultGroupName=Smidja Studio
; Asset Workbench's group is not reused; [InstallDelete] takes it away.
UsePreviousGroup=no
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputBaseFilename=SmidjaStudio-Setup-{#AppVersion}
SetupIconFile={#Stage}\icon.ico
UninstallDisplayIcon={app}\Smidja Studio.exe
UninstallDisplayName=Smidja Studio
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; Upgrading over a running copy: ask it to close rather than leave files half replaced.
CloseApplications=yes
RestartApplications=no

[Tasks]
Name: desktopicon; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"
Name: startup; Description: "Start Smidja Studio when I sign in to Windows"; GroupDescription: "Start:"; Flags: unchecked

[InstallDelete]
; The bundled Python is replaced whole, so no package of an older version lingers.
Type: filesandordirs; Name: "{app}\runtime"
; Smidja Studio was Asset Workbench: an upgrade keeps the folder but not the old exe and shortcuts.
Type: files; Name: "{app}\Asset Workbench.exe"
Type: filesandordirs; Name: "{autoprograms}\Asset Workbench"
Type: files; Name: "{autodesktop}\Asset Workbench.lnk"
Type: files; Name: "{userstartup}\Asset Workbench.lnk"

[Files]
Source: "{#Stage}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Smidja Studio"; Filename: "{app}\Smidja Studio.exe"
Name: "{autodesktop}\Smidja Studio"; Filename: "{app}\Smidja Studio.exe"; Tasks: desktopicon
Name: "{userstartup}\Smidja Studio"; Filename: "{app}\Smidja Studio.exe"; Parameters: "--no-browser"; Tasks: startup

[Run]
Filename: "{app}\Smidja Studio.exe"; Description: "Start Smidja Studio"; Flags: nowait postinstall skipifsilent
; An update the app started (/relaunch=yes, services/updates.py) is quiet; start the app again after it.
Filename: "{app}\Smidja Studio.exe"; Flags: nowait; Check: Relaunching

[UninstallRun]
; A running copy holds files open; its own quit stops the server and removes the lock.
Filename: "{sys}\taskkill.exe"; Parameters: "/f /im ""Smidja Studio.exe"""; Flags: runhidden; RunOnceId: "StopWorkbench"

[UninstallDelete]
Type: filesandordirs; Name: "{app}\runtime"

[Messages]
UninstallStatusLabel=Removing Smidja Studio. Your settings, library and catalog (.asset-workbench in your user folder) and your game folders are kept.

[Code]
function Relaunching: Boolean;
begin
  Result := ExpandConstant('{param:relaunch|no}') = 'yes';
end;

var
  Installed: Boolean;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then Installed := True;
end;

{ An update that gave up (a copy it could not close, a file in use) has rolled back; start the
  version that is still there, which says the setup did not finish, rather than leave none. }
procedure DeinitializeSetup;
var
  Code: Integer;
  App: String;
begin
  if Relaunching and not Installed then
  begin
    try
      App := ExpandConstant('{app}\Smidja Studio.exe');
    except
      App := '';
    end;
    if (App <> '') and FileExists(App) then
      Exec(App, '', '', SW_SHOWNORMAL, ewNoWait, Code);
  end;
end;
