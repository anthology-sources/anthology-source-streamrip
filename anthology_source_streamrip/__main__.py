"""Run the service: python -m anthology_source_streamrip."""

import argparse
import logging
import sys

import uvicorn
from pydantic import ValidationError

from anthology_source_streamrip.adapter.base import Adapter
from anthology_source_streamrip.adapter.fake import FakeAdapter
from anthology_source_streamrip.adapter.tidal import TidalAdapter
from anthology_source_streamrip.api.app import create_app
from anthology_source_streamrip.core.config import Settings, explain

LOG_FORMAT = "%(levelname)s %(name)s %(message)s"


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="anthology_source_streamrip", description=__doc__)
    parser.add_argument(
        "--fake", action="store_true", help="serve test data instead of Tidal (development only)"
    )
    options = parser.parse_args(arguments)
    try:
        settings = Settings()
    except ValidationError as error:
        logging.basicConfig(format=LOG_FORMAT)
        for problem in explain(error):
            logging.getLogger(__name__).error(problem)
        return 2
    logging.basicConfig(level=settings.log_level.upper(), format=LOG_FORMAT)
    adapter: Adapter = FakeAdapter(confirm_after=10.0) if options.fake else TidalAdapter(settings)
    uvicorn.run(
        create_app(settings, adapter),
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
