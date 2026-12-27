; Inno Setup script for FORENSIC v1.0.0 (Windows x64)
; Produces: release\FORENSIC_Setup_v1.0.0_x64.exe

#define MyAppName "FORENSIC"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Nikhil Nayak"
#define MyAppExeName "FORENSIC.exe"

[Setup]
AppId={{8D4F6A2E-9C1B-4E7A-A2D5-3F1B8E6C4D90}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppCopyright=Copyright (c) 2026 Nikhil Nayak. All rights reserved.
VersionInfoCompany=Nikhil Nayak
VersionInfoDescription=FORENSIC - Digital Forensics and Data Recovery Platform
VersionInfoProductName=FORENSIC
VersionInfoProductVersion=1.0.0
VersionInfoCopyright=Copyright (c) 2026 Nikhil Nayak
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=release
OutputBaseFilename=FORENSIC_Setup_v1.0.0_x64
SetupIconFile=frontend\assets\forensic_logo.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
LicenseFile=release\LICENSE.txt
InfoBeforeFile=release\RELEASE_NOTES.txt

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Messages]
WelcomeLabel2=This will install FORENSIC v1.0.0 on your computer.%n%nDeveloped by Nikhil Nayak%nCopyright © 2026 Nikhil Nayak. All rights reserved.%n%nIt is recommended that you close all other applications before continuing.
FinishedLabelNoIcons=Setup has finished installing FORENSIC on your computer.%n%nDeveloped by Nikhil Nayak
FinishedLabel=Setup has finished installing FORENSIC on your computer. The application may be launched by selecting the installed shortcuts.%n%nDeveloped by Nikhil Nayak
BeveledLabel=Developed by Nikhil Nayak — FORENSIC v1.0.0

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "dist\FORENSIC\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "FORENSIC_User_Manual.pdf"; DestDir: "{app}"; Flags: ignoreversion
Source: "release\LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "release\THIRD_PARTY_LICENSES.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\User Manual (PDF)"; Filename: "{app}\FORENSIC_User_Manual.pdf"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  UserDataDir: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    UserDataDir := ExpandConstant('{localappdata}\FORENSIC');
    if DirExists(UserDataDir) then
    begin
      if MsgBox('Do you want to remove local FORENSIC settings, case records, and logs?' + #13#10 +
                'Your original forensic images and exported recovered files will NOT be deleted.',
                mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      begin
        DelTree(UserDataDir, True, True, True);
      end;
    end;
  end;
end;
