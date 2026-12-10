"""Réglages de fenêtre propres à macOS, que Qt n'expose pas.

Sur Mac, une fenêtre ordinaire reste sur son bureau (Space) : elle n'apparaît ni sur les autres
bureaux, ni par-dessus une app en plein écran (jeu, Discord, navigateur...). L'overlay doit pourtant
s'afficher partout. On règle donc directement la NSWindow via le runtime Objective-C (ctypes,
aucune dépendance en plus).
"""
import ctypes
import ctypes.util
import sys

# NSWindowCollectionBehavior
CAN_JOIN_ALL_SPACES = 1 << 0     # présente sur tous les bureaux
STATIONARY = 1 << 4              # ne bouge pas avec Mission Control
IGNORES_CYCLE = 1 << 6           # pas dans Cmd+`
FULL_SCREEN_AUXILIARY = 1 << 8   # peut s'afficher par-dessus une app en plein écran
# Au-dessus des fenêtres normales, des fenêtres flottantes et des apps en plein écran
SCREEN_SAVER_WINDOW_LEVEL = 1000

_objc = None
_activity = None

# NSActivityOptions : « tâche lancée par l'utilisateur, mais l'ordinateur peut quand même se mettre en veille »
ACTIVITY_USER_INITIATED_ALLOWING_IDLE_SYSTEM_SLEEP = 0x00FFFFFF & ~(1 << 20)


def _msg(receiver, selector, *args, argtypes=(), restype=ctypes.c_void_p):
    send = ctypes.cast(
        _objc.objc_msgSend,
        ctypes.CFUNCTYPE(restype, ctypes.c_void_p, ctypes.c_void_p, *argtypes),
    )
    return send(receiver, _objc.sel_registerName(selector.encode()), *args)


def _load_objc():
    global _objc
    if _objc is None:
        _objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
        _objc.sel_registerName.restype = ctypes.c_void_p
        _objc.sel_registerName.argtypes = [ctypes.c_char_p]
        _objc.objc_getClass.restype = ctypes.c_void_p
        _objc.objc_getClass.argtypes = [ctypes.c_char_p]


def disable_app_nap():
    """Empêche macOS de mettre l'appli en sommeil (App Nap) quand aucune fenêtre n'est visible.

    Sans ça, entre deux médias, macOS ralentit les minuteries de l'appli : la connexion au serveur
    n'envoie plus ses signes de vie à temps, le serveur la ferme et plus rien ne s'affiche.
    """
    global _activity
    if sys.platform != "darwin" or _activity is not None:
        return
    try:
        _load_objc()
        info = _msg(_objc.objc_getClass(b"NSProcessInfo"), "processInfo")
        reason = _msg(_objc.objc_getClass(b"NSString"), "stringWithUTF8String:", b"LiveChat attend les medias du serveur",
                      argtypes=(ctypes.c_char_p,))
        activity = _msg(info, "beginActivityWithOptions:reason:", ACTIVITY_USER_INITIATED_ALLOWING_IDLE_SYSTEM_SLEEP,
                        reason, argtypes=(ctypes.c_uint64, ctypes.c_void_p))
        # Gardée pour toute la vie de l'appli : si elle était libérée, macOS pourrait de nouveau l'endormir
        _activity = _msg(activity, "retain")
    except Exception as e:
        print("Impossible de désactiver App Nap :", e)


def make_overlay_window(widget):
    """Affiche `widget` sur tous les bureaux et par-dessus les apps en plein écran. Sans effet hors macOS."""
    from PyQt6.QtGui import QGuiApplication
    # Seulement avec le vrai affichage macOS : en mode « offscreen » (auto-test, CI), winId() n'est pas
    # une NSView et l'appel Objective-C planterait l'appli
    if sys.platform != "darwin" or QGuiApplication.platformName() != "cocoa":
        return
    try:
        _load_objc()
        view = int(widget.winId())  # sous macOS, winId() est la NSView de la fenêtre
        window = _msg(view, "window")
        if not window:
            return
        behavior = CAN_JOIN_ALL_SPACES | STATIONARY | IGNORES_CYCLE | FULL_SCREEN_AUXILIARY
        _msg(window, "setCollectionBehavior:", behavior, argtypes=(ctypes.c_ulong,), restype=None)
        _msg(window, "setLevel:", SCREEN_SAVER_WINDOW_LEVEL, argtypes=(ctypes.c_long,), restype=None)
        # Une fenêtre « outil » se cache quand l'app n'est pas au premier plan : ce n'est jamais le cas ici
        _msg(window, "setHidesOnDeactivate:", False, argtypes=(ctypes.c_bool,), restype=None)
        if widget.isVisible():
            # Déjà affichée sur un autre bureau : on la ramène sur celui qu'on regarde, sans voler le focus
            _msg(window, "orderFrontRegardless", restype=None)
    except Exception as e:
        print("Réglage de la fenêtre macOS impossible :", e)
