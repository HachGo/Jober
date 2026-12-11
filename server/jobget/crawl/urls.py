"""One spelling per detail page, so the same posting is never collected twice.

Sites decorate links with per-click tracking ids (`tid`, `spm`, `utm_*`) and empty filter
parameters (`deptCodes=`). They change nothing on the page but make every click look like a
new URL. Hash routes (`#/job/123`) are kept: in single-page apps they *are* the address.
"""

import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

# Generic web analytics/tracking parameter names (not tied to any one site).
_TRACKING = re.compile(
    r"^(utm_\w+|spm|scm|tid|trace\w*|track\w*|share\w*|from|ref|refer\w*|_t|timestamp|"
    r"gclid|fbclid|msclkid|_hsenc|_hsmi|mc_\w+)$",
    re.I,
)


def canonical(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        return url
    query = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if v != "" and not _TRACKING.match(k)
    ]
    frag = parts.fragment if parts.fragment.startswith(("/", "!")) else ""
    return urlunsplit((parts.scheme, parts.netloc, parts.path or "/", urlencode(query), frag))
