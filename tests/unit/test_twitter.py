from livechat_desktop.providers.twitter import TwitterProvider


def photo(n):
    return {"type": "photo", "url": f"https://pbs.twimg.com/media/{n}.jpg"}


def test_matches_tweet_links_only():
    provider = TwitterProvider()
    assert provider.can_handle("https://x.com/user/status/123")
    assert provider.can_handle("https://twitter.com/user/status/123?s=20")
    assert not provider.can_handle("https://www.netflix.com/title/123")
    assert not provider.can_handle("https://x.com/user")


def test_single_photo():
    result = TwitterProvider.from_tweet({"text": "salut", "media": {"all": [photo(1)]}})
    assert result["type"] == "image"
    assert result["url"].endswith("1.jpg")
    assert result["images"] == [photo(1)["url"]]
    assert result["top_text"] == "salut"
    assert result["lien"] is None


def test_every_photo_of_the_tweet_is_kept():
    result = TwitterProvider.from_tweet({"text": "", "media": {"all": [photo(i) for i in range(4)]}})
    assert result["images"] == [photo(i)["url"] for i in range(4)]
    assert "top_text" not in result


def test_video_first_plays_the_video():
    video = {"type": "video", "url": "https://video.twimg.com/a.mp4"}
    result = TwitterProvider.from_tweet({"text": "x", "media": {"all": [video, photo(1)]}})
    assert result["type"] == "video" and result["url"] == video["url"]
    assert "images" not in result


def test_gif_is_played_as_video():
    gif = {"type": "gif", "url": "https://video.twimg.com/b.mp4"}
    assert TwitterProvider.from_tweet({"media": {"all": [gif]}})["type"] == "video"


def test_quote_tweet_text_and_media():
    tweet = {
        "text": "regardez",
        "media": None,
        "quote": {"text": "les photos", "author": {"screen_name": "nasa"},
                  "media": {"all": [photo(1), photo(2)]}},
    }
    result = TwitterProvider.from_tweet(tweet)
    assert result["top_text"] == "regardez\n\n🔁 @nasa : les photos"
    assert len(result["images"]) == 2


def test_text_only_tweet_shows_the_text_without_the_page():
    result = TwitterProvider.from_tweet({"text": "juste du texte"})
    assert result == {"lien": None, "top_text": "juste du texte"}


def test_missing_tweet_falls_back_to_other_providers():
    assert TwitterProvider.from_tweet({}) == {}
