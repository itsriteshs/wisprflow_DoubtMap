from sqlalchemy import create_engine

from app.core.config import settings


engine = create_engine(
    settings.database_url,
    connect_args={"connect_timeout": 3},
    pool_pre_ping=True,
    pool_timeout=3,
    hide_parameters=True,
)
