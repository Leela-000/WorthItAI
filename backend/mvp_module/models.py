from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, JSON, String, Text

from .database import Base


class MVPRecommendation(Base):
    __tablename__ = "mvp_recommendations"

    id = Column(Integer, primary_key=True, index=True)

    startup_name = Column(String(255), nullable=True)
    industry = Column(String(255), nullable=True)

    extracted_details = Column(JSON, nullable=False)
    recommendation_result = Column(JSON, nullable=False)

    status = Column(String(50), default="completed", nullable=False)
    error_message = Column(Text, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )