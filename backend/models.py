from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.sql import func

from database import Base


class Idea(Base):

    __tablename__ = "ideas"

    id = Column(Integer, primary_key=True, index=True)

    idea_text = Column(Text, nullable=False)

    startup_name = Column(String(200))
    industry = Column(String(200))
    problem = Column(Text)
    solution = Column(Text)
    target_audience = Column(Text)
    summary = Column(Text)

    created_at = Column(DateTime(timezone=True), server_default=func.now())


class MarketOpportunityAnalysis(Base):

    __tablename__ = "market_opportunity_analyses"

    id = Column(Integer, primary_key=True, index=True)

    idea_id = Column(Integer, ForeignKey("ideas.id"), index=True, nullable=True)

    status = Column(String(50), nullable=False, default="completed")

    result_json = Column(Text, nullable=True)

    error_message = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class CompetitorAnalysis(Base):

    __tablename__ = "competitor_analyses"

    id = Column(Integer, primary_key=True, index=True)

    idea_id = Column(Integer, ForeignKey("ideas.id"), index=True, nullable=True)

    status = Column(String(50), nullable=False, default="completed")

    result_json = Column(Text, nullable=True)

    error_message = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class SwotRiskAnalysis(Base):

    __tablename__ = "swot_risk_analyses"

    id = Column(Integer, primary_key=True, index=True)

    idea_id = Column(Integer, ForeignKey("ideas.id"), index=True, nullable=True)

    status = Column(String(50), nullable=False, default="completed")

    result_json = Column(Text, nullable=True)

    error_message = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
