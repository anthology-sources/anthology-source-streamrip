"""The source service interface v1."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from anthology_source_streamrip import INTERFACE, __version__
from anthology_source_streamrip.adapter import links
from anthology_source_streamrip.adapter.base import KINDS, Adapter
from anthology_source_streamrip.api import errors, models
from anthology_source_streamrip.core import volumes
from anthology_source_streamrip.core.config import Settings
from anthology_source_streamrip.core.errors import InvalidRequest, LoginRequired, UnsupportedLink
from anthology_source_streamrip.tasks.registry import Tasks

logger = logging.getLogger(__name__)

SERVICE_ID = "streamrip"
QUALITIES = ["best", "flac_cd", "aac_320"]


def create_app(settings: Settings, adapter: Adapter) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        await adapter.open()
        try:
            yield
        finally:
            await adapter.close()

    # No interactive documentation: it would load scripts from the internet.
    app = FastAPI(
        title="Anthology source service: streamrip",
        version=__version__,
        docs_url=None,
        redoc_url=None,
        lifespan=lifespan,
    )
    errors.install(app)
    tasks = Tasks()
    for problem in volumes.problems(settings):
        logger.error(problem)

    @app.get("/v1/info")
    async def info() -> models.Info:
        provider = adapter.provider
        return models.Info(
            id=SERVICE_ID,
            name=provider.name,
            interface=INTERFACE,
            version=__version__,
            source=provider.source,
            short=provider.short,
            capabilities=models.Capabilities(
                search=True, video=False, link_patterns=[links.PATTERN], qualities=QUALITIES
            ),
            login=models.LoginMethod(),
        )

    @app.get("/v1/health")
    async def health() -> models.Health:
        broken = volumes.problems(settings)
        messages = [*broken, *([adapter.problem] if adapter.problem else [])]
        return models.Health(
            ok=not broken,
            version=__version__,
            logged_in=adapter.logged_in,
            rate_limited_until=adapter.rate_limited_until,
            message=" ".join(messages) or None,
        )

    # --- session

    @app.post("/v1/login")
    async def login() -> None:
        raise InvalidRequest("This service uses a device login.")

    @app.post("/v1/login/device")
    async def start_device_login() -> models.DeviceLogin:
        return models.DeviceLogin.model_validate(await adapter.start_login())

    @app.get("/v1/login/device")
    async def device_login() -> models.DeviceLogin:
        return models.DeviceLogin.model_validate(adapter.device_login())

    @app.delete("/v1/login/device", status_code=204)
    async def cancel_device_login() -> None:
        await adapter.cancel_login()

    @app.post("/v1/logout", status_code=204)
    async def logout() -> None:
        await adapter.logout()

    # --- catalogue

    @app.post("/v1/search")
    async def search(request: models.SearchRequest) -> models.SearchAnswer:
        kinds = [kind for kind in KINDS if kind in request.kinds]
        page = await adapter.search(request.query, kinds, request.page, request.page_size)
        return models.SearchAnswer.model_validate(page)

    @app.post("/v1/resolve")
    async def resolve(request: models.ResolveRequest) -> models.ResolveAnswer:
        ref = request.ref if request.url is None else links.ref_of(request.url)
        if ref is None:
            raise UnsupportedLink("Only links to albums, tracks and playlists of Tidal work.")
        return models.ResolveAnswer.model_validate(await adapter.resolve(ref))

    # --- downloads

    @app.post("/v1/download", status_code=202)
    async def download(request: models.DownloadRequest) -> models.DownloadAnswer:
        if not adapter.logged_in:
            raise LoginRequired("Log in to Tidal first.")
        return models.DownloadAnswer(task_id=tasks.create(request.tracks))

    @app.get("/v1/tasks/{task_id}")
    async def task(task_id: str) -> models.TaskAnswer:
        return models.TaskAnswer.model_validate(tasks.get(task_id))

    @app.delete("/v1/tasks/{task_id}", status_code=204)
    async def cancel_task(task_id: str) -> None:
        await tasks.cancel(task_id)

    return app
