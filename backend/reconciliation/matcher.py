"""
Core multi-pass matching algorithm for transaction reconciliation.

Implements a 5-pass strategy:
  Pass 1: Exact ID match
  Pass 2: Fuzzy ID match (Levenshtein)
  Pass 3: ARN match
  Pass 4: Composite score match
  Pass 5: Classification & discrepancy detection
"""

from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from reconciliation.normalizer import normalize_identifier, normalize_merchant_id
from reconciliation.rules import MatchingConfig

try:
    from Levenshtein import distance as levenshtein_distance, ratio as levenshtein_ratio
except ImportError:
    # Fallback if python-Levenshtein not installed
    def levenshtein_distance(s1: str, s2: str) -> int:
        if len(s1) < len(s2):
            return levenshtein_distance(s2, s1)
        if len(s2) == 0:
            return len(s1)
        prev_row = range(len(s2) + 1)
        for i, c1 in enumerate(s1):
            curr_row = [i + 1]
            for j, c2 in enumerate(s2):
                insertions = prev_row[j + 1] + 1
                deletions = curr_row[j] + 1
                substitutions = prev_row[j] + (c1 != c2)
                curr_row.append(min(insertions, deletions, substitutions))
            prev_row = curr_row
        return prev_row[-1]

    def levenshtein_ratio(s1: str, s2: str) -> float:
        if not s1 and not s2:
            return 1.0
        max_len = max(len(s1), len(s2))
        if max_len == 0:
            return 1.0
        return 1.0 - levenshtein_distance(s1, s2) / max_len


class Discrepancy:
    """A specific field-level discrepancy between matched records."""

    def __init__(self, field: str, internal_value: str, processor_value: str,
                 severity: str, delta: Optional[str] = None):
        self.field = field
        self.internal_value = internal_value
        self.processor_value = processor_value
        self.severity = severity  # "low", "medium", "high"
        self.delta = delta

    def to_dict(self) -> dict:
        return {
            "field": self.field,
            "internal_value": self.internal_value,
            "processor_value": self.processor_value,
            "severity": self.severity,
            "delta": self.delta,
        }


class MatchResult:
    """Result of matching a single transaction pair."""

    def __init__(self, status: str, confidence: float,
                 internal_record=None, processor_record=None,
                 match_method: Optional[str] = None,
                 suggested_reason: Optional[str] = None):
        self.status = status
        self.confidence = confidence
        self.internal_record = internal_record
        self.processor_record = processor_record
        self.discrepancies: list[Discrepancy] = []
        self.match_method = match_method
        self.suggested_reason = suggested_reason

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "confidence": self.confidence,
            "match_method": self.match_method,
            "suggested_reason": self.suggested_reason,
            "discrepancies": [d.to_dict() for d in self.discrepancies],
        }


class TransactionMatcher:
    """Multi-pass transaction matching engine."""

    def __init__(self, config: Optional[MatchingConfig] = None):
        self.config = config or MatchingConfig()

    def match(self, internal_txns: list, processor_txns: list) -> list[MatchResult]:
        """
        Run the full multi-pass matching algorithm.

        Args:
            internal_txns: List of normalized internal transactions (dicts with DB id)
            processor_txns: List of normalized processor transactions (dicts with DB id)

        Returns:
            List of MatchResult objects
        """
        results = []

        # Build working sets (keyed by DB id)
        unmatched_internal = {t["id"]: t for t in internal_txns}
        unmatched_processor = {t["id"]: t for t in processor_txns}

        # Pass 1: Exact ID Match
        pass1_matches = self._pass_exact_id(unmatched_internal, unmatched_processor)
        for int_id, proc_id, confidence in pass1_matches:
            int_rec = unmatched_internal.pop(int_id)
            proc_rec = unmatched_processor.pop(proc_id)
            result = MatchResult(
                status="matched", confidence=confidence,
                internal_record=int_rec, processor_record=proc_rec,
                match_method="exact_id",
                suggested_reason="Exact ID match between internal and processor records"
            )
            self._detect_discrepancies(result)
            results.append(result)

        # Pass 2: Fuzzy ID Match
        pass2_matches = self._pass_fuzzy_id(unmatched_internal, unmatched_processor)
        for int_id, proc_id, confidence in pass2_matches:
            if int_id not in unmatched_internal or proc_id not in unmatched_processor:
                continue
            int_rec = unmatched_internal.pop(int_id)
            proc_rec = unmatched_processor.pop(proc_id)
            result = MatchResult(
                status="matched", confidence=confidence,
                internal_record=int_rec, processor_record=proc_rec,
                match_method="fuzzy_id",
                suggested_reason="Fuzzy ID match (minor character differences)"
            )
            self._detect_discrepancies(result)
            results.append(result)

        # Pass 3: ARN Match
        if self.config.auto_match_on_arn:
            pass3_matches = self._pass_arn(unmatched_internal, unmatched_processor)
            for int_id, proc_id, confidence in pass3_matches:
                if int_id not in unmatched_internal or proc_id not in unmatched_processor:
                    continue
                int_rec = unmatched_internal.pop(int_id)
                proc_rec = unmatched_processor.pop(proc_id)
                result = MatchResult(
                    status="matched", confidence=confidence,
                    internal_record=int_rec, processor_record=proc_rec,
                    match_method="arn",
                    suggested_reason="Matched via Acquirer Reference Number (ARN)"
                )
                self._detect_discrepancies(result)
                results.append(result)

        # Pass 4: Composite Score Match
        pass4_matches = self._pass_composite(unmatched_internal, unmatched_processor)
        for int_id, proc_id, score in pass4_matches:
            if int_id not in unmatched_internal or proc_id not in unmatched_processor:
                continue
            int_rec = unmatched_internal.pop(int_id)
            proc_rec = unmatched_processor.pop(proc_id)
            confidence = score / 100.0
            result = MatchResult(
                status="matched", confidence=confidence,
                internal_record=int_rec, processor_record=proc_rec,
                match_method="composite_score",
                suggested_reason=f"Composite score match ({score:.1f}/100)"
            )
            self._detect_discrepancies(result)
            results.append(result)

        # Pass 5: Classification — upgrade matched with discrepancies to suspicious
        for result in results:
            if result.discrepancies:
                has_high = any(d.severity == "high" for d in result.discrepancies)
                has_medium = any(d.severity == "medium" for d in result.discrepancies)
                if has_high or (has_medium and len(result.discrepancies) > 1):
                    result.status = "suspicious"

        # Remaining unmatched
        for int_id, int_rec in unmatched_internal.items():
            results.append(MatchResult(
                status="unmatched_internal", confidence=0.0,
                internal_record=int_rec, processor_record=None,
                match_method=None,
                suggested_reason="No matching processor record found"
            ))

        for proc_id, proc_rec in unmatched_processor.items():
            results.append(MatchResult(
                status="unmatched_processor", confidence=0.0,
                internal_record=None, processor_record=proc_rec,
                match_method=None,
                suggested_reason="No matching internal record found"
            ))

        return results

    def _pass_exact_id(self, internal: dict, processor: dict) -> list[tuple]:
        """Pass 1: Exact ID match on normalized identifiers."""
        matches = []

        # Build index: normalized internal_ref from processor → processor id
        proc_by_ref = {}
        for pid, prec in processor.items():
            ref = prec.get("internal_ref", "")
            if ref:
                norm = normalize_identifier(ref)
                if norm:
                    proc_by_ref.setdefault(norm, []).append(pid)

        for iid, irec in list(internal.items()):
            norm_id = normalize_identifier(irec.get("source_id", ""))
            if not norm_id:
                continue
            if norm_id in proc_by_ref and proc_by_ref[norm_id]:
                pid = proc_by_ref[norm_id][0]
                if pid in processor:
                    matches.append((iid, pid, 0.95))
                    proc_by_ref[norm_id].pop(0)

        return matches

    def _pass_fuzzy_id(self, internal: dict, processor: dict) -> list[tuple]:
        """Pass 2: Fuzzy ID match using Levenshtein distance."""
        matches = []
        max_dist = self.config.fuzzy_id_max_distance

        # Only try fuzzy matching for processor records with internal_ref
        proc_refs = []
        for pid, prec in processor.items():
            ref = prec.get("internal_ref", "")
            if ref:
                proc_refs.append((pid, normalize_identifier(ref)))

        for iid, irec in list(internal.items()):
            norm_id = normalize_identifier(irec.get("source_id", ""))
            if not norm_id:
                continue

            best_match = None
            best_dist = max_dist + 1

            for pid, proc_norm in proc_refs:
                if pid not in processor:
                    continue
                dist = levenshtein_distance(norm_id, proc_norm)
                if dist <= max_dist and dist < best_dist:
                    # Also check amount is within tolerance
                    int_amount = Decimal(str(irec.get("amount_gross", 0)))
                    proc_amount = Decimal(str(processor[pid].get("amount_gross", 0)))
                    if int_amount > 0:
                        diff_pct = abs(int_amount - proc_amount) / int_amount * 100
                        if diff_pct <= self.config.max_amount_diff_pct:
                            best_match = pid
                            best_dist = dist

            if best_match is not None:
                confidence = 0.80 - (best_dist * 0.05)
                matches.append((iid, best_match, confidence))

        return matches

    def _pass_arn(self, internal: dict, processor: dict) -> list[tuple]:
        """Pass 3: Match on Acquirer Reference Number (ARN)."""
        matches = []

        # Build ARN index from processor
        proc_by_arn = {}
        for pid, prec in processor.items():
            arn = prec.get("arn", "")
            if arn:
                proc_by_arn.setdefault(arn.strip(), []).append(pid)

        for iid, irec in list(internal.items()):
            arn = irec.get("arn", "")
            if not arn:
                # Check if ARN is in raw_data
                raw = irec.get("raw_data", {})
                arn = raw.get("arn", "") if raw else ""
            if arn and arn.strip() in proc_by_arn:
                candidates = proc_by_arn[arn.strip()]
                if candidates:
                    pid = candidates[0]
                    if pid in processor:
                        matches.append((iid, pid, 0.95))
                        candidates.pop(0)

        return matches

    def _pass_composite(self, internal: dict, processor: dict) -> list[tuple]:
        """Pass 4: Composite score matching."""
        if not internal or not processor:
            return []

        # Compute scores for all pairs
        candidates = []
        for iid, irec in internal.items():
            for pid, prec in processor.items():
                score = self._compute_match_score(irec, prec)
                if score >= self.config.min_composite_score:
                    candidates.append((iid, pid, score))

        # Greedy best-match (sorted by score descending)
        candidates.sort(key=lambda x: x[2], reverse=True)

        matched_internal = set()
        matched_processor = set()
        matches = []

        for iid, pid, score in candidates:
            if iid in matched_internal or pid in matched_processor:
                continue
            matches.append((iid, pid, score))
            matched_internal.add(iid)
            matched_processor.add(pid)

        return matches

    def _compute_match_score(self, internal: dict, processor: dict) -> float:
        """
        Compute a match score between an internal and processor transaction.

        Scoring weights:
          - Amount similarity: max 40 points
          - Time proximity: max 25 points
          - Merchant match: max 15 points
          - Payment method match: max 10 points
          - Currency match: max 5 points
          - Partial ID similarity: max 5 points

        Total: max 100 points
        """
        score = 0.0

        # --- Amount similarity (max 40) ---
        int_amount = Decimal(str(internal.get("amount_gross", 0)))
        proc_amount = Decimal(str(processor.get("amount_gross", 0)))

        if int_amount > 0:
            amount_diff_pct = float(abs(int_amount - proc_amount) / int_amount * 100)

            # Also try gross vs net comparison (fee-aware)
            proc_net = processor.get("amount_net")
            if proc_net:
                proc_net = Decimal(str(proc_net))
                net_diff_pct = float(abs(int_amount - proc_net) / int_amount * 100)
                # Use whichever gives better match
                amount_diff_pct = min(amount_diff_pct, net_diff_pct)

            if amount_diff_pct == 0:
                score += 40
            elif amount_diff_pct < 1:
                score += 35
            elif amount_diff_pct < 3:
                score += 25
            elif amount_diff_pct < 5:
                score += 15
            elif amount_diff_pct < 10:
                score += 5

        # --- Time proximity (max 25) ---
        int_time = internal.get("transaction_time")
        proc_time = processor.get("transaction_time")

        if int_time and proc_time:
            if isinstance(int_time, str):
                int_time = datetime.fromisoformat(int_time.replace("Z", "+00:00"))
            if isinstance(proc_time, str):
                proc_time = datetime.fromisoformat(proc_time.replace("Z", "+00:00"))
            time_diff_hours = abs((int_time - proc_time).total_seconds()) / 3600
            if time_diff_hours < 1:
                score += 25
            elif time_diff_hours < 24:
                score += 20
            elif time_diff_hours < 72:
                score += 15
            elif time_diff_hours < 120:
                score += 5

        # --- Merchant match (max 15) ---
        int_merchant = normalize_merchant_id(internal.get("merchant_id", ""), "internal")
        proc_merchant = normalize_merchant_id(processor.get("merchant_id", ""), processor.get("source", ""))

        if int_merchant and proc_merchant and int_merchant == proc_merchant:
            score += 15
        elif int_merchant and proc_merchant:
            # Partial match
            if int_merchant in proc_merchant or proc_merchant in int_merchant:
                score += 10

        # --- Payment method match (max 10) ---
        if internal.get("payment_method") == processor.get("payment_method"):
            score += 10

        # --- Currency match (max 5) ---
        if internal.get("currency") == processor.get("currency"):
            score += 5

        # --- Partial ID similarity (max 5) ---
        int_id = normalize_identifier(internal.get("source_id", ""))
        proc_ref = normalize_identifier(processor.get("internal_ref", "") or "")

        if int_id and proc_ref:
            similarity = levenshtein_ratio(int_id, proc_ref)
            score += similarity * 5

        return score

    def _detect_discrepancies(self, result: MatchResult) -> None:
        """Detect field-level discrepancies between matched records."""
        if not result.internal_record or not result.processor_record:
            return

        internal = result.internal_record
        processor = result.processor_record

        # Amount discrepancy
        int_amount = Decimal(str(internal.get("amount_gross", 0)))
        proc_amount = Decimal(str(processor.get("amount_gross", 0)))

        if int_amount > 0 and proc_amount > 0:
            diff = proc_amount - int_amount
            diff_pct = float(abs(diff) / int_amount * 100)

            if diff_pct > self.config.suspicious_amount_diff_pct:
                severity = "high" if diff_pct > 5 else "medium"
                result.discrepancies.append(Discrepancy(
                    field="amount",
                    internal_value=f"{internal.get('currency', '')} {int_amount}",
                    processor_value=f"{processor.get('currency', '')} {proc_amount}",
                    severity=severity,
                    delta=f"{diff:+} ({diff_pct:.1f}%)"
                ))
            elif diff_pct > 0.1:
                result.discrepancies.append(Discrepancy(
                    field="amount",
                    internal_value=f"{internal.get('currency', '')} {int_amount}",
                    processor_value=f"{processor.get('currency', '')} {proc_amount}",
                    severity="low",
                    delta=f"{diff:+} ({diff_pct:.1f}%)"
                ))

        # Status discrepancy
        int_status = internal.get("status", "").lower()
        proc_status = processor.get("status", "").lower()

        if int_status and proc_status and int_status != proc_status:
            # Status conflicts are high severity
            conflict_pairs = {
                ("settled", "refunded"), ("refunded", "settled"),
                ("settled", "chargebacked"), ("chargebacked", "settled"),
            }
            severity = "high" if (int_status, proc_status) in conflict_pairs else "medium"
            result.discrepancies.append(Discrepancy(
                field="status",
                internal_value=int_status,
                processor_value=proc_status,
                severity=severity,
                delta=None
            ))

        # Timestamp discrepancy
        int_time = internal.get("transaction_time")
        proc_time = processor.get("transaction_time")

        if int_time and proc_time:
            if isinstance(int_time, str):
                int_time = datetime.fromisoformat(int_time.replace("Z", "+00:00"))
            if isinstance(proc_time, str):
                proc_time = datetime.fromisoformat(proc_time.replace("Z", "+00:00"))
            time_diff_hours = abs((int_time - proc_time).total_seconds()) / 3600

            if time_diff_hours > self.config.suspicious_time_diff_hours:
                result.discrepancies.append(Discrepancy(
                    field="timestamp",
                    internal_value=str(int_time.isoformat()),
                    processor_value=str(proc_time.isoformat()),
                    severity="medium",
                    delta=f"{time_diff_hours:.1f} hours"
                ))

        # Merchant discrepancy
        int_merchant = normalize_merchant_id(internal.get("merchant_id", ""), "internal")
        proc_merchant = normalize_merchant_id(processor.get("merchant_id", ""), processor.get("source", ""))

        if int_merchant and proc_merchant and int_merchant != proc_merchant:
            result.discrepancies.append(Discrepancy(
                field="merchant",
                internal_value=int_merchant,
                processor_value=proc_merchant,
                severity="medium",
                delta=None
            ))
