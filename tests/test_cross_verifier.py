"""Unit tests for CrossVerifier Checkpoints A, B, and C."""

import unittest
from src.config import GROUND_TRUTH_TOTALS, KNOWN_SECTIONS
from src.cross_verifier import CrossVerifier
from src.models import (
    ElectorStatus,
    ExtractionError,
    GenderEnum,
    GroundTruthSummary,
    RelationshipEnum,
    VoterRecord,
)


class TestCrossVerifier(unittest.TestCase):

    def setUp(self):
        self.verifier = CrossVerifier(
            ground_truth=GroundTruthSummary(**GROUND_TRUTH_TOTALS),
            known_sections=KNOWN_SECTIONS
        )

    def test_checkpoint_a_valid_record(self):
        rec = VoterRecord(
            serial_number=1,
            voter_id="WWB1222660",
            name="VENKATESH G",
            gender=GenderEnum.MALE,
            age=34,
            relationship_type=RelationshipEnum.FATHER,
            relative_name="GOPAL G",
        )
        is_valid, missing = self.verifier.run_checkpoint_a_card(rec)
        self.assertTrue(is_valid)
        self.assertEqual(len(missing), 0)

    def test_checkpoint_a_invalid_record(self):
        rec = VoterRecord(
            serial_number=None,
            voter_id="",
            name="",
            gender=None,
        )
        is_valid, missing = self.verifier.run_checkpoint_a_card(rec)
        self.assertFalse(is_valid)
        self.assertIn("serial_number", missing)
        self.assertIn("voter_id", missing)
        self.assertIn("name", missing)
        self.assertIn("gender", missing)

    def test_checkpoint_b_duplicate_detection(self):
        r1 = VoterRecord(
            serial_number=1,
            voter_id="WWB1222660",
            name="VENKATESH G",
            gender=GenderEnum.MALE,
            section_name="1-Giddamakarajapuram 1",
            page_no=3
        )
        r2 = VoterRecord(
            serial_number=1,  # duplicate serial
            voter_id="WWB1222660",  # duplicate epic
            name="VENKATESH G",
            gender=GenderEnum.MALE,
            section_name="1-Giddamakarajapuram 1",
            page_no=3
        )
        cp_b = self.verifier.run_checkpoint_b_page_and_section([r1, r2], page_card_counts={3: 2})
        self.assertFalse(cp_b.passed)
        self.assertEqual(cp_b.metrics["duplicate_serials_count"], 1)
        self.assertEqual(cp_b.metrics["duplicate_epics_count"], 1)

    def test_checkpoint_c_ground_truth_match(self):
        # Construct exact 1139 records matching ground truth
        records = []
        for i in range(1, 1140):
            # 553 males (1..553), 586 females (554..1139)
            gender = GenderEnum.MALE if i <= 553 else GenderEnum.FEMALE
            has_hash = (i == 547)
            status = ElectorStatus.MODIFIED if has_hash else ElectorStatus.ACTIVE
            records.append(VoterRecord(
                serial_number=i,
                voter_id=f"WWB{i:07d}",
                name=f"VOTER {i}",
                gender=gender,
                has_hash_marker=has_hash,
                status=status,
                section_name="1-Giddamakarajapuram 1",
                page_no=3 + (i // 30)
            ))

        report, cp_c = self.verifier.run_checkpoint_c_ground_truth(
            records=records,
            errors=[],
            total_cards_detected=1139
        )

        self.assertTrue(report.is_valid)
        self.assertTrue(report.closure_assertion_passed)
        self.assertTrue(report.match_results["total_electors"])
        self.assertTrue(report.match_results["male"])
        self.assertTrue(report.match_results["female"])
        self.assertTrue(report.match_results["third_gender"])
        self.assertTrue(report.match_results["modifications"])
        self.assertTrue(report.match_results["additions"])
        self.assertTrue(report.match_results["deletions"])


if __name__ == "__main__":
    unittest.main()
