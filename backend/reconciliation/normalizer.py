"""
Normalization utilities for reconciliation.

All functions normalize source-specific formats into a unified schema
for consistent comparison during matching.
"""

import re
from datetime import datetime, timezone, timedelta
from decimal import Decimal

JAKARTA_TZ = timezone(timedelta(hours=7))

# Common ID prefixes to strip for comparison
ID_PREFIXES = ["KSM-", "INV-", "TP", "DL-", "PA", "GC-", "PA-M-"]


def normalize_identifier(raw_id: str) -> str:
    """
    Normalize a transaction identifier for comparison.

    Strips common prefixes (KSM-, INV-, TP, DL-, PA, GC-),
    lowercases, removes dashes/underscores, trims whitespace.
    """
    if not raw_id:
        return ""

    result = raw_id.strip()

    # Strip known prefixes
    for prefix in ID_PREFIXES:
        if result.upper().startswith(prefix.upper()):
            result = result[len(prefix):]
            break

    # Lowercase, remove separators
    result = result.lower()
    result = result.replace("-", "").replace("_", "").replace(" ", "")

    return result


def normalize_status(raw_status: str, source: str) -> str:
    """
    Map source-specific status codes to unified status enum.

    Returns one of: settled, refunded, chargebacked, authorized, captured, failed
    """
    if not raw_status:
        return "settled"

    raw = raw_status.strip().upper()

    # TokoPay status codes
    if source == "tokopay":
        mapping = {"00": "settled", "05": "refunded", "12": "chargebacked", "99": "failed"}
        return mapping.get(raw, "settled")

    # DanaLink statuses
    if source == "danalink":
        mapping = {
            "COMPLETED": "settled", "REFUNDED": "refunded",
            "REVERSED": "chargebacked", "PENDING": "authorized",
        }
        return mapping.get(raw, "settled")

    # PayAsia statuses
    if source == "payasia":
        mapping = {"S": "settled", "R": "refunded", "C": "chargebacked", "V": "authorized"}
        return mapping.get(raw, "settled")

    # GlobalCard statuses
    if source == "globalcard":
        mapping = {"CLEARED": "settled", "REVERSED": "refunded", "DISPUTED": "chargebacked"}
        return mapping.get(raw, "settled")

    # Internal / generic
    normalized = raw.lower()
    valid = {"settled", "refunded", "chargebacked", "authorized", "captured", "failed"}
    return normalized if normalized in valid else "settled"


def normalize_timestamp(raw_ts, source: str, tz: str = None) -> datetime:
    """
    Parse various timestamp formats and convert to UTC.

    Handles:
    - Jakarta time strings (YYYY-MM-DD HH:MM:SS)
    - DD/MM/YYYY HH:mm (TokoPay)
    - Unix epoch milliseconds (DanaLink)
    - ISO 8601 with/without milliseconds
    """
    if isinstance(raw_ts, datetime):
        if raw_ts.tzinfo is None:
            if tz == "jakarta":
                raw_ts = raw_ts.replace(tzinfo=JAKARTA_TZ)
            else:
                raw_ts = raw_ts.replace(tzinfo=timezone.utc)
        return raw_ts.astimezone(timezone.utc)

    if isinstance(raw_ts, (int, float)):
        # Epoch milliseconds
        return datetime.fromtimestamp(raw_ts / 1000, tz=timezone.utc)

    if isinstance(raw_ts, str):
        raw_ts = raw_ts.strip()
        if not raw_ts:
            return datetime.now(timezone.utc)

        # Try DD/MM/YYYY HH:mm (TokoPay)
        try:
            dt = datetime.strptime(raw_ts, "%d/%m/%Y %H:%M")
            dt = dt.replace(tzinfo=JAKARTA_TZ)
            return dt.astimezone(timezone.utc)
        except ValueError:
            pass

        # Try YYYY-MM-DD HH:MM:SS (internal)
        try:
            dt = datetime.strptime(raw_ts, "%Y-%m-%d %H:%M:%S")
            dt = dt.replace(tzinfo=JAKARTA_TZ if tz == "jakarta" else timezone.utc)
            return dt.astimezone(timezone.utc)
        except ValueError:
            pass

        # Try ISO 8601
        try:
            ts = raw_ts.replace("Z", "+00:00")
            dt = datetime.fromisoformat(ts)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except ValueError:
            pass

    return datetime.now(timezone.utc)


def normalize_payment_method(raw_method: str, source: str) -> str:
    """
    Map source-specific payment method codes to unified values.

    Returns one of: card, e_wallet, bank_transfer
    """
    if not raw_method:
        return "card"

    raw = raw_method.strip().upper()

    card_codes = {"CC", "DC", "CREDIT_CARD", "DEBIT_CARD", "CARD", "VISA", "MASTERCARD", "AMEX", "JCB"}
    ewallet_codes = {"EW", "EWALLET", "E_WALLET", "E-WALLET", "DANA", "OVO", "GOPAY"}
    bank_codes = {"BT", "VA", "BANK_TRANSFER", "VIRTUAL_ACCOUNT"}

    if raw in card_codes:
        return "card"
    if raw in ewallet_codes:
        return "e_wallet"
    if raw in bank_codes:
        return "bank_transfer"

    return "card"


def normalize_amount(amount, currency: str, source: str) -> Decimal:
    """
    Normalize monetary amount, handling minor unit conversion and rounding.

    For USD amounts that appear to be in cents (> 10000), convert to dollars.
    """
    if isinstance(amount, str):
        amount = Decimal(amount.strip()) if amount.strip() else Decimal("0")
    elif isinstance(amount, float):
        amount = Decimal(str(amount))
    elif not isinstance(amount, Decimal):
        amount = Decimal(str(amount))

    # Detect minor units: USD values > 10000 are likely cents
    if currency.upper() == "USD" and amount > Decimal("10000"):
        amount = amount / Decimal("100")

    return amount


def normalize_merchant_id(raw_id: str, source: str) -> str:
    """
    Normalize merchant identifiers across sources.

    Strips source-specific prefixes (PA-M-, etc.) and standardizes format.
    """
    if not raw_id:
        return ""

    result = raw_id.strip()

    if result.startswith("PA-M-"):
        result = result[5:]

    # Remove unicode suffixes that might be appended
    # Keep only the base merchant ID pattern (MER-NNNNN)
    match = re.match(r"(MER-\d{5})", result)
    if match:
        return match.group(1)

    return result
