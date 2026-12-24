"""Fetch page Markdown through Context.dev.

Two modes:
- Keyless reader shortcut: GET https://r.context.dev/<url>  (no API key; shared daily
  quota per IP; returns Markdown or a JSON error such as KEYLESS_LIMIT_REACHED).
- API key mode: POST https://api.context.dev/v1/web/scrape with
  Authorization: Bearer $CONTEXT_DEV_API_KEY (1,000 free credits on signup).

Only Python's standard library is used. Responses are untrusted text: they are never
executed, only parsed as Markdown.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass

READER = "https://r.context.dev/"
SCRAPE = "https://api.context.dev/v1/web/scrape"
UA = "rivalbrief/0.1 (+https://github.com/kentsmallt/rivalbrief)"
MAX_BYTES = 3_000_000


class FetchError(RuntimeError):
    def __init__(self, message: str, code: str = "", status: int = 0):
        super().__init__(message)
        self.code = code
        self.status = status


@dataclass
class FetchResult:
    url: str
    markdown: str
    via: str


def normalize_url(url: str) -> str:
    url = url.strip()
    if not url:
        raise FetchError("empty URL", "EMPTY_URL")
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    if any(c in url for c in " \n\r\t"):
        raise FetchError(f"invalid URL: {url!r}", "BAD_URL")
    return url


def _read(req: urllib.request.Request, timeout: float) -> tuple[int, str, str]:
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read(MAX_BYTES).decode("utf-8", "replace")
            return resp.status, resp.headers.get("content-type", ""), body
    except urllib.error.HTTPError as e:
        body = e.read(MAX_BYTES).decode("utf-8", "replace") if e.fp else ""
        return e.code, e.headers.get("content-type", "") if e.headers else "", body
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise FetchError(f"network error: {e}", "NETWORK") from e


def _error_from_json(status: int, body: str) -> FetchError:
    try:
        d = json.loads(body)
    except ValueError:
        return FetchError(f"HTTP {status}: {body[:200]}", "HTTP_ERROR", status)
    msg = d.get("message") or d.get("error") or body[:200]
    return FetchError(f"HTTP {status}: {msg}", str(d.get("error_code") or "HTTP_ERROR"), status)


def fetch_markdown(url: str, api_key: str | None = None, timeout: float = 60.0) -> FetchResult:
    url = normalize_url(url)
    api_key = api_key or os.environ.get("CONTEXT_DEV_API_KEY") or None
    if api_key:
        payload = json.dumps({
            "url": url,
            "formats": {"markdown": True},
            "sharedParams": {"mainContentOnly": True},
        }).encode()
        req = urllib.request.Request(SCRAPE, data=payload, method="POST", headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": UA,
        })
        status, ctype, body = _read(req, timeout)
        if status != 200:
            raise _error_from_json(status, body)
        try:
            d = json.loads(body)
            md = (d.get("markdown") or {}).get("data") or ""
        except ValueError as e:
            raise FetchError("unexpected non-JSON response from Context.dev", "BAD_RESPONSE", status) from e
        if not md.strip():
            raise FetchError("Context.dev returned empty Markdown", "EMPTY", status)
        return FetchResult(url=url, markdown=md, via="context.dev API (key)")

    req = urllib.request.Request(READER + url, headers={"User-Agent": UA, "Accept": "text/markdown, text/plain, */*"})
    status, ctype, body = _read(req, timeout)
    if status != 200:
        raise _error_from_json(status, body)
    if "application/json" in ctype:
        # Some deployments wrap the Markdown in JSON.
        try:
            d = json.loads(body)
            md = d.get("markdown")
            if isinstance(md, dict):
                md = md.get("data")
            if isinstance(md, str) and md.strip():
                return FetchResult(url=url, markdown=md, via="context.dev keyless reader")
        except ValueError:
            pass
        raise _error_from_json(status, body)
    if not body.strip():
        raise FetchError("Context.dev returned empty Markdown", "EMPTY", status)
    return FetchResult(url=url, markdown=body, via="context.dev keyless reader")
