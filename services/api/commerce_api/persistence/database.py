from collections.abc import Iterator

from commerce_core.database import engine_from_url
from fastapi import Request
from sqlalchemy.orm import Session

from commerce_api.settings import Settings


def build_engine(settings: Settings):
    return engine_from_url(settings.database_url.get_secret_value(), settings.db_pool_size)


def get_session(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine) as session:
        yield session
