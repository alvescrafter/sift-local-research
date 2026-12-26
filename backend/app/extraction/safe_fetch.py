import asyncio
import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpcore
import httpx
from httpcore import AsyncConnectionPool
from httpcore._backends.auto import AutoBackend
from httpcore._backends.base import SOCKET_OPTION, AsyncNetworkStream

from app.errors import AppError

MAX_DOWNLOAD_BYTES = 5_000_000
MAX_REDIRECTS = 5
ALLOWED_CONTENT = ("text/html", "application/xhtml+xml", "application/pdf", "text/plain")


@dataclass
class Download:
    url: str
    content: bytes
    content_type: str
    status_code: int


def validate_public_url(url: str) -> None:
    resolve_public_addresses(url)


def resolve_public_addresses(url: str) -> list[str]:
    """Resolve once and return only globally routable addresses for this request."""
    try:
        parsed = urlsplit(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError("Only HTTP(S) URLs are supported")
        if parsed.username or parsed.password:
            raise ValueError("Credentialed URLs are not supported")
        host = parsed.hostname.rstrip(".").lower()
        if host in ("localhost", "localhost.localdomain") or host.endswith((".local", ".internal")):
            raise ValueError("Local destinations are blocked")
        try:
            addresses = [ipaddress.ip_address(host)]
        except ValueError:
            info = socket.getaddrinfo(
                host,
                parsed.port or (443 if parsed.scheme == "https" else 80),
                type=socket.SOCK_STREAM,
            )
            addresses = [ipaddress.ip_address(item[4][0]) for item in info]
        if not addresses or any(
            not address.is_global
            or address.is_private
            or address.is_loopback
            or address.is_link_local
            for address in addresses
        ):
            raise ValueError("Private, local, and non-routable destinations are blocked")
        return [str(address) for address in addresses]
    except (ValueError, socket.gaierror, UnicodeError) as exc:
        raise AppError(f"Blocked unsafe page URL: {url}", code="unsafe_url") from exc


class PinnedNetworkBackend(AutoBackend):
    """Connect only to the addresses validated for this particular request.

    httpcore retains the original origin for the HTTP Host header, TLS SNI and
    certificate hostname verification. Only the TCP destination is replaced.
    """

    def __init__(self, addresses: list[str], hostname: str) -> None:
        super().__init__()
        self.addresses = addresses
        self.hostname = hostname

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options: list[SOCKET_OPTION] | None = None,
    ) -> AsyncNetworkStream:
        if host != self.hostname:
            raise AppError("Unexpected TCP destination hostname.", code="unsafe_url")
        destination = self.addresses[0]
        return await super().connect_tcp(destination, port, timeout, local_address, socket_options)


class HTTPXResponseStream(httpx.AsyncByteStream):
    def __init__(self, stream) -> None:
        self.stream = stream

    async def __aiter__(self):
        async for chunk in self.stream:
            yield chunk

    async def aclose(self) -> None:
        await self.stream.aclose()


class PinnedTransport(httpx.AsyncBaseTransport):
    """HTTPX adapter for httpcore's supported network-backend extension."""

    def __init__(self, addresses: list[str], hostname: str) -> None:
        self.pool = AsyncConnectionPool(
            max_connections=1,
            max_keepalive_connections=0,
            network_backend=PinnedNetworkBackend(addresses, hostname),
            retries=0,
        )

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        response = await self.pool.handle_async_request(
            httpcore.Request(
                method=request.method,
                url=httpcore.URL(
                    scheme=request.url.raw_scheme,
                    host=request.url.raw_host,
                    port=request.url.port,
                    target=request.url.raw_path,
                ),
                headers=request.headers.raw,
                content=request.stream,
                extensions=request.extensions,
            )
        )
        return httpx.Response(
            status_code=response.status,
            headers=response.headers,
            stream=HTTPXResponseStream(response.stream),
            extensions=response.extensions,
            request=request,
        )

    async def aclose(self) -> None:
        await self.pool.aclose()


class SafeFetcher:
    """Bounded HTTP fetcher. DNS is validated before every request and redirect.

    Production deployments should additionally enforce these restrictions at an egress proxy;
    Python's standard HTTP transport does not expose a portable connect-time address pin.
    """

    def __init__(self, max_concurrency: int = 4, per_domain: int = 2) -> None:
        self.semaphore = asyncio.Semaphore(max_concurrency)
        self.domain_semaphores: dict[str, asyncio.Semaphore] = {}
        self.per_domain = per_domain

    def _domain_semaphore(self, url: str) -> asyncio.Semaphore:
        host = urlsplit(url).hostname or "unknown"
        if host not in self.domain_semaphores:
            self.domain_semaphores[host] = asyncio.Semaphore(self.per_domain)
        return self.domain_semaphores[host]

    async def fetch(self, url: str, timeout: float = 20) -> Download:
        async with self.semaphore, self._domain_semaphore(url):
            return await self._fetch(url, timeout)

    async def _fetch(self, url: str, timeout: float) -> Download:
        current = url
        try:
            for _ in range(MAX_REDIRECTS + 1):
                addresses = await asyncio.to_thread(resolve_public_addresses, current)
                # Recreate the transport for each validated hop: no cross-host
                # connection reuse and no second DNS lookup during connection.
                transport = PinnedTransport(addresses, urlsplit(current).hostname or "")
                async with httpx.AsyncClient(
                    transport=transport,
                    timeout=httpx.Timeout(timeout, connect=min(7, timeout)),
                    follow_redirects=False,
                    trust_env=False,
                    headers={
                        "User-Agent": "LocalResearchChat/0.1 (+local research; respectful fetching)",
                        "Accept": "text/html,application/pdf,text/plain",
                    },
                ) as client:
                    async with client.stream("GET", current) as response:
                        if response.status_code in (301, 302, 303, 307, 308):
                            location = response.headers.get("location")
                            if not location:
                                raise AppError(
                                    "Page redirect had no destination.", code="invalid_redirect"
                                )
                            current = str(response.url.join(location))
                            continue
                        response.raise_for_status()
                        content_type = (
                            response.headers.get("content-type", "").split(";")[0].lower()
                        )
                        if content_type and content_type not in ALLOWED_CONTENT:
                            raise AppError(
                                f"Unsupported page content type: {content_type}",
                                code="unsupported_content",
                            )
                        size = int(response.headers.get("content-length", "0") or 0)
                        if size > MAX_DOWNLOAD_BYTES:
                            raise AppError(
                                "Page exceeded the 5 MB download limit.", code="page_too_large"
                            )
                        content = bytearray()
                        async for chunk in response.aiter_bytes():
                            content.extend(chunk)
                            if len(content) > MAX_DOWNLOAD_BYTES:
                                raise AppError(
                                    "Page exceeded the 5 MB download limit.",
                                    code="page_too_large",
                                )
                        return Download(
                            str(response.url),
                            bytes(content),
                            content_type or "text/html",
                            response.status_code,
                        )
            raise AppError("Page exceeded the redirect limit.", code="too_many_redirects")
        except AppError:
            raise
        except httpx.TimeoutException as exc:
            raise AppError(f"Timed out while reading {url}", code="page_timeout") from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise AppError(f"Could not fetch page: {url}", code="page_fetch_failed") from exc
