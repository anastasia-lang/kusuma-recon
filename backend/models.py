"""SQLAlchemy database models."""

from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, DateTime, Text, Float, JSON, Enum as SAEnum
)
from database import Base
import enum


class ReconciliationStatus(str, enum.Enum):
    MATCHED = "matched"
    UNMATCHED_INTERNAL = "unmatched_internal"
    UNMATCHED_PROCESSOR = "unmatched_processor"
    SUSPICIOUS = "suspicious"


class NormalizedTransactionDB(Base):
    """Stores all normalized transactions from every source."""
    __tablename__ = "normalized_transactions"

    id = Column(Integer, primary_key=True, index=True)
    source = Column(String(50), nullable=False, index=True)
    source_id = Column(String(100), nullable=False, index=True)
    internal_ref = Column(String(100), nullable=True, index=True)
    processor_ref = Column(String(100), nullable=True, index=True)
    arn = Column(String(100), nullable=True, index=True)
    merchant_id = Column(String(100), nullable=False)
    amount_gross = Column(String(50), nullable=False)  # Stored as string to preserve Decimal precision
    amount_net = Column(String(50), nullable=True)
    fee = Column(String(50), nullable=True)
    currency = Column(String(10), nullable=False)
    payment_method = Column(String(50), nullable=False)
    status = Column(String(50), nullable=False)
    transaction_time = Column(DateTime, nullable=False, index=True)
    settlement_time = Column(DateTime, nullable=True)
    raw_data = Column(JSON, nullable=True)
    upload_batch_id = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ReconciliationResult(Base):
    """Stores reconciliation match results."""
    __tablename__ = "reconciliation_results"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(String(100), nullable=False, index=True)
    status = Column(String(50), nullable=False, index=True)
    confidence = Column(Float, nullable=False)
    internal_tx_id = Column(Integer, nullable=True, index=True)
    processor_tx_id = Column(Integer, nullable=True, index=True)
    match_method = Column(String(50), nullable=True)
    suggested_reason = Column(Text, nullable=True)
    discrepancies = Column(JSON, nullable=True)  # List of discrepancy dicts
    created_at = Column(DateTime, default=datetime.utcnow)


class MatchingRule(Base):
    """Stores configurable matching rules."""
    __tablename__ = "matching_rules"

    id = Column(Integer, primary_key=True, index=True)
    max_time_diff_hours = Column(Integer, default=72)
    max_amount_diff_pct = Column(Float, default=5.0)
    max_amount_diff_absolute = Column(String(50), default="500")
    min_composite_score = Column(Float, default=70.0)
    fuzzy_id_max_distance = Column(Integer, default=3)
    auto_match_on_arn = Column(Integer, default=1)  # boolean as int
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
