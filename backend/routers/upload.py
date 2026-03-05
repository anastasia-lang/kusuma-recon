"""File upload endpoints."""

import os
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import NormalizedTransactionDB
from parsers import get_parser

router = APIRouter(prefix="/api", tags=["upload"])

TEST_DATA_DIR = Path(__file__).parent.parent.parent / "test_data"


@router.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    source: str = Form(...),
    db: Session = Depends(get_db),
):
    """Upload a transaction file and parse it into normalized records."""
    valid_sources = ["internal", "tokopay", "danalink", "payasia", "globalcard"]
    if source not in valid_sources:
        raise HTTPException(400, f"Invalid source: {source}. Must be one of: {valid_sources}")

    content = await file.read()

    parser = get_parser(source)

    # Validate
    is_valid, error = parser.validate(content)
    if not is_valid:
        raise HTTPException(400, f"File validation failed: {error}")

    # Parse
    transactions = parser.parse(content)
    if not transactions:
        raise HTTPException(400, "No valid transactions found in file")

    # Store in database
    stored = 0
    errors = []
    for txn in transactions:
        try:
            db_txn = NormalizedTransactionDB(
                source=txn.source,
                source_id=txn.source_id,
                internal_ref=txn.internal_ref,
                processor_ref=txn.processor_ref,
                arn=txn.arn,
                merchant_id=txn.merchant_id,
                amount_gross=str(txn.amount_gross),
                amount_net=str(txn.amount_net) if txn.amount_net is not None else None,
                fee=str(txn.fee) if txn.fee is not None else None,
                currency=txn.currency,
                payment_method=txn.payment_method,
                status=txn.status,
                transaction_time=txn.transaction_time,
                settlement_time=txn.settlement_time,
                raw_data=txn.raw_data,
            )
            db.add(db_txn)
            stored += 1
        except Exception as e:
            errors.append(str(e))

    db.commit()

    return {
        "filename": file.filename,
        "source": source,
        "records_parsed": len(transactions),
        "records_stored": stored,
        "errors": errors[:10],  # Limit error list
    }


@router.post("/upload/seed")
async def load_seed_data(db: Session = Depends(get_db)):
    """Load pre-generated test data files from test_data/ directory."""
    if not TEST_DATA_DIR.exists():
        raise HTTPException(404, "Test data directory not found. Run seed_data.py first.")

    # Map filenames to source types
    file_map = {
        "kusuma_internal_jan_feb_2024.csv": "internal",
        "tokopay_settlement_jan_feb_2024.csv": "tokopay",
        "danalink_settlement_jan_feb_2024.json": "danalink",
        "payasia_report_jan_feb_2024.csv": "payasia",
        "globalcard_clearing_jan_feb_2024.csv": "globalcard",
    }

    # Clear existing data
    db.query(NormalizedTransactionDB).delete()
    db.commit()

    results = []
    for filename, source in file_map.items():
        filepath = TEST_DATA_DIR / filename
        if not filepath.exists():
            results.append({
                "filename": filename,
                "source": source,
                "records_parsed": 0,
                "records_stored": 0,
                "errors": [f"File not found: {filepath}"],
            })
            continue

        content = filepath.read_bytes()
        parser = get_parser(source)

        is_valid, error = parser.validate(content)
        if not is_valid:
            results.append({
                "filename": filename,
                "source": source,
                "records_parsed": 0,
                "records_stored": 0,
                "errors": [error],
            })
            continue

        transactions = parser.parse(content)
        stored = 0
        errors = []

        for txn in transactions:
            try:
                db_txn = NormalizedTransactionDB(
                    source=txn.source,
                    source_id=txn.source_id,
                    internal_ref=txn.internal_ref,
                    processor_ref=txn.processor_ref,
                    arn=txn.arn,
                    merchant_id=txn.merchant_id,
                    amount_gross=str(txn.amount_gross),
                    amount_net=str(txn.amount_net) if txn.amount_net is not None else None,
                    fee=str(txn.fee) if txn.fee is not None else None,
                    currency=txn.currency,
                    payment_method=txn.payment_method,
                    status=txn.status,
                    transaction_time=txn.transaction_time,
                    settlement_time=txn.settlement_time,
                    raw_data=txn.raw_data,
                )
                db.add(db_txn)
                stored += 1
            except Exception as e:
                errors.append(str(e))

        db.commit()

        results.append({
            "filename": filename,
            "source": source,
            "records_parsed": len(transactions),
            "records_stored": stored,
            "errors": errors[:10],
        })

    total_stored = sum(r["records_stored"] for r in results)
    return {
        "total_records_stored": total_stored,
        "files": results,
    }
