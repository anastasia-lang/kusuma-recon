"""Parser for PayAsia settlement reports (CSV, UTC, different column names)."""

import csv
import io
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from schemas import NormalizedTransaction
from parsers.base import BaseParser

EXPECTED_COLUMNS = {
    "pa_transaction_id", "external_ref", "store_id", "txn_date_utc",
    "settle_date_utc", "original_amount", "currency_code", "charges",
    "remitted_amount", "instrument_type", "txn_status"
}

STATUS_MAP = {
    "S": "settled",
    "R": "refunded",
    "C": "chargebacked",
    "V": "authorized",
}

PAYMENT_METHOD_MAP = {
    "CC": "card",
    "DC": "card",
    "EW": "e_wallet",
    "BT": "bank_transfer",
}


class PayasiaParser(BaseParser):
    """Parser for PayAsia settlement CSV files."""

    @property
    def source_name(self) -> str:
        return "payasia"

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
        """Parse PayAsia CSV into normalized transactions."""
        text = content.decode("utf-8")
        reader = csv.DictReader(io.StringIO(text))
        transactions = []

        for row in reader:
            try:
                currency = row.get("currency_code", "IDR").strip().upper()

                # Parse amount, handling minor units for USD
                amount_str = row.get("original_amount", "0").strip()
                amount = Decimal(amount_str)

                # Detect minor units: if USD and amount > 10000, likely cents
                if currency == "USD" and amount > Decimal("10000"):
                    amount = amount / Decimal("100")

                charges_str = row.get("charges", "0").strip()
                charges = Decimal(charges_str)
                # Apply same minor-unit fix to charges if needed
                if currency == "USD" and charges > Decimal("1000"):
                    charges = charges / Decimal("100")

                remitted_str = row.get("remitted_amount", "0").strip()
                remitted = Decimal(remitted_str)
                if currency == "USD" and remitted > Decimal("10000"):
                    remitted = remitted / Decimal("100")

                # Parse UTC ISO 8601 timestamps
                txn_date_str = row.get("txn_date_utc", "").strip()
                settle_date_str = row.get("settle_date_utc", "").strip()

                txn_time = self._parse_iso_timestamp(txn_date_str)
                settle_time = self._parse_iso_timestamp(settle_date_str)

                # Map status
                raw_status = row.get("txn_status", "S").strip()
                status = STATUS_MAP.get(raw_status, "settled")

                # Map payment method
                instrument = row.get("instrument_type", "CC").strip()
                payment_method = PAYMENT_METHOD_MAP.get(instrument, "card")

                # Handle external_ref → internal_ref (strip whitespace)
                external_ref = row.get("external_ref", "").strip()
                internal_ref = external_ref if external_ref else None

                # Handle store_id → merchant_id (strip PA-M- prefix)
                store_id = row.get("store_id", "").strip()
                merchant_id = store_id
                if merchant_id.startswith("PA-M-"):
                    merchant_id = merchant_id[5:]

                # ARN for card transactions
                arn = row.get("arn_number", "").strip() or None

                txn = NormalizedTransaction(
                    source="payasia",
                    source_id=row.get("pa_transaction_id", "").strip(),
                    internal_ref=internal_ref,
                    processor_ref=row.get("pa_transaction_id", "").strip(),
                    arn=arn,
                    merchant_id=merchant_id,
                    amount_gross=amount,
                    amount_net=remitted,
                    fee=charges,
                    currency=currency,
                    payment_method=payment_method,
                    status=status,
                    transaction_time=txn_time,
                    settlement_time=settle_time,
                    raw_data=dict(row),
                )
                transactions.append(txn)
            except (ValueError, InvalidOperation):
                continue

        return transactions

    @staticmethod
    def _parse_iso_timestamp(ts_str: str) -> datetime:
        """Parse ISO 8601 timestamp with optional milliseconds to UTC datetime."""
        if not ts_str:
            return datetime.now(timezone.utc)
        try:
            # Handle various ISO formats
            ts_str = ts_str.replace("Z", "+00:00")
            if "." in ts_str:
                # Has milliseconds
                dt = datetime.fromisoformat(ts_str)
            else:
                dt = datetime.fromisoformat(ts_str)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except ValueError:
            return datetime.now(timezone.utc)
