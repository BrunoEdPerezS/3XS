#define MyAppName "3XS"
#define MyAppVersion "0.1.0"
#define MyAppPublisher "Simple Stem Separator"
#define MyAppExeName "3XS.exe"

[Setup]
AppId={{8E3C7B4A-2F1D-4C9B-9A7E-5B6D2C1F0A34}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\3XS
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=dist\installer
OutputBaseFilename=3XS-setup-{#MyAppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#MyAppExeName}
SetupIconFile=assets\3xs.ico
CloseApplications=yes

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo en el escritorio"; GroupDescription: "Accesos directos:"

[Files]
Source: "dist\3XS\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Desinstalar {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Abrir {#MyAppName}"; Flags: nowait postinstall skipifsilent


[Code]
function InitializeSetup(): Boolean;
var
  found: Boolean;
begin
  Result := True;
  found := DirExists(ExpandConstant('{localappdata}\Microsoft\EdgeWebView\Application')) or
           DirExists(ExpandConstant('{programfiles(x86)}\Microsoft\EdgeWebView\Application')) or
           DirExists(ExpandConstant('{pf32}\Microsoft\EdgeWebView\Application'));
  if not found then
    MsgBox('3XS usa Microsoft Edge WebView2. Si la ventana no abre, instala el runtime "Evergreen" desde Microsoft.',
           mbInformation, MB_OK);
end;
