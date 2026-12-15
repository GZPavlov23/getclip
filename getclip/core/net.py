"""HTTPS requests with a certificate list that travels with the app.

Python on macOS doesn't use the system's certificates, and a packaged GetClip can't rely on
a Python install being on the Mac, so the certificates come from the certifi package instead.
(yt-dlp finds certifi on its own.)
"""
import ssl
import urllib.request

import certifi

_CONTEXT = ssl.create_default_context(cafile=certifi.where())
USER_AGENT = "GetClip"


def urlopen(url: str, timeout: float = 10, headers: dict | None = None):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    return urllib.request.urlopen(request, timeout=timeout, context=_CONTEXT)
