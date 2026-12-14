"""Retour de la connexion Discord, de bout en bout, avec la vraie appli.

Le navigateur ouvre livechat-desktop://auth?id=... : le système lance une deuxième copie de LiveChat avec
ce lien. Elle doit le passer à la copie déjà ouverte, qui enregistre l'identifiant Discord.

Lancé à part (il démarre l'appli, il faut un écran) : python -m pytest tests/e2e -v
Avec LIVECHAT_E2E_APP=chemin/vers/l'exécutable, il teste l'appli construite au lieu des sources.
"""
import json
import os
import subprocess
import sys
import time

import pytest

STARTUP_TIMEOUT_S = 60
HANDOFF_TIMEOUT_S = 30
APP = [os.environ["LIVECHAT_E2E_APP"]] if os.environ.get("LIVECHAT_E2E_APP") else [sys.executable, "-m", "livechat_desktop"]


def read_user_id(home):
    path = os.path.join(home, ".config", "livechat-desktop", "configLiveChat.json")
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f).get("userId")
    except (OSError, ValueError):
        return None


def wait_for(condition, timeout_s):
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.5)
    return False


def instance_running():
    from PyQt6.QtCore import QCoreApplication
    from livechat_desktop import instance
    QCoreApplication.instance() or QCoreApplication(sys.argv)
    return instance.is_running()


@pytest.fixture
def app_env(tmp_path):
    home = str(tmp_path)
    env = dict(os.environ, HOME=home, USERPROFILE=home, LIVECHAT_DEBUG="1",
               # Serveur injoignable : ce test ne vérifie que le passage du lien entre les deux copies
               SOCKET_URL="http://127.0.0.1:9")
    return home, env


@pytest.fixture
def running_app(app_env):
    home, env = app_env
    assert not instance_running(), "une autre LiveChat tourne déjà sur cette machine"
    log = open(os.path.join(home, "app.log"), "w")
    app = subprocess.Popen(APP, env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        assert wait_for(instance_running, STARTUP_TIMEOUT_S), "la première copie n'a pas démarré"
        yield home, env
    finally:
        if sys.platform == "win32":
            # L'exe PyInstaller (un seul fichier) lance l'appli dans un processus enfant : on ferme tout l'arbre
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(app.pid)], capture_output=True)
        app.kill()
        app.wait()
        assert wait_for(lambda: not instance_running(), 15), "l'appli ne s'est pas fermée"
        log.close()
        with open(os.path.join(home, "app.log"), encoding="utf-8", errors="replace") as f:
            print(f.read())


def test_link_reaches_running_app(running_app):
    home, env = running_app
    second = subprocess.run(APP + ["livechat-desktop://auth?id=123456789/"],
                            env=env, timeout=STARTUP_TIMEOUT_S, capture_output=True, text=True)
    print(second.stdout, second.stderr)
    assert second.returncode == 0
    assert wait_for(lambda: read_user_id(home) == "123456789", HANDOFF_TIMEOUT_S), \
        f"identifiant non reçu par l'appli ouverte (config : {read_user_id(home)!r})"


@pytest.mark.skipif(sys.platform != "win32", reason="association de protocole testée sous Windows")
def test_windows_protocol_link_reaches_running_app(running_app):
    # Comme le navigateur : Windows retrouve l'appli grâce au protocole enregistré au démarrage
    home, _ = running_app
    os.startfile("livechat-desktop://auth?id=987654321/")
    assert wait_for(lambda: read_user_id(home) == "987654321", HANDOFF_TIMEOUT_S), \
        f"identifiant non reçu via le protocole Windows (config : {read_user_id(home)!r})"
