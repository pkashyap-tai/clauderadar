"""Vocabulary shared by every step, and URL identity."""
import re
from urllib.parse import parse_qsl, urlencode, urlsplit

SLOTS = {
    "models": "Models",
    "agents": "Agentic systems and scaling",
    "context": "Context and caching",
    "cloud": "Cloud and Kubernetes",
    "tools": "Tools and languages",
    "architecture": "Architecture and practices",
    "operations": "Deployment and operations",
    "security": "Boundaries and security",
    "industry": "Industry signal",
}
STAGES = {
    "requirements": "Requirements",
    "design": "Design",
    "execution": "Execution",
    "languages": "Languages and frameworks",
    "deployment": "Deployment",
    "scaling": "Scaling",
}
VERDICTS = {"adopt": "Adopt", "trial": "Trial", "assess": "Assess", "hold": "Hold"}
MAX_ITEMS = 12
MAX_PAPERS = 3

_TRACKING = re.compile(r"^(utm_.*|ref|ref_src|fbclid|gclid|mc_[ce]id)$", re.I)
_PAPER = re.compile(r"^/(?:abs|pdf|html|papers)/(\d{4}\.\d{4,5})(?:v\d+)?(?:\.pdf)?$")

_DATED = re.compile(r"^[A-Z][a-z]+_\d{1,2}_\d{4}$")


def is_https(url):
    if not isinstance(url, str) or re.search(r"[\s\x00-\x1f\"'<>\\]", url):
        return False
    try:
        parts = urlsplit(url)
        return parts.scheme == "https" and bool(parts.hostname)
    except ValueError:
        return False


def canonical_url(url):
    """One identity per page, whatever tracking or format variant was used."""
    parts = urlsplit(url)
    host = (parts.hostname or "").removeprefix("www.")
    path = parts.path.rstrip("/")
    paper = _PAPER.match(path)
    if host in ("arxiv.org", "export.arxiv.org", "huggingface.co") and paper:
        return f"https://arxiv.org/abs/{paper.group(1)}"
    query = urlencode([(k, v) for k, v in parse_qsl(parts.query) if not _TRACKING.match(k)])
    # Release notes put every date on one page, so a dated anchor is its own story.
    dated = f"#{parts.fragment}" if _DATED.match(parts.fragment) else ""
    return f"https://{host}{path}" + (f"?{query}" if query else "") + dated
