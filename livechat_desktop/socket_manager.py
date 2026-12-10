import os
import threading
import time
import socketio
from PyQt6.QtCore import QThread, QTimer, pyqtSignal
from livechat_desktop.config import config_manager
from livechat_desktop.version import __version__

class SocketManager(QThread):
    # Le chien de garde passe toutes les WATCHDOG_MS. S'il s'est écoulé bien plus longtemps entre deux
    # passages, l'ordinateur était en veille : la connexion est sûrement morte sans que le client le sache
    WATCHDOG_MS = 15_000
    SLEEP_DETECTED_S = 60
    RETRY_DELAY_S = 5

    # Signaux pour communiquer avec l'interface graphique (Overlay)
    media_signal = pyqtSignal(dict)
    stop_signal = pyqtSignal()
    guilds_updated_signal = pyqtSignal(list)
    
    def __init__(self):
        super().__init__()
        self.sio = socketio.Client()
        self.bot_client_id = None
        self.client_guilds = []
        
        self.setup_events()

        # Créé ici : il tourne dans le thread de l'interface, pas dans le thread réseau
        self._last_tick = time.time()
        self._watchdog = QTimer()
        self._watchdog.setInterval(self.WATCHDOG_MS)
        self._watchdog.timeout.connect(self._check_wake)
        self._watchdog.start()

    def setup_events(self):
        @self.sio.on('connect')
        def on_connect():
            print("Connecté au serveur Socket")
            print("Vérification de user_id :", config_manager.user_id)
            if config_manager.user_id:
                print("Envoi de get-my-guilds avec l'id :", config_manager.user_id)
                self.get_my_guilds()
            else:
                print("Aucun user_id trouvé dans config_manager!")

        @self.sio.on('bot-config')
        def on_bot_config(config):
            print("Config reçue du bot :", config)
            self.bot_client_id = config.get('clientId')
            self.guilds_updated_signal.emit(self.client_guilds)

        @self.sio.on('list-guilds')
        def on_list_guilds(guilds):
            print(f"Liste des serveurs reçue ({len(guilds)} serveurs)")
            self.client_guilds = guilds
            
            # On rejoint les rooms actives
            for room_id in list(config_manager.active_rooms):
                if any(g.get('id') == room_id for g in guilds):
                    print(f"Rejoint la room active : {room_id}")
                    self.join_room(room_id)
                else:
                    config_manager.active_rooms.remove(room_id)
            
            config_manager.save_config()
            self.guilds_updated_signal.emit(self.client_guilds)

        @self.sio.on('display-media')
        def on_display_media(data):
            self.media_signal.emit(data)
            
        @self.sio.on('stop')
        def on_stop():
            self.stop_signal.emit()

    def is_connected(self):
        # Pas self.sio.connected seul : il ne passe à True qu'APRÈS l'événement 'connect'. Dans on_connect
        # il vaut encore False, et les rooms n'étaient alors jamais rejointes après une (re)connexion
        return self.sio.connected or "/" in self.sio.namespaces

    def get_my_guilds(self):
        # Pas encore connecté au serveur : on_connect les demandera
        if config_manager.user_id and self.is_connected():
            self.sio.emit("get-my-guilds", config_manager.user_id)

    def join_room(self, guild_id):
        if self.is_connected():
            self.sio.emit("join-server-room", guild_id)

    def leave_room(self, guild_id):
        if self.is_connected():
            self.sio.emit("leave-server-room", guild_id)

    def _check_wake(self):
        now = time.time()
        slept = now - self._last_tick > self.SLEEP_DETECTED_S
        self._last_tick = now
        if slept and self.is_connected():
            print("Sortie de veille : reconnexion au serveur")
            # Dans un thread : sur une connexion morte, la déconnexion peut prendre quelques secondes.
            # run() se reconnecte tout seul ensuite (et on_connect rejoint les rooms)
            threading.Thread(target=self.sio.disconnect, daemon=True).start()

    def run(self):
        socket_url = os.environ.get("SOCKET_URL", "http://iceboxer.hd.free.fr:8080")
        # L'appli tourne des jours : quelle que soit la raison de la coupure (serveur redémarré, Wi-Fi,
        # veille...), on se reconnecte. sio.wait() rend la main quand la connexion est finie pour de bon.
        while True:
            try:
                # retry=True : si le serveur est injoignable (PC qui démarre avant le réseau,
                # bot redémarré...), on réessaie au lieu d'abandonner
                if not self.is_connected():
                    # La version permet au bot d'afficher « mets à jour » aux vieilles applis, qui n'en envoient pas
                    self.sio.connect(socket_url, auth={"version": __version__}, retry=True)
                self.sio.wait()
            except Exception as e:
                print("SocketIO Error:", e)
            time.sleep(self.RETRY_DELAY_S)
