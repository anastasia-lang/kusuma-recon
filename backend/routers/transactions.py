"""Transaction browsing, filtering, and search endpoints."""

from datetime import datetime
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_

from database import get_db
from models import NormalizedTransactionDB, ReconciliationResult

router = APIRouter(prefix="/api/transactions", tags=["transactions"])


@router.get("")
def list_transactions(
    status: str = Query(None, description="Filter by recon status: matched|unmatched_internal|unmatched_processor|suspicious"),
    source: str = Query(None, description="Filter by source: internal|tokopay|danalink|payasia|globalcard"),
    date_from: str = Query(None, description="Start date (YYYY-MM-DD)"),
    date_to: str = Query(None, description="End date (YYYY-MM-DD)"),
    amount_min: float = Query(None, description="Minimum amount"),
    amount_max: float = Query(None, description="Maximum amount"),
    search: str = Query(None, description="Search across all ID fields"),
    payment_method: str = Query(None, description="Filter by payment method: card|e_wallet|bank_transfer"),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """List all normalized transactions with comprehensive filtering."""
    query = db.query(NormalizedTransactionDB)

    # Source filter
    if source:
        query = query.filter(NormalizedTransactionDB.source == source)

    # Date range filter
    if date_from:
        try:
            dt_from = datetime.strptime(date_from, "%Y-%m-%d")
            query = query.filter(NormalizedTransactionDB.transaction_time >= dt_from)
        except ValueError:
            raise HTTPException(400, "Invalid date_from format. Use YYYY-MM-DD.")

    if date_to:
        try:
            dt_to = datetime.strptime(date_to, "%Y-%m-%d")
            # Include the full day
            dt_to = dt_to.replace(hour=23, minute=59, second=59)
            query = query.filter(NormalizedTransactionDB.transaction_time <= dt_to)
        except ValueError:
            raise HTTPException(400, "Invalid date_to format. Use YYYY-MM-DD.")

    # Payment method filter
    if payment_method:
        query = query.filter(NormalizedTransactionDB.payment_method == payment_method)

    # Search across ID fields
    if search:
        search_term = f"%{search}%"
        query = query.filter(or_(
            NormalizedTransactionDB.source_id.like(search_term),
            NormalizedTransactionDB.internal_ref.like(search_term),
            NormalizedTransactionDB.processor_ref.like(search_term),
            NormalizedTransactionDB.arn.like(search_term),
            NormalizedTransactionDB.merchant_id.like(search_term),
        ))

    # Amount filter (compare as string-encoded decimals — approximate for SQLite)
    # Note: For production, use proper numeric columns
    if amount_min is not None or amount_max is not None:
        all_ids = [t.id for t in query.all()]
        filtered_ids = []
        for tid in all_ids:
            txn = db.query(NormalizedTransactionDB).get(tid)
            if txn:
                try:
                    amt = float(txn.amount_gross)
                    if amount_min is not None and amt < amount_min:
                        continue
                    if amount_max is not None and amt > amount_max:
                        continue
                    filtered_ids.append(tid)
                except (ValueError, TypeError):
                    continue
        query = db.query(NormalizedTransactionDB).filter(
            NormalizedTransactionDB.id.in_(filtered_ids)
        )

    # If filtering by reconciliation status, join with results
    if status:
        if status == "unmatched_internal":
            result_ids = db.query(ReconciliationResult.internal_tx_id).filter(
                ReconciliationResult.status == "unmatched_internal"
            ).all()
            tx_ids = [r[0] for r in result_ids if r[0]]
            query = query.filter(NormalizedTransactionDB.id.in_(tx_ids))
        elif status == "unmatched_processor":
            result_ids = db.query(ReconciliationResult.processor_tx_id).filter(
                ReconciliationResult.status == "unmatched_processor"
            ).all()
            tx_ids = [r[0] for r in result_ids if r[0]]
            query = query.filter(NormalizedTransactionDB.id.in_(tx_ids))
        elif status in ("matched", "suspicious"):
            result_ids = db.query(ReconciliationResult.internal_tx_id).filter(
                ReconciliationResult.status == status
            ).all()
            tx_ids = [r[0] for r in result_ids if r[0]]
            query = query.filter(NormalizedTransactionDB.id.in_(tx_ids))

    # Paginate
    total = query.count()
    transactions = query.order_by(
        NormalizedTransactionDB.transaction_time.desc()
    ).offset((page - 1) * per_page).limit(per_page).all()

    items = []
    for txn in transactions:
        # Get reconciliation status for this transaction
        recon_result = None
        recon = db.query(ReconciliationResult).filter(
            or_(
                ReconciliationResult.internal_tx_id == txn.id,
                ReconciliationResult.processor_tx_id == txn.id,
            )
        ).first()

        item = {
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
            "transaction_time": txn.transaction_time.isoformat() if txn.transaction_time else None,
            "settlement_time": txn.settlement_time.isoformat() if txn.settlement_time else None,
            "recon_status": recon.status if recon else None,
            "recon_confidence": recon.confidence if recon else None,
            "recon_method": recon.match_method if recon else None,
            "recon_id": recon.id if recon else None,
        }
        items.append(item)

    return {
        "items": items,
        "total": total,
        "page": page,
        "per_page": per_page,
        "pages": (total + per_page - 1) // per_page if per_page > 0 else 0,
    }


@router.get("/{tx_id}")
def get_transaction(tx_id: int, db: Session = Depends(get_db)):
    """Get a single transaction's full details."""
    txn = db.query(NormalizedTransactionDB).get(tx_id)
    if not txn:
        raise HTTPException(404, f"Transaction {tx_id} not found")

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
        "transaction_time": txn.transaction_time.isoformat() if txn.transaction_time else None,
        "settlement_time": txn.settlement_time.isoformat() if txn.settlement_time else None,
        "raw_data": txn.raw_data,
    }


@router.get("/{tx_id}/comparison")
def get_comparison(tx_id: int, db: Session = Depends(get_db)):
    """Get side-by-side comparison of a transaction with its matched record."""
    # Find the reconciliation result for this transaction
    recon = db.query(ReconciliationResult).filter(
        or_(
            ReconciliationResult.internal_tx_id == tx_id,
            ReconciliationResult.processor_tx_id == tx_id,
        )
    ).first()

    if not recon:
        raise HTTPException(404, "No reconciliation result found for this transaction")

    internal_record = None
    processor_record = None

    if recon.internal_tx_id:
        txn = db.query(NormalizedTransactionDB).get(recon.internal_tx_id)
        if txn:
            internal_record = {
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
                "transaction_time": txn.transaction_time.isoformat() if txn.transaction_time else None,
                "settlement_time": txn.settlement_time.isoformat() if txn.settlement_time else None,
                "raw_data": txn.raw_data,
            }

    if recon.processor_tx_id:
        txn = db.query(NormalizedTransactionDB).get(recon.processor_tx_id)
        if txn:
            processor_record = {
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
                "transaction_time": txn.transaction_time.isoformat() if txn.transaction_time else None,
                "settlement_time": txn.settlement_time.isoformat() if txn.settlement_time else None,
                "raw_data": txn.raw_data,
            }

    return {
        "recon_id": recon.id,
        "status": recon.status,
        "confidence": recon.confidence,
        "match_method": recon.match_method,
        "suggested_reason": recon.suggested_reason,
        "discrepancies": recon.discrepancies or [],
        "internal_record": internal_record,
        "processor_record": processor_record,
    }
