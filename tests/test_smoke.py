"""Pages render, including the blank card shell the feed clones."""


def test_pages_render(client):
    for path in ("/", "/following", "/login", "/register", "/search?q=clip"):
        assert client.get(path).status_code == 200, path


def test_feed_shows_videos(client, seed):
    body = client.get("/").get_data(as_text=True)
    assert "first clip" in body
    assert "second clip" in body


def test_blank_card_shell_renders(client, seed):
    """The template is rendered with no video to clone; it must not 500."""
    body = client.get("/").get_data(as_text=True)
    assert 'id="card-template"' in body
    assert 'data-id=""' in body


def test_following_empty_for_guest(client, seed):
    body = client.get("/following").get_data(as_text=True)
    assert "Nothing here yet" in body
