; ========================================================
; Script Inno Setup — Tạo bộ cài đặt SpriteNormalizer_Setup.exe
; Đặc tính quan trọng:
; - Cài đặt chương trình vào thư mục riêng ({autopf}\SpriteNormalizer)
; - KHÔNG bao giờ ghi đè hoặc xóa dữ liệu người dùng tại %LOCALAPPDATA%\SpriteNormalizer
;   (CSDL SQLite, config.json, khóa bảo mật DPAPI, model AI Local đã tải).
; ========================================================

#define MyAppName "Sprite Normalizer & AI Studio"
#define MyAppVersion "2.0.0"
#define MyAppPublisher "UET AI Sprite Normalizer Team"
#define MyAppExeName "SpriteNormalizer.exe"
#define MySourceDir "..\dist\SpriteNormalizer"

[Setup]
; Mã định danh cố định giúp Inno Setup nhận diện nâng cấp phiên bản an toàn
AppId={{8D6E4C9A-7B12-4F5A-9C31-2E8A9B4D10F2}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\SpriteNormalizer
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
; Cho phép cài đặt ở mức người dùng không bắt buộc quyền Administrator, vẫn cho phép chọn cài toàn máy nếu cần
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist\installer
OutputBaseFilename=SpriteNormalizer_Setup_{#MyAppVersion}
Compression=lzma2/normal
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; Chỉ đóng gói thư mục chương trình do PyInstaller --onedir tạo ra
Source: "{#MySourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
