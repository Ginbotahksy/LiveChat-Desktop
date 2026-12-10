import os
import re
import tempfile
import time
from pathlib import Path

import yt_dlp
from .base import MediaProvider

class TikTokProvider(MediaProvider):
    TIKTOK_URL_REGEX = r'tiktok\.com\/.*\/video\/([0-9]+)'
    TIKTOK_EMBED_BASE = "https://www.tiktok.com/embed/v2/"
    TIKTOK_ASPECT_RATIO = 9 / 16
    TIKTOK_DEFAULT_WIDTH = 405
    TIKTOK_DEFAULT_HEIGHT = 720
    # Temps laissé à l'embed pour charger avant que la vidéo démarre
    LOAD_MARGIN_MS = 3000

    CACHE_DIR = os.path.join(tempfile.gettempdir(), "livechat-desktop-media")
    # Une vidéo TikTok dure au plus 10 min : au-delà de 15 min le fichier n'est plus lu
    CACHE_MAX_AGE_S = 15 * 60
    MAX_FILESIZE = 200 * 1024 * 1024
    # H.264 en premier : c'est le codec que le lecteur vidéo de Qt lit partout
    VIDEO_FORMAT = "best[vcodec^=h264][ext=mp4]/best[ext=mp4]/best"

    def __init__(self):
        script_dir = os.path.dirname(os.path.abspath(__file__))
        script_path = os.path.join(script_dir, 'scripts', 'tiktok_bypass.js')
        with open(script_path, 'r', encoding='utf-8') as f:
            self.js_bypass_script = f.read()

    def can_handle(self, url: str) -> bool:
        return bool(re.search(self.TIKTOK_URL_REGEX, url))

    def process(self, url: str, data: dict, window_size: tuple) -> dict:
        match = re.search(self.TIKTOK_URL_REGEX, url)
        if not match:
            return {}

        # La page d'intégration TikTok affiche souvent « Regarde maintenant » au lieu de la vidéo :
        # on télécharge la vidéo (quelques Mo) et on la lit avec le lecteur de l'overlay, qui sait
        # quand elle se termine (appelé hors du thread de l'interface, rien ne fige)
        path, duration = self._download(url)
        if path:
            return {"url": Path(path).as_uri(), "type": "video", "lien": None}

        # Secours : la page d'intégration, affichée le temps de la vidéo si on le connaît
        video_id = match.group(1)
        if data.get('format', 'illustration') == "fullscreen":
            h = window_size[1]
            web_size = (int(h * self.TIKTOK_ASPECT_RATIO), h)
        else:
            web_size = (self.TIKTOK_DEFAULT_WIDTH, self.TIKTOK_DEFAULT_HEIGHT)
        result = {
            "embed_url": f"{self.TIKTOK_EMBED_BASE}{video_id}",
            "web_size": web_size,
            "js_injection": self.js_bypass_script,
        }
        if duration:
            result["max_duration"] = int(duration * 1000) + self.LOAD_MARGIN_MS
        return result

    def _download(self, url):
        """(chemin du mp4, durée en s). Chemin None si le téléchargement a échoué."""
        self._clean_cache()
        options = {
            'quiet': True,
            'no_warnings': True,
            'noprogress': True,
            'format': self.VIDEO_FORMAT,
            'max_filesize': self.MAX_FILESIZE,
            'outtmpl': os.path.join(self.CACHE_DIR, 'tiktok-%(id)s.%(ext)s'),
        }
        info = None
        try:
            os.makedirs(self.CACHE_DIR, exist_ok=True)
            with yt_dlp.YoutubeDL(options) as ydl:
                info = ydl.extract_info(url, download=True)
            downloads = info.get('requested_downloads') or []
            path = downloads[0].get('filepath') if downloads else None
            if path and os.path.exists(path):
                os.utime(path)  # déjà en cache : repart pour 15 min, il ne sera pas supprimé pendant la lecture
                return path, info.get('duration')
        except Exception as e:
            print("Vidéo TikTok non téléchargée:", e)
        return None, (info or {}).get('duration')

    def _clean_cache(self):
        if not os.path.isdir(self.CACHE_DIR):
            return
        limit = time.time() - self.CACHE_MAX_AGE_S
        for name in os.listdir(self.CACHE_DIR):
            path = os.path.join(self.CACHE_DIR, name)
            try:
                if os.path.getmtime(path) < limit:
                    os.remove(path)
            except OSError:
                pass  # Windows : encore ouverte par le lecteur, supprimée la prochaine fois
