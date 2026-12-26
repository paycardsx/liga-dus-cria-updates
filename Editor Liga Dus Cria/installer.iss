#define MyAppName "Editor Liga Dus Cria"
#define MyAppVersion "1.0.4"
#define MyAppExeName "Editor Liga Dus Cria.exe"

[Setup]
AppId={{A514348E-D820-4F2A-9923-E131562CDF76}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
DefaultDirName={autopf}\Editor Liga Dus Cria
DefaultGroupName={#MyAppName}
OutputDir=installer
OutputBaseFilename=Instalador Editor Liga Dus Cria 1.0.4
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
CloseApplications=yes
RestartApplications=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Files]
Source: "dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; GroupDescription: "Atalhos:"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Abrir o Editor Liga Dus Cria"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
begin
  if CurStep = ssInstall then
  begin
    Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM "{#MyAppExeName}"', '', SW_HIDE,
      ewWaitUntilTerminated, ResultCode);
    Sleep(500);
  end;
end;
