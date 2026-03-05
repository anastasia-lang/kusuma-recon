"""Parser for GlobalCard clearing reports (CSV, ISO timestamps, USD)."""

import csv
import io
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from schemas import NormalizedTransaction
from parsers.base import BaseParser

EXPECTED_COLUMNS = {
    "clearing_ref", "merchant_ref", "card_brand", "last_four",
    "auth_code", "transaction_amount_usd", "interchange_fee",
    "processing_fee", "net_usd", "transaction_datetime",
    "clearing_date", "status", "arn"
}

STATUS_MAP = {
    "CLEARED": "settled",
    "REVERSED": "refunded",
    "DISPUTED": "chargebacked",
}


class GlobalcardParser(BaseParser):
    """Parser for GlobalCard clearing CSV files."""

    @property
    def source_name(self) -> str:
        return "globalcard"

    @property
    def expected_format(self) -> str:
        return "csv"

    def validate(self, content: bytes) -> tuple[bool, str]:
        try:
            text = content.decode("utf-8")
            reader = csv.DictReader(io.StringIO(text))
            if reader.fieldnames is None:
                return False, "Empty file or no headers found"
            columns = set(reader.fieldnames)
            missing = EXPECTED_COLUMNS - columns
            if missing:
                return False, f"Missing columns: {missing}"
            return True, ""
        except Exception as e:
            return False, f"Failed to parse CSV: {str(e)}"

    def parse(self, content: bytes) -> list[NormalizedTransaction]:
        """Parse GlobalCard CSV into normalized transactions."""
        text = content.decode("utf-8")
        reader = csv.DictReader(io.StringIO(text))
        transactions = []

        for row in reader:
            try:
                # Parse amounts (USD with 2 decimal places)
                amount_usd = Decimal(row.get("transaction_amount_usd", "0").strip())
                interchange = Decimal(row.get("interchange_fee", "0").strip())
                processing = Decimal(row.get("processing_fee", "0").strip())
                net = Decimal(row.get("net_usd", "0").strip())
                total_fee = interchange + processing

                # Parse ISO 8601 timestamp (no millis): 2024-01-15T07:30:22Z
                txn_dt_str = row.get("transaction_datetime", "").strip()
                txn_time = self._parse_iso_timestamp(txn_dt_str)

                # Parse clearing date: YYYY-MM-DD
                clearing_str = row.get("clearing_date", "").strip()
                clearing_time = None
                if clearing_str:
                    try:
                        clearing_time = datetime.strptime(clearing_str, "%Y-%m-%d").replace(
                            tzinfo=timezone.utc
                        )
                    except ValueError:
                        pass

                # Map status
                raw_status = row.get("status", "CLEARED").strip()
                status = STATUS_MAP.get(raw_status, "settled")

                # Handle merchant_ref: uppercased with underscores → normalize back
                merchant_ref = row.get("merchant_ref", "").strip()
                internal_ref = None
                if merchant_ref:
                    # Convert KSM_20240115_00042 back to KSM-20240115-00042
                    internal_ref = merchant_ref.replace("_", "-")
                    # Handle case: make it match original case
                    if internal_ref.startswith("KSM-"):
                        pass  # Already correct format
                    elif internal_ref.upper().startswith("KSM-"):
                        internal_ref = "KSM-" + internal_ref[4:]

                # ARN
                arn = row.get("arn", "").strip() or None

                txn = NormalizedTransaction(
                    source="globalcard",
                    source_id=row.get("clearing_ref", "").strip(),
                    internal_ref=internal_ref,
                    processor_ref=row.get("clearing_ref", "").strip(),
                    arn=arn,
                    merchant_id="",  # GlobalCard doesn't provide merchant_id directly
                    amount_gross=amount_usd,
                    amount_net=net,
                    fee=total_fee,
                    currency="USD",
                    payment_method="card",  # GlobalCard is always cards
                    status=status,
                    transaction_time=txn_time,
                    settlement_time=clearing_time,
                    raw_data=dict(row),
                )
                transactions.append(txn)
            except (ValueError, InvalidOperation):
                continue

        return transactions

    @staticmethod
    def _parse_iso_timestamp(ts_str: str) -> datetime:
        """Parse ISO 8601 timestamp to UTC datetime."""
        if not ts_str:
            return datetime.now(timezone.utc)
        try:
            ts_str = ts_str.replace("Z", "+00:00")
            dt = datetime.fromisoformat(ts_str)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except ValueError:
            return datetime.now(timezone.utc)
