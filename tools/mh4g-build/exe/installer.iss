; S7-10: the installer of the Windows program, made with Inno Setup 7.1.1 (its portable mode is enough: nothing is installed to make it).
;   ISCC.exe /DBundle=<dist>\mh4g-genesis /DArt=<dist>\installer-art /DOut=<folder> installer.iss
; One file, no administrator rights: it unpacks the program for the current user and adds it to the Start menu. It carries no game content.
#define Version GetStringFileInfo(Bundle + "\mh4g-genesis.exe", "ProductVersion")
#define Page "https://github.com/ZeroUnoDLC/MH4-GENESIS-SWITCH"

[Setup]
AppId={{6C0B1E0E-6D5B-4B53-9A59-5B7C2B0E7A41}
AppName=MH4 Genesis
AppVersion={#Version}
AppVerName=MH4 Genesis {#Version}
AppPublisher=ZeroUnoDLC
AppPublisherURL={#Page}
AppSupportURL={#Page}/issues
AppUpdatesURL={#Page}/releases/latest
VersionInfoVersion={#Version}
DefaultDirName={autopf}\MH4 Genesis
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
DisableWelcomePage=no
DisableProgramGroupPage=yes
DisableReadyPage=yes
ShowLanguageDialog=auto
WizardStyle=modern dynamic
SetupIconFile={#Art}\mh4g-genesis.ico
UninstallDisplayIcon={app}\mh4g-genesis.exe
WizardImageFile={#Art}\side-202.png,{#Art}\side-336.png,{#Art}\side-534.png
WizardSmallImageFile={#Art}\small-58.png,{#Art}\small-97.png,{#Art}\small-159.png
; with Windows in dark mode, the same images: without these two lines it goes back to its own
WizardImageFileDynamicDark={#Art}\side-202.png,{#Art}\side-336.png,{#Art}\side-534.png
WizardSmallImageFileDynamicDark={#Art}\small-58.png,{#Art}\small-97.png,{#Art}\small-159.png
Compression=lzma2/ultra64
SolidCompression=yes
LZMANumBlockThreads=4
OutputDir={#Out}
OutputBaseFilename=mh4g-genesis-setup

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"; InfoBeforeFile: "installer-es.txt"
Name: "en"; MessagesFile: "compiler:Default.isl"; InfoBeforeFile: "installer-en.txt"

[Messages]
es.WelcomeLabel1=Bienvenido a MH4 Genesis
es.WelcomeLabel2=Se va a instalar [name/ver] en esta PC: el programa que arma, con tu propia copia de Monster Hunter 4 Ultimate de 3DS, el juego para tu Nintendo Switch.%n%nNo hace falta ser administrador ni instalar nada más.
es.ClickNext=Pulsa Siguiente para continuar, o Cancelar para salir.
es.ClickFinish=Pulsa Finalizar para cerrar el instalador.
es.WizardSelectDir=Dónde se instala
es.SelectDirDesc=La carpeta propuesta sirve para casi todo el mundo.
es.SelectDirLabel3=[name] se va a instalar en esta carpeta.
es.SelectDirBrowseLabel=Pulsa Siguiente para seguir, o Examinar para elegir otra.
es.DiskSpaceMBLabel=Ocupa [mb] MB. Para armar el juego hacen falta, además, unos 7 GB libres por un rato.
es.WizardSelectTasks=Un último detalle
es.SelectTasksDesc=Cómo quieres abrir el programa.
es.SelectTasksLabel2=Marca lo que quieras y pulsa Siguiente. También queda en el menú Inicio.
es.InstallingLabel=Copiando los archivos. Tarda menos de un minuto.
es.ExitSetupMessage=Todavía no terminó. Si sales ahora, el programa no queda instalado.%n%n¿Salir?
es.ConfirmUninstall=¿Quieres quitar %1 de esta PC?%n%nLo que ya copiaste a la tarjeta SD no se toca.
es.WizardInfoBefore=Antes de empezar
es.InfoBeforeLabel=Lo que conviene saber, en un minuto.
es.InfoBeforeClickLabel=Cuando lo hayas leído, pulsa Siguiente.
es.FinishedHeadingLabel=Ya está instalado
es.FinishedLabel=Falta el paso importante: armar tu copia del juego. El programa te guía página por página. Lo encuentras también en el menú Inicio, como MH4 Genesis.
en.WelcomeLabel1=Welcome to MH4 Genesis
en.WelcomeLabel2=This will install [name/ver] on this PC: the program that builds the game for your Nintendo Switch from your own 3DS copy of Monster Hunter 4 Ultimate.%n%nYou do not need to be an administrator or to install anything else.
en.DiskSpaceMBLabel=It takes [mb] MB. Building the game also needs about 7 GB free for a while.
en.ConfirmUninstall=Do you want to remove %1 from this PC?%n%nWhat you already copied to the SD card is not touched.
en.WizardInfoBefore=Before you start
en.InfoBeforeLabel=What is good to know, in one minute.
en.InfoBeforeClickLabel=When you have read it, press Next.
en.FinishedHeadingLabel=It is installed
en.FinishedLabel=The important step comes now: building your copy of the game. The program guides you page by page. You will also find it in the Start menu, as MH4 Genesis.

[CustomMessages]
es.Desktop=Poner un ícono en el escritorio
en.Desktop=Put an icon on the desktop
es.Shortcuts=Accesos directos:
en.Shortcuts=Shortcuts:
es.OpenNow=Abrir MH4 Genesis ahora
en.OpenNow=Open MH4 Genesis now
es.About=Arma tu copia del juego para la Switch
en.About=Build your copy of the game for the Switch

[Tasks]
Name: "desktop"; Description: "{cm:Desktop}"; GroupDescription: "{cm:Shortcuts}"

[InstallDelete]
; an earlier version's files: nothing of the player's is ever kept in these two folders
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\payload"

[Files]
Source: "{#Bundle}\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\MH4 Genesis"; Filename: "{app}\mh4g-genesis.exe"; Parameters: "--lang {language}"; Comment: "{cm:About}"; AppUserModelID: "ZeroUnoDLC.MH4Genesis"
Name: "{autodesktop}\MH4 Genesis"; Filename: "{app}\mh4g-genesis.exe"; Parameters: "--lang {language}"; Comment: "{cm:About}"; AppUserModelID: "ZeroUnoDLC.MH4Genesis"; Tasks: desktop

[Run]
Filename: "{app}\mh4g-genesis.exe"; Parameters: "--lang {language}"; Description: "{cm:OpenNow}"; Flags: nowait postinstall skipifsilent
