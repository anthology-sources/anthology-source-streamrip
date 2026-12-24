"""Search and resolve at Tidal (spec: catalogue)."""

import asyncio
import re
from collections.abc import Awaitable, Callable, Coroutine
from itertools import chain, zip_longest
from typing import Any

from anthology_source_streamrip.adapter import mapping
from anthology_source_streamrip.adapter.base import Item, Kind, Resolved, SearchPage
from anthology_source_streamrip.core.clock import Clock
from anthology_source_streamrip.core.errors import NotFound, UpstreamFailed

# The most that Tidal gives in one answer; streamrip always asks for so many.
PAGE = 100
# Requests for one long playlist at the same time.
PARALLEL = 4
# The results of a search are kept for its next pages: they stay in the same order, and
# scrolling needs no further requests.
KEPT_SECONDS, KEPT_SEARCHES = 300.0, 50
REF = re.compile(r"(album|track):([0-9]+)|(playlist):([0-9a-f-]{36})")

Get = Callable[..., Awaitable[dict[str, Any]]]


class Catalogue:
    def __init__(self, get: Get, clock: Clock, per_minute: int) -> None:
        self._get = get
        self._clock = clock
        self._per_minute = per_minute
        self._kept: dict[tuple[Kind, str], tuple[float, list[Item]]] = {}

    def forget(self) -> None:
        """Another account may see other results."""
        self._kept.clear()

    # --- search

    async def search(self, query: str, kinds: list[Kind], page: int, page_size: int) -> SearchPage:
        found = await _together(*(self._hits(kind, query.strip()) for kind in kinds))
        # In turns, so that the first page shows every kind.
        turns = chain.from_iterable(zip_longest(*found))
        items = [item for item in turns if item is not None]
        end = page * page_size
        return SearchPage(items[end - page_size : end], page + 1 if len(items) > end else None)

    async def _hits(self, kind: Kind, query: str) -> list[Item]:
        now = self._clock.now()
        self._kept = {key: kept for key, kept in self._kept.items() if kept[0] > now}
        if kept := self._kept.get((kind, query)):
            return kept[1]
        # Not streamrip's search(): it drops single hits (issue #6).
        answer = await self._get(f"search/{kind}s", query=query)
        hits = [mapping.item(kind, hit) for hit in _items(answer)]
        items = list({hit.ref: hit for hit in hits if hit}.values())
        while len(self._kept) >= KEPT_SEARCHES:
            del self._kept[next(iter(self._kept))]
        self._kept[kind, query] = (now + KEPT_SECONDS, items)
        return items

    # --- resolve

    async def resolve(self, ref: str) -> Resolved:
        # Refs are part of the address of a request, so they are checked.
        match = REF.fullmatch(ref)
        if match is None:
            raise NotFound("Tidal does not have this item.")
        if match[1] == "track":
            return await self._track(match[2])
        if match[1] == "album":
            return await self._list("album", match[2])
        return await self._list("playlist", match[4])

    async def _track(self, number: str) -> Resolved:
        data = await self._get(f"tracks/{number}")
        album = None
        named = data.get("album")
        if isinstance(named, dict) and isinstance(named.get("id"), int):
            try:
                album = await self._get(f"albums/{named['id']}")
            except NotFound:
                album = None
        track = mapping.track(data, album)
        item = mapping.item("track", data if album is None else data | {"album": album})
        if track is None or item is None:
            raise UpstreamFailed("Tidal gave an answer that the service does not understand.")
        return Resolved(item, [track])

    async def _list(self, kind: Kind, number: str) -> Resolved:
        path = f"{kind}s/{number}"
        data, first = await _together(self._get(path), self._get(f"{path}/items"))
        entries = _items(first)
        total = mapping.number(first.get("totalNumberOfItems")) or sum(
            mapping.number(data.get(name)) or 0 for name in ("numberOfTracks", "numberOfVideos")
        )
        offsets = range(PAGE, total, PAGE)
        # Such a list would never be complete within one answer, however often it is tried.
        if len(offsets) + 2 > self._per_minute:
            raise UpstreamFailed("This list is too long for the allowed requests per minute.")
        free = asyncio.Semaphore(PARALLEL)

        async def page(offset: int) -> list[dict[str, Any]]:
            async with free:
                return _items(await self._get(f"{path}/items", offset=offset))

        for more in await _together(*(page(offset) for offset in offsets)):
            entries += more
        album = data if kind == "album" else None
        found = [
            mapping.track(entry["item"], album)
            for entry in entries
            if entry.get("type") == "track" and isinstance(entry.get("item"), dict)
        ]
        tracks = [track for track in found if track]
        item = mapping.item(kind, data, tracks)
        if item is None:
            raise UpstreamFailed("Tidal gave an answer that the service does not understand.")
        return Resolved(item, tracks)


def _items(answer: dict[str, Any]) -> list[dict[str, Any]]:
    items = answer.get("items")
    if not isinstance(items, list):
        raise UpstreamFailed("Tidal gave an answer that the service does not understand.")
    return [item for item in items if isinstance(item, dict)]


async def _together[T](*calls: Coroutine[Any, Any, T]) -> list[T]:
    """All results; the first error ends the other calls."""
    tasks = [asyncio.create_task(call) for call in calls]
    try:
        return list(await asyncio.gather(*tasks))
    finally:
        for task in tasks:
            task.cancel()
