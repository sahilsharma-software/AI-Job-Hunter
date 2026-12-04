
import ipaddress
import re
import socket

from urllib.parse import urlsplit


ALLOWED_SCHEMES = {"http", "https"}
ALLOWED_PORTS = {
    "http": 80,
    "https": 443,
}

BLOCKED_HOST_SUFFIXES = (
    ".localhost",
    ".local",
    ".internal",
    ".lan",
)


def _is_public_ip(address: str) -> bool:
    try:
        ip = ipaddress.ip_address(address.split("%")[0])
    except ValueError:
        return False

    return ip.is_global


def _validate_hostname(hostname: str) -> str:
    hostname = hostname.rstrip(".").lower()

    if not hostname:
        raise ValueError("URL hostname is missing")

    if hostname == "localhost":
        raise ValueError("Localhost URLs are not allowed")

    if any(hostname.endswith(suffix) for suffix in BLOCKED_HOST_SUFFIXES):
        raise ValueError("Internal hostnames are not allowed")

    try:
        hostname = hostname.encode("idna").decode("ascii")
    except UnicodeError:
        raise ValueError("Invalid hostname") from None

    # IP addresses are checked separately.
    try:
        ipaddress.ip_address(hostname)
        return hostname
    except ValueError:
        pass

    if "." not in hostname:
        raise ValueError("Single-label hostnames are not allowed")

    labels = hostname.split(".")

    for label in labels:
        if (
            not label
            or len(label) > 63
            or not re.fullmatch(r"[a-z0-9-]+", label)
            or label.startswith("-")
            or label.endswith("-")
        ):
            raise ValueError("Invalid hostname")

    return hostname


def _resolve_and_validate_public_host(
    hostname: str,
    port: int,
) -> None:
    try:
        ipaddress.ip_address(hostname)
        addresses = [hostname]
    except ValueError:
        try:
            results = socket.getaddrinfo(
                hostname,
                port,
                type=socket.SOCK_STREAM,
            )
        except OSError:
            raise ValueError(
                "Unable to resolve the destination hostname"
            ) from None

        addresses = list({
            result[4][0]
            for result in results
            if result[4]
        })

    if not addresses:
        raise ValueError("Destination hostname has no IP addresses")

    for address in addresses:
        if not _is_public_ip(address):
            raise ValueError(
                "URLs resolving to non-public IP addresses are not allowed"
            )


def validate_public_url(url: str) -> str:
    """
    Validate an HTTP/HTTPS URL before browser navigation.

    This checks DNS resolution at validation time. Browser requests and
    redirects must also be intercepted and validated separately.
    """
    if not isinstance(url, str) or not url:
        raise ValueError("URL is required")

    if url != url.strip():
        raise ValueError("URL cannot contain surrounding whitespace")

    if any(character.isspace() or ord(character) < 32 for character in url):
        raise ValueError("URL contains whitespace or control characters")

    if "\\" in url:
        raise ValueError("Backslashes are not allowed in URLs")

    try:
        parsed = urlsplit(url)
    except ValueError:
        raise ValueError("Invalid URL") from None

    scheme = parsed.scheme.lower()

    if scheme not in ALLOWED_SCHEMES:
        raise ValueError("Only HTTP and HTTPS URLs are allowed")

    if not parsed.netloc or not parsed.hostname:
        raise ValueError("URL must contain a hostname")

    if parsed.username is not None or parsed.password is not None:
        raise ValueError("URLs containing credentials are not allowed")

    try:
        port = parsed.port
    except ValueError:
        raise ValueError("Invalid URL port") from None

    expected_port = ALLOWED_PORTS[scheme]

    if port is not None and port != expected_port:
        raise ValueError("Non-standard URL ports are not allowed")

    hostname = _validate_hostname(parsed.hostname)

    _resolve_and_validate_public_host(
        hostname,
        expected_port,
    )

    return url
