"""Tidal through streamrip. Placeholder: the session follows in sprint 2, the catalogue in sprint 3
and the downloads in sprint 5 (docs/sprint-plan.md). Until then the service reports that it is
logged out, and a login fails with a message."""

from datetime import datetime

from anthology_source_streamrip.adapter.base import (
    DeviceLogin,
    Kind,
    Provider,
    Resolved,
    SearchPage,
)
from anthology_source_streamrip.core.errors import LoginRequired

NOT_YET = "This version of the service cannot connect to Tidal yet."


class TidalAdapter:
    provider = Provider(name="Tidal", source="tidal", short="TD")
    logged_in = False
    rate_limited_until: datetime | None = None
    problem: str | None = NOT_YET

    def __init__(self) -> None:
        self._login = DeviceLogin("none")

    async def start_login(self) -> DeviceLogin:
        self._login = DeviceLogin("failed", message=NOT_YET)
        return self._login

    def device_login(self) -> DeviceLogin:
        return self._login

    async def cancel_login(self) -> None:
        """No login can be pending."""

    async def logout(self) -> None:
        self._login = DeviceLogin("none")

    async def search(self, query: str, kinds: list[Kind], page: int, page_size: int) -> SearchPage:
        raise LoginRequired(NOT_YET)

    async def resolve(self, ref: str) -> Resolved:
        raise LoginRequired(NOT_YET)
