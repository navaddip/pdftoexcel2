"""Validator: Aggregates validation metrics into formatted audit summaries."""

from typing import Dict, List
from src.cross_verifier import CrossVerifier
from src.models import (
    CheckpointResult,
    ExtractionError,
    GroundTruthSummary,
    ValidationReport,
    VoterRecord,
)


class PipelineValidator:
    """Consolidates cross-verification assertions into a comprehensive validation report."""

    def __init__(self, ground_truth: GroundTruthSummary = None, known_sections: List[str] = None):
        self.verifier = CrossVerifier(ground_truth, known_sections)

    def validate_dataset(
        self,
        records: List[VoterRecord],
        errors: List[ExtractionError],
        page_card_counts: Dict[int, int],
        total_cards_detected: int
    ) -> ValidationReport:
        """Run all verification checkpoints and produce full ValidationReport."""

        # Checkpoint A (Per-card) audit summary
        invalid_card_count = 0
        for r in records:
            valid, _ = self.verifier.run_checkpoint_a_card(r)
            if not valid:
                invalid_card_count += 1

        cp_a = CheckpointResult(
            checkpoint_name="Checkpoint A: Per-Card Completeness",
            passed=invalid_card_count == 0,
            details=f"Audited {len(records)} records. {invalid_card_count} records have missing mandatory fields.",
            metrics={"invalid_records": invalid_card_count}
        )

        # Checkpoint B (Per-page & Section)
        cp_b = self.verifier.run_checkpoint_b_page_and_section(records, page_card_counts)

        # Checkpoint C (Document Ground Truth & Closure)
        report, cp_c = self.verifier.run_checkpoint_c_ground_truth(records, errors, total_cards_detected)

        report.checkpoints = [cp_a, cp_b, cp_c]
        report.is_valid = cp_a.passed and cp_b.passed and cp_c.passed
        return report
