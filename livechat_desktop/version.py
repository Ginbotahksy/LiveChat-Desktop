"""Version de l'application en cours d'exécution.

La version vient du tag git (hatch-vcs) : au build, hatch écrit livechat_desktop/_version.py.
Lancée depuis les sources sans build, l'appli se rabat sur la version du paquet installé.
"""

try:
    from livechat_desktop._version import __version__
except ImportError:
    try:
        from importlib.metadata import version as _package_version
        __version__ = _package_version("livechat-desktop")
    except Exception:
        __version__ = "0+dev"
