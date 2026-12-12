#define AppName "GameLingo"
#define AppVersion "0.8.0"
#define AppPublisher "GameLingo"
#define AppExeName "GameLingo.exe"

[Setup]
AppId={{A8C0E6A1-5C63-4F76-8E8A-0B5D2E9A6F31}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\GameLingo
DefaultGroupName={#AppName}
UninstallDisplayIcon={app}\{#AppExeName}
OutputDir=installer-output
OutputBaseFilename=GameLingo-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=admin
DisableProgramGroupPage=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "dist\GameLingo\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\GameLingo"; Filename: "{app}\{#AppExeName}"
Name: "{autodesktop}\GameLingo"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Launch GameLingo"; Flags: postinstall nowait skipifsilent
