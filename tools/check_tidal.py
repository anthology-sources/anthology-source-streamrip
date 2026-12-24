"""Check by hand, with a real account, what only Tidal can answer (issue #15): does the login
work, does the session survive a restart, do search and resolve understand Tidal's answers, and
are the streams unencrypted? Nothing is downloaded. The session lives in a temporary folder and is
deleted at the end. The output holds no personal data, so it can be put into an issue.

    uv run python tools/check_tidal.py [links to tracks] [--revoke]
"""

import argparse
import asyncio
import base64
import json
import logging
import os
import tempfile
from pathlib import Path

import aiohttp

from anthology_source_streamrip.adapter.base import KINDS
from anthology_source_streamrip.adapter.links import ref_of
from anthology_source_streamrip.adapter.tidal import TidalAdapter
from anthology_source_streamrip.core.config import Settings
from anthology_source_streamrip.core.errors import SourceError

QUERY = "Bach"
QUALITIES = ("LOSSLESS", "HIGH")
REVOKE_SECONDS, REVOKE_PAUSE = 300, 15


async def ask(adapter: TidalAdapter, path: str, **params: str) -> dict:
    return await adapter.session.authorized(
        lambda: adapter._client._api_request(path, dict(params))
    )


async def log_in(adapter: TidalAdapter) -> bool:
    login = await adapter.start_login()
    if login.state == "pending":
        print(
            f"Open this link and confirm it within five minutes:\n\n    {login.verification_url}\n"
        )
    while (login := adapter.device_login()).state == "pending":  # noqa: ASYNC110
        await asyncio.sleep(1)
    print(f"login: {login.state} {login.message or ''}")
    return login.state == "done"


async def stream(adapter: TidalAdapter, track: str, quality: str) -> str:
    """Format and encryption of a stream, without its address."""
    try:
        answer = await ask(
            adapter,
            f"tracks/{track}/playbackinfopostpaywall",
            audioquality=quality,
            playbackmode="STREAM",
            assetpresentation="FULL",
        )
    except aiohttp.ClientResponseError as error:
        return f"refused with status {error.status}"
    kind = answer.get("manifestMimeType")
    text = f"delivered as {answer.get('audioQuality')}, manifest {kind}"
    try:
        manifest = json.loads(base64.b64decode(answer["manifest"]))
    except (KeyError, ValueError):
        return f"{text}, not readable by streamrip"
    return f"{text}, codec {manifest.get('codecs')}, encryption {manifest.get('encryptionType')}"


async def catalogue(adapter: TidalAdapter) -> None:
    """Numbers only: how much of the answers the service understands."""
    for kind in KINDS:
        try:
            hits = (await adapter.search(QUERY, [kind], 1, 100)).results
            print(
                f"search {kind}: {len(hits)} hits, "
                f"{sum(hit.offered is not None for hit in hits)} with a quality"
            )
            if hits:
                found = await adapter.resolve(hits[0].ref)
                known = sum(track.isrc is not None for track in found.tracks)
                offered = sum(track.offered is not None for track in found.tracks)
                print(
                    f"resolve {kind}: {len(found.tracks)} of {hits[0].track_count} tracks, "
                    f"{known} with ISRC, {offered} available"
                )
        except SourceError as error:
            print(f"{kind}: failed with {error.code}: {error}")


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", nargs="*", help=f'default: the first hits for "{QUERY}"')
    parser.add_argument("--revoke", action="store_true", help="also wait for a withdrawn access")
    options = parser.parse_args()
    logging.basicConfig(level=logging.WARNING)
    refs = [ref_of(link) or "" for link in options.links]
    if not all(ref.startswith("track:") for ref in refs):
        parser.error("only links to tracks can be checked")

    with tempfile.TemporaryDirectory() as folder:
        settings = Settings(state_dir=Path(folder))
        adapter = TidalAdapter(settings)
        await adapter.open()
        try:
            if not await log_in(adapter):
                return 1
            await adapter.close()
            adapter = TidalAdapter(settings)
            await adapter.open()
            print(f"logged in after a restart: {adapter.logged_in}")

            await catalogue(adapter)
            tracks = [ref.partition(":")[2] for ref in refs]
            if not tracks:
                hits = await ask(adapter, "search/tracks", query=QUERY)
                tracks = [str(hit["id"]) for hit in hits["items"][:3]]
            for number, track in enumerate(tracks, 1):
                for quality in QUALITIES:
                    print(f"track {number}, {quality}: {await stream(adapter, track, quality)}")

            if options.revoke:
                print("Withdraw the access in your Tidal account now (up to five minutes).")
                for _ in range(REVOKE_SECONDS // REVOKE_PAUSE):
                    await asyncio.sleep(REVOKE_PAUSE)
                    try:
                        await ask(adapter, "search/tracks", query=QUERY)
                    except SourceError:
                        break
                print(f"logged in after the access was withdrawn: {adapter.logged_in}")
            await adapter.logout()
            left = len(os.listdir(folder))
            print(f"logged in after the logout: {adapter.logged_in}, files left: {left}")
            return 0
        finally:
            await adapter.close()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
