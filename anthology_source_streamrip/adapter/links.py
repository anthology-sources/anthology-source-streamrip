"""Links to Tidal (spec: catalogue, Links)."""

import re

# The core matches pasted links against this pattern, the service resolves exactly the same ones.
# It has no named groups, so other regular expression engines understand it as well.
PATTERN = (
    r"^https://(?:(?:www|listen)\.)?tidal\.com/(?:browse/)?"
    r"(?:(album|track)/([0-9]+)|(playlist)/([0-9a-fA-F-]{36}))/?(?:\?[^\s]*)?$"
)
_LINK = re.compile(PATTERN)


def ref_of(url: str) -> str | None:
    """The ref of the item a link leads to, or None if the service does not handle the link."""
    match = _LINK.fullmatch(url)
    if match is None:
        return None
    kind, number, playlist, uuid = match.groups()
    return f"{kind}:{number}" if kind else f"{playlist}:{uuid.lower()}"
