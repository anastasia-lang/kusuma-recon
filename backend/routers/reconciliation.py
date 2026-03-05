"""Reconciliation endpoints — run matching, get results and summary."""

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func

from database import get_db
from models import NormalizedTransactionDB, ReconciliationResult, MatchingRule
from reconciliation.matcher import TransactionMatcher
from reconciliation.rules import MatchingConfig

router = APIRouter(prefix="/api/reconciliation", tags=["reconciliation"])


def _txn_to_dict(txn: NormalizedTransactionDB) -> dict:
    """Convert a DB transaction to a dict for the matcher."""
    return {
        "id": txn.id,
        "source": txn.source,
        "source_id": txn.source_id,
        "internal_ref": txn.internal_ref,
        "processor_ref": txn.processor_ref,
        "arn": txn.arn,
        "merchant_id": txn.merchant_id,
        "amount_gross": txn.amount_gross,
        "amount_net": txn.amount_net,
        "fee": txn.fee,
        "currency": txn.currency,
        "payment_method": txn.payment_method,
        "status": txn.status,
        "transaction_time": txn.transaction_time,
        "settlement_time": txn.settlement_time,
        "raw_data": txn.raw_data,
    }


@router.post("/run")
def run_reconciliation(db: Session = Depends(get_db)):
    """Trigger the reconciliation matching engine."""
    # Load all transactions
    internal_txns = db.query(NormalizedTransactionDB).filter(
        NormalizedTransactionDB.source == "internal"
    ).all()

    processor_txns = db.query(NormalizedTransactionDB).filter(
        NormalizedTransactionDB.source != "internal"
    ).all()

    if not internal_txns:
        raise HTTPException(400, "No internal transactions found. Upload data first.")
    if not processor_txns:
        raise HTTPException(400, "No processor transactions found. Upload data first.")

    # Load matching config
    config = MatchingConfig()
    db_rule = db.query(MatchingRule).order_by(MatchingRule.id.desc()).first()
    if db_rule:
        config = MatchingConfig(
            max_time_diff_hours=db_rule.max_time_diff_hours,
            max_amount_diff_pct=db_rule.max_amount_diff_pct,
            max_amount_diff_absolute=Decimal(db_rule.max_amount_diff_absolute),
            min_composite_score=db_rule.min_composite_score,
            fuzzy_id_max_distance=db_rule.fuzzy_id_max_distance,
            auto_match_on_arn=bool(db_rule.auto_match_on_arn),
        )

    # Run matcher
    matcher = TransactionMatcher(config)
    internal_dicts = [_txn_to_dict(t) for t in internal_txns]
    processor_dicts = [_txn_to_dict(t) for t in processor_txns]

    results = matcher.match(internal_dicts, processor_dicts)

    # Clear previous results and store new ones
    db.query(ReconciliationResult).delete()
    run_id = str(uuid.uuid4())

    for result in results:
        db_result = ReconciliationResult(
            run_id=run_id,
            status=result.status,
            confidence=result.confidence,
            internal_tx_id=result.internal_record["id"] if result.internal_record else None,
            processor_tx_id=result.processor_record["id"] if result.processor_record else None,
            match_method=result.match_method,
            suggested_reason=result.suggested_reason,
            discrepancies=[d.to_dict() for d in result.discrepancies],
        )
        db.add(db_result)

    db.commit()

    # Count results
    matched = sum(1 for r in results if r.status == "matched")
    suspicious = sum(1 for r in results if r.status == "suspicious")
    unmatched_int = sum(1 for r in results if r.status == "unmatched_internal")
    unmatched_proc = sum(1 for r in results if r.status == "unmatched_processor")

    return {
        "run_id": run_id,
        "total_results": len(results),
        "matched": matched,
        "suspicious": suspicious,
        "unmatched_internal": unmatched_int,
        "unmatched_processor": unmatched_proc,
    }


@router.get("/results")
def get_results(
    status: str = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Get reconciliation results with pagination and optional status filter."""
    query = db.query(ReconciliationResult)

    if status:
        query = query.filter(ReconciliationResult.status == status)

    total = query.count()
    results = query.offset((page - 1) * per_page).limit(per_page).all()

    items = []
    for r in results:
        item = {
            "id": r.id,
            "status": r.status,
            "confidence": r.confidence,
            "match_method": r.match_method,
            "suggested_reason": r.suggested_reason,
            "discrepancies": r.discrepancies or [],
            "internal_record": None,
            "processor_record": None,
        }

        if r.internal_tx_id:
            txn = db.query(NormalizedTransactionDB).get(r.internal_tx_id)
            if txn:
                item["internal_record"] = _txn_to_dict(txn)

        if r.processor_tx_id:
            txn = db.query(NormalizedTransactionDB).get(r.processor_tx_id)
            if txn:
                item["processor_record"] = _txn_to_dict(txn)

        items.append(item)

    return {
        "items": items,
        "total": total,
        "page": page,
        "per_page": per_page,
        "pages": (total + per_page - 1) // per_page if per_page > 0 else 0,
    }


@router.get("/summary")
def get_summary(db: Session = Depends(get_db)):
    """Get summary statistics for the most recent reconciliation run."""
    results = db.query(ReconciliationResult).all()

    if not results:
        return {
            "total_internal": 0, "total_processor": 0,
            "matched": 0, "unmatched_internal": 0,
            "unmatched_processor": 0, "suspicious": 0,
            "match_rate_pct": 0.0,
            "total_value_matched": "0",
            "total_value_unmatched": "0",
            "total_value_suspicious": "0",
            "by_processor": {},
            "by_discrepancy_type": {},
        }

    total_internal = db.query(NormalizedTransactionDB).filter(
        NormalizedTransactionDB.source == "internal"
    ).count()
    total_processor = db.query(NormalizedTransactionDB).filter(
        NormalizedTransactionDB.source != "internal"
    ).count()

    matched = sum(1 for r in results if r.status == "matched")
    suspicious = sum(1 for r in results if r.status == "suspicious")
    unmatched_int = sum(1 for r in results if r.status == "unmatched_internal")
    unmatched_proc = sum(1 for r in results if r.status == "unmatched_processor")

    match_rate = (matched + suspicious) / total_internal * 100 if total_internal > 0 else 0

    # Calculate totals by value
    value_matched = Decimal("0")
    value_unmatched = Decimal("0")
    value_suspicious = Decimal("0")

    for r in results:
        amount = Decimal("0")
        if r.internal_tx_id:
            txn = db.query(NormalizedTransactionDB).get(r.internal_tx_id)
            if txn:
                amount = Decimal(txn.amount_gross)
        elif r.processor_tx_id:
            txn = db.query(NormalizedTransactionDB).get(r.processor_tx_id)
            if txn:
                amount = Decimal(txn.amount_gross)

        if r.status == "matched":
            value_matched += amount
        elif r.status == "suspicious":
            value_suspicious += amount
        else:
            value_unmatched += amount

    # By processor breakdown
    by_processor = {}
    for r in results:
        proc_source = None
        if r.processor_tx_id:
            txn = db.query(NormalizedTransactionDB).get(r.processor_tx_id)
            if txn:
                proc_source = txn.source
        if not proc_source:
            continue

        if proc_source not in by_processor:
            by_processor[proc_source] = {"matched": 0, "unmatched": 0, "suspicious": 0}

        if r.status == "matched":
            by_processor[proc_source]["matched"] += 1
        elif r.status == "suspicious":
            by_processor[proc_source]["suspicious"] += 1
        else:
            by_processor[proc_source]["unmatched"] += 1

    # By discrepancy type
    by_disc_type = {}
    for r in results:
        if r.discrepancies:
            for d in r.discrepancies:
                field = d.get("field", "unknown")
                key = f"{field}_mismatch" if field != "duplicate_id" else field
                by_disc_type[key] = by_disc_type.get(key, 0) + 1

    return {
        "total_internal": total_internal,
        "total_processor": total_processor,
        "matched": matched,
        "unmatched_internal": unmatched_int,
        "unmatched_processor": unmatched_proc,
        "suspicious": suspicious,
        "match_rate_pct": round(match_rate, 1),
        "total_value_matched": str(value_matched),
        "total_value_unmatched": str(value_unmatched),
        "total_value_suspicious": str(value_suspicious),
        "by_processor": by_processor,
        "by_discrepancy_type": by_disc_type,
    }
