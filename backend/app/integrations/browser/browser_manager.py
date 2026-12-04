
from contextlib import suppress
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from app.integrations.browser.url_security import validate_public_url


class BrowserManager:
    def __init__(
        self,
        headless: bool = False,
        navigation_timeout_ms: int = 30000,
    ):
        if navigation_timeout_ms <= 0:
            raise ValueError("Navigation timeout must be positive")

        self.headless = headless
        self.navigation_timeout_ms = navigation_timeout_ms

        self._playwright = None
        self.browser = None
        self.context = None
        self.page = None

    def start(self):
        if self.browser is not None:
            raise RuntimeError("Browser session is already running")

        try:
            self._playwright = sync_playwright().start()

            self.browser = self._playwright.chromium.launch(
                headless=self.headless,
            )

            self.context = self.browser.new_context(
                accept_downloads=False,
                service_workers="block",
            )

            self.context.set_default_navigation_timeout(
                self.navigation_timeout_ms
            )

            self.context.route("**/*", self._handle_route)

            self.page = self.context.new_page()

            return self

        except Exception:
            self.close()
            raise

    def _handle_route(self, route):
        request_url = route.request.url

        try:
            parsed = urlsplit(request_url)

            if parsed.scheme.lower() not in {"http", "https"}:
                raise ValueError("Unsupported browser request scheme")

            validate_public_url(request_url)

        except ValueError:
            route.abort("blockedbyclient")
            return

        route.continue_()

    def open_url(self, url: str) -> dict:
        if self.page is None:
            raise RuntimeError("Browser session has not been started")

        # Validate before initiating navigation.
        validate_public_url(url)

        response = self.page.goto(
            url,
            wait_until="domcontentloaded",
            timeout=self.navigation_timeout_ms,
        )

        return {
            "url": self.page.url,
            "title": self.page.title(),
            "http_status": response.status if response else None,
        }

    def close(self):
        # Close each resource independently so one failure does not
        # prevent the remaining resources from being released.
        for resource, method in (
            (self.context, "close"),
            (self.browser, "close"),
            (self._playwright, "stop"),
        ):
            if resource is not None:
                with suppress(Exception):
                    getattr(resource, method)()

        self.page = None
        self.context = None
        self.browser = None
        self._playwright = None

    def __enter__(self):
        return self.start()

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
        return False
