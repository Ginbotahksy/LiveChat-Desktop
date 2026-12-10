from livechat_desktop.instance import auth_url_from_args, parse_auth_url, server_name


def test_parse_auth_url():
    assert parse_auth_url("livechat-desktop://auth?id=123456789/") == "123456789"
    assert parse_auth_url("livechat-desktop://auth/?userId=42") == "42"
    assert parse_auth_url("livechat-desktop://other?id=1") is None
    assert parse_auth_url("https://evil.example/auth?id=1") is None
    assert parse_auth_url(None) is None
    assert parse_auth_url("livechat-desktop://auth?id=") is None


def test_auth_url_from_args():
    assert auth_url_from_args(["livechat-desktop", "livechat-desktop://auth?id=1"]) == "livechat-desktop://auth?id=1"
    assert auth_url_from_args(["livechat-desktop", "--restarted"]) is None
    assert auth_url_from_args(["livechat-desktop"]) is None


def test_server_name_is_safe():
    name = server_name()
    assert name.startswith("livechat-desktop-")
    assert all(c.isalnum() or c in "-_" for c in name)
