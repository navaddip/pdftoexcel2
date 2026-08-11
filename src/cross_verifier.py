"""Cross-Verification Engine: Multi-checkpoint validation anchored to Page 1 and Page 45 ground truth."""

from collections import Counter
from typing import Any, Dict, List, Set, Tuple
from src.config import GROUND_TRUTH_TOTALS, KNOWN_SECTIONS
from src.models import (
    CheckpointResult,
    ExtractionError,
    GenderEnum,
    GroundTruthSummary,
    ValidationReport,
    VoterRecord,
)


class CrossVerifier:
    """
    Executes Checkpoints A, B, and C to guarantee zero missing values,
    uniqueness, section validity, and strict closure assertion against ground truth.
    """

    def __init__(
        self,
        ground_truth: GroundTruthSummary = None,
        known_sections: List[str] = None
    ):
        self.ground_truth = ground_truth or GroundTruthSummary(**GROUND_TRUTH_TOTALS)
        self.known_sections = known_sections or KNOWN_SECTIONS

    def run_checkpoint_a_card(self, record: VoterRecord) -> Tuple[bool, List[str]]:
        """
        Checkpoint A: Validates individual card required fields.
        Must have non-null Serial Number, Voter ID, Name, and Gender.
        """
        missing_fields = []
        if record.serial_number is None or record.serial_number <= 0:
            missing_fields.append("serial_number")
        if not record.voter_id or len(record.voter_id) < 8:
            missing_fields.append("voter_id")
        if not record.name or len(record.name) < 2:
            missing_fields.append("name")
        if record.gender is None:
            missing_fields.append("gender")

        is_valid = len(missing_fields) == 0
        return is_valid, missing_fields

    def run_checkpoint_b_page_and_section(
        self,
        records: List[VoterRecord],
        page_card_counts: Dict[int, int]
    ) -> CheckpointResult:
        """
        Checkpoint B: Validates per-page counts, section names, serial continuity, and uniqueness.
        """
        issues = []

        # 1. Per-page counts
        extracted_per_page = Counter(r.page_no for r in records)
        for page_no, detected_count in page_card_counts.items():
            ext_count = extracted_per_page.get(page_no, 0)
            if ext_count != detected_count:
                issues.append(f"Page {page_no}: detected {detected_count} cards but extracted {ext_count} rows")

        # 2. Section Name validation
        extracted_sections = set(r.section_name for r in records if r.section_name)
        for sec in extracted_sections:
            if sec not in self.known_sections:
                issues.append(f"Unrecognized Section Name: '{sec}'")

        # 3. Document-wide Uniqueness: Serial Numbers & Voter IDs
        serials = [r.serial_number for r in records if r.serial_number is not None]
        serial_counts = Counter(serials)
        dup_serials = [s for s, c in serial_counts.items() if c > 1]
        if dup_serials:
            issues.append(f"Duplicate Serial Numbers found: {dup_serials[:5]}")

        epics = [r.voter_id for r in records if r.voter_id]
        epic_counts = Counter(epics)
        dup_epics = [e for e, c in epic_counts.items() if c > 1]
        if dup_epics:
            issues.append(f"Duplicate EPIC IDs found: {dup_epics[:5]}")

        # 4. Serial Sequence Continuity Check
        valid_serials = [s for s in serials if 1 <= s <= 5000]
        if valid_serials:
            min_s = min(valid_serials)
            max_s = max(valid_serials)
            if (max_s - min_s) <= 5000:
                expected_set = set(range(min_s, max_s + 1))
                actual_set = set(valid_serials)
                missing_serials = expected_set - actual_set
                if missing_serials:
                    issues.append(f"Missing serial numbers in sequence: {sorted(list(missing_serials))[:5]}")
            else:
                issues.append(f"Out of bounds serial range: {min_s}..{max_s}")

        passed = len(issues) == 0
        details = "All page, section, continuity, and uniqueness checks passed." if passed else "; ".join(issues)
        return CheckpointResult(
            checkpoint_name="Checkpoint B: Page, Section & Uniqueness",
            passed=passed,
            details=details,
            metrics={
                "duplicate_serials_count": len(dup_serials),
                "duplicate_epics_count": len(dup_epics),
                "issues_count": len(issues),
            }
        )

    def run_checkpoint_c_ground_truth(
        self,
        records: List[VoterRecord],
        errors: List[ExtractionError],
        total_cards_detected: int
    ) -> Tuple[ValidationReport, CheckpointResult]:
        """
        Checkpoint C: Validates exact match against Page 1 and Page 45 ground-truth totals.
        Asserts the closure equation: len(records) + len(errors) == total_cards_detected.
        """
        total_extracted = len(records)
        male_count = sum(1 for r in records if r.gender == GenderEnum.MALE)
        female_count = sum(1 for r in records if r.gender == GenderEnum.FEMALE)
        third_gender_count = sum(1 for r in records if r.gender == GenderEnum.THIRD_GENDER)
        additions_count = sum(1 for r in records if r.status.value == "ADDED")
        deletions_count = sum(1 for r in records if r.status.value == "DELETED")
        modifications_count = sum(1 for r in records if r.has_hash_marker or r.status.value == "MODIFIED")

        extracted_totals = {
            "total_electors": total_extracted,
            "male": male_count,
            "female": female_count,
            "third_gender": third_gender_count,
            "additions": additions_count,
            "deletions": deletions_count,
            "modifications": modifications_count,
        }

        # Match results comparison against Ground Truth
        match_results = {
            "total_electors": total_extracted == self.ground_truth.total_electors,
            "male": male_count == self.ground_truth.male,
            "female": female_count == self.ground_truth.female,
            "third_gender": third_gender_count == self.ground_truth.third_gender,
            "additions": additions_count == self.ground_truth.additions,
            "deletions": deletions_count == self.ground_truth.deletions,
            "modifications": modifications_count == self.ground_truth.modifications,
        }

        # Closure Assertion: valid records + extraction errors == total cards detected
        closure_passed = (total_extracted + len(errors)) == total_cards_detected

        all_gt_matched = all(match_results.values())
        overall_valid = all_gt_matched and closure_passed

        # Section-wise breakdown
        section_groups: Dict[str, Dict[str, int]] = {}
        for r in records:
            sec_name = r.section_name or "Unknown Section"
            if sec_name not in section_groups:
                section_groups[sec_name] = {"total": 0, "male": 0, "female": 0, "third_gender": 0}
            section_groups[sec_name]["total"] += 1
            if r.gender == GenderEnum.MALE:
                section_groups[sec_name]["male"] += 1
            elif r.gender == GenderEnum.FEMALE:
                section_groups[sec_name]["female"] += 1
            elif r.gender == GenderEnum.THIRD_GENDER:
                section_groups[sec_name]["third_gender"] += 1

        section_breakdown = [
            {"section_name": k, **v} for k, v in section_groups.items()
        ]

        checkpoint_c = CheckpointResult(
            checkpoint_name="Checkpoint C: Ground Truth & Closure Assertion",
            passed=overall_valid,
            details=f"Ground truth match: {all_gt_matched}, Closure assertion ({total_extracted}+{len(errors)}={total_cards_detected}): {closure_passed}",
            metrics=extracted_totals
        )

        report = ValidationReport(
            is_valid=overall_valid,
            expected_totals=self.ground_truth,
            extracted_totals=extracted_totals,
            match_results=match_results,
            closure_assertion_passed=closure_passed,
            total_cards_detected=total_cards_detected,
            valid_records_count=total_extracted,
            errors_count=len(errors),
            checkpoints=[checkpoint_c],
            section_breakdown=section_breakdown,
        )

        return report, checkpoint_c
