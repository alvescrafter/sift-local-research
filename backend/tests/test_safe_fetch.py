import pytest

from app.errors import AppError
from app.extraction.safe_fetch import PinnedNetworkBackend, validate_public_url


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "ftp://example.com/file",
        "http://localhost:8000/admin",
        "http://127.0.0.1/private",
        "http://[::1]/private",
        "http://10.0.0.1/",
        "http://192.168.1.5/",
        "http://169.254.169.254/latest/meta-data",
        "http://0.0.0.0/",
        "https://user:password@example.com/",
        "not a URL",
    ],
)
def test_rejects_unsafe_destinations(url):
    with pytest.raises(AppError) as error:
        validate_public_url(url)
    assert error.value.code == "unsafe_url"


def test_rejects_hostname_resolving_to_private_network(monkeypatch):
    import socket

    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 80))],
    )
    with pytest.raises(AppError):
        validate_public_url("http://rebound.example/")


def test_accepts_global_ip():
    validate_public_url("https://93.184.216.34/docs?q=test")


async def test_pinned_backend_never_resolves_unvalidated_host(monkeypatch):
    destinations = []

    class FakeStream:
        pass

    async def connect(self, host, port, *args):
        destinations.append(host)
        return FakeStream()

    monkeypatch.setattr("httpcore._backends.auto.AutoBackend.connect_tcp", connect)
    backend = PinnedNetworkBackend(["93.184.216.34"], "example.com")
    assert await backend.connect_tcp("example.com", 443) is not None
    assert destinations == ["93.184.216.34"]
    with pytest.raises(AppError):
        await backend.connect_tcp("attacker.example", 443)
