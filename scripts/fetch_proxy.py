"""Chess.com through our Cloudflare Worker (cloudflare/fetch-proxy).

Chess.com answers 403 to GitHub's runners (since 2026-12-04); through the
Worker its feed and pages come back (tested 2026-12-10). get() sends
www.chess.com requests through the Worker when FETCH_PROXY_URL and
FETCH_PROXY_KEY are set, and everything else -- or everything, without the
secrets -- directly, so a missing or broken Worker never stops a run.
"""

import os
from urllib.parse import urlparse

import requests

PROXIED_HOSTS = {"www.chess.com"}


def _proxy() -> tuple[str, str] | None:
    url = os.environ.get("FETCH_PROXY_URL", "").strip()
    key = os.environ.get("FETCH_PROXY_KEY", "").strip()
    # The Worker's address is often copied without its scheme
    # ("fetch-proxy.x.workers.dev"; 2026-12-11: requests refused it).
    if url and "://" not in url:
        url = "https://" + url
    return (url, key) if url and key else None


def get(url: str, headers: dict | None = None, timeout: float = 20, **kwargs) -> requests.Response:
    proxy = _proxy()
    if proxy and urlparse(url).netloc.lower() in PROXIED_HOSTS:
        proxy_url, key = proxy
        h = {"X-Proxy-Key": key}
        if headers and headers.get("User-Agent"):
            h["X-Upstream-User-Agent"] = headers["User-Agent"]
        if headers and headers.get("Accept"):
            h["Accept"] = headers["Accept"]
        return requests.get(proxy_url, params={"url": url}, headers=h, timeout=timeout, **kwargs)
    return requests.get(url, headers=headers, timeout=timeout, **kwargs)
