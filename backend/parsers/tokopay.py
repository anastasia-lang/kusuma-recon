"""Parser for TokoPay settlement reports (CSV, Jakarta time)."""

import csv
import io
from datetime import datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation
from schemas import NormalizedTransaction
from parsers.base import BaseParser

JAKARTA_TZ = timezone(timedelta(hours=7))

EXPECTED_COLUMNS = {
    "trx_ref", "merchant_code", "settlement_date", "gross_amount",
    "fee_amount", "net_amount", "trx_type", "payment_channel",
    "status_code", "original_trx_date"
}

STATUS_MAP = {
    "00": "settled",
    "05": "refunded",
    "12": "chargebacked",
    "99": "failed",
}

PAYMENT_METHOD_MAP = {
    "CC": "card",
    "DC": "card",
    "EWALLET": "e_wallet",
    "VA": "bank_transfer",
}


class TokopayParser(BaseParser):
    """Parser for TokoPay settlement CSV files."""

    @property
    def source_name(self) -> str:
        return "tokopay"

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
        """Parse TokoPay CSV into normalized transactions."""
        text = content.decode("utf-8")
        reader = csv.DictReader(io.StringIO(text))
        transactions = []

        for row in reader:
            try:
                # Parse amounts
                gross = Decimal(row.get("gross_amount", "0").strip())
                fee = Decimal(row.get("fee_amount", "0").strip())
                net = Decimal(row.get("net_amount", "0").strip())

                # Parse timestamp: DD/MM/YYYY HH:mm in Jakarta time
                txn_date_str = row.get("original_trx_date", "").strip()
                settle_date_str = row.get("settlement_date", "").strip()

                txn_time_utc = self._parse_jakarta_timestamp(txn_date_str)
                settle_time_utc = self._parse_jakarta_timestamp(settle_date_str)

                # Map status
                status_code = row.get("status_code", "00").strip()
                status = STATUS_MAP.get(status_code, "settled")

                # Map payment method
                channel = row.get("payment_channel", "CC").strip()
                payment_method = PAYMENT_METHOD_MAP.get(channel, "card")

                txn = NormalizedTransaction(
                    source="tokopay",
                    source_id=row.get("trx_ref", "").strip(),
                    internal_ref=None,  # TokoPay doesn't include Kusuma's internal ID
                    processor_ref=row.get("trx_ref", "").strip(),
                    arn=None,
                    merchant_id=row.get("merchant_code", "").strip(),
                    amount_gross=gross,
                    amount_net=net,
                    fee=fee,
                    currency="IDR",  # TokoPay is always IDR
                    payment_method=payment_method,
                    status=status,
                    transaction_time=txn_time_utc,
                    settlement_time=settle_time_utc,
                    raw_data=dict(row),
                )
                transactions.append(txn)
            except (ValueError, InvalidOperation):
                continue

        return transactions

    @staticmethod
    def _parse_jakarta_timestamp(ts_str: str) -> datetime:
        """Parse DD/MM/YYYY HH:mm in Jakarta time to UTC datetime."""
        if not ts_str:
            return datetime.now(timezone.utc)
        try:
            local_dt = datetime.strptime(ts_str, "%d/%m/%Y %H:%M")
            local_dt = local_dt.replace(tzinfo=JAKARTA_TZ)
            return local_dt.astimezone(timezone.utc)
        except ValueError:
            return datetime.now(timezone.utc)
