"""Parser for Kusuma internal records (CSV)."""

import csv
import io
from datetime import datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation
from schemas import NormalizedTransaction
from parsers.base import BaseParser

JAKARTA_TZ = timezone(timedelta(hours=7))

EXPECTED_COLUMNS = {
    "internal_id", "order_id", "merchant_id", "customer_email",
    "amount", "currency", "payment_method", "status",
    "processor_name", "processor_ref", "created_at", "updated_at"
}


class InternalParser(BaseParser):
    """Parser for Kusuma internal transaction records."""

    @property
    def source_name(self) -> str:
        return "internal"

    @property
    def expected_format(self) -> str:
        return "csv"

    def validate(self, content: bytes) -> tuple[bool, str]:
        """Validate CSV has expected columns."""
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
        """Parse Kusuma internal CSV into normalized transactions."""
        text = content.decode("utf-8")
        reader = csv.DictReader(io.StringIO(text))
        transactions = []

        for row in reader:
            try:
                # Parse amount
                amount_str = row.get("amount", "0").strip()
                if not amount_str:
                    amount_str = "0"
                amount = Decimal(amount_str)

                # Parse timestamp: Jakarta time YYYY-MM-DD HH:MM:SS
                created_at_str = row.get("created_at", "").strip()
                if created_at_str:
                    created_at_local = datetime.strptime(created_at_str, "%Y-%m-%d %H:%M:%S")
                    created_at_local = created_at_local.replace(tzinfo=JAKARTA_TZ)
                    created_at_utc = created_at_local.astimezone(timezone.utc)
                else:
                    created_at_utc = datetime.now(timezone.utc)

                # Normalize payment method
                payment_method = row.get("payment_method", "").strip().lower()
                if payment_method in ("card", "credit_card", "debit_card"):
                    payment_method = "card"
                elif payment_method in ("e_wallet", "ewallet", "e-wallet"):
                    payment_method = "e_wallet"
                elif payment_method in ("bank_transfer", "va", "virtual_account"):
                    payment_method = "bank_transfer"

                # Normalize status
                status = row.get("status", "").strip().lower()

                txn = NormalizedTransaction(
                    source="internal",
                    source_id=row.get("internal_id", "").strip(),
                    internal_ref=row.get("internal_id", "").strip(),
                    processor_ref=row.get("processor_ref", "").strip() or None,
                    arn=None,
                    merchant_id=row.get("merchant_id", "").strip(),
                    amount_gross=amount,
                    amount_net=None,
                    fee=None,
                    currency=row.get("currency", "IDR").strip().upper(),
                    payment_method=payment_method,
                    status=status,
                    transaction_time=created_at_utc,
                    settlement_time=None,
                    raw_data=dict(row),
                )
                transactions.append(txn)
            except (ValueError, InvalidOperation) as e:
                # Skip malformed rows but log
                continue

        return transactions
