"""Page blueprints."""
from urllib.parse import urlparse

from flask import request, url_for


def safe_next(default_endpoint, **kwargs):
    """Return ?next=/local/path if it is a safe local URL, otherwise a default page."""
    target = request.values.get("next", "")
    parsed = urlparse(target)
    if target.startswith("/") and not target.startswith("//") and not parsed.netloc:
        return target
    return url_for(default_endpoint, **kwargs)
