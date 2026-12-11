from sqlalchemy import create_engine


def engine_from_url(url: str, pool_size: int = 5):
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=pool_size,
        max_overflow=0,
        hide_parameters=True,
        connect_args={"connect_timeout": 5},
    )
