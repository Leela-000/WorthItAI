from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, JSON, String, Text

from .database import Base


class GTMStrategy(Base):
    __tablename__ = "gtm_strategies"

    id = Column(Integer, primary_key=True, index=True)
    idea_id = Column(Integer, index=True, nullable=True)

    startup_name = Column(String(255), nullable=True)
    industry = Column(String(255), nullable=True)

    status = Column(String(50), default="completed", nullable=False)
    input_context = Column(JSON, nullable=False)
    strategy_result = Column(JSON, nullable=False)
    error_message = Column(Text, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
