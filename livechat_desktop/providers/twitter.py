import re
import requests
from .base import MediaProvider

class TwitterProvider(MediaProvider):
    TWITTER_URL_REGEX = r'(?:twitter\.com|x\.com)\/[^\/]+\/status\/(\d+)'
    FXTWITTER_API_BASE = "https://api.fxtwitter.com/status/"
    API_TIMEOUT = 5
    # Un tweet contient au plus 4 photos
    MAX_IMAGES = 4

    def can_handle(self, url: str) -> bool:
        # Regex et pas un simple "x.com" in url, sinon netflix.com, box.com... passent par ici
        return bool(re.search(self.TWITTER_URL_REGEX, url))

    def process(self, url: str, data: dict, window_size: tuple) -> dict:
        match = re.search(self.TWITTER_URL_REGEX, url)
        if not match:
            return {}

        try:
            resp = requests.get(f"{self.FXTWITTER_API_BASE}{match.group(1)}", timeout=self.API_TIMEOUT)
            if resp.status_code != 200:
                return {}
            tweet = resp.json().get("tweet") or {}
        except Exception as e:
            print("Erreur extraction Twitter:", e)
            return {}
        return self.from_tweet(tweet)

    @classmethod
    def from_tweet(cls, tweet: dict) -> dict:
        """Transforme la réponse de l'API fxtwitter en instructions d'affichage."""
        if not tweet:
            return {}

        text = tweet.get("text", "")
        # Gestion des Quote Tweets (republications avec citation)
        quote = tweet.get("quote")
        if quote:
            quote_author = (quote.get("author") or {}).get("screen_name", "unknown")
            if text:
                text += "\n\n"
            text += f"🔁 @{quote_author} : {quote.get('text', '')}"

        # On affiche le contenu du tweet nous-mêmes, pas la page x.com
        result = {"lien": None}
        if text:
            result["top_text"] = text

        media = (tweet.get("media") or {}).get("all") or []
        # Si le tweet principal n'a pas de média mais que la citation en a un
        if not media and quote:
            media = (quote.get("media") or {}).get("all") or []
        if not media:
            return result

        first = media[0]
        if first.get("type") in ("video", "gif"):
            result["url"] = first.get("url")
            result["type"] = "video"
            return result

        images = [m.get("url") for m in media if m.get("type") == "photo" and m.get("url")][:cls.MAX_IMAGES]
        if images:
            result["url"] = images[0]
            result["type"] = "image"
            # Plusieurs photos : l'overlay les affiche toutes, en grille
            result["images"] = images
        return result
