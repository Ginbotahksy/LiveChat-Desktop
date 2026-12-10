import os
import re
import sys
import webbrowser
import urllib.parse
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QSystemTrayIcon, QMenu, QApplication
from PyQt6.QtGui import QAction, QActionGroup, QIcon
from livechat_desktop.config import config_manager
from livechat_desktop.version import __version__

IS_WINDOWS = sys.platform == "win32"

# Sur Linux le menu est rendu nativement par le bureau (GNOME/KDE), sur Windows c'est Qt
# qui le dessine avec le style "windowsvista" : tout petit et serré. On lui donne donc
# un look proche des menus de Windows 11.
WINDOWS_MENU_STYLE = """
QMenu {
    background-color: #2b2b2b;
    color: #f2f2f2;
    border: 1px solid #3f3f3f;
    border-radius: 8px;
    padding: 6px 4px;
    font-family: "Segoe UI";
    font-size: 10pt;
}
QMenu::item {
    padding: 7px 28px 7px 34px;
    margin: 1px 2px;
    border-radius: 5px;
    background-color: transparent;
}
QMenu::item:selected {
    background-color: #3d3d3d;
}
QMenu::item:disabled {
    color: #9a9a9a;
    font-weight: 600;
}
QMenu::separator {
    height: 1px;
    background-color: #3f3f3f;
    margin: 5px 10px;
}
QMenu::indicator {
    width: 12px;
    height: 12px;
    left: 12px;
    border-radius: 3px;
}
QMenu::indicator:non-exclusive:unchecked {
    border: 1px solid #8a8a8a;
}
QMenu::indicator:non-exclusive:checked {
    background-color: #4cc2ff;
    border: 1px solid #4cc2ff;
}
QMenu::indicator:exclusive {
    border-radius: 6px;
}
QMenu::indicator:exclusive:unchecked {
    border: 1px solid #8a8a8a;
}
QMenu::indicator:exclusive:checked {
    background-color: #4cc2ff;
    border: 1px solid #4cc2ff;
}
QMenu::right-arrow {
    width: 10px;
    height: 10px;
    right: 10px;
}
"""

class TrayManager:
    def __init__(self, style, socket_manager, overlay, update_manager):
        self.tray_icon = QSystemTrayIcon()
        self.tray_icon.setToolTip(f"LiveChat Desktop {__version__}")
        
        # Load custom icon if available
        icon_path = os.path.join(os.path.dirname(__file__), 'assets', 'icons', 'romain_guillon.jpg')
        if os.path.exists(icon_path):
            self.tray_icon.setIcon(QIcon(icon_path))
        else:
            # Fallback system icon
            self.tray_icon.setIcon(style.standardIcon(style.StandardPixmap.SP_ComputerIcon))
        
        self.menu = QMenu()
        self._style_menu(self.menu)
        self.tray_icon.setContextMenu(self.menu)
        
        self.socket_manager = socket_manager
        self.overlay = overlay
        self.update_manager = update_manager
        self.action_update = None
        update_manager.state_changed.connect(self.refresh_update_action)
        update_manager.update_ready.connect(self.on_update_ready)
        # Clic sur la notification « mise à jour prête » : on l'installe
        self.tray_icon.messageClicked.connect(self.on_message_clicked)
        self._last_notification = None
        
        # Branchement / débranchement d'un écran : on met la liste à jour
        app = QApplication.instance()
        app.screenAdded.connect(self.on_screens_changed)
        app.screenRemoved.connect(self.on_screens_changed)
        
        self.update_menu([])
        self.tray_icon.show()

    @staticmethod
    def _style_menu(menu):
        if not IS_WINDOWS:
            return
        # Fond transparent + sans cadre natif pour que les coins arrondis du style soient visibles
        menu.setWindowFlags(menu.windowFlags() | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
        menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        menu.setStyleSheet(WINDOWS_MENU_STYLE)

    def _add_header(self, text):
        action = self.menu.addAction(text)
        # GNOME masque parfois les éléments désactivés ; sur Windows on les grise pour en faire des titres
        action.setEnabled(not IS_WINDOWS)
        return action

    def update_menu(self, guilds):
        self.menu.clear()
        
        # Version en cours d'exécution : la première chose à vérifier quand quelque chose ne marche pas
        self._add_header(f"LiveChat Desktop {self.version_label()}")
        self.menu.addSeparator()
        
        # User status
        status_text = f"Connecté: {config_manager.user_id}" if config_manager.user_id else "Non connecté"
        self._add_header(status_text)
        
        if not config_manager.user_id and self.socket_manager.bot_client_id:
            action_login = self.menu.addAction("Se connecter à Discord")
            action_login.triggered.connect(self.login_discord)
            
        if config_manager.user_id:
            action_refresh = self.menu.addAction("Recharger la liste des serveurs")
            action_refresh.triggered.connect(self.socket_manager.get_my_guilds)
            
            action_logout = self.menu.addAction("Se déconnecter")
            action_logout.triggered.connect(self.logout)
            
        self.menu.addSeparator()
        
        self._add_header("Rooms disponibles :")
        
        if not guilds:
            self._add_header("Aucune room disponible")
        else:
            for guild in guilds:
                guild_id = guild.get('id')
                
                raw_name = guild.get('name', 'Serveur inconnu')
                clean_name = re.sub(r'[^\x00-\x7F\xC0-\xFF]', '', raw_name).strip() or raw_name
                action = QAction(clean_name, self.menu)
                action.setCheckable(True)
                action.setChecked(guild_id in config_manager.active_rooms)
                # On utilise lambda avec paramètre par défaut pour figer la valeur de guild_id
                action.triggered.connect(lambda checked, gid=guild_id: self.toggle_room(gid))
                self.menu.addAction(action)
                
        self.menu.addSeparator()
        
        self._add_screen_menu()
        
        self.menu.addSeparator()
        
        self.action_update = QAction(self.menu)
        self.action_update.triggered.connect(self.update_manager.trigger)
        self.menu.addAction(self.action_update)
        self.refresh_update_action()
        
        quit_action = QAction("Quitter LiveChat", self.menu)
        quit_action.triggered.connect(QApplication.instance().quit)
        self.menu.addAction(quit_action)

    def _add_screen_menu(self):
        # menu.clear() ne détruit pas les sous-menus, on supprime l'ancien nous-mêmes
        if getattr(self, "screen_menu", None):
            self.screen_menu.deleteLater()
        screen_menu = self.screen_menu = QMenu("Écran d'affichage", self.menu)
        self._style_menu(screen_menu)
        self.menu.addMenu(screen_menu)
        
        group = QActionGroup(screen_menu)
        group.setExclusive(True)
        
        app = QApplication.instance()
        primary_name = app.primaryScreen().name()
        current_name = self.overlay.target_screen().name()
        
        for index, screen in enumerate(app.screens(), start=1):
            size = screen.size()
            label = f"Écran {index} - {size.width()}x{size.height()}"
            if screen.model():
                label += f" ({screen.model()})"
            if screen.name() == primary_name:
                label += " - principal"
            
            action = QAction(label, screen_menu)
            action.setCheckable(True)
            action.setChecked(screen.name() == current_name)
            action.setActionGroup(group)
            action.triggered.connect(lambda checked, name=screen.name(): self.select_screen(name))
            screen_menu.addAction(action)

    def select_screen(self, screen_name):
        config_manager.set_screen_name(screen_name)
        self.overlay.apply_screen()
        self.update_menu(self.socket_manager.client_guilds)

    def on_screens_changed(self, _screen):
        self.overlay.apply_screen()
        self.update_menu(self.socket_manager.client_guilds)

    @staticmethod
    def version_label():
        # 1.0.8.post1.dev3 = 3 commits après la 1.0.8 : version de développement, pas une release
        return f"v{__version__}" if ".dev" not in __version__ and "+" not in __version__ else f"v{__version__} (dev)"

    def refresh_update_action(self):
        if self.action_update is None:
            return
        manager = self.update_manager
        self.action_update.setText(manager.menu_text())
        self.action_update.setEnabled(manager.menu_enabled())
        # Coche native du menu quand tout est à jour, sans icône externe
        self.action_update.setCheckable(manager.status == "up_to_date")
        self.action_update.setChecked(manager.status == "up_to_date")

    def notify(self, title, text):
        self._last_notification = title
        self.tray_icon.showMessage(title, text, QSystemTrayIcon.MessageIcon.Information, 10_000)

    def on_update_ready(self, version):
        text = f"LiveChat {version} est prête. Clique ici (ou sur « Installer la version {version} » dans le menu)."
        if self.update_manager.kind != "deb":  # le .deb demande le mot de passe : jamais installé sans clic
            text += " Sinon, elle s'installera au prochain lancement."
        self.notify("Mise à jour disponible", text)

    def on_message_clicked(self):
        if self._last_notification == "Mise à jour disponible":
            self.update_manager.install()

    def login_discord(self):
        redirect_uri = urllib.parse.quote("http://iceboxer.hd.free.fr:8080/callback")
        auth_url = f"https://discord.com/api/oauth2/authorize?client_id={self.socket_manager.bot_client_id}&redirect_uri={redirect_uri}&response_type=code&scope=identify%20guilds"
        webbrowser.open(auth_url)

    def logout(self):
        config_manager.set_user_id(None)
        config_manager.active_rooms.clear()
        config_manager.save_config()
        self.socket_manager.client_guilds = []
        self.update_menu([])

    def toggle_room(self, guild_id):
        if guild_id in config_manager.active_rooms:
            config_manager.active_rooms.remove(guild_id)
            self.socket_manager.leave_room(guild_id)
        else:
            config_manager.active_rooms.add(guild_id)
            self.socket_manager.join_room(guild_id)
        
        config_manager.save_config()
        # Rafraîchir le menu pour mettre à jour les cases cochées
        self.update_menu(self.socket_manager.client_guilds)
