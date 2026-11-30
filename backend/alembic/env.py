from alembic import context

from app.core.config import settings
from app.core.database import engine
from app.models.foundation import Base
from app.models import diagnostic, generated, sessions  # Register application tables.


if context.is_offline_mode():
    context.configure(url=settings.database_url, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
else:
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
