"""Mise à jour automatique depuis les releases GitHub.

Chaque type d'installation se met à jour avec son propre fichier de release :
- windows : livechat-desktop-windows.exe, remplace l'exe en cours (Windows autorise de le renommer)
- linux   : livechat-desktop-linux (binaire seul), remplace le binaire en cours
- deb     : livechat-desktop_X_amd64.deb (installé dans /opt), installé via pkexec dpkg -i
- macos   : livechat-desktop-macos-<arch>.dmg, l'app est remplacée dans son dossier (Applications)

La mise à jour est téléchargée en arrière-plan, puis proposée dans le menu et par une notification.
Sans clic, elle s'installe toute seule au prochain lancement (sauf .deb, qui demande le mot de passe).
"""
import glob
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time

import requests
from packaging.version import InvalidVersion, Version
from PyQt6.QtCore import QObject, QProcess, QThread, QTimer, pyqtSignal

from livechat_desktop.version import __version__ as CURRENT_VERSION

GITHUB_RELEASES_URL = "https://api.github.com/repos/Ginbotahksy/LiveChat-Desktop/releases"
IS_FROZEN = getattr(sys, "frozen", False)

# L'appli tourne des jours dans la barre des tâches : on revérifie régulièrement
CHECK_INTERVAL_MS = 6 * 60 * 60 * 1000

# Noms des fichiers publiés par la CI. Ne pas les changer : les versions déjà installées les cherchent.
WINDOWS_ASSET = "livechat-desktop-windows.exe"
LINUX_ASSET = "livechat-desktop-linux"
DEB_ASSET_SUFFIX = "_amd64.deb"
MACOS_ASSET = "livechat-desktop-macos-{arch}.dmg"

DEB_INSTALL_DIR = "/opt/livechat-desktop"
# Ancien nom du fichier de mise à jour Windows (jusqu'à la 1.0.7)
LEGACY_WINDOWS_UPDATE = "livechat-desktop-update.exe"


# --- Fonctions pures (testées dans tests/unit/test_updater.py) ---

def parse_version(text):
    """'v1.0.10' -> Version('1.0.10'). None si ce n'est pas un numéro de version (ex: tag 'vBox')."""
    if not text:
        return None
    try:
        return Version(text.strip().lstrip("vV"))
    except InvalidVersion:
        return None


def install_kind(plat=None, executable=None, frozen=None):
    """Comment l'appli a été installée, ce qui décide du fichier de mise à jour. None = pas de mise à jour."""
    plat = sys.platform if plat is None else plat
    executable = sys.executable if executable is None else executable
    frozen = IS_FROZEN if frozen is None else frozen
    if not frozen:
        return None  # pip ou sources : pip install -U livechat-desktop
    if plat == "win32":
        return "windows"
    if plat == "darwin":
        return "macos" if macos_app_path(executable) else None
    if plat.startswith("linux"):
        # Lancée via le lien /usr/bin/livechat-desktop du .deb : c'est le chemin réel qui compte
        real = os.path.realpath(executable)
        return "deb" if real.startswith(DEB_INSTALL_DIR + "/") or executable.startswith(DEB_INSTALL_DIR + "/") else "linux"
    return None


def macos_arch(machine=None):
    machine = (machine or platform.machine()).lower()
    return "arm64" if machine in ("arm64", "aarch64") else "x86_64"


def asset_matches(kind, name, machine=None):
    if kind == "windows":
        return name == WINDOWS_ASSET
    if kind == "linux":
        return name == LINUX_ASSET
    if kind == "deb":
        return name.endswith(DEB_ASSET_SUFFIX)
    if kind == "macos":
        return name == MACOS_ASSET.format(arch=macos_arch(machine))
    return False


def pick_asset(assets, kind, machine=None):
    return next((a for a in assets if asset_matches(kind, a.get("name", ""), machine)), None)


def latest_release(releases):
    """Release publiée avec le plus grand numéro de version (ignore brouillons, pré-versions et tags du type 'vBox')."""
    candidates = [
        r for r in releases
        if not r.get("draft") and not r.get("prerelease") and parse_version(r.get("tag_name"))
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda r: parse_version(r["tag_name"]))


def is_newer(latest, current=CURRENT_VERSION):
    latest_v, current_v = parse_version(latest), parse_version(current)
    if latest_v is None:
        return False
    # Version courante illisible (ex: '0+dev') : on ne propose rien plutôt que de boucler
    return current_v is not None and latest_v > current_v


def expected_sha256(asset):
    """GitHub publie l'empreinte de chaque fichier de release ('digest': 'sha256:...')."""
    digest = asset.get("digest") or ""
    return digest.split(":", 1)[1].lower() if digest.startswith("sha256:") else None


def macos_app_path(executable=None):
    """/Applications/LiveChat Desktop.app/Contents/MacOS/livechat-desktop -> /Applications/LiveChat Desktop.app"""
    executable = executable or sys.executable
    contents = os.path.dirname(os.path.dirname(executable))
    app = os.path.dirname(contents)
    if os.path.basename(contents) == "Contents" and app.endswith(".app"):
        return app
    return None


def pending_dir(kind, executable=None):
    """Dossier où la mise à jour attend d'être installée."""
    executable = executable or sys.executable
    if kind in ("windows", "linux"):
        # À côté de l'exécutable : on le remplace par un simple renommage (même disque)
        return os.path.dirname(executable)
    if kind == "macos":
        return os.path.expanduser("~/Library/Caches/livechat-desktop")
    return os.path.join(os.path.expanduser("~/.cache"), "livechat-desktop")


def pending_name(kind, version):
    if kind == "windows":
        return f"livechat-desktop-update-{version}.exe"
    if kind == "linux":
        return f".livechat-desktop-update-{version}"
    if kind == "macos":
        return f"livechat-desktop-{version}.dmg"
    return f"livechat-desktop_{version}{DEB_ASSET_SUFFIX}"


def version_from_pending_name(kind, filename):
    prefix, suffix = pending_name(kind, "\0").split("\0")
    if not (filename.startswith(prefix) and filename.endswith(suffix)):
        return None
    return parse_version(filename[len(prefix):len(filename) - len(suffix)])


def find_pending_update(kind, executable=None, current=CURRENT_VERSION):
    """Mise à jour déjà téléchargée et plus récente que la version en cours. Supprime les obsolètes."""
    folder = pending_dir(kind, executable)
    best = None
    prefix, suffix = pending_name(kind, "\0").split("\0")
    for path in glob.glob(os.path.join(glob.escape(folder), glob.escape(prefix) + "*" + glob.escape(suffix))):
        version = version_from_pending_name(kind, os.path.basename(path))
        if version is None:
            continue
        if not is_newer(str(version), current):
            _remove_quietly(path)  # déjà installée ou plus ancienne : ne jamais revenir en arrière
            continue
        if best is None or version > best[1]:
            best = (path, version)
    return (best[0], str(best[1])) if best else None


def _remove_quietly(path):
    try:
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path)
        else:
            os.remove(path)
    except OSError:
        pass


# --- Installation ---

def restart_app(kind=None):
    """Relance l'application dans un nouveau processus indépendant.
    --restarted : la nouvelle instance attend que celle-ci se ferme au lieu de lui passer la main."""
    kind = kind or install_kind()
    if kind == "macos":
        subprocess.Popen(["open", "-n", macos_app_path(), "--args", "--restarted"])
        return
    env = os.environ.copy()
    # Sans ça, le nouvel exe PyInstaller (onefile) réutilise le dossier temporaire de l'ancien,
    # qui est supprimé quand l'ancien se ferme -> le nouveau plante au démarrage
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    subprocess.Popen([sys.executable, "--restarted"], env=env, start_new_session=sys.platform != "win32")


def _rename(source, target, attempts=10, delay=0.5):
    """os.rename, en réessayant : sous Windows, l'antivirus verrouille un .exe tout juste téléchargé le temps de l'analyser."""
    for attempt in range(attempts):
        try:
            os.rename(source, target)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(delay)


def replace_executable(update_path, executable):
    """Remplace un exécutable en cours d'utilisation (Windows et Linux autorisent de le renommer)."""
    old = executable + ".old"
    _remove_quietly(old)
    _rename(executable, old)
    try:
        _rename(update_path, executable)
    except OSError:
        _rename(old, executable)  # on remet l'ancien pour ne pas se retrouver sans application
        raise
    os.chmod(executable, 0o755)
    _remove_quietly(old)  # échoue sous Windows tant que l'ancien tourne : nettoyé au lancement suivant


def replace_macos_app(dmg_path, app_path):
    """Monte le .dmg, copie la nouvelle app à côté de l'ancienne puis échange les deux."""
    mount_point = tempfile.mkdtemp(prefix="livechat-update-")
    subprocess.run(["hdiutil", "attach", "-nobrowse", "-readonly", "-mountpoint", mount_point, dmg_path],
                   check=True, capture_output=True)
    try:
        new_apps = glob.glob(os.path.join(mount_point, "*.app"))
        if not new_apps:
            raise IOError("aucune application dans le .dmg")
        staging, old = app_path + ".new", app_path + ".old"
        _remove_quietly(staging)
        _remove_quietly(old)
        # ditto garde les liens symboliques et la signature des frameworks Qt
        subprocess.run(["ditto", new_apps[0], staging], check=True, capture_output=True)
        os.rename(app_path, old)
        try:
            os.rename(staging, app_path)
        except OSError:
            os.rename(old, app_path)
            raise
        _remove_quietly(old)
    finally:
        subprocess.run(["hdiutil", "detach", "-force", mount_point], capture_output=True)
        _remove_quietly(mount_point)


def install_update_file(kind, update_path):
    """Installe une mise à jour téléchargée (sauf .deb, voir UpdateManager.install)."""
    if kind in ("windows", "linux"):
        replace_executable(update_path, sys.executable)
    elif kind == "macos":
        replace_macos_app(update_path, macos_app_path())
        _remove_quietly(update_path)
    else:
        raise ValueError(f"installation automatique impossible pour {kind}")


def apply_pending_update():
    """Au lancement, avant l'interface : installe la mise à jour téléchargée et relance. Ne revient pas si appliquée."""
    kind = install_kind()
    if kind in (None, "deb"):
        return
    if kind in ("windows", "linux"):
        # Restes d'une mise à jour précédente
        _remove_quietly(sys.executable + ".old")
        _remove_quietly(os.path.join(os.path.dirname(sys.executable), LEGACY_WINDOWS_UPDATE))
    pending = find_pending_update(kind)
    if not pending:
        return
    try:
        install_update_file(kind, pending[0])
    except Exception as e:
        print(f"Impossible d'appliquer la mise à jour {pending[1]}: {e}")
        return
    restart_app(kind)
    sys.exit(0)


# --- Vérification et téléchargement (thread réseau) ---

class UpdaterThread(QThread):
    update_ready_signal = pyqtSignal(str, str)  # (chemin du fichier téléchargé, version)
    no_update_signal = pyqtSignal()
    error_signal = pyqtSignal(str)
    progress_signal = pyqtSignal(int)  # pourcentage du téléchargement

    def __init__(self, kind, parent=None):
        super().__init__(parent)
        self.kind = kind

    def run(self):
        try:
            response = requests.get(GITHUB_RELEASES_URL, params={"per_page": 30}, timeout=10)
            response.raise_for_status()
            release = latest_release(response.json())
            if not release or not is_newer(release["tag_name"]):
                self.no_update_signal.emit()
                return
            version = str(parse_version(release["tag_name"]))

            asset = pick_asset(release.get("assets", []), self.kind)
            if not asset:
                self.error_signal.emit(f"Pas de fichier de mise à jour pour ce système dans la version {version}.")
                return

            folder = pending_dir(self.kind)
            os.makedirs(folder, exist_ok=True)
            target = os.path.join(folder, pending_name(self.kind, version))
            if os.path.exists(target) and os.path.getsize(target) == asset.get("size"):
                self.update_ready_signal.emit(target, version)  # déjà téléchargée lors d'un lancement précédent
                return

            self._download(asset, target)
            self.update_ready_signal.emit(target, version)
        except Exception as e:
            print(f"Erreur lors de la mise à jour: {e}")
            self.error_signal.emit(str(e))

    def _download(self, asset, target):
        # On écrit dans un .part puis on renomme : un téléchargement coupé ne laisse jamais
        # un fichier incomplet qui serait pris pour une mise à jour prête
        part = target + ".part"
        sha256 = hashlib.sha256()
        expected_size = asset.get("size")
        with requests.get(asset["browser_download_url"], stream=True, timeout=30) as resp:
            resp.raise_for_status()
            total = int(resp.headers.get("content-length") or expected_size or 0)
            received, last_percent = 0, -1
            with open(part, "wb") as f:
                for chunk in resp.iter_content(chunk_size=1024 * 256):
                    f.write(chunk)
                    sha256.update(chunk)
                    received += len(chunk)
                    if total and received * 100 // total != last_percent:
                        last_percent = received * 100 // total
                        self.progress_signal.emit(last_percent)

        expected = expected_sha256(asset)
        if (expected_size and os.path.getsize(part) != expected_size) or (expected and sha256.hexdigest() != expected):
            _remove_quietly(part)
            raise IOError("fichier téléchargé incomplet ou corrompu")
        if self.kind == "linux":
            os.chmod(part, 0o755)
        os.replace(part, target)


class UpdateManager(QObject):
    """État de la mise à jour, affiché dans le menu de la barre des tâches."""
    state_changed = pyqtSignal()
    update_ready = pyqtSignal(str)  # version prête à installer

    def __init__(self, parent=None):
        super().__init__(parent)
        self.kind = install_kind()
        self.status = "idle"
        self.progress = 0
        self.ready_path = None
        self.ready_version = None
        self._thread = None
        self._install_process = None
        self._timer = QTimer(self)
        self._timer.setInterval(CHECK_INTERVAL_MS)
        self._timer.timeout.connect(self.check)

    def start(self):
        if self.kind:
            self.check()
            self._timer.start()

    def menu_text(self):
        return {
            "unsupported": "Mises à jour : passer par pip",
            "checking": "Recherche de mises à jour...",
            "downloading": f"Téléchargement de la mise à jour... {self.progress} %",
            "ready": f"Installer la version {self.ready_version} (redémarre)",
            "installing": "Installation de la mise à jour...",
            "up_to_date": "À jour - vérifier à nouveau",
            "error": "Échec de la mise à jour - réessayer",
        }.get(self.status, "Rechercher des mises à jour")

    def menu_enabled(self):
        return self.status not in ("checking", "downloading", "installing", "unsupported")

    def trigger(self):
        """Clic sur l'entrée du menu."""
        if self.status == "ready":
            self.install()
        else:
            self.check()

    def check(self):
        if not self.kind:
            self._set("unsupported")
            return
        if self.status in ("checking", "downloading", "installing", "ready"):
            return
        self._set("checking")
        self._thread = UpdaterThread(self.kind, self)
        self._thread.progress_signal.connect(self._on_progress)
        self._thread.update_ready_signal.connect(self._on_ready)
        self._thread.no_update_signal.connect(lambda: self._set("up_to_date"))
        self._thread.error_signal.connect(lambda _msg: self._set("error"))
        self._thread.start()

    def _on_progress(self, percent):
        self.progress = percent
        self._set("downloading")

    def _on_ready(self, path, version):
        self.ready_path, self.ready_version = path, version
        self._set("ready")
        self.update_ready.emit(version)

    def _set(self, status):
        self.status = status
        self.state_changed.emit()

    def install(self):
        if self.status != "ready":
            return
        if self.kind == "deb":
            self._install_deb()
            return
        self._set("installing")
        try:
            install_update_file(self.kind, self.ready_path)
        except Exception as e:
            print(f"Échec de l'installation de la mise à jour: {e}")
            self._set("ready")
            self._warn(f"L'installation a échoué : {e}\n\n"
                       "Télécharge la dernière version à la main depuis la page des releases GitHub.")
            return
        self._restart()

    def _restart(self):
        from PyQt6.QtWidgets import QApplication
        restart_app(self.kind)
        QApplication.instance().quit()

    def _install_deb(self):
        # QProcess plutôt que subprocess : on est prévenu de la fin sans bloquer l'interface.
        # pkexec ouvre la fenêtre de mot de passe native (GNOME, KDE...)
        self._set("installing")
        process = self._install_process = QProcess(self)

        def on_finished(exit_code, _status):
            self._install_process = None
            if exit_code == 0:
                _remove_quietly(self.ready_path)
                self._restart()
                return
            self._set("ready")
            if exit_code != 126:  # 126 = demande de mot de passe annulée
                self._warn(f"L'installation a échoué (code {exit_code}).")

        def on_error(error):
            if error == QProcess.ProcessError.FailedToStart:
                self._install_process = None
                self._set("ready")
                self._warn(f"pkexec introuvable, installe la mise à jour à la main :\nsudo dpkg -i {self.ready_path}")

        process.finished.connect(on_finished)
        process.errorOccurred.connect(on_error)
        process.start("pkexec", ["dpkg", "-i", self.ready_path])

    @staticmethod
    def _warn(text):
        from PyQt6.QtWidgets import QMessageBox
        QMessageBox.warning(None, "Échec de la mise à jour", text)
