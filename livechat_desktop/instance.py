"""Une seule instance de LiveChat à la fois.

Un deuxième lancement (double-clic, ou retour de la connexion Discord via livechat-desktop://)
transmet son message à l'instance déjà ouverte puis se ferme : pas de deuxième overlay, et la
connexion Discord s'applique tout de suite, sans quitter/relancer l'appli.
"""
import getpass
import re
import time

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtNetwork import QLocalServer, QLocalSocket

PROTOCOL = "livechat-desktop"
TIMEOUT_MS = 500


def server_name():
    # Un nom par utilisateur : deux sessions sur le même PC ont chacune leur appli
    user = re.sub(r"[^A-Za-z0-9_-]", "_", getpass.getuser() or "user")
    return f"livechat-desktop-{user}"


def parse_auth_url(url):
    """'livechat-desktop://auth?id=123/' -> '123'. None si ce n'est pas un retour de connexion."""
    if not url or not url.startswith(f"{PROTOCOL}://auth"):
        return None
    user_id = url.split("=")[-1].strip().strip("/")
    return user_id or None


def auth_url_from_args(argv):
    return next((arg for arg in argv[1:] if arg.startswith(f"{PROTOCOL}://")), None)


def is_running():
    socket = QLocalSocket()
    socket.connectToServer(server_name())
    if not socket.waitForConnected(TIMEOUT_MS):
        return False
    socket.disconnectFromServer()
    return True


def send_to_running_instance(message):
    """True si une instance tourne déjà et a reçu le message."""
    socket = QLocalSocket()
    socket.connectToServer(server_name())
    if not socket.waitForConnected(TIMEOUT_MS):
        return False
    socket.write((message + "\n").encode("utf-8"))
    socket.flush()
    socket.waitForBytesWritten(TIMEOUT_MS)
    socket.disconnectFromServer()
    return True


def wait_for_previous_instance(timeout_s=10):
    """Après un redémarrage (mise à jour), l'ancienne instance met un instant à se fermer."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        socket = QLocalSocket()
        socket.connectToServer(server_name())
        if not socket.waitForConnected(200):
            return
        socket.disconnectFromServer()
        time.sleep(0.3)


class InstanceServer(QObject):
    """Écoute les messages des lancements suivants."""
    message_received = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.server = QLocalServer(self)
        # Socket laissé par une instance plantée (Linux/macOS) : sinon listen() échoue
        QLocalServer.removeServer(server_name())
        self.server.newConnection.connect(self._on_connection)
        if not self.server.listen(server_name()):
            print("Instance unique indisponible :", self.server.errorString())

    def _on_connection(self):
        socket = self.server.nextPendingConnection()
        socket.readyRead.connect(lambda: self._read(socket))
        socket.disconnected.connect(socket.deleteLater)

    def _read(self, socket):
        while socket.canReadLine():
            message = bytes(socket.readLine()).decode("utf-8", "replace").strip()
            if message:
                self.message_received.emit(message)
