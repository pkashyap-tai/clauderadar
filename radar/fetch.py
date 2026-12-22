"""Opens pages and keeps proof of every attempt in a run log."""
import hashlib
import urllib.error
import urllib.request
from datetime import datetime, timezone

from .model import is_https

MAX_BYTES = 6_000_000


class _HttpsOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not is_https(newurl):
            raise urllib.error.URLError("redirect to a non-https address")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_HttpsOnly)


def fetch(url, log, timeout=20):
    """Body of the page, or None. Either way the attempt is recorded in log."""
    entry = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "ok": False}
    log[url] = entry
    if not is_https(url):
        entry["error"] = "not an https url"
        return None
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "architect-radar/1.0"})
        with _OPENER.open(request, timeout=timeout) as reply:
            body = reply.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise ValueError("page is too large")
            entry.update(ok=True, status=reply.status, sha256=hashlib.sha256(body).hexdigest()[:16])
            return body
    except (OSError, ValueError) as error:  # URLError, HTTPError and timeouts are OSError
        entry["error"] = str(error)[:200]
        return None
