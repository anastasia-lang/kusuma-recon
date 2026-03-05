#!/usr/bin/env python3
"""
Test data generator for Kusuma Reconciliation Tool.

Generates 500 ground truth transactions and derives processor-specific reports
with realistic messiness for reconciliation testing.

Usage: python seed_data.py
"""

import csv
import json
import os
import random
import string
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

# Fixed seed for reproducibility
RANDOM_SEED = 42
random.seed(RANDOM_SEED)

# Timezone constants
UTC = timezone.utc
JAKARTA_TZ = timezone(timedelta(hours=7))

# Output directory
OUTPUT_DIR = Path(__file__).parent.parent / "test_data"

# --- Merchant and customer pools ---

MERCHANT_IDS = [f"MER-{str(i).zfill(5)}" for i in range(1, 51)]

FIRST_NAMES = [
    "Adi", "Budi", "Citra", "Dewi", "Eka", "Fajar", "Gita", "Hadi",
    "Indra", "Joko", "Kartika", "Lina", "Maya", "Nuri", "Oki", "Putri",
    "Rini", "Sari", "Toni", "Umi", "Vina", "Wati", "Yuli", "Zara",
    "Agus", "Bayu", "Dian", "Feri", "Gunawan", "Herman",
]
LAST_NAMES = [
    "Susanto", "Wijaya", "Pratama", "Santoso", "Kurniawan", "Saputra",
    "Hidayat", "Nugroho", "Rahmawati", "Purnama", "Setiawan", "Utami",
    "Wibowo", "Hartono", "Suryadi", "Permana", "Lestari", "Handoko",
    "Gunawan", "Firmansyah",
]
EMAIL_DOMAINS = [
    "gmail.com", "yahoo.co.id", "outlook.com", "hotmail.com",
    "mail.com", "protonmail.com", "ymail.com",
]


def generate_email() -> str:
    """Generate a fake email address."""
    first = random.choice(FIRST_NAMES).lower()
    last = random.choice(LAST_NAMES).lower()
    num = random.randint(1, 999)
    domain = random.choice(EMAIL_DOMAINS)
    return f"{first}.{last}{num}@{domain}"


def generate_amount(currency: str) -> Decimal:
    """Generate realistic e-commerce transaction amount."""
    if currency == "USD":
        # USD: $1 - $1,500 range
        r = random.random()
        if r < 0.6:
            return Decimal(str(round(random.uniform(1, 30), 2)))
        elif r < 0.9:
            return Decimal(str(round(random.uniform(30, 300), 2)))
        else:
            return Decimal(str(round(random.uniform(300, 1500), 2)))
    else:
        # IDR distribution: 60% under 500K, 30% 500K-5M, 10% over 5M
        r = random.random()
        if r < 0.6:
            amount = random.randint(15000, 500000)
        elif r < 0.9:
            amount = random.randint(500000, 5000000)
        else:
            amount = random.randint(5000000, 25000000)
        # Round to nearest 500 IDR
        amount = round(amount / 500) * 500
        return Decimal(str(amount))


def random_timestamp(start: datetime, end: datetime) -> datetime:
    """Generate a random timestamp between start and end."""
    delta = end - start
    random_seconds = random.randint(0, int(delta.total_seconds()))
    return start + timedelta(seconds=random_seconds)


def generate_base_transactions() -> list[dict]:
    """Generate 500 ground truth transactions."""
    start_date = datetime(2024, 1, 1, 0, 0, 0, tzinfo=JAKARTA_TZ)
    end_date = datetime(2024, 2, 28, 23, 59, 59, tzinfo=JAKARTA_TZ)

    transactions = []
    seq_counter = {}

    # Unicode merchant names for edge cases
    unicode_merchants = ["MER-00048", "MER-00049"]

    for i in range(500):
        created_at = random_timestamp(start_date, end_date)
        date_key = created_at.strftime("%Y%m%d")

        if date_key not in seq_counter:
            seq_counter[date_key] = 0
        seq_counter[date_key] += 1
        seq = seq_counter[date_key]

        internal_id = f"KSM-{date_key}-{str(seq).zfill(5)}"

        # Currency: 90% IDR, 10% USD
        currency = "USD" if random.random() < 0.10 else "IDR"

        amount = generate_amount(currency)

        # Payment method distribution: cards 40%, e-wallet 35%, bank_transfer 25%
        r = random.random()
        if r < 0.40:
            payment_method = "card"
        elif r < 0.75:
            payment_method = "e_wallet"
        else:
            payment_method = "bank_transfer"

        # If USD, force card (global card processor)
        if currency == "USD":
            payment_method = "card"

        merchant_id = random.choice(MERCHANT_IDS)

        # Status flow
        status_r = random.random()
        if status_r < 0.85:
            status = "settled"
        elif status_r < 0.93:
            status = "refunded"
        elif status_r < 0.97:
            status = "chargebacked"
        else:
            status = "authorized"

        # Assign to processor based on payment method and currency
        if currency == "USD":
            processor = "globalcard"
        elif payment_method == "card":
            if random.random() < 0.7:
                processor = "tokopay"
            else:
                processor = "payasia"
        elif payment_method == "e_wallet":
            if random.random() < 0.5:
                processor = "tokopay"
            elif random.random() < 0.7:
                processor = "danalink"
            else:
                processor = "payasia"
        else:  # bank_transfer
            if random.random() < 0.6:
                processor = "danalink"
            else:
                processor = "payasia"

        # Generate ARN for card transactions
        arn = None
        if payment_method == "card":
            arn = f"{''.join(random.choices(string.digits, k=23))}"

        # Generate auth code for card transactions
        auth_code = None
        if payment_method == "card":
            auth_code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))

        txn = {
            "index": i,
            "internal_id": internal_id,
            "order_id": f"ORD-{date_key}-{str(seq).zfill(5)}",
            "merchant_id": merchant_id,
            "customer_email": generate_email(),
            "amount": amount,
            "currency": currency,
            "payment_method": payment_method,
            "status": status,
            "processor": processor,
            "created_at": created_at,
            "updated_at": created_at + timedelta(minutes=random.randint(1, 60)),
            "arn": arn,
            "auth_code": auth_code,
        }
        transactions.append(txn)

    return transactions


def assign_scenarios(transactions: list[dict]) -> dict:
    """
    Assign matching scenarios to transactions.
    Returns a dict mapping transaction index to scenario type.
    """
    indices = list(range(len(transactions)))
    random.shuffle(indices)

    scenarios = {}
    pos = 0

    # 375 clean matches (75%)
    for i in range(375):
        scenarios[indices[pos]] = "clean_match"
        pos += 1

    # 50 unmatched internal-only (10%)
    for i in range(50):
        scenarios[indices[pos]] = "unmatched_internal"
        pos += 1

    # 25 unmatched processor-only (5%)
    for i in range(25):
        scenarios[indices[pos]] = "unmatched_processor"
        pos += 1

    # 40 suspicious matches (8%)
    # 15 amount diff > 2%
    for i in range(15):
        scenarios[indices[pos]] = "suspicious_amount"
        pos += 1
    # 10 status conflicts
    for i in range(10):
        scenarios[indices[pos]] = "suspicious_status"
        pos += 1
    # 10 timestamp gaps > 72 hours
    for i in range(10):
        scenarios[indices[pos]] = "suspicious_timestamp"
        pos += 1
    # 5 duplicate IDs
    for i in range(5):
        scenarios[indices[pos]] = "suspicious_duplicate"
        pos += 1

    # 10 edge cases (2%)
    # 3 null/empty critical fields
    for i in range(3):
        scenarios[indices[pos]] = "edge_null_fields"
        pos += 1
    # 3 extremely large amounts
    for i in range(3):
        scenarios[indices[pos]] = "edge_large_amount"
        pos += 1
    # 2 identical amounts different merchants
    for i in range(2):
        scenarios[indices[pos]] = "edge_same_amount_diff_merchant"
        pos += 1
    # 2 unicode in merchant names
    for i in range(2):
        scenarios[indices[pos]] = "edge_unicode"
        pos += 1

    return scenarios


# --- Processor-specific data generators ---

def generate_tokopay_ref() -> str:
    """Generate a TokoPay reference: TP{YYMMDD}{8-alphanumeric}."""
    return "TP" + ''.join(random.choices(string.ascii_lowercase + string.digits, k=14))


def generate_danalink_ref() -> str:
    """Generate a DanaLink reference: DL-{UUID-v4}."""
    return f"DL-{uuid.uuid4()}"


def generate_payasia_ref() -> str:
    """Generate a PayAsia reference: PA{10-digit}."""
    return f"PA{random.randint(0, 9999999999):010d}"


def generate_globalcard_ref(seq: int) -> str:
    """Generate a GlobalCard reference: GC-2024-{8-digit-seq}."""
    return f"GC-2024-{seq:08d}"


def status_to_tokopay(status: str) -> str:
    """Map normalized status to TokoPay status code."""
    mapping = {
        "settled": "00",
        "refunded": "05",
        "chargebacked": "12",
        "authorized": "00",
        "captured": "00",
        "failed": "99",
    }
    return mapping.get(status, "00")


def status_to_danalink(status: str) -> str:
    """Map normalized status to DanaLink status."""
    mapping = {
        "settled": "COMPLETED",
        "refunded": "REFUNDED",
        "chargebacked": "REVERSED",
        "authorized": "PENDING",
        "captured": "COMPLETED",
    }
    return mapping.get(status, "COMPLETED")


def status_to_payasia(status: str) -> str:
    """Map normalized status to PayAsia status."""
    mapping = {
        "settled": "S",
        "refunded": "R",
        "chargebacked": "C",
        "authorized": "V",
    }
    return mapping.get(status, "S")


def status_to_globalcard(status: str) -> str:
    """Map normalized status to GlobalCard status."""
    mapping = {
        "settled": "CLEARED",
        "refunded": "REVERSED",
        "chargebacked": "DISPUTED",
        "authorized": "CLEARED",
    }
    return mapping.get(status, "CLEARED")


def payment_method_to_tokopay(method: str) -> str:
    mapping = {"card": "CC", "e_wallet": "EWALLET", "bank_transfer": "VA"}
    return mapping.get(method, "CC")


def payment_method_to_payasia(method: str) -> str:
    mapping = {"card": "CC", "e_wallet": "EW", "bank_transfer": "BT"}
    if method == "card" and random.random() < 0.3:
        return "DC"  # Some debit cards
    return mapping.get(method, "CC")


def generate_kusuma_internal(transactions: list[dict], scenarios: dict) -> None:
    """Generate Kusuma internal records CSV. All 500 transactions."""
    filepath = OUTPUT_DIR / "kusuma_internal_jan_feb_2024.csv"
    fieldnames = [
        "internal_id", "order_id", "merchant_id", "customer_email",
        "amount", "currency", "payment_method", "status",
        "processor_name", "processor_ref", "created_at", "updated_at"
    ]

    rows = []
    for txn in transactions:
        scenario = scenarios.get(txn["index"], "clean_match")

        # Generate a processor_ref that Kusuma recorded
        processor_ref = txn.get("_processor_ref", "")
        if scenario == "clean_match" and random.random() < 0.05:
            # 5% of clean matches: processor_ref slightly wrong
            processor_ref = processor_ref[:-1] + random.choice(string.ascii_lowercase)
        elif scenario in ("unmatched_internal",):
            processor_ref = ""  # No processor ref for internal-only

        merchant_id = txn["merchant_id"]
        if scenario == "edge_unicode":
            # Add unicode to merchant name in internal record
            unicode_suffixes = ["Toko Bücher", "Café Résumé", "日本語ストア"]
            merchant_id = merchant_id + "-" + random.choice(unicode_suffixes)

        amount = txn["amount"]
        if scenario == "edge_large_amount":
            amount = Decimal(str(random.randint(20000000, 25000000)))
            txn["amount"] = amount

        row = {
            "internal_id": txn["internal_id"],
            "order_id": txn["order_id"],
            "merchant_id": merchant_id if scenario == "edge_unicode" else txn["merchant_id"],
            "customer_email": txn["customer_email"],
            "amount": str(amount),
            "currency": txn["currency"],
            "payment_method": txn["payment_method"],
            "status": txn["status"],
            "processor_name": txn["processor"],
            "processor_ref": processor_ref,
            "created_at": txn["created_at"].strftime("%Y-%m-%d %H:%M:%S"),
            "updated_at": txn["updated_at"].strftime("%Y-%m-%d %H:%M:%S"),
        }

        # Edge case: null fields
        if scenario == "edge_null_fields":
            if random.random() < 0.5:
                row["processor_ref"] = ""
            else:
                row["merchant_id"] = ""

        rows.append(row)

    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"  Generated {len(rows)} records -> {filepath}")


def generate_tokopay(transactions: list[dict], scenarios: dict) -> None:
    """Generate TokoPay settlement CSV."""
    filepath = OUTPUT_DIR / "tokopay_settlement_jan_feb_2024.csv"
    fieldnames = [
        "trx_ref", "merchant_code", "settlement_date", "gross_amount",
        "fee_amount", "net_amount", "trx_type", "payment_channel",
        "status_code", "original_trx_date"
    ]

    rows = []
    for txn in transactions:
        if txn["processor"] != "tokopay":
            continue

        scenario = scenarios.get(txn["index"], "clean_match")

        # Skip if unmatched_internal (not in processor report)
        if scenario == "unmatched_internal":
            continue

        trx_ref = generate_tokopay_ref()
        txn["_processor_ref"] = trx_ref  # Store for Kusuma internal

        # Amount handling
        gross_amount = txn["amount"]
        if scenario == "suspicious_amount":
            # Introduce > 2% amount difference
            diff_pct = Decimal(str(random.uniform(0.025, 0.08)))
            if random.random() < 0.5:
                gross_amount = gross_amount * (1 + diff_pct)
            else:
                gross_amount = gross_amount * (1 - diff_pct)
            gross_amount = gross_amount.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        elif random.random() < 0.15:
            # Some clean matches: round to nearest 100 IDR
            gross_amount = (gross_amount / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * 100

        # Fees
        if txn["payment_method"] == "card":
            fee_rate = Decimal("0.025")
        else:
            fee_rate = Decimal("0.015")
        fee_amount = (gross_amount * fee_rate).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        net_amount = gross_amount - fee_amount

        # Status
        status_code = status_to_tokopay(txn["status"])
        if scenario == "suspicious_status":
            # Status conflict: e.g., Kusuma says refunded, processor says settled
            if txn["status"] == "settled":
                status_code = "05"  # refunded
            else:
                status_code = "00"  # success

        # Timestamps: Jakarta time, DD/MM/YYYY HH:mm
        txn_date = txn["created_at"]
        if scenario == "suspicious_timestamp":
            # Shift timestamp by > 72 hours
            shift_hours = random.randint(73, 168)
            txn_date = txn_date + timedelta(hours=shift_hours)

        settlement_date = txn_date + timedelta(days=random.randint(1, 3))

        # Fuzzy ref for some transactions
        if scenario == "clean_match" and random.random() < 0.05:
            # Modify ref by 1-2 characters
            ref_list = list(trx_ref)
            pos = random.randint(2, len(ref_list) - 1)
            ref_list[pos] = random.choice(string.ascii_lowercase + string.digits)
            trx_ref = "".join(ref_list)

        row = {
            "trx_ref": trx_ref,
            "merchant_code": txn["merchant_id"],
            "settlement_date": settlement_date.strftime("%d/%m/%Y %H:%M"),
            "gross_amount": str(gross_amount),
            "fee_amount": str(fee_amount),
            "net_amount": str(net_amount),
            "trx_type": "PAYMENT" if txn["status"] != "refunded" else "REFUND",
            "payment_channel": payment_method_to_tokopay(txn["payment_method"]),
            "status_code": status_code,
            "original_trx_date": txn_date.strftime("%d/%m/%Y %H:%M"),
        }

        # Duplicate ID edge case
        if scenario == "suspicious_duplicate":
            rows.append(row)  # Add duplicate

        rows.append(row)

    # Add some processor-only transactions (unmatched_processor scenario)
    for txn in transactions:
        scenario = scenarios.get(txn["index"], "clean_match")
        if scenario == "unmatched_processor" and txn["processor"] == "tokopay":
            trx_ref = generate_tokopay_ref()
            fake_date = random_timestamp(
                datetime(2024, 1, 1, tzinfo=JAKARTA_TZ),
                datetime(2024, 2, 28, tzinfo=JAKARTA_TZ)
            )
            gross = generate_amount("IDR")
            fee = (gross * Decimal("0.025")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            rows.append({
                "trx_ref": trx_ref,
                "merchant_code": random.choice(MERCHANT_IDS),
                "settlement_date": (fake_date + timedelta(days=2)).strftime("%d/%m/%Y %H:%M"),
                "gross_amount": str(gross),
                "fee_amount": str(fee),
                "net_amount": str(gross - fee),
                "trx_type": "PAYMENT",
                "payment_channel": "CC",
                "status_code": "00",
                "original_trx_date": fake_date.strftime("%d/%m/%Y %H:%M"),
            })

    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"  Generated {len(rows)} records -> {filepath}")


def generate_danalink(transactions: list[dict], scenarios: dict) -> None:
    """Generate DanaLink settlement JSON."""
    filepath = OUTPUT_DIR / "danalink_settlement_jan_feb_2024.json"

    records = []
    for txn in transactions:
        if txn["processor"] != "danalink":
            continue

        scenario = scenarios.get(txn["index"], "clean_match")

        if scenario == "unmatched_internal":
            continue

        ref = generate_danalink_ref()
        txn["_processor_ref"] = ref

        # Order reference mapping (messy)
        order_ref = txn["internal_id"]
        if random.random() < 0.15:
            order_ref = f"INV-{order_ref}"  # Add prefix
        elif random.random() < 0.10:
            order_ref = order_ref.replace("KSM-", "")  # Drop prefix
        if scenario == "edge_null_fields":
            if random.random() < 0.5:
                order_ref = None

        # ~3% null order_reference
        if random.random() < 0.03:
            order_ref = None

        # Amount handling
        amount = txn["amount"]
        if scenario == "suspicious_amount":
            diff_pct = Decimal(str(random.uniform(0.025, 0.08)))
            amount = amount * (1 + diff_pct) if random.random() < 0.5 else amount * (1 - diff_pct)
            amount = amount.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        elif random.random() < 0.10:
            # Small rounding differences (1-500 IDR)
            diff = Decimal(str(random.randint(1, 500)))
            amount = amount + diff if random.random() < 0.5 else amount - diff

        # Fees: flat IDR 2500 + 1%
        fee = Decimal("2500") + (amount * Decimal("0.01")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        settlement_amount = amount - fee

        # Status
        status = status_to_danalink(txn["status"])
        if scenario == "suspicious_status":
            if txn["status"] == "settled":
                status = "REFUNDED"
            else:
                status = "COMPLETED"

        # Timestamps: epoch milliseconds
        created_ts = txn["created_at"]
        if scenario == "suspicious_timestamp":
            shift_hours = random.randint(73, 168)
            created_ts = created_ts + timedelta(hours=shift_hours)
        elif random.random() < 0.20:
            # Up to 30 minutes off
            created_ts = created_ts + timedelta(minutes=random.randint(-30, 30))

        created_epoch_ms = int(created_ts.timestamp() * 1000)
        settled_ts = created_ts + timedelta(days=random.randint(1, 3), hours=random.randint(0, 12))
        settled_epoch_ms = int(settled_ts.timestamp() * 1000)

        payment_type_map = {"card": "CREDIT_CARD", "e_wallet": "E_WALLET", "bank_transfer": "BANK_TRANSFER"}

        record = {
            "reference_number": ref,
            "order_reference": order_ref,
            "merchant_id": txn["merchant_id"],
            "transaction_amount": float(amount),
            "service_fee": float(fee),
            "settlement_amount": float(settlement_amount),
            "payment_type": payment_type_map.get(txn["payment_method"], "E_WALLET"),
            "transaction_status": status,
            "created_timestamp": created_epoch_ms,
            "settled_timestamp": settled_epoch_ms,
        }

        if scenario == "suspicious_duplicate":
            records.append(record)

        records.append(record)

    # Processor-only transactions
    for txn in transactions:
        scenario = scenarios.get(txn["index"], "clean_match")
        if scenario == "unmatched_processor" and txn["processor"] == "danalink":
            fake_date = random_timestamp(
                datetime(2024, 1, 1, tzinfo=JAKARTA_TZ),
                datetime(2024, 2, 28, tzinfo=JAKARTA_TZ)
            )
            gross = generate_amount("IDR")
            fee = Decimal("2500") + (gross * Decimal("0.01")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            records.append({
                "reference_number": generate_danalink_ref(),
                "order_reference": None,
                "merchant_id": random.choice(MERCHANT_IDS),
                "transaction_amount": float(gross),
                "service_fee": float(fee),
                "settlement_amount": float(gross - fee),
                "payment_type": "E_WALLET",
                "transaction_status": "COMPLETED",
                "created_timestamp": int(fake_date.timestamp() * 1000),
                "settled_timestamp": int((fake_date + timedelta(days=2)).timestamp() * 1000),
            })

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)

    print(f"  Generated {len(records)} records -> {filepath}")


def generate_payasia(transactions: list[dict], scenarios: dict) -> None:
    """Generate PayAsia settlement CSV."""
    filepath = OUTPUT_DIR / "payasia_report_jan_feb_2024.csv"
    fieldnames = [
        "pa_transaction_id", "external_ref", "store_id", "txn_date_utc",
        "settle_date_utc", "original_amount", "currency_code", "charges",
        "remitted_amount", "instrument_type", "txn_status", "arn_number"
    ]

    rows = []
    pa_seq = 0
    for txn in transactions:
        if txn["processor"] != "payasia":
            continue

        scenario = scenarios.get(txn["index"], "clean_match")

        if scenario == "unmatched_internal":
            continue

        pa_seq += 1
        pa_id = generate_payasia_ref()
        txn["_processor_ref"] = pa_id

        # External ref mapping (messy)
        external_ref = txn["internal_id"]
        if random.random() < 0.10:
            external_ref = f"  {external_ref}  "  # Leading/trailing whitespace
        elif random.random() < 0.05:
            external_ref = f" {external_ref}"

        # Store ID uses different scheme
        store_id = f"PA-M-{txn['merchant_id']}"

        # Amount handling
        amount = txn["amount"]
        currency = txn["currency"]

        if scenario == "suspicious_amount":
            diff_pct = Decimal(str(random.uniform(0.025, 0.08)))
            amount = amount * (1 + diff_pct) if random.random() < 0.5 else amount * (1 - diff_pct)
            if currency == "IDR":
                amount = amount.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            else:
                amount = amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        # Minor units issue for USD: sometimes in cents
        original_amount = amount
        if currency == "USD" and random.random() < 0.15:
            original_amount = amount * 100  # Stored as cents
            # Note: this is the "messiness"

        # Fees
        if txn["payment_method"] == "card":
            fee_rate = Decimal("0.028")
        else:
            fee_rate = Decimal("0.012")
        charges = (amount * fee_rate).quantize(
            Decimal("0.01") if currency == "USD" else Decimal("1"),
            rounding=ROUND_HALF_UP
        )
        remitted = amount - charges

        # Status
        txn_status = status_to_payasia(txn["status"])
        if scenario == "suspicious_status":
            if txn["status"] == "settled":
                txn_status = "R"
            else:
                txn_status = "S"

        # Timestamps: UTC, ISO 8601 with milliseconds
        txn_date_utc = txn["created_at"].astimezone(UTC)
        if scenario == "suspicious_timestamp":
            shift_hours = random.randint(73, 168)
            txn_date_utc = txn_date_utc + timedelta(hours=shift_hours)

        settle_date_utc = txn_date_utc + timedelta(days=random.randint(2, 5))

        instrument_type = payment_method_to_payasia(txn["payment_method"])

        # ARN for card transactions
        arn_number = txn.get("arn", "") or ""

        row = {
            "pa_transaction_id": pa_id,
            "external_ref": external_ref,
            "store_id": store_id,
            "txn_date_utc": txn_date_utc.strftime("%Y-%m-%dT%H:%M:%S.") + f"{random.randint(0,999):03d}Z",
            "settle_date_utc": settle_date_utc.strftime("%Y-%m-%dT%H:%M:%S.") + f"{random.randint(0,999):03d}Z",
            "original_amount": str(original_amount),
            "currency_code": currency,
            "charges": str(charges),
            "remitted_amount": str(remitted),
            "instrument_type": instrument_type,
            "txn_status": txn_status,
            "arn_number": arn_number,
        }

        if scenario == "suspicious_duplicate":
            rows.append(row)

        if scenario == "edge_same_amount_diff_merchant":
            # Create a record with same amount but different merchant
            dupe_row = row.copy()
            dupe_row["pa_transaction_id"] = generate_payasia_ref()
            dupe_row["store_id"] = f"PA-M-{random.choice(MERCHANT_IDS)}"
            dupe_row["external_ref"] = ""
            rows.append(dupe_row)

        rows.append(row)

    # Processor-only transactions
    for txn in transactions:
        scenario = scenarios.get(txn["index"], "clean_match")
        if scenario == "unmatched_processor" and txn["processor"] == "payasia":
            fake_date = random_timestamp(
                datetime(2024, 1, 1, tzinfo=UTC),
                datetime(2024, 2, 28, tzinfo=UTC)
            )
            gross = generate_amount("IDR")
            fee = (gross * Decimal("0.012")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            rows.append({
                "pa_transaction_id": generate_payasia_ref(),
                "external_ref": "",
                "store_id": f"PA-M-{random.choice(MERCHANT_IDS)}",
                "txn_date_utc": fake_date.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                "settle_date_utc": (fake_date + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                "original_amount": str(gross),
                "currency_code": "IDR",
                "charges": str(fee),
                "remitted_amount": str(gross - fee),
                "instrument_type": "EW",
                "txn_status": "S",
                "arn_number": "",
            })

    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"  Generated {len(rows)} records -> {filepath}")


def generate_globalcard(transactions: list[dict], scenarios: dict) -> None:
    """Generate GlobalCard clearing CSV."""
    filepath = OUTPUT_DIR / "globalcard_clearing_jan_feb_2024.csv"
    fieldnames = [
        "clearing_ref", "merchant_ref", "card_brand", "last_four",
        "auth_code", "transaction_amount_usd", "interchange_fee",
        "processing_fee", "net_usd", "transaction_datetime",
        "clearing_date", "status", "arn"
    ]

    rows = []
    gc_seq = 0
    for txn in transactions:
        if txn["processor"] != "globalcard":
            continue

        scenario = scenarios.get(txn["index"], "clean_match")

        if scenario == "unmatched_internal":
            continue

        gc_seq += 1
        clearing_ref = generate_globalcard_ref(gc_seq)
        txn["_processor_ref"] = clearing_ref

        # Merchant ref: uppercased, dashes → underscores
        merchant_ref = txn["internal_id"].upper().replace("-", "_")

        # Amount in USD
        amount_usd = txn["amount"]
        if scenario == "suspicious_amount":
            diff_pct = Decimal(str(random.uniform(0.025, 0.08)))
            amount_usd = amount_usd * (1 + diff_pct) if random.random() < 0.5 else amount_usd * (1 - diff_pct)
            amount_usd = amount_usd.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        # Two fee columns
        interchange_fee = (amount_usd * Decimal("0.018")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        processing_fee = (amount_usd * Decimal("0.007")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        net_usd = amount_usd - interchange_fee - processing_fee

        # Card details
        card_brands = ["VISA", "MASTERCARD", "AMEX", "JCB"]
        card_brand = random.choice(card_brands)
        last_four = f"{random.randint(1000, 9999)}"

        # Status
        status = status_to_globalcard(txn["status"])
        if scenario == "suspicious_status":
            if txn["status"] == "settled":
                status = "REVERSED"
            else:
                status = "CLEARED"

        # Timestamps: UTC ISO 8601 no millis
        txn_datetime = txn["created_at"].astimezone(UTC)
        if scenario == "suspicious_timestamp":
            shift_hours = random.randint(73, 168)
            txn_datetime = txn_datetime + timedelta(hours=shift_hours)

        clearing_date = (txn_datetime + timedelta(days=random.randint(1, 3))).strftime("%Y-%m-%d")

        auth_code = txn.get("auth_code", "")

        row = {
            "clearing_ref": clearing_ref,
            "merchant_ref": merchant_ref,
            "card_brand": card_brand,
            "last_four": last_four,
            "auth_code": auth_code,
            "transaction_amount_usd": str(amount_usd),
            "interchange_fee": str(interchange_fee),
            "processing_fee": str(processing_fee),
            "net_usd": str(net_usd),
            "transaction_datetime": txn_datetime.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "clearing_date": clearing_date,
            "status": status,
            "arn": txn.get("arn", ""),
        }

        if scenario == "suspicious_duplicate":
            rows.append(row)

        rows.append(row)

    # Processor-only transactions
    for txn in transactions:
        scenario = scenarios.get(txn["index"], "clean_match")
        if scenario == "unmatched_processor" and txn["processor"] == "globalcard":
            gc_seq += 1
            fake_date = random_timestamp(
                datetime(2024, 1, 1, tzinfo=UTC),
                datetime(2024, 2, 28, tzinfo=UTC)
            )
            gross = generate_amount("USD")
            i_fee = (gross * Decimal("0.018")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            p_fee = (gross * Decimal("0.007")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            rows.append({
                "clearing_ref": generate_globalcard_ref(gc_seq),
                "merchant_ref": "",
                "card_brand": "VISA",
                "last_four": f"{random.randint(1000,9999)}",
                "auth_code": ''.join(random.choices(string.ascii_uppercase + string.digits, k=6)),
                "transaction_amount_usd": str(gross),
                "interchange_fee": str(i_fee),
                "processing_fee": str(p_fee),
                "net_usd": str(gross - i_fee - p_fee),
                "transaction_datetime": fake_date.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "clearing_date": (fake_date + timedelta(days=2)).strftime("%Y-%m-%d"),
                "status": "CLEARED",
                "arn": ''.join(random.choices(string.digits, k=23)),
            })

    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"  Generated {len(rows)} records -> {filepath}")


def generate_test_data_readme(scenarios: dict) -> None:
    """Generate README documenting test data."""
    filepath = OUTPUT_DIR / "README.md"

    # Count scenarios
    counts = {}
    for s in scenarios.values():
        counts[s] = counts.get(s, 0) + 1

    content = f"""# Test Data Documentation

## Overview
Generated by `seed_data.py` with random seed {RANDOM_SEED} for reproducibility.
Contains 500 ground truth transactions spanning January 1 - February 28, 2024.

## Scenario Distribution

| Scenario | Count | Percentage |
|----------|-------|------------|
| Clean matches | {counts.get('clean_match', 0)} | {counts.get('clean_match', 0) / 5:.1f}% |
| Unmatched (internal only) | {counts.get('unmatched_internal', 0)} | {counts.get('unmatched_internal', 0) / 5:.1f}% |
| Unmatched (processor only) | {counts.get('unmatched_processor', 0)} | {counts.get('unmatched_processor', 0) / 5:.1f}% |
| Suspicious - amount diff | {counts.get('suspicious_amount', 0)} | {counts.get('suspicious_amount', 0) / 5:.1f}% |
| Suspicious - status conflict | {counts.get('suspicious_status', 0)} | {counts.get('suspicious_status', 0) / 5:.1f}% |
| Suspicious - timestamp gap | {counts.get('suspicious_timestamp', 0)} | {counts.get('suspicious_timestamp', 0) / 5:.1f}% |
| Suspicious - duplicate IDs | {counts.get('suspicious_duplicate', 0)} | {counts.get('suspicious_duplicate', 0) / 5:.1f}% |
| Edge - null fields | {counts.get('edge_null_fields', 0)} | {counts.get('edge_null_fields', 0) / 5:.1f}% |
| Edge - large amounts | {counts.get('edge_large_amount', 0)} | {counts.get('edge_large_amount', 0) / 5:.1f}% |
| Edge - same amount/diff merchant | {counts.get('edge_same_amount_diff_merchant', 0)} | {counts.get('edge_same_amount_diff_merchant', 0) / 5:.1f}% |
| Edge - unicode chars | {counts.get('edge_unicode', 0)} | {counts.get('edge_unicode', 0) / 5:.1f}% |

## File Formats

### kusuma_internal_jan_feb_2024.csv
- **Source**: Kusuma internal system (source of truth)
- **Records**: 500
- **Format**: CSV
- **Timestamps**: Jakarta time (UTC+7), format: YYYY-MM-DD HH:MM:SS
- **Key fields**: internal_id, amount, currency, status, processor_ref

### tokopay_settlement_jan_feb_2024.csv
- **Source**: TokoPay (Indonesian payment processor)
- **Format**: CSV
- **Timestamps**: Jakarta time, format: DD/MM/YYYY HH:mm (no seconds)
- **Status codes**: 00=success, 05=refunded, 12=chargeback, 99=failed
- **Fees**: 2.5% cards, 1.5% e-wallets
- **Messiness**: Rounds amounts to nearest 100 IDR, settlement delay 1-3 days, fuzzy refs

### danalink_settlement_jan_feb_2024.json
- **Source**: DanaLink (Indonesian e-wallet/bank processor)
- **Format**: JSON array
- **Timestamps**: Unix epoch milliseconds
- **Status values**: COMPLETED, REFUNDED, REVERSED, PENDING
- **Fees**: Flat IDR 2,500 + 1% of amount
- **Messiness**: INV- prefix on order refs, amounts off by 1-500 IDR, ~3% null order_reference

### payasia_report_jan_feb_2024.csv
- **Source**: PayAsia (Regional SEA processor)
- **Format**: CSV
- **Timestamps**: UTC, ISO 8601 with milliseconds
- **Status codes**: S=settled, R=refunded, C=chargeback, V=void
- **Fees**: 2.8% cards, 1.2% others
- **Messiness**: Whitespace in external_ref, different merchant ID scheme (PA-M-prefix), USD in minor units sometimes

### globalcard_clearing_jan_feb_2024.csv
- **Source**: GlobalCard (International card processor)
- **Format**: CSV
- **Timestamps**: UTC, ISO 8601 (no milliseconds)
- **Status values**: CLEARED, REVERSED, DISPUTED
- **Fees**: Two columns (interchange_fee + processing_fee)
- **Messiness**: Merchant ref uppercased with underscores, USD amounts (FX differences)
"""
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)

    print(f"  Generated README -> {filepath}")


def main():
    """Generate all test data files."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("Generating base transactions...")
    transactions = generate_base_transactions()

    print("Assigning scenarios...")
    scenarios = assign_scenarios(transactions)

    # Pre-assign processor refs by generating them in processor generators
    # We need to generate processors first, then internal (since internal needs processor refs)
    print("Generating processor reports...")
    generate_tokopay(transactions, scenarios)
    generate_danalink(transactions, scenarios)
    generate_payasia(transactions, scenarios)
    generate_globalcard(transactions, scenarios)

    print("Generating Kusuma internal records...")
    generate_kusuma_internal(transactions, scenarios)

    print("Generating documentation...")
    generate_test_data_readme(scenarios)

    print("\nDone! All test data files written to test_data/")

    # Print summary
    processor_counts = {}
    for txn in transactions:
        p = txn["processor"]
        processor_counts[p] = processor_counts.get(p, 0) + 1

    print("\nProcessor distribution:")
    for p, c in sorted(processor_counts.items()):
        print(f"  {p}: {c} transactions")

    scenario_counts = {}
    for s in scenarios.values():
        scenario_counts[s] = scenario_counts.get(s, 0) + 1
    print("\nScenario distribution:")
    for s, c in sorted(scenario_counts.items()):
        print(f"  {s}: {c}")


if __name__ == "__main__":
    main()
