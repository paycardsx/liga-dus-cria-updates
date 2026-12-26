#define MyAppName "Liga Dus Cria"
#define MyAppVersion "7.3.19"
#define MyAppPublisher "Liga Dus Cria"
#define MyAppExeName "Liga Dus Cria.exe"
#ifndef BuildRoot
  #define BuildRoot "dist-v7319\Liga Dus Cria"
#endif
#ifndef OutputRoot
  #define OutputRoot "installer"
#endif

[Setup]
AppId={{B587B019-AD31-4D35-A88D-12E9FEBC725E}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#OutputRoot}
OutputBaseFilename=Instalador Liga Dus Cria 7.3.19
SetupIconFile=liga-dus-cria-v2.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar um atalho na Área de Trabalho"; GroupDescription: "Atalhos:"; Flags: checkedonce
Name: "prerequisites"; Description: "Instalar componentes necessários para os jogos (recomendado)"; GroupDescription: "Componentes adicionais:"; Flags: checkedonce
Name: "controllersupport"; Description: "Compatibilidade com controles PS4, PS5 e genéricos (recomendado)"; GroupDescription: "Componentes adicionais:"; Flags: checkedonce

[Files]
Source: "{#BuildRoot}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "prerequisites\vcredist_x64.exe"; DestDir: "{tmp}\LigaDusCria"; Flags: deleteafterinstall; Tasks: prerequisites
Source: "prerequisites\vcredist_x86.exe"; DestDir: "{tmp}\LigaDusCria"; Flags: deleteafterinstall; Tasks: prerequisites
Source: "prerequisites\dxwebsetup.exe"; DestDir: "{tmp}\LigaDusCria"; Flags: deleteafterinstall; Tasks: prerequisites
Source: "prerequisites\windowsdesktop-runtime-8-x64.exe"; DestDir: "{tmp}\LigaDusCria"; Flags: deleteafterinstall; Tasks: controllersupport
Source: "prerequisites\vc_redist-2015-2022-x64.exe"; DestDir: "{tmp}\LigaDusCria"; Flags: deleteafterinstall; Tasks: controllersupport
Source: "controller-support\ViGEmBus_1.22.0.exe"; DestDir: "{tmp}\LigaDusCria"; Flags: deleteafterinstall; Tasks: controllersupport
Source: "controller-support\DS4Windows\*"; DestDir: "{app}\controller-support\DS4Windows"; Flags: ignoreversion recursesubdirs createallsubdirs; Tasks: controllersupport
; Correção completa das faces dos seis Brasis. Ela só é aplicada quando o
; terceiro Sider já existe no local padrão usado pelo Liga Dus Cria.
Source: "..\Patch Brasil Classico\build\Raw Asset Stage\GOGOSZ\Faces\*"; DestDir: "{userdocs}\Jogos\eFootball PES 2021\sider-brasil-classico\GOGOSZ\Brasil Classico\Faces"; Flags: ignoreversion recursesubdirs createallsubdirs; Check: BrasilClassicoSiderExists
Source: "..\Patch Brasil Classico\sider.ini"; DestDir: "{userdocs}\Jogos\eFootball PES 2021\sider-brasil-classico"; Flags: ignoreversion; Check: BrasilClassicoSiderExists
Source: "..\Patch Brasil Classico\README.md"; DestDir: "{userdocs}\Jogos\eFootball PES 2021\sider-brasil-classico"; DestName: "LEIA-ME - CREDITOS.md"; Flags: ignoreversion; Check: BrasilClassicoSiderExists
Source: "..\Patch Brasil Classico\build\all-classic-player-assets-audit.json"; DestDir: "{userdocs}\Jogos\eFootball PES 2021\sider-brasil-classico"; DestName: "auditoria-rostos-completos.json"; Flags: ignoreversion; Check: BrasilClassicoSiderExists
Source: "..\Patch Brasil Classico\build\permanent-face-relink-audit.json"; DestDir: "{userdocs}\Jogos\eFootball PES 2021\sider-brasil-classico"; DestName: "auditoria-faces-relinkadas.json"; Flags: ignoreversion; Check: BrasilClassicoSiderExists
; Camadas efetivas do jogador e dos uniformes. Somente o terceiro Sider recebe
; estes arquivos; o patch de Lendas não é modificado.
Source: "..\Patch Brasil Classico\build\Database Brasil Classico\common\etc\pesdb\Player.bin"; DestDir: "{userdocs}\Jogos\eFootball PES 2021\sider-brasil-classico\GOGOSZ\Database Brasil Classico\common\etc\pesdb"; Flags: ignoreversion; Check: BrasilClassicoSiderExists
Source: "..\Patch Brasil Classico\build\Database Brasil Classico\common\character0\model\character\appearance\PlayerAppearance.bin"; DestDir: "{userdocs}\Jogos\eFootball PES 2021\sider-brasil-classico\GOGOSZ\Database Brasil Classico\common\character0\model\character\appearance"; Flags: ignoreversion; Check: BrasilClassicoSiderExists
Source: "..\Patch Brasil Classico\build\Database Brasil Classico\common\character0\model\character\uniform\team\UniColor.bin"; DestDir: "{userdocs}\Jogos\eFootball PES 2021\sider-brasil-classico\GOGOSZ\Database Brasil Classico\common\character0\model\character\uniform\team"; Flags: ignoreversion; Check: BrasilClassicoSiderExists
Source: "..\Patch Brasil Classico\build\EDIT00000000-team-strips-fixed"; DestDir: "{localappdata}\Liga Dus Cria\patch-fixes\brasil-classico"; DestName: "EDIT00000000"; Flags: ignoreversion
Source: "..\Patch Brasil Classico\build\effective-playerx-audit.json"; DestDir: "{userdocs}\Jogos\eFootball PES 2021\sider-brasil-classico"; DestName: "auditoria-playerx.json"; Flags: ignoreversion; Check: BrasilClassicoSiderExists
Source: "..\Patch Brasil Classico\build\team-strip-repair-audit.json"; DestDir: "{userdocs}\Jogos\eFootball PES 2021\sider-brasil-classico"; DestName: "auditoria-uniformes-save.json"; Flags: ignoreversion; Check: BrasilClassicoSiderExists
Source: "..\Patch Brasil Classico\build\classic-unicolor-audit.json"; DestDir: "{userdocs}\Jogos\eFootball PES 2021\sider-brasil-classico"; DestName: "auditoria-unicolor.json"; Flags: ignoreversion; Check: BrasilClassicoSiderExists
; Quarto patch independente: Lendas como base e todas as 110 selecoes do 2026.
Source: "..\Patch Lendas Selecoes 2026\build\sider-lendas-selecoes-2026\*"; DestDir: "{userdocs}\Jogos\eFootball PES 2021\sider-lendas-selecoes-2026"; Flags: ignoreversion recursesubdirs createallsubdirs; Check: Pes2021FolderExists
Source: "..\Patch Lendas Selecoes 2026\build\EDIT00000000"; DestDir: "{localappdata}\Liga Dus Cria\patch-fixes\lendas-selecoes-2026"; DestName: "EDIT00000000"; Flags: ignoreversion
Source: "..\Patch Lendas Selecoes 2026\build\merge-audit.json"; DestDir: "{userdocs}\Jogos\eFootball PES 2021\sider-lendas-selecoes-2026"; DestName: "auditoria-mesclagem.json"; Flags: ignoreversion; Check: Pes2021FolderExists
Source: "..\Patch Lendas Selecoes 2026\build\runtime-audit.json"; DestDir: "{userdocs}\Jogos\eFootball PES 2021\sider-lendas-selecoes-2026"; DestName: "auditoria-runtime.json"; Flags: ignoreversion; Check: Pes2021FolderExists

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Registry]
Root: HKCR; Subkey: "Applications\{#MyAppExeName}"; ValueType: string; ValueName: "FriendlyAppName"; ValueData: "Liga Dus Cria"
Root: HKCR; Subkey: "Applications\{#MyAppExeName}\SupportedTypes"; ValueType: string; ValueName: ".torrent"; ValueData: ""
Root: HKCR; Subkey: "Applications\{#MyAppExeName}\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""
Root: HKCR; Subkey: ".torrent\OpenWithList\{#MyAppExeName}"; ValueType: none; ValueName: ""; Flags: uninsdeletekey

[Run]
Filename: "{cmd}"; Parameters: "/C taskkill /IM sider.exe /F >nul 2>&1 & exit /B 0"; StatusMsg: "Encerrando uma sessão antiga do Sider..."; Flags: runhidden waituntilterminated
Filename: "{tmp}\LigaDusCria\vcredist_x64.exe"; Parameters: "/install /quiet /norestart"; StatusMsg: "Instalando Microsoft Visual C++ 64 bits..."; Flags: runhidden waituntilterminated; Tasks: prerequisites
Filename: "{tmp}\LigaDusCria\vcredist_x86.exe"; Parameters: "/install /quiet /norestart"; StatusMsg: "Instalando Microsoft Visual C++ 32 bits..."; Flags: runhidden waituntilterminated; Tasks: prerequisites
Filename: "{tmp}\LigaDusCria\dxwebsetup.exe"; Parameters: "/Q"; StatusMsg: "Instalando componentes do Microsoft DirectX..."; Flags: runhidden waituntilterminated; Tasks: prerequisites
Filename: "{tmp}\LigaDusCria\windowsdesktop-runtime-8-x64.exe"; Parameters: "/install /quiet /norestart"; StatusMsg: "Instalando Microsoft .NET 8 Desktop Runtime..."; Flags: runhidden waituntilterminated; Tasks: controllersupport
Filename: "{tmp}\LigaDusCria\vc_redist-2015-2022-x64.exe"; Parameters: "/install /quiet /norestart"; StatusMsg: "Instalando Microsoft Visual C++ para controles..."; Flags: runhidden waituntilterminated; Tasks: controllersupport
Filename: "{tmp}\LigaDusCria\ViGEmBus_1.22.0.exe"; Parameters: "/quiet /norestart"; StatusMsg: "Instalando driver de controle virtual..."; Flags: runhidden waituntilterminated; Tasks: controllersupport
Filename: "{cmd}"; Parameters: "/C if not exist ""{userdocs}\Jogos\eFootball PES 2021\sider-lendas-selecoes-2026\content"" mklink /J ""{userdocs}\Jogos\eFootball PES 2021\sider-lendas-selecoes-2026\content"" ""{userdocs}\Jogos\eFootball PES 2021\content"" >nul 2>&1 & exit /B 0"; StatusMsg: "Ligando o conteudo compartilhado do patch Lendas + Selecoes 2026..."; Flags: runhidden waituntilterminated; Check: Pes2021FolderExists
Filename: "{app}\{#MyAppExeName}"; Description: "Abrir {#MyAppName}"; Flags: nowait postinstall runasoriginaluser

[Code]
function BrasilClassicoSiderExists: Boolean;
begin
  Result := DirExists(
    ExpandConstant('{userdocs}\Jogos\eFootball PES 2021\sider-brasil-classico')
  );
end;

function Pes2021FolderExists: Boolean;
begin
  Result := DirExists(
    ExpandConstant('{userdocs}\Jogos\eFootball PES 2021')
  );
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
begin
  Exec(
    ExpandConstant('{cmd}'),
    '/C taskkill /IM "Liga Dus Cria.exe" /F >nul 2>&1 & taskkill /IM DS4Windows.exe /F >nul 2>&1 & taskkill /IM sider.exe /F >nul 2>&1 & exit /B 0',
    '',
    SW_HIDE,
    ewWaitUntilTerminated,
    ResultCode
  );
  Result := '';
end;
