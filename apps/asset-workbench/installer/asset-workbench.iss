; The setup exe: installs build.ps1's stage for the current user, no admin needed.
; build.ps1 compiles it with /DAppVersion=<pyproject version> /DStage=<build\stage>.

#ifndef AppVersion
  #error Compile through build.ps1, which passes AppVersion and Stage
#endif

[Setup]
; Never change the AppId: upgrades and the uninstaller find the installed copy by it.
AppId={{6F1D7C2E-4B8A-4E8B-9A57-3C1E0B2D9F41}
AppName=Asset Workbench
AppVersion={#AppVersion}
AppVerName=Asset Workbench {#AppVersion}
AppPublisher=ppincak
DefaultDirName={autopf}\Asset Workbench
DefaultGroupName=Asset Workbench
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputBaseFilename=AssetWorkbench-Setup-{#AppVersion}
SetupIconFile={#Stage}\icon.ico
UninstallDisplayIcon={app}\Asset Workbench.exe
UninstallDisplayName=Asset Workbench
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; Upgrading over a running copy: ask it to close rather than leave files half replaced.
CloseApplications=yes
RestartApplications=no

[Tasks]
Name: desktopicon; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"
Name: startup; Description: "Start Asset Workbench when I sign in to Windows"; GroupDescription: "Start:"; Flags: unchecked

[InstallDelete]
; The bundled Python is replaced whole, so no package of an older version lingers.
Type: filesandordirs; Name: "{app}\runtime"

[Files]
Source: "{#Stage}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Asset Workbench"; Filename: "{app}\Asset Workbench.exe"
Name: "{autodesktop}\Asset Workbench"; Filename: "{app}\Asset Workbench.exe"; Tasks: desktopicon
Name: "{userstartup}\Asset Workbench"; Filename: "{app}\Asset Workbench.exe"; Parameters: "--no-browser"; Tasks: startup

[Run]
Filename: "{app}\Asset Workbench.exe"; Description: "Start Asset Workbench"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; A running copy holds files open; its own quit stops the server and removes the lock.
Filename: "{sys}\taskkill.exe"; Parameters: "/f /im ""Asset Workbench.exe"""; Flags: runhidden; RunOnceId: "StopWorkbench"

[UninstallDelete]
Type: filesandordirs; Name: "{app}\runtime"

[Messages]
UninstallStatusLabel=Removing Asset Workbench. Your settings, library and catalog (.asset-workbench in your user folder) and your game folders are kept.
