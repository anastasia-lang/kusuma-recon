"""Parser for DanaLink settlement reports (JSON, epoch timestamps)."""

import json
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from schemas import NormalizedTransaction
from parsers.base import BaseParser

STATUS_MAP = {
    "COMPLETED": "settled",
    "REFUNDED": "refunded",
    "REVERSED": "chargebacked",
    "PENDING": "authorized",
}

PAYMENT_METHOD_MAP = {
    "CREDIT_CARD": "card",
    "DEBIT_CARD": "card",
    "E_WALLET": "e_wallet",
    "BANK_TRANSFER": "bank_transfer",
}


class DanalinkParser(BaseParser):
    """Parser for DanaLink settlement JSON files."""

    @property
    def source_name(self) -> str:
        return "danalink"

    @property
    def expected_format(self) -> str:
        return "json"

    def validate(self, content: bytes) -> tuple[bool, str]:
        try:
            text = content.decode("utf-8")
            data = json.loads(text)
            if not isinstance(data, list):
                return False, "Expected JSON array at top level"
            if len(data) == 0:
                return True, ""
            # Check first record has expected fields
            expected_fields = {
                "reference_number", "transaction_amount", "transaction_status",
                "created_timestamp"
            }
            sample = data[0]
            missing = expected_fields - set(sample.keys())
            if missing:
                return False, f"Missing fields in records: {missing}"
            return True, ""
        except json.JSONDecodeError as e:
            return False, f"Invalid JSON: {str(e)}"
        except Exception as e:
            return False, f"Validation error: {str(e)}"

    def parse(self, content: bytes) -> list[NormalizedTransaction]:
        """Parse DanaLink JSON into normalized transactions."""
        text = content.decode("utf-8")
        data = json.loads(text)
        transactions = []

        for record in data:
            try:
                # Parse amounts (stored as floats in JSON)
                amount = Decimal(str(record.get("transaction_amount", 0)))
                fee = Decimal(str(record.get("service_fee", 0)))
                settlement = Decimal(str(record.get("settlement_amount", 0)))

                # Parse epoch millisecond timestamps
                created_ts = record.get("created_timestamp", 0)
                settled_ts = record.get("settled_timestamp")

                created_utc = datetime.fromtimestamp(created_ts / 1000, tz=timezone.utc)
                settled_utc = None
                if settled_ts:
                    settled_utc = datetime.fromtimestamp(settled_ts / 1000, tz=timezone.utc)

                # Map status
                raw_status = record.get("transaction_status", "COMPLETED")
                status = STATUS_MAP.get(raw_status, "settled")

                # Map payment method
                raw_method = record.get("payment_type", "E_WALLET")
                payment_method = PAYMENT_METHOD_MAP.get(raw_method, "e_wallet")

                # Handle order_reference mapping to internal_ref
                order_ref = record.get("order_reference")
                internal_ref = None
                if order_ref:
                    internal_ref = str(order_ref).strip()
                    # Remove common prefixes that DanaLink adds
                    if internal_ref.startswith("INV-"):
                        internal_ref = internal_ref[4:]
                    # Re-add KSM- if it was stripped
                    if internal_ref and not internal_ref.startswith("KSM-"):
                        # Check if it looks like a bare ID (YYYYMMDD-NNNNN)
                        if len(internal_ref) >= 14 and internal_ref[8:9] == "-":
                            internal_ref = f"KSM-{internal_ref}"

                txn = NormalizedTransaction(
                    source="danalink",
                    source_id=record.get("reference_number", ""),
                    internal_ref=internal_ref,
                    processor_ref=record.get("reference_number", ""),
                    arn=None,
                    merchant_id=record.get("merchant_id", ""),
                    amount_gross=amount,
                    amount_net=settlement,
                    fee=fee,
                    currency="IDR",  # DanaLink is always IDR
                    payment_method=payment_method,
                    status=status,
                    transaction_time=created_utc,
                    settlement_time=settled_utc,
                    raw_data=record,
                )
                transactions.append(txn)
            except (ValueError, InvalidOperation, TypeError):
                continue

        return transactions
