[Setup]
AppId=JameelEdu.TeacherPigeonholeCabinet
AppName=Teacher Pigeonhole Cabinet
AppVersion=1.0.0
AppPublisher=JameelEdu
DefaultDirName={localappdata}\Programs\JameelEdu\Teacher Pigeonhole Cabinet
DefaultGroupName=Teacher Pigeonhole Cabinet
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=Release
OutputBaseFilename=Teacher_Pigeonhole_Cabinet_v1.0.0_Setup
SetupIconFile=icons\Teacher_Pigeonhole_Cabinet.ico
UninstallDisplayIcon={app}\Teacher_Pigeonhole_Cabinet.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Files]
Source: "dist_streamlined\Teacher_Pigeonhole_Cabinet\Teacher_Pigeonhole_Cabinet.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist_streamlined\Teacher_Pigeonhole_Cabinet\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "dist_streamlined\Teacher_Pigeonhole_Cabinet\Third_Party_Licences\*"; DestDir: "{app}\Third_Party_Licences"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "dist_streamlined\Teacher_Pigeonhole_Cabinet\THIRD_PARTY_NOTICES.txt"; DestDir: "{app}"; Flags: ignoreversion

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Icons]
Name: "{autoprograms}\Teacher Pigeonhole Cabinet"; Filename: "{app}\Teacher_Pigeonhole_Cabinet.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\Teacher Pigeonhole Cabinet"; Filename: "{app}\Teacher_Pigeonhole_Cabinet.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\Teacher_Pigeonhole_Cabinet.exe"; Description: "Launch Teacher Pigeonhole Cabinet"; Flags: nowait postinstall skipifsilent
