# -*- mode: python ; coding: utf-8 -*-
"""Build de l'exécutable : python -m PyInstaller --noconfirm packaging/livechat-desktop.spec

Produit selon le système :
- Windows : dist/livechat-desktop-windows.exe   (un seul fichier, se met à jour tout seul)
- Linux   : dist/livechat-desktop-linux         (un seul fichier, se met à jour tout seul)
            dist/livechat-desktop/              (dossier, mis dans /opt par le .deb : démarre plus vite)
- macOS   : dist/LiveChat Desktop.app

Lancer `hatch build` avant : il écrit livechat_desktop/_version.py (la version vient du tag git).

ALLÈGEMENT : PyQt6 embarque tout Qt (3D, QML, contrôles Quick, traductions, outils de dev de
Chromium...). L'appli n'utilise que les widgets, le moteur web et le lecteur vidéo : le reste est
retiré ci-dessous. Après toute modification, `livechat-desktop --self-test` vérifie qu'il ne manque
rien (la CI le lance sur chaque exécutable).
"""
import os
import re
import sys

ROOT = os.path.dirname(SPECPATH)
PKG = os.path.join(ROOT, "livechat_desktop")
ICON = os.path.join(PKG, "assets", "icons", "wilson_maillard.png")

IS_WINDOWS = sys.platform == "win32"
IS_MACOS = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")


def read_version():
    try:
        with open(os.path.join(PKG, "_version.py"), encoding="utf-8") as f:
            return re.search(r"__version__ = version = '([^']+)'", f.read()).group(1)
    except (OSError, AttributeError):
        return "0.0.0"


VERSION = read_version()

# Modules Qt jamais utilisés (ni par l'appli, ni par le moteur web ou le lecteur vidéo)
UNUSED_QT_MODULES = (
    "3DAnimation|3DCore|3DExtras|3DInput|3DLogic|3DQuick\\w*|3DRender|Bluetooth|Charts\\w*|"
    "DataVisualization\\w*|Designer\\w*|Graphs\\w*|Help|HttpServer|LabsAnimation|LabsFolderListModel|"
    "LabsPlatform|LabsQmlModels|LabsSettings|LabsSharedImage|LabsSynchronizer|LabsWavefrontMesh|Lottie\\w*|"
    "Location|Nfc|Pdf\\w*|Quick3D\\w*|QuickControls2\\w*|QuickDialogs2\\w*|QuickEffects|QuickParticles|"
    "QuickTemplates2|QuickTest|QuickTimeline\\w*|QuickVectorImage\\w*|RemoteObjects\\w*|Scxml\\w*|Sensors\\w*|"
    "SerialBus|SerialPort|ShaderTools|SpatialAudio|Sql|StateMachine\\w*|Test|TextToSpeech|UiTools|"
    "VirtualKeyboard\\w*|WebEngineQuick\\w*|WebSockets|WebView\\w*|MultimediaQuick|QuickWidgets3D"
)

DROP_PATTERNS = [re.compile(p) for p in (
    # Fichiers QML : l'appli n'a aucune interface QML
    r"[/\\]Qt6[/\\]qml[/\\]",
    # Traductions des boîtes de dialogue Qt (l'appli a ses propres textes), sauf les langues du moteur web
    r"[/\\]Qt6[/\\]translations[/\\](?!qtwebengine_locales)",
    # Outils de développement de Chromium (F12) : jamais ouverts
    r"qtwebengine_devtools_resources",
    # Bibliothèques des modules inutilisés : QtQuick3D.framework, libQt6Quick3D.so.6, Qt6Quick3D.dll...
    rf"(?:^|[/\\])(?:lib)?Qt6?(?:{UNUSED_QT_MODULES})(?:\.framework|\.so|\.dll|\.dylib|[/\\])",
    # Plugins inutiles : géolocalisation, capteurs, bases de données, debug QML, formats d'image exotiques
    r"[/\\]plugins[/\\](?:position|sensors|sqldrivers|qmltooling|texttospeech|virtualkeyboard|"
    r"geoservices|canbus|designer|scenegraph|qmllint|assetimporters|renderers|sceneparsers|"
    r"geometryloaders|renderplugins|webview)[/\\]",
    r"[/\\]plugins[/\\]imageformats[/\\].*(?:pdf|tiff|tga|wbmp|icns|heif|jp2|macjp2)",
    # Linux : l'appli force X11 (xcb), les plateformes Wayland/eglfs/vnc ne servent pas
    r"[/\\]plugins[/\\](?:wayland-\w+|egldeviceintegrations)[/\\]",
    r"[/\\]plugins[/\\]platforms[/\\]lib[\w-]*(?:wayland|eglfs|linuxfb|vnc|vkkhrdisplay)[\w-]*\.so",
)]

# Langues du moteur web : il en faut au moins une, on garde l'anglais (secours) et le français
KEEP_WEBENGINE_LOCALES = {"en-US.pak", "fr.pak"}
WEBENGINE_LOCALE = re.compile(r"qtwebengine_locales[/\\]([^/\\]+\.pak)$")


def is_needed(entry):
    dest = "/" + entry[0]
    source = entry[1] or ""
    for path in (dest, source):
        locale = WEBENGINE_LOCALE.search(path)
        if locale:
            return locale.group(1) in KEEP_WEBENGINE_LOCALES
    return not any(p.search(dest) or p.search(source) for p in DROP_PATTERNS)


a = Analysis(
    [os.path.join(PKG, "__main__.py")],
    pathex=[ROOT],
    datas=[
        (os.path.join(PKG, "assets"), "livechat_desktop/assets"),
        (os.path.join(PKG, "providers", "scripts"), "livechat_desktop/providers/scripts"),
    ],
    # Modules Python inutiles à l'exécution
    excludes=["tkinter", "unittest", "pydoc", "pydoc_data", "setuptools", "pkg_resources", "_pyrepl",
              "PyQt6.QtQml", "PyQt6.QtQuick", "PyQt6.QtQuickWidgets", "PyQt6.QtDBus", "PyQt6.QtTest"],
    noarchive=False,
)

dropped = [e for e in a.binaries + a.datas if not is_needed(e)]
a.binaries = [e for e in a.binaries if is_needed(e)]
a.datas = [e for e in a.datas if is_needed(e)]
print(f"[livechat] version {VERSION} : {len(dropped)} fichiers Qt inutiles retirés")

pyz = PYZ(a.pure)

# Pas de strip : celui d'Ubuntu 22.04 (binutils 2.38) abîme les bibliothèques FFmpeg de Qt
# (« ELF load command address/offset not page-aligned ») et la vidéo ne marche plus
STRIP = False

if IS_WINDOWS or IS_LINUX:
    # Un seul fichier : c'est ce qui se télécharge et se remplace lors des mises à jour
    EXE(
        pyz, a.scripts, a.binaries, a.datas, [],
        name="livechat-desktop-windows" if IS_WINDOWS else "livechat-desktop-linux",
        icon=ICON, console=False, strip=STRIP, upx=False,
    )

if IS_LINUX or IS_MACOS:
    # Dossier : pour le .deb (Linux) et l'app (macOS), pas de décompression à chaque lancement
    exe = EXE(
        pyz, a.scripts, [],
        exclude_binaries=True,
        name="livechat-desktop",
        icon=ICON, console=False, strip=STRIP, upx=False,
    )
    coll = COLLECT(exe, a.binaries, a.datas, name="livechat-desktop", strip=STRIP, upx=False)

    if IS_MACOS:
        BUNDLE(
            coll,
            name="LiveChat Desktop.app",
            icon=ICON,
            bundle_identifier="io.github.ginbotahksy.livechat-desktop",
            version=VERSION,
            info_plist={
                "CFBundleDisplayName": "LiveChat Desktop",
                "CFBundleShortVersionString": VERSION,
                "CFBundleVersion": VERSION,
                # Appli de barre des menus : pas d'icône dans le Dock
                "LSUIElement": True,
                # Pas d'App Nap : l'appli doit rester réveillée pour recevoir les médias
                "NSAppSleepDisabled": True,
                "NSHighResolutionCapable": True,
                # Retour de la connexion Discord (livechat-desktop://auth?...)
                "CFBundleURLTypes": [{
                    "CFBundleURLName": "LiveChat Desktop",
                    "CFBundleURLSchemes": ["livechat-desktop"],
                }],
            },
        )
