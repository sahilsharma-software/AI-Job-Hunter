
import socket

import pytest

from app.integrations.browser.url_security import validate_public_url


def mock_public_dns(monkeypatch, address="93.184.216.34"):
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *args, **kwargs: [
            (
                socket.AF_INET,
                socket.SOCK_STREAM,
                6,
                "",
                (address, 443),
            )
        ],
    )


def test_accepts_public_https_url(monkeypatch):
    mock_public_dns(monkeypatch)

    url = "https://example.com/jobs/123"

    assert validate_public_url(url) == url


def test_accepts_public_http_url(monkeypatch):
    mock_public_dns(monkeypatch)

    url = "http://example.com/jobs"

    assert validate_public_url(url) == url


def test_rejects_unsupported_scheme():
    with pytest.raises(ValueError, match="Only HTTP and HTTPS"):
        validate_public_url("javascript:alert(1)")


def test_rejects_localhost():
    with pytest.raises(ValueError, match="Localhost"):
        validate_public_url("http://localhost/jobs")


def test_rejects_private_ip():
    with pytest.raises(ValueError, match="non-public"):
        validate_public_url("http://192.168.1.10/jobs")


def test_rejects_embedded_credentials():
    with pytest.raises(ValueError, match="credentials"):
        validate_public_url("https://user:password@example.com/jobs")


def test_rejects_non_standard_port():
    with pytest.raises(ValueError, match="Non-standard"):
        validate_public_url("https://example.com:8080/jobs")


def test_rejects_hostname_resolving_to_private_ip(monkeypatch):
    mock_public_dns(monkeypatch, "127.0.0.1")

    with pytest.raises(ValueError, match="non-public"):
        validate_public_url("https://example.com/jobs")


def test_rejects_unresolvable_hostname(monkeypatch):
    def fail_dns(*args, **kwargs):
        raise socket.gaierror("DNS resolution failed")

    monkeypatch.setattr(socket, "getaddrinfo", fail_dns)

    with pytest.raises(ValueError, match="Unable to resolve"):
        validate_public_url("https://example.com/jobs")


def test_rejects_internal_hostname():
    with pytest.raises(ValueError, match="Internal hostnames"):
        validate_public_url("https://company.internal/jobs")


def test_rejects_surrounding_whitespace():
    with pytest.raises(ValueError, match="surrounding whitespace"):
        validate_public_url(" https://example.com/jobs ")
