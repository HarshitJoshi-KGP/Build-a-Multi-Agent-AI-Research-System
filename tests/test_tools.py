import requests

import tools


class Response:
    def __init__(self, text, error=None):
        self.text, self.error = text, error

    def raise_for_status(self):
        if self.error:
            raise self.error


def test_scrape_strips_boilerplate_and_truncates(monkeypatch):
    html = "<nav>menu</nav><script>x()</script><p>" + "body " * 5000 + "</p>"
    monkeypatch.setattr(tools.requests, "get", lambda *a, **k: Response(html))
    text = tools.scrape_url.invoke("https://example.com")
    assert text.startswith("body") and "menu" not in text and len(text) <= 8000


def test_http_error_page_is_not_returned_as_content(monkeypatch):
    error = requests.HTTPError("404 Not Found")
    monkeypatch.setattr(tools.requests, "get", lambda *a, **k: Response("<p>oops</p>", error))
    text = tools.scrape_url.invoke("https://example.com")
    assert text.startswith("Could not scrape URL") and "oops" not in text
