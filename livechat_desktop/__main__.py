import sys
import os
import builtins
import time

SELF_TEST = "--self-test" in sys.argv

if os.environ.get("LIVECHAT_DEBUG") != "1" and not SELF_TEST:
    builtins.print = lambda *args, **kwargs: None

if SELF_TEST:
    # Vérification de l'exécutable en CI : pas d'écran
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
elif sys.platform.startswith('linux'):
    # Obligatoire pour garantir que Wayland ne capture pas l'overlay et laisse passer les clics
    os.environ['QT_QPA_PLATFORM'] = 'xcb'
elif sys.platform == 'win32':
    os.environ.pop('QT_QPA_PLATFORM', None)
    os.environ.pop('QT_PLUGIN_PATH', None)

from PyQt6.QtCore import QEvent, QEventLoop, QTimer, pyqtSignal
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QIcon

from livechat_desktop import instance
from livechat_desktop.config import config_manager
from livechat_desktop.macos import disable_app_nap
# Le moteur web (dans overlay) doit être importé avant de créer l'application Qt
from livechat_desktop.overlay import Overlay
from livechat_desktop.socket_manager import SocketManager
from livechat_desktop.tray import TrayManager
from livechat_desktop.updater import UpdateManager, apply_pending_update
from livechat_desktop.version import __version__


class LiveChatApp(QApplication):
    url_opened = pyqtSignal(str)

    def event(self, event):
        # macOS : livechat-desktop:// n'arrive pas dans sys.argv mais par un événement « ouvrir l'URL »
        if event.type() == QEvent.Type.FileOpen and event.url().toString():
            self.url_opened.emit(event.url().toString())
            return True
        return super().event(event)


def register_custom_protocol():
    """Enregistre le protocole livechat-desktop:// pour capter le retour Discord sur Windows et Linux.
    Sur macOS, c'est l'Info.plist de l'app (packaging/livechat-desktop.spec) qui le déclare."""
    if getattr(sys, "frozen", False):
        command = [sys.executable]
    else:
        command = [sys.executable, "-m", "livechat_desktop"]

    if sys.platform == "win32":
        try:
            import winreg
            key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\livechat-desktop")
            winreg.SetValue(key, "", winreg.REG_SZ, "URL:LiveChat Desktop Protocol")
            winreg.SetValueEx(key, "URL Protocol", 0, winreg.REG_SZ, "")
            command_key = winreg.CreateKey(key, r"shell\open\command")
            winreg.SetValue(command_key, "", winreg.REG_SZ, " ".join(f'"{part}"' for part in command) + ' "%1"')
        except Exception:
            pass
    elif sys.platform.startswith("linux"):
        try:
            import shlex
            import subprocess
            desktop_file = os.path.expanduser("~/.local/share/applications/livechat-desktop-handler.desktop")
            os.makedirs(os.path.dirname(desktop_file), exist_ok=True)
            with open(desktop_file, "w") as f:
                f.write(f"[Desktop Entry]\nName=LiveChat Protocol Handler\nExec={shlex.join(command)} %U\nType=Application\n"
                        "Terminal=false\nNoDisplay=true\nMimeType=x-scheme-handler/livechat-desktop;\n")
            subprocess.run(["xdg-mime", "default", "livechat-desktop-handler.desktop", "x-scheme-handler/livechat-desktop"], check=False)
        except Exception:
            pass


def self_test(app):
    """`livechat-desktop --self-test` : vérifie qu'il ne manque rien à l'exécutable (modules Qt retirés pour l'alléger)."""
    import requests
    from PyQt6.QtGui import QImageReader
    from PyQt6.QtMultimedia import QMediaFormat
    from livechat_desktop import providers  # charge aussi yt-dlp et les scripts embarqués

    errors = []
    image_formats = {bytes(f).decode() for f in QImageReader.supportedImageFormats()}
    missing_formats = {"jpeg", "png", "gif", "webp"} - image_formats
    if missing_formats:
        errors.append(f"formats d'image manquants : {sorted(missing_formats)}")
    if QMediaFormat.FileFormat.MPEG4 not in QMediaFormat().supportedFileFormats(QMediaFormat.ConversionMode.Decode):
        errors.append("lecture vidéo MP4 indisponible (plugin multimédia manquant)")
    if len(providers.PROVIDERS) < 4:
        errors.append("providers manquants")
    try:
        # N'importe quelle réponse prouve que HTTPS marche (certificats embarqués) : pas de raise_for_status,
        # l'API GitHub répond 403 quand trop d'appels ont été faits depuis la même adresse
        requests.head("https://github.com", timeout=15)
    except Exception as e:
        errors.append(f"HTTPS indisponible : {e}")

    overlay = Overlay()

    def finish(ok, reason=""):
        if not ok:
            errors.append(f"moteur web : {reason or 'page non chargée'}")
        lines = [f"LiveChat Desktop {__version__}"] + [f"ERREUR : {e}" for e in errors]
        lines.append("self-test OK" if not errors else "self-test ÉCHEC")
        print("\n".join(lines))
        # L'exe Windows n'a pas de console : la CI lit le résultat dans ce fichier
        log_path = os.environ.get("LIVECHAT_SELF_TEST_LOG")
        if log_path:
            with open(log_path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
        app.exit(0 if not errors else 1)

    overlay.web_view.loadFinished.connect(lambda ok: finish(ok))
    overlay.web_view.setHtml("<html><body>LiveChat</body></html>")
    QTimer.singleShot(60_000, lambda: finish(False, "délai dépassé"))
    return app.exec()


def wait_for_opened_url(app, timeout_s=2.0):
    received = []
    app.url_opened.connect(received.append)
    deadline = time.monotonic() + timeout_s
    while not received and time.monotonic() < deadline:
        app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 50)
    return received[0] if received else None


def main():
    # Mise à jour téléchargée lors d'un lancement précédent : installée avant de créer l'interface
    if not SELF_TEST:
        apply_pending_update()

    app = LiveChatApp(sys.argv)
    app.setApplicationName("LiveChat Desktop")
    app.setApplicationVersion(__version__)
    if SELF_TEST:
        sys.exit(self_test(app))

    auth_url = instance.auth_url_from_args(sys.argv)
    if "--restarted" in sys.argv:
        instance.wait_for_previous_instance()
    elif instance.is_running():
        if not auth_url and sys.platform == "darwin":
            # macOS lance parfois une autre copie de l'app pour le lien livechat-desktop:// :
            # il n'est pas dans sys.argv mais arrive juste après le démarrage
            auth_url = wait_for_opened_url(app)
        # Déjà lancée : on lui passe le message (connexion Discord ou simple relance) et on s'arrête
        instance.send_to_running_instance(auth_url or "show")
        sys.exit(0)

    # Lancement par le retour Discord alors que l'appli était fermée
    user_id = instance.parse_auth_url(auth_url)
    if user_id:
        config_manager.set_user_id(user_id)

    register_custom_protocol()
    app.setQuitOnLastWindowClosed(False)
    # L'appli doit rester éveillée en arrière-plan pour recevoir les médias (macOS : App Nap)
    disable_app_nap()

    icon_path = os.path.join(os.path.dirname(__file__), 'assets', 'icons', 'wilson_maillard.png')
    app.setWindowIcon(QIcon(icon_path))

    overlay = Overlay()
    socket_manager = SocketManager()
    update_manager = UpdateManager(app)
    tray_manager = TrayManager(app.style(), socket_manager, overlay, update_manager)

    socket_manager.media_signal.connect(overlay.handle_media)
    socket_manager.stop_signal.connect(overlay.hide_all)
    socket_manager.guilds_updated_signal.connect(tray_manager.update_menu)

    def on_url(url):
        user_id = instance.parse_auth_url(url)
        if not user_id:
            return
        config_manager.set_user_id(user_id)
        socket_manager.get_my_guilds()
        tray_manager.update_menu(socket_manager.client_guilds)
        tray_manager.notify("Connexion réussie", "Ton compte Discord est connecté, choisis tes rooms dans le menu.")

    def on_message(message):
        if message == "show":
            tray_manager.notify("LiveChat est déjà lancé", "Clique sur son icône dans la barre des tâches.")
        else:
            on_url(message)

    server = instance.InstanceServer(app)
    server.message_received.connect(on_message)
    app.url_opened.connect(on_url)

    socket_manager.start()
    update_manager.start()

    sys.exit(app.exec())


if __name__ == '__main__':
    main()
