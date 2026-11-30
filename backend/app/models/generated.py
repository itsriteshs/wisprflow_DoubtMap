from datetime import datetime

from sqlalchemy import DateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.foundation import Base


class Draft(Base):
    __tablename__ = "generated_drafts"

    id: Mapped[str] = mapped_column(primary_key=True)
    owner_hash: Mapped[str] = mapped_column(index=True)
    revision: Mapped[str]
    content: Mapped[dict] = mapped_column(JSONB)
    provider: Mapped[str]
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
