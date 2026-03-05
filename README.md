# Kusuma Reconciliation Tool

A full-stack transaction reconciliation engine for Kusuma Marketplace. It ingests transaction data from multiple payment processors, normalizes it into a unified format, and runs a multi-pass matching algorithm to identify matches, discrepancies, and suspicious transactions.

## Overview

Payment reconciliation is the process of comparing internal transaction records against settlement reports from external payment processors to ensure every transaction is accounted for. This tool automates that process across four Southeast Asian payment processors, each with different file formats, timestamp conventions, ID schemes, and data quirks.

**Key capabilities:**
- Parse 5 different data sources (1 internal + 4 processors) with format-specific handling
- Normalize all records into a unified schema with UTC timestamps, standardized statuses, and consistent IDs
- Run a 5-pass matching algorithm (exact ID, fuzzy ID, ARN, composite scoring, classification)
- Surface discrepancies with severity levels and human-readable explanations
- Interactive dashboard with filters, charts, and side-by-side comparison views

## Setup Instructions

### Prerequisites
- Python 3.9+
- Node.js 18+

### Backend

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Generate test data
python seed_data.py

# Start the API server
uvicorn main:app --reload
```

The API runs at `http://localhost:8000`. API docs at `http://localhost:8000/docs`.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

The dashboard runs at `http://localhost:5173`.

### Quick Start

1. Start both servers (backend + frontend)
2. Click **Upload Data** > **Load Test Data** on the dashboard
3. Click **Run Reconciliation**
4. Explore results — click any row to see the side-by-side comparison

## Architecture

```
Browser (React) <--HTTP--> FastAPI <--SQLAlchemy--> SQLite
                              |
                          Parsers (5 sources)
                              |
                          Normalizer
                              |
                          Matcher (5-pass)
```

**Data flow:**
1. User uploads files or loads seed data via the API
2. Source-specific parsers validate and extract records
3. Normalizer converts everything to a unified schema (UTC times, standardized statuses, consistent IDs)
4. All normalized transactions are stored in SQLite
5. Reconciliation engine runs the 5-pass matcher against internal vs. processor records
6. Results (matches, discrepancies, unmatched) are stored and served to the frontend

**Backend** — Python/FastAPI with SQLAlchemy ORM. Each processor has its own parser class implementing a common interface. The reconciliation engine is stateless — it reads from the DB, computes matches, and writes results back.

**Frontend** — React (Vite) with Tailwind CSS. Recharts for the processor breakdown chart. Axios for API communication. The Vite dev server proxies `/api` requests to the backend.

## Matching Algorithm

The matching engine uses a 5-pass strategy, running each pass on the remaining unmatched transactions from the previous pass.

### Pass 1: Exact ID Match

Compares the normalized `internal_ref` from processor records against the `source_id` from internal records. IDs are normalized by stripping common prefixes (`KSM-`, `INV-`, `TP`, `DL-`, `PA`, `GC-`), lowercasing, and removing separators.

- Match found: **High confidence (95%)**

### Pass 2: Fuzzy ID Match (Levenshtein)

For remaining unmatched records that have an `internal_ref`, compute edit distance between normalized IDs. Requires:
- Levenshtein distance <= 3 edits
- Amount within 5% tolerance

- Match found: **Medium confidence (75-80%)**

### Pass 3: ARN Cross-Reference

For card transactions, match on Acquirer Reference Number (ARN) if available in both internal and processor records. ARNs are unique per transaction across all systems.

- Match found: **High confidence (95%)** regardless of other fields

### Pass 4: Composite Scoring

For all remaining unmatched records, compute a pairwise score:

| Factor | Max Points | Scoring |
|--------|-----------|---------|
| Amount similarity | 40 | 0%=40, <1%=35, <3%=25, <5%=15 |
| Time proximity | 25 | <1h=25, <24h=20, <72h=15, <120h=5 |
| Merchant match | 15 | Exact=15, partial=10 |
| Payment method | 10 | Exact=10 |
| Currency match | 5 | Exact=5 |
| ID similarity | 5 | Levenshtein ratio * 5 |

**Threshold:** Score >= 70 is a match candidate. Greedy best-match assignment (highest scores first) prevents duplicate assignments.

The amount comparison is fee-aware — if the processor provides a net amount, it compares `internal.gross` vs `processor.net` as well, using whichever gives the better match.

### Pass 5: Classification

After matching, each pair is classified:
- **Matched** — Clean match, minor formatting differences only
- **Suspicious** — Matched but has concerning discrepancies:
  - Amount difference > 2% (high severity)
  - Status conflict, e.g. settled vs refunded (high severity)
  - Timestamp gap > 72 hours (medium severity)
  - Multiple medium-severity discrepancies
- **Unmatched (Internal)** — In Kusuma's records but no processor match
- **Unmatched (Processor)** — In processor report but no internal match

Each discrepancy includes the field name, both values, severity level, and a computed delta.

## Test Data

Generated by `seed_data.py` with a fixed random seed (42) for reproducibility.

### 500 Ground Truth Transactions
- Date range: January 1 – February 28, 2024
- Amounts: IDR 15,000 – 25,000,000 (realistic e-commerce distribution)
- Currency: 90% IDR, 10% USD
- Payment methods: Cards 40%, E-wallet 35%, Bank transfer 25%
- 50 unique merchants

### Processor Formats

| Processor | Format | Timezone | Records | Key Quirks |
|-----------|--------|----------|---------|------------|
| **Kusuma Internal** | CSV | Jakarta (UTC+7) | 500 | Source of truth; some missing processor refs |
| **TokoPay** | CSV | Jakarta, DD/MM/YYYY HH:mm | ~193 | Rounds to nearest 100 IDR; 1-3 day settlement delay; fuzzy refs |
| **DanaLink** | JSON | Epoch milliseconds | ~127 | INV- prefix on order refs; 1-500 IDR rounding; ~3% null refs; 30min timestamp drift |
| **PayAsia** | CSV | UTC, ISO 8601 + millis | ~122 | Whitespace in refs; PA-M- merchant prefix; USD sometimes in cents |
| **GlobalCard** | CSV | UTC, ISO 8601 | ~38 | Uppercased refs with underscores; USD amounts; two fee columns |

### Scenario Distribution

| Scenario | Count | Description |
|----------|-------|-------------|
| Clean matches | 375 (75%) | Exists in both systems, clearly matchable |
| Unmatched internal | 50 (10%) | In Kusuma only — never settled at processor |
| Unmatched processor | 25 (5%) | In processor only — Kusuma missed recording it |
| Suspicious - amount | 15 (3%) | Amount difference > 2% |
| Suspicious - status | 10 (2%) | Status conflict between systems |
| Suspicious - timestamp | 10 (2%) | Time gap > 72 hours |
| Suspicious - duplicate | 5 (1%) | Duplicate transaction IDs |
| Edge cases | 10 (2%) | Null fields, large amounts, same-amount/different-merchant, unicode |

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/upload` | Upload a transaction file (multipart form) |
| `POST` | `/api/upload/seed` | Load pre-generated test data |
| `POST` | `/api/reconciliation/run` | Run the matching engine |
| `GET` | `/api/reconciliation/results` | Paginated match results (filter by status) |
| `GET` | `/api/reconciliation/summary` | Summary stats, processor breakdown |
| `GET` | `/api/transactions` | List transactions with filters |
| `GET` | `/api/transactions/{id}` | Single transaction detail |
| `GET` | `/api/transactions/{id}/comparison` | Side-by-side comparison |

**Transaction filters:** `status`, `source`, `date_from`, `date_to`, `amount_min`, `amount_max`, `search`, `payment_method`, `page`, `per_page`

## Trade-offs & Future Improvements

### Current Limitations
- **In-memory matching** — The composite scoring pass computes pairwise scores between all unmatched records. Fine for 500 transactions, but O(n*m) won't scale to millions. Would need blocking/bucketing by date range or merchant first.
- **Single-user** — No authentication or multi-tenancy. All data is in a single SQLite database.
- **No real FX conversion** — USD transactions are compared by face value. A real system would fetch historical FX rates and convert to a common currency.
- **SQLite** — Good for a demo, but amounts stored as strings to preserve Decimal precision. Production would use PostgreSQL with NUMERIC columns.

### With More Time
- **Machine learning for match prediction** — Train a classifier on confirmed matches to improve the composite scoring weights
- **Real-time webhook ingestion** — Stream processor settlement files as they arrive instead of batch upload
- **Multi-currency FX integration** — Pull historical rates from an exchange rate API for accurate cross-currency comparison
- **Audit trail** — Log every match decision with timestamp and user for compliance
- **User authentication** — Role-based access (viewer, reviewer, admin)
- **Bulk actions** — Mark multiple transactions as verified/ignored in one operation
- **Export** — CSV/PDF download of filtered results for reporting
- **Configurable rules UI** — Let users adjust matching thresholds from the frontend

## Screenshots

[Dashboard with summary cards and processor breakdown chart]

[Transaction table with status badges and pagination]

[Discrepancy detail modal with side-by-side comparison]
