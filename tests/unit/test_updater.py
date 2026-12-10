import os

import pytest

from livechat_desktop import updater
from livechat_desktop.updater import (
    asset_matches, expected_sha256, find_pending_update, install_kind, is_newer, latest_release,
    macos_app_path, parse_version, pending_name, pick_asset, replace_executable, version_from_pending_name,
)

ASSETS = [
    {"name": "livechat-desktop-linux"},
    {"name": "livechat-desktop-windows.exe"},
    {"name": "livechat-desktop_1.0.8_amd64.deb"},
    {"name": "livechat-desktop-macos-arm64.dmg"},
    {"name": "livechat-desktop-macos-x86_64.dmg"},
    {"name": "livechat_desktop-1.0.8-py3-none-any.whl"},
    {"name": "livechat_desktop-1.0.8.tar.gz"},
]


def test_parse_version():
    assert parse_version("v1.0.10") > parse_version("v1.0.9")
    assert parse_version("1.0.7.post1.dev3") > parse_version("1.0.7")
    assert parse_version("1.0.8") > parse_version("1.0.7.post1.dev3")
    assert parse_version("vBox") is None
    assert parse_version("") is None


def test_is_newer():
    assert is_newer("v1.0.8", "1.0.7")
    assert not is_newer("v1.0.7", "1.0.7")
    assert not is_newer("v1.0.6", "1.0.7")
    # Version de dev construite après la 1.0.8 : la 1.0.8 n'est pas plus récente
    assert not is_newer("v1.0.8", "1.0.8.post1.dev2")
    assert is_newer("v1.0.9", "1.0.8.post1.dev2")
    # Version courante illisible : ne jamais proposer (sinon mise à jour en boucle)
    assert not is_newer("v9.9.9", "inconnue")
    assert not is_newer("vBox", "1.0.7")


def test_latest_release_ignores_drafts_prereleases_and_named_tags():
    releases = [
        {"tag_name": "vBox"},
        {"tag_name": "v1.0.10"},
        {"tag_name": "v1.0.9"},
        {"tag_name": "v2.0.0", "draft": True},
        {"tag_name": "v1.1.0", "prerelease": True},
    ]
    assert latest_release(releases)["tag_name"] == "v1.0.10"
    assert latest_release([{"tag_name": "vLien"}]) is None


@pytest.mark.parametrize("kind,machine,expected", [
    ("windows", None, "livechat-desktop-windows.exe"),
    ("linux", None, "livechat-desktop-linux"),
    ("deb", None, "livechat-desktop_1.0.8_amd64.deb"),
    ("macos", "arm64", "livechat-desktop-macos-arm64.dmg"),
    ("macos", "x86_64", "livechat-desktop-macos-x86_64.dmg"),
])
def test_pick_asset(kind, machine, expected):
    assert pick_asset(ASSETS, kind, machine)["name"] == expected


def test_pick_asset_missing():
    assert pick_asset([{"name": "livechat-desktop-linux"}], "windows") is None
    assert not asset_matches(None, "livechat-desktop-linux")


def test_install_kind():
    assert install_kind("win32", r"C:\Users\a\Downloads\livechat-desktop-windows.exe", True) == "windows"
    assert install_kind("linux", "/opt/livechat-desktop/livechat-desktop", True) == "deb"
    assert install_kind("linux", "/home/a/Téléchargements/livechat-desktop-linux", True) == "linux"
    assert install_kind("darwin", "/Applications/LiveChat Desktop.app/Contents/MacOS/livechat-desktop", True) == "macos"
    assert install_kind("darwin", "/usr/local/bin/python3", True) is None
    # Lancée avec Python (pip, sources) : pas de mise à jour automatique
    assert install_kind("win32", r"C:\Python311\python.exe", False) is None


def test_macos_app_path():
    assert macos_app_path("/Applications/LiveChat Desktop.app/Contents/MacOS/livechat-desktop") == "/Applications/LiveChat Desktop.app"
    assert macos_app_path("/usr/bin/python3") is None


def test_expected_sha256():
    assert expected_sha256({"digest": "sha256:ABC123"}) == "abc123"
    assert expected_sha256({"digest": None}) is None
    assert expected_sha256({}) is None


@pytest.mark.parametrize("kind", ["windows", "linux", "deb", "macos"])
def test_pending_name_round_trip(kind):
    assert str(version_from_pending_name(kind, pending_name(kind, "1.2.3"))) == "1.2.3"
    assert version_from_pending_name(kind, "autre-fichier.txt") is None


def test_find_pending_update_keeps_only_newer_versions(tmp_path):
    exe = str(tmp_path / "livechat-desktop-windows.exe")
    for version in ("1.0.6", "1.0.7", "1.0.9", "1.0.8"):
        (tmp_path / pending_name("windows", version)).write_bytes(b"x")
    (tmp_path / "unrelated.exe").write_bytes(b"x")

    path, version = find_pending_update("windows", exe, current="1.0.7")
    assert version == "1.0.9"
    assert os.path.basename(path) == pending_name("windows", "1.0.9")
    # Les versions déjà installées ou plus anciennes sont supprimées : jamais de retour en arrière
    assert not (tmp_path / pending_name("windows", "1.0.6")).exists()
    assert not (tmp_path / pending_name("windows", "1.0.7")).exists()
    assert (tmp_path / "unrelated.exe").exists()


def test_find_pending_update_nothing(tmp_path):
    assert find_pending_update("linux", str(tmp_path / "livechat-desktop-linux"), current="1.0.7") is None


def test_replace_executable(tmp_path):
    exe = tmp_path / "livechat-desktop-linux"
    exe.write_bytes(b"old")
    update = tmp_path / pending_name("linux", "1.0.8")
    update.write_bytes(b"new")

    replace_executable(str(update), str(exe))

    assert exe.read_bytes() == b"new"
    assert not update.exists()
    assert not (tmp_path / "livechat-desktop-linux.old").exists()
    if os.name != "nt":
        assert os.access(exe, os.X_OK)


def test_replace_executable_restores_the_old_one_on_failure(tmp_path):
    exe = tmp_path / "app"
    exe.write_bytes(b"old")
    with pytest.raises(OSError):
        replace_executable(str(tmp_path / "missing-update"), str(exe))
    assert exe.read_bytes() == b"old"


class FakeResponse:
    def __init__(self, payload=None, chunks=(), status=200):
        self.payload, self.chunks, self.status_code = payload, chunks, status
        self.headers = {"content-length": str(sum(len(c) for c in chunks))}

    def json(self):
        return self.payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)

    def iter_content(self, chunk_size):
        return iter(self.chunks)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def run_thread(monkeypatch, tmp_path, release, content, current="1.0.7"):
    """Exécute UpdaterThread.run() sans réseau ni thread, et retourne les signaux émis."""
    monkeypatch.setattr(updater, "CURRENT_VERSION", current)
    monkeypatch.setattr(updater, "is_newer", lambda latest, cur=current: updater.parse_version(latest) > updater.parse_version(cur))
    monkeypatch.setattr(updater, "pending_dir", lambda kind, executable=None: str(tmp_path))

    def fake_get(url, **kwargs):
        if url == updater.GITHUB_RELEASES_URL:
            return FakeResponse([release])
        return FakeResponse(chunks=[content[:3], content[3:]])

    monkeypatch.setattr(updater.requests, "get", fake_get)
    thread = updater.UpdaterThread("linux")
    events = []
    thread.update_ready_signal.connect(lambda path, version: events.append(("ready", path, version)))
    thread.no_update_signal.connect(lambda: events.append(("none",)))
    thread.error_signal.connect(lambda msg: events.append(("error", msg)))
    thread.run()
    return events


def release_with(content, digest=None):
    import hashlib
    asset = {"name": "livechat-desktop-linux", "size": len(content), "browser_download_url": "https://example/dl",
             "digest": digest or "sha256:" + hashlib.sha256(content).hexdigest()}
    return {"tag_name": "v1.0.8", "assets": [asset]}


def test_download_ok(monkeypatch, tmp_path, qapp):
    content = b"nouvelle version"
    events = run_thread(monkeypatch, tmp_path, release_with(content), content)
    assert events[0][0] == "ready" and events[0][2] == "1.0.8"
    assert open(events[0][1], "rb").read() == content
    assert not os.path.exists(events[0][1] + ".part")


def test_download_with_wrong_checksum_is_rejected(monkeypatch, tmp_path, qapp):
    content = b"nouvelle version"
    events = run_thread(monkeypatch, tmp_path, release_with(content, digest="sha256:" + "0" * 64), content)
    assert events[0][0] == "error"
    assert os.listdir(tmp_path) == []  # rien de corrompu ne reste, ni .part ni fichier prêt


def test_already_up_to_date(monkeypatch, tmp_path, qapp):
    content = b"x"
    events = run_thread(monkeypatch, tmp_path, release_with(content), content, current="1.0.8")
    assert events == [("none",)]


def test_rename_retries_while_the_file_is_locked(monkeypatch, tmp_path):
    calls = []
    real_rename = os.rename

    def flaky_rename(src, dst):
        calls.append(src)
        if len(calls) < 3:
            raise PermissionError("verrouillé par l'antivirus")
        real_rename(src, dst)

    monkeypatch.setattr(updater.os, "rename", flaky_rename)
    (tmp_path / "a").write_bytes(b"x")
    updater._rename(str(tmp_path / "a"), str(tmp_path / "b"), delay=0)
    assert len(calls) == 3 and (tmp_path / "b").exists()
