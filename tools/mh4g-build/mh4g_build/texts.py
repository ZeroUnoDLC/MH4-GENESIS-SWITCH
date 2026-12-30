"""Every text of the window, in Spanish and in English, side by side so that neither is left behind (tests/test_texts.py)."""

T = {
    # --- the frame ---
    "title": ("MH4 Genesis: tu copia para la Switch", "MH4 Genesis: your copy for the Switch"),
    "side_note": ("versión {v} (modificada)\nHecho por fans, no oficial", "version {v} (modified)\nMade by fans, unofficial"),
    "step_start": ("Inicio", "Start"),
    "step_files": ("Tu juego", "Your game"),
    "step_textures": ("Texturas HD", "HD textures"),
    "step_target": ("Dónde guardarlo", "Where to save it"),
    "step_review": ("Repaso", "Review"),
    "step_work": ("Instalación", "Installation"),
    "back": ("Atrás", "Back"),
    "next": ("Siguiente", "Next"),
    "begin": ("Empezar", "Begin"),
    "close": ("Cerrar", "Close"),
    "cancel": ("Detener", "Stop"),
    "choose": ("Elegir archivo…", "Choose file…"),
    "change": ("Cambiar…", "Change…"),
    # --- start ---
    "start_h": ("¿Qué quieres hacer?", "What do you want to do?"),
    "start_p": ("Este programa arma el juego para tu Switch a partir de tu propia copia de Monster Hunter 4 Ultimate de 3DS. Todo pasa en "
                "esta PC: no trae el juego y no envía nada a internet.",
                "This program builds the game for your Switch from your own 3DS copy of Monster Hunter 4 Ultimate. Everything happens on this "
                "PC: it does not come with the game and it sends nothing to the internet."),
    "do_game": ("Instalar el juego", "Install the game"),
    "do_game_p": ("La primera vez, o para actualizar a una versión nueva del programa. Tu partida guardada no se toca.",
                  "The first time, or to update to a new version of the program. Your saved game is not touched."),
    "do_tex": ("Agregar texturas HD", "Add HD textures"),
    "do_tex_p": ("El juego ya está en tu tarjeta SD y quieres sumarle un paquete de texturas. No hay que armarlo de nuevo.",
                 "The game is already on your SD card and you want to add a texture pack. There is no need to build it again."),
    "need_h": ("Ten esto a mano", "Have this ready"),
    "need_game": ("Tu juego base, versión europea (.3ds, .cci o .cxi)\nSu actualización v1.1.0 (.cia)\nLa tarjeta SD de la Switch, con 3 GB libres "
                  "(6 GB es más cómodo)\nUna Switch 1 que ya abra aplicaciones homebrew",
                  "Your base game, European version (.3ds, .cci or .cxi)\nIts v1.1.0 update (.cia)\nThe Switch's SD card, with 3 GB free "
                  "(6 GB is more comfortable)\nA Switch 1 that already opens homebrew applications"),
    "need_tex": ("El paquete de texturas: su carpeta, su .zip o un .hdpk\nLa tarjeta SD de la Switch",
                 "The texture pack: its folder, its .zip or an .hdpk\nThe Switch's SD card"),
    "credits": ("Runtime: 4u-native, de khorne-hub (GPL-3.0 o posterior, con términos adicionales), modificado aquí.\nRecompilador y port: "
                "MH4UltimateDC, de CompaLarios18 (GPL-3.0 o posterior).\nVulkan: NXVK, de PalindromicBreadLoaf (sobre Mesa).   Compilador: "
                "devkitA64 y libnx, de devkitPro y switchbrew.",
                "Runtime: 4u-native, by khorne-hub (GPL-3.0-or-later with additional terms), modified here.\nRecompiler and port: "
                "MH4UltimateDC, by CompaLarios18 (GPL-3.0-or-later).\nVulkan: NXVK, by PalindromicBreadLoaf (on Mesa).   Compiler: "
                "devkitA64 and libnx, by devkitPro and switchbrew."),
    "licences": ("Créditos y licencias", "Credits and licences"),
    # --- files ---
    "files_h": ("Elige los dos archivos de tu juego", "Choose your game's two files"),
    "files_p": ("Tienen que salir de tu propio juego y estar descifrados. Si los eliges al revés no pasa nada: el programa los reconoce y los acomoda.",
                "They must come from your own game and be decrypted. If you mix them up it does not matter: the program recognises them and puts "
                "each in its place."),
    "slot_base": ("Juego base", "Base game"),
    "slot_base_p": ("Termina en .3ds, .cci o .cxi. Suele pesar entre 3 y 4 GB.", "It ends in .3ds, .cci or .cxi. It usually takes 3 to 4 GB."),
    "slot_update": ("Actualización v1.1.0", "v1.1.0 update"),
    "slot_update_p": ("Termina en .cia. Pesa unos 50 MB.", "It ends in .cia. It takes about 50 MB."),
    "ok_base": ("Es el juego base europeo.", "This is the European base game."),
    "ok_update": ("Es la actualización europea v1.1.0.", "This is the European v1.1.0 update."),
    "bad_usa": ("Es la versión norteamericana (USA). Por ahora sólo funciona la europea (EUR), y las dos partes tienen que ser de ella.",
                "This is the North American version (USA). For now only the European one (EUR) works, and both parts must be from it."),
    "bad_other-game": ("Es otro juego, o una región que todavía no funciona. Hace falta Monster Hunter 4 Ultimate europeo (EUR).",
                       "This is another game, or a region that does not work yet. The European (EUR) Monster Hunter 4 Ultimate is needed."),
    "bad_other-version": ("Es una actualización del juego, pero no la v1.1.0. Hace falta esa.", "This is an update of the game, but not v1.1.0. That one is needed."),
    "bad_encrypted": ("El archivo está cifrado y así no se puede leer. Vuelve a sacarlo de tu consola descifrado; este programa no descifra.",
                      "The file is encrypted and cannot be read like this. Dump it again from your console, decrypted; this program does not decrypt."),
    "bad_compressed": ("Es un archivo comprimido (.zip, .7z o .rar). Descomprímelo y elige lo que sale de adentro.",
                       "This is a compressed file (.zip, .7z or .rar). Unpack it and choose what comes out."),
    "bad_missing": ("No encuentro ese archivo. ¿Se movió o cambió de nombre?", "That file is not there. Was it moved or renamed?"),
    "bad_unknown": ("Esto no es un archivo de juego de 3DS, o está incompleto.", "This is not a 3DS game file, or it is incomplete."),
    "bad_twice": ("Ese es el mismo tipo de archivo que ya elegiste. Falta el otro: {what}.", "That is the same kind of file you already chose. The other one is missing: {what}."),
    "kind_dump": ("Juego de 3DS", "3DS game"),
    "kind_all": ("Todos los archivos", "All files"),
    # --- textures ---
    "tex_h": ("¿Quieres texturas HD?", "Do you want HD textures?"),
    "tex_only_h": ("Elige tu paquete de texturas", "Choose your texture pack"),
    "tex_none": ("Sin texturas HD", "No HD textures"),
    "tex_none_p": ("El juego se ve con sus texturas originales. Es lo más simple, y puedes agregarlas otro día.",
                   "The game uses its original textures. This is the simplest, and you can add them another day."),
    "tex_have": ("Tengo un paquete de texturas", "I have a texture pack"),
    "tex_have_p": ("El programa lo convierte y lo pone en su lugar. No trae ninguno: tiene que ser tuyo.",
                   "The program converts it and puts it in its place. It does not come with one: it must be yours."),
    "tex_folder": ("Elegir carpeta…", "Choose folder…"),
    "tex_file": ("Elegir .zip o .hdpk…", "Choose .zip or .hdpk…"),
    "tex_wait": ("Revisando el paquete…", "Checking the pack…"),
    "tex_ok": ("{n} texturas listas para usar. Ocuparán {mb} en la tarjeta.", "{n} textures ready to use. They will take {mb} on the card."),
    "tex_ok_hdpk": ("Paquete ya convertido, con {n} texturas ({mb}). Sólo hay que copiarlo.",
                    "Already converted pack, with {n} textures ({mb}). It only has to be copied."),
    "tex_skipped": ("Imágenes que no se usan: {n} ({why}).", "Images not used: {n} ({why})."),
    "why_name": ("con un nombre que el juego no conoce: {n}", "with a name the game does not know: {n}"),
    "why_capitals": ("con .PNG en mayúsculas: {n}", "with .PNG in capitals: {n}"),
    "why_dds": (".dds que el paquete no habilita: {n}", ".dds the pack does not enable: {n}"),
    "why_ktx": (".ktx, que no se convierten: {n}", ".ktx, which are not converted: {n}"),
    "why_outside": ("fuera de la carpeta del pack.json: {n}", "outside pack.json's folder: {n}"),
    "why_excluded": ("en carpetas que dejaste fuera: {n}", "in folders you left out: {n}"),
    "tex_leave": ("Carpetas del paquete que no quieres usar (opcional, separadas por comas):", "Folders of the pack you do not want (optional, separated by commas):"),
    "tex_leave_do": ("Aplicar", "Apply"),
    "tex_how_h": ("Cómo tiene que ser el paquete", "What the pack must look like"),
    "tex_tree": ("Mi paquete  (una carpeta o un .zip)\n├─ pack.json   (sólo si el paquete lo trae)\n├─ Armas\n│   └─ tex1_64x64_0123456789ABCDEF_13.png\n"
                 "└─ Mapas\n    └─ Aldea\n        └─ tex1_128x128_FEDCBA9876543210_12.png",
                 "My pack  (a folder or a .zip)\n├─ pack.json   (only if the pack has one)\n├─ Weapons\n│   └─ tex1_64x64_0123456789ABCDEF_13.png\n"
                 "└─ Maps\n    └─ Village\n        └─ tex1_128x128_FEDCBA9876543210_12.png"),
    "tex_rules": ("Son los paquetes para Azahar o Citra.\n"
                  "Lo que cuenta es el nombre de cada imagen: empieza con tex1_ y termina en .png. No lo cambies.\n"
                  "Las carpetas de adentro pueden llamarse como quieras y estar una dentro de otra.\n"
                  "Si trae pack.json, déjalo donde venía.\n"
                  "¿Es un .rar o un .7z? Descomprímelo antes y elige la carpeta.",
                  "These are the packs made for Azahar or Citra.\n"
                  "What counts is each image's name: it starts with tex1_ and ends in .png. Do not change it.\n"
                  "The folders inside can have any name and be one inside another.\n"
                  "If it has a pack.json, leave it where it was.\n"
                  "Is it a .rar or a .7z? Unpack it first and choose the folder."),
    "kind_pack": ("Paquete de texturas", "Texture pack"),
    "hint_files": ("Hacen falta los dos archivos correctos.", "The two right files are needed."),
    "hint_file": ("Falta: {what}.", "Missing: {what}."),
    "hint_tex": ("Elige el paquete, o sigue sin texturas HD.", "Choose the pack, or continue without HD textures."),
    "hint_tex_only": ("Elige el paquete.", "Choose the pack."),
    "hint_sd": ("Falta la tarjeta SD.", "The SD card is missing."),
    "hint_folder": ("Falta elegir la carpeta.", "Choose the folder."),
    "hint_replace": ("Marca la casilla para reemplazar el paquete anterior.", "Tick the box to replace the earlier pack."),
    # --- target ---
    "target_h": ("¿Dónde lo guardo?", "Where should it go?"),
    "to_sd": ("En la tarjeta SD de la Switch", "On the Switch's SD card"),
    "to_sd_p": ("Ponla en el lector de la PC. El programa copia cada cosa a su lugar.", "Put it in the PC's reader. The program copies everything to its place."),
    "to_folder": ("En una carpeta de esta PC", "In a folder on this PC"),
    "to_folder_p": ("Después lo copias tú a la tarjeta. Sirve si no tienes lector y pasas los archivos por cable, por ejemplo con DBI.",
                    "You copy it to the card yourself later. Useful if you have no reader and send the files by cable, for example with DBI."),
    "sd_searching": ("Todavía no veo ninguna tarjeta. Ponla en el lector: esta lista se actualiza sola.",
                     "No card yet. Put it in the reader: this list refreshes by itself."),
    "sd_line": ("{letter}:  {label}  ({free} libres)", "{letter}:  {label}  ({free} free)"),
    "sd_nolabel": ("sin nombre", "no name"),
    "sd_ok": ("Parece la tarjeta de una Switch.", "This looks like a Switch's card."),
    "sd_doubt": ("En esta unidad no hay carpetas de una Switch. Comprueba que sea la tarjeta correcta.",
                 "This drive has no Switch folders. Make sure it is the right card."),
    "sd_format": ("La unidad {letter}: no está en FAT32 ni exFAT, y la Switch no la lee.", "Drive {letter}: is not FAT32 or exFAT, and the Switch cannot read it."),
    "sd_space": ("A la unidad {letter}: le falta espacio: tiene {free} libres y hacen falta {need}.", "Drive {letter}: needs more room: it has {free} free and {need} are needed."),
    "folder_pick": ("Elegir carpeta…", "Choose folder…"),
    "folder_ok": ("Se creará ahí una carpeta sd con todo listo para copiar.", "A folder called sd will be made there with everything ready to copy."),
    "folder_space": ("A ese disco le falta espacio: tiene {free} libres y hacen falta {need}.", "That disk needs more room: it has {free} free and {need} are needed."),
    "tex_there": ("Ahí ya hay un paquete de texturas ({name}). El juego sólo usa uno.", "There is already a texture pack there ({name}). The game only uses one."),
    "tex_replace": ("Reemplazarlo por el nuevo", "Replace it with the new one"),
    # --- review ---
    "review_h": ("Todo listo para empezar", "Everything is ready"),
    "rev_game": ("Juego base", "Base game"),
    "rev_update": ("Actualización", "Update"),
    "rev_tex": ("Texturas HD", "HD textures"),
    "rev_to": ("Se guarda en", "Saved to"),
    "rev_time": ("Tiempo", "Time"),
    "rev_sd": ("Tarjeta SD ({letter}:)", "SD card ({letter}:)"),
    "rev_time_game": ("Unos 8 minutos en una PC rápida; de 15 a 30 en un portátil", "About 8 minutes on a fast PC; 15 to 30 on a laptop"),
    "rev_time_tex": ("Unos minutos más por las texturas", "A few more minutes for the textures"),
    "rev_time_only": ("Unos minutos, según el tamaño del paquete", "A few minutes, depending on the pack's size"),
    "rev_tips": ("No saques la tarjeta SD hasta que termine.\nSi es un portátil, enchúfalo.\nPuedes seguir usando la PC: irá un poco más lenta.\nTu partida guardada no se toca.",
                 "Do not take the SD card out until it ends.\nOn a laptop, plug it in.\nYou can keep using the PC: it will be a bit slower.\nYour saved game is not touched."),
    # --- work ---
    "work_h": ("Armando tu copia", "Building your copy"),
    "work_tex_h": ("Preparando las texturas", "Preparing the textures"),
    "work_left": ("{pct} %  ·  quedan {left}", "{pct}%  ·  {left} left"),
    "work_stop": ("Deteniendo…", "Stopping…"),
    "s_check": ("Revisar tus archivos", "Check your files"),
    "s_data": ("Preparar los datos del juego", "Prepare the game's data"),
    "s_translate": ("Traducir el código del juego", "Translate the game's code"),
    "s_compile": ("Compilarlo para la Switch", "Compile it for the Switch"),
    "s_link": ("Armar el programa", "Put the program together"),
    "s_copy": ("Copiar todo y comprobar la copia", "Copy everything and check the copy"),
    "s_textures": ("Convertir y copiar las texturas", "Convert and copy the textures"),
    "details_show": ("Ver detalles técnicos", "Show technical details"),
    "details_hide": ("Ocultar detalles técnicos", "Hide technical details"),
    "stop_q": ("¿Detener la instalación?\n\nTu partida guardada no se toca. Para jugar habrá que empezar de nuevo.", "Stop the installation?\n\nYour saved game is not touched. To play, you will have to start again."),
    # --- done ---
    "done_h": ("¡Listo! Ya puedes jugar", "Done! You can play now"),
    "done_tex_h": ("¡Listo! Las texturas están en su lugar", "Done! The textures are in place"),
    "done_eject": ("En Windows, expulsa la tarjeta SD (clic derecho sobre ella, Expulsar) y ponla en la Switch.",
                   "In Windows, eject the SD card (right click on it, Eject) and put it in the Switch."),
    "done_copy": ("Abre la carpeta de abajo y copia la carpeta switch a la tarjeta SD, fuera de cualquier otra carpeta. Si Windows o DBI preguntan si "
                  "combinar carpetas, responde que sí.",
                  "Open the folder below and copy the switch folder to the SD card, outside any other folder. If Windows or DBI asks whether to merge "
                  "folders, say yes."),
    "done_open": ("En la Switch, mantén apretado el botón R y abre cualquier juego instalado. Suelta R cuando aparezca hbmenu, la lista de homebrew. "
                  "No entres desde el Álbum: ahí no alcanza la memoria.",
                  "On the Switch, hold the R button and open any installed game. Let go of R when hbmenu, the homebrew list, appears. Do not enter from "
                  "the Album: there is not enough memory there."),
    "done_pick": ("Elige mh4g-genesis. Tiene el ícono de tu juego.", "Choose mh4g-genesis. It has your game's icon."),
    "done_first": ("La primera vez en cada lugar se traba un poco: la consola está preparando los gráficos. Después se pasa.",
                   "The first time in each place it stutters a little: the console is preparing the graphics. After that it goes away."),
    "done_tex": ("Las texturas HD se activan solas al abrir el juego.", "The HD textures turn on by themselves when the game opens."),
    "done_keys": ("L3 (apretar la palanca izquierda): menú de imagen.   R3: mostrar u ocultar la pantalla táctil.\nPara salir: guarda en el juego y "
                  "mantén ZL, ZR, L, R, + y − a la vez.",
                  "L3 (press the left stick): image menu.   R3: show or hide the touch screen.\nTo leave: save in the game and hold ZL, ZR, L, R, + and "
                  "− together."),
    "done_never": ("No compartas nunca lo que se creó (mh4g-genesis.nro y la carpeta game): lleva código y datos de tu juego.",
                   "Never share what was made (mh4g-genesis.nro and the game folder): it holds your game's code and data."),
    "open_folder": ("Abrir la carpeta", "Open the folder"),
    # --- failed ---
    "fail_h": ("No se pudo terminar", "It could not finish"),
    "stopped_h": ("Instalación detenida", "Installation stopped"),
    "stopped_p": ("Detuviste la instalación. Puedes volver atrás y empezar de nuevo cuando quieras.", "You stopped the installation. You can go back and start again whenever you like."),
    "fail_do": ("Qué puedes hacer", "What you can do"),
    "fail_retry": ("Volver a intentar", "Try again"),
    "fail_anyway": ("Seguir de todos modos", "Continue anyway"),
    "fail_copy": ("Copiar los detalles", "Copy the details"),
    "fail_copied": ("Copiado", "Copied"),
    "fix_any": ("Copia los detalles y cuéntalo en la página del proyecto (github.com/ZeroUnoDLC/MH4-GENESIS-SWITCH/issues). No adjuntes archivos del juego.",
                "Copy the details and report it on the project's page (github.com/ZeroUnoDLC/MH4-GENESIS-SWITCH/issues). Do not attach game files."),
    "fix_integrity": ("El archivo está dañado o incompleto. Vuelve a sacarlo de tu consola, o cópialo otra vez si vino de otro disco.",
                      "The file is damaged or incomplete. Dump it again from your console, or copy it again if it came from another disk."),
    "fix_romfs-unknown": ("Los datos del juego no son los de la copia europea conocida: puede ser una copia dañada o con mods. Usa una sin modificar. "
                          "Si sabes que está bien, puedes seguir, pero nadie lo probó.",
                          "The game's data is not that of the known European copy: it may be damaged or have mods. Use an unmodified one. If you know it is "
                          "fine you can continue, but nobody has tested it."),
    "fix_space": ("Libera espacio en ese disco y vuelve a intentarlo.", "Free some room on that disk and try again."),
    "fix_card": ("Comprueba que la tarjeta esté bien puesta y tenga espacio. Si vuelve a pasar, prueba con otro lector: puede estar fallando.",
                 "Check that the card is properly in and has room. If it happens again, try another reader: it may be failing."),
    "fix_incomplete": ("Vuelve a instalar el programa. Si tu antivirus borró algún archivo, revisa su historial.",
                       "Install the program again. If your antivirus removed a file, check its history."),
    "fix_pack": ("Vuelve atrás y elige otro paquete, o sigue sin texturas HD: puedes agregarlas otro día.",
                 "Go back and choose another pack, or continue without HD textures: you can add them another day."),
}
FIXES = {"integrity": "fix_integrity", "romfs-unknown": "fix_romfs-unknown", "disk-full": "fix_space", "work-space": "fix_space", "sd-space": "fix_space",
         "card-bad": "fix_card", "sd-gone": "fix_card", "disk": "fix_card", "incomplete": "fix_incomplete"}


def get(key, lang, **values):
    text = T[key][0 if lang == "es" else 1]
    return text.format(**values) if values else text


def fix_for(key):
    return "fix_pack" if key.startswith(("pack-", "hdpk-")) else FIXES.get(key, "fix_any")


def size(n, lang):
    """1.4 GB, 320 MB; with a decimal comma in Spanish."""
    s = f"{n / (1 << 30):.1f} GB" if n >= 1 << 30 else f"{max(1, round(n / (1 << 20)))} MB"
    return s.replace(".", ",") if lang == "es" else s


def number(n, lang):
    s = f"{n:,}"
    return s.replace(",", "\u00a0") if lang == "es" else s


def windows_language():
    """'es' when Windows is in Spanish, else 'en'."""
    try:
        import ctypes
        return "es" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x0A else "en"
    except Exception:
        return "en"
