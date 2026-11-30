from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.database import engine
from app.models.foundation import PersistenceProbe


def check_connection() -> None:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1")).scalar_one()


def insert_probe(probe_id: UUID) -> None:
    with Session(engine) as session, session.begin():
        session.add(PersistenceProbe(id=probe_id))


def read_probe(probe_id: UUID) -> PersistenceProbe | None:
    with Session(engine) as session:
        return session.get(PersistenceProbe, probe_id)
