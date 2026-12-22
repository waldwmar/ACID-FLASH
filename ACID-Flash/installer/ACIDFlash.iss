#define MyAppName "ACID FLASH"
#define MyAppVersion "0.36.0"
#define MyAppPublisher "ACID"
#define MyAppExeName "ACID-Flash.exe"

[Setup]
AppId={{D77A8D9A-32C7-4F4D-9466-AC1DFB8F4A92}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\ACID FLASH
DefaultGroupName=ACID FLASH
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=ACID-FLASH-Setup-{#MyAppVersion}-x64
ArchitecturesInstallIn64BitMode=x64
ArchitecturesAllowed=x64
PrivilegesRequired=admin
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
UninstallDisplayIcon={app}\{#MyAppExeName}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "czech"; MessagesFile: "compiler:Languages\Czech.isl"

[Files]
Source: "..\dist\ACID-Flash\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\ACID FLASH"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\ACID FLASH"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"; Flags: unchecked

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch ACID FLASH"; Flags: nowait postinstall skipifsilent
