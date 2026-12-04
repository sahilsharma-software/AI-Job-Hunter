
import pytest

from app.integrations.browser import browser_manager as module
from app.integrations.browser.browser_manager import BrowserManager


class FakeResponse:
    status = 200


class FakePage:
    def __init__(self):
        self.url = ""
        self.goto_calls = []
        self.timeout = None

    def goto(self, url, **kwargs):
        self.goto_calls.append((url, kwargs))
        self.url = url
        return FakeResponse()

    def title(self):
        return "Test Job Application"


class FakeRouteRequest:
    def __init__(self, url):
        self.url = url


class FakeRoute:
    def __init__(self, url):
        self.request = FakeRouteRequest(url)
        self.aborted = False
        self.continued = False

    def abort(self, reason):
        self.aborted = True

    def continue_(self):
        self.continued = True


class FakeContext:
    def __init__(self):
        self.page = FakePage()
        self.handler = None
        self.closed = False

    def set_default_navigation_timeout(self, timeout):
        self.timeout = timeout

    def route(self, pattern, handler):
        self.handler = handler

    def new_page(self):
        return self.page

    def close(self):
        self.closed = True


class FakeBrowser:
    def __init__(self):
        self.context = FakeContext()
        self.closed = False

    def new_context(self, **kwargs):
        self.context_options = kwargs
        return self.context

    def close(self):
        self.closed = True


class FakeChromium:
    def __init__(self):
        self.browser = FakeBrowser()

    def launch(self, **kwargs):
        self.launch_options = kwargs
        return self.browser


class FakePlaywright:
    def __init__(self):
        self.chromium = FakeChromium()
        self.stopped = False

    def stop(self):
        self.stopped = True


class FakePlaywrightStarter:
    def __init__(self):
        self.instance = FakePlaywright()

    def start(self):
        return self.instance


def install_fake_playwright(monkeypatch):
    starter = FakePlaywrightStarter()

    monkeypatch.setattr(
        module,
        "sync_playwright",
        lambda: starter,
    )

    return starter.instance


def test_browser_manager_starts_visible_browser(monkeypatch):
    fake = install_fake_playwright(monkeypatch)

    manager = BrowserManager(headless=False)
    manager.start()

    assert manager.browser is not None
    assert manager.page is not None
    assert fake.chromium.launch_options["headless"] is False
    assert fake.chromium.browser.context.handler is not None

    manager.close()


def test_browser_manager_opens_validated_url(monkeypatch):
    fake = install_fake_playwright(monkeypatch)

    monkeypatch.setattr(
        module,
        "validate_public_url",
        lambda url: url,
    )

    manager = BrowserManager()
    manager.start()

    result = manager.open_url("https://example.com/jobs")

    assert result["url"] == "https://example.com/jobs"
    assert result["title"] == "Test Job Application"
    assert result["http_status"] == 200

    assert len(fake.chromium.browser.context.page.goto_calls) == 1

    manager.close()


def test_browser_manager_rejects_invalid_url(monkeypatch):
    install_fake_playwright(monkeypatch)

    def reject_url(url):
        raise ValueError("Unsafe URL")

    monkeypatch.setattr(
        module,
        "validate_public_url",
        reject_url,
    )

    manager = BrowserManager()
    manager.start()

    with pytest.raises(ValueError, match="Unsafe URL"):
        manager.open_url("http://localhost")

    assert manager.page.goto_calls == []

    manager.close()


def test_browser_manager_blocks_unsafe_request(monkeypatch):
    install_fake_playwright(monkeypatch)

    def reject_url(url):
        raise ValueError("Unsafe URL")

    monkeypatch.setattr(
        module,
        "validate_public_url",
        reject_url,
    )

    manager = BrowserManager()
    manager.start()

    route = FakeRoute("https://example.com/redirect")

    manager._handle_route(route)

    assert route.aborted is True
    assert route.continued is False

    manager.close()


def test_browser_manager_allows_valid_request(monkeypatch):
    install_fake_playwright(monkeypatch)

    monkeypatch.setattr(
        module,
        "validate_public_url",
        lambda url: url,
    )

    manager = BrowserManager()
    manager.start()

    route = FakeRoute("https://example.com/assets/style.css")

    manager._handle_route(route)

    assert route.continued is True
    assert route.aborted is False

    manager.close()


def test_browser_manager_blocks_non_http_request():
    manager = BrowserManager()

    route = FakeRoute("file:///C:/Windows/win.ini")

    manager._handle_route(route)

    assert route.aborted is True
    assert route.continued is False


def test_browser_manager_rejects_open_without_starting():
    manager = BrowserManager()

    with pytest.raises(RuntimeError, match="not been started"):
        manager.open_url("https://example.com")


def test_browser_manager_close_releases_resources(monkeypatch):
    fake = install_fake_playwright(monkeypatch)

    manager = BrowserManager()
    manager.start()

    browser = fake.chromium.browser
    context = browser.context

    manager.close()

    assert context.closed is True
    assert browser.closed is True
    assert fake.stopped is True

    assert manager.browser is None
    assert manager.context is None
    assert manager.page is None
