"""The two volumes the service writes to (spec: service, Container)."""

import os

from anthology_source_streamrip.core.config import Settings


def problems(settings: Settings) -> list[str]:
    """What is wrong with the volumes, in words for the admin; empty if both are writable."""
    found = []
    for name, path in (("imports", settings.imports_dir), ("state", settings.state_dir)):
        if not path.is_dir():
            found.append(f"The {name} volume is missing ({path}).")
        elif not os.access(path, os.W_OK | os.X_OK):
            found.append(f"The {name} volume is not writable ({path}).")
    return found
