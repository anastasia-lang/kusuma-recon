"""Pydantic schemas for API request/response models."""

from __future__ import annotations
from datetime import datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, Field


class NormalizedTransaction(BaseModel):
    """Unified transaction schema after normalization."""
    source: str
    source_id: str
    internal_ref: Optional[str] = None
    processor_ref: Optional[str] = None
    arn: Optional[str] = None
    merchant_id: str
    amount_gross: Decimal
    amount_net: Optional[Decimal] = None
    fee: Optional[Decimal] = None
    currency: str
    payment_method: str
    status: str
    transaction_time: datetime
    settlement_time: Optional[datetime] = None
    raw_data: Optional[dict] = None


class Discrepancy(BaseModel):
    """A specific field-level discrepancy between matched records."""
    field: str
    internal_value: str
    processor_value: str
    severity: str  # "low", "medium", "high"
    delta: Optional[str] = None


class ReconciliationResultSchema(BaseModel):
    """Result of matching a single transaction pair."""
    id: Optional[int] = None
    status: str  # "matched", "unmatched_internal", "unmatched_processor", "suspicious"
    confidence: float
    internal_record: Optional[TransactionDetail] = None
    processor_record: Optional[TransactionDetail] = None
    discrepancies: list[Discrepancy] = []
    match_method: Optional[str] = None
    suggested_reason: Optional[str] = None


class TransactionDetail(BaseModel):
    """Transaction detail for API responses."""
    id: int
    source: str
    source_id: str
    internal_ref: Optional[str] = None
    processor_ref: Optional[str] = None
    arn: Optional[str] = None
    merchant_id: str
    amount_gross: str
    amount_net: Optional[str] = None
    fee: Optional[str] = None
    currency: str
    payment_method: str
    status: str
    transaction_time: datetime
    settlement_time: Optional[datetime] = None
    raw_data: Optional[dict] = None

    class Config:
        from_attributes = True


# Fix forward reference
ReconciliationResultSchema.model_rebuild()


class ReconciliationSummary(BaseModel):
    """Summary statistics for a reconciliation run."""
    total_internal: int
    total_processor: int
    matched: int
    unmatched_internal: int
    unmatched_processor: int
    suspicious: int
    match_rate_pct: float
    total_value_matched: str
    total_value_unmatched: str
    total_value_suspicious: str
    by_processor: dict
    by_discrepancy_type: dict


class MatchingConfig(BaseModel):
    """Configurable matching parameters."""
    max_time_diff_hours: int = 72
    max_amount_diff_pct: float = 5.0
    max_amount_diff_absolute: str = "500"
    min_composite_score: float = 70.0
    fuzzy_id_max_distance: int = 3
    auto_match_on_arn: bool = True


class UploadResponse(BaseModel):
    """Response after uploading a file."""
    filename: str
    source: str
    records_parsed: int
    records_stored: int
    errors: list[str] = []


class PaginatedResponse(BaseModel):
    """Generic paginated response."""
    items: list
    total: int
    page: int
    per_page: int
    pages: int
