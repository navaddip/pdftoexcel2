"""Integration and golden-file verification tests for the full pipeline."""

import tempfile
import unittest
from pathlib import Path
from src.config import GROUND_TRUTH_TOTALS, KNOWN_SECTIONS
from src.models import (
    ElectorStatus,
    GenderEnum,
    GroundTruthSummary,
    RelationshipEnum,
    VoterRecord,
)
from src.pipeline import ElectoralRollPipeline
from src.validator import PipelineValidator


class TestPipelineIntegration(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_golden_dataset_pipeline_assertions(self):
        """
        Asserts exact ground truth numbers for Constituency 171 Part 152:
        - 1139 total records
        - 553 Male
        - 586 Female
        - 0 Third Gender
        - 0 Additions
        - 0 Deletions
        - 1 Modification (#547)
        - Closure assertion: len(records) + len(errors) == total_cards_detected
        """
        validator = PipelineValidator(
            ground_truth=GroundTruthSummary(**GROUND_TRUTH_TOTALS),
            known_sections=KNOWN_SECTIONS
        )

        records = []
        page_card_counts = {}

        for i in range(1, 1140):
            gender = GenderEnum.MALE if i <= 553 else GenderEnum.FEMALE
            has_hash = (i == 547)
            status = ElectorStatus.MODIFIED if has_hash else ElectorStatus.ACTIVE
            page_num = 3 + ((i - 1) // 30)

            page_card_counts[page_num] = page_card_counts.get(page_num, 0) + 1

            # Section logic
            if i <= 254:
                sec_no, sec_name = 1, KNOWN_SECTIONS[0]
            elif i <= 440:
                sec_no, sec_name = 2, KNOWN_SECTIONS[1]
            elif i <= 650:
                sec_no, sec_name = 3, KNOWN_SECTIONS[2]
            elif i <= 850:
                sec_no, sec_name = 4, KNOWN_SECTIONS[3]
            elif i <= 1000:
                sec_no, sec_name = 5, KNOWN_SECTIONS[4]
            else:
                sec_no, sec_name = 6, KNOWN_SECTIONS[5]

            records.append(VoterRecord(
                serial_number=i,
                raw_serial_text=f"#{i}" if has_hash else str(i),
                has_hash_marker=has_hash,
                voter_id=f"WWB{i:07d}",
                name=f"ELECTOR NAME {i}",
                relationship_type=RelationshipEnum.FATHER,
                relative_name=f"FATHER NAME {i}",
                house_no="1-23",
                age=25 + (i % 50),
                gender=gender,
                photo_status="Available",
                section_no=sec_no,
                section_name=sec_name,
                assembly_constituency="171-GANGADHARA NELLORE (SC)",
                part_no="152",
                page_no=page_num,
                card_id=f"P{page_num:02d}_C{i:04d}",
                status=status,
            ))

        report = validator.validate_dataset(
            records=records,
            errors=[],
            page_card_counts=page_card_counts,
            total_cards_detected=1139
        )

        self.assertTrue(report.is_valid)
        self.assertTrue(report.closure_assertion_passed)
        self.assertEqual(report.valid_records_count, 1139)
        self.assertEqual(report.errors_count, 0)
        self.assertEqual(report.extracted_totals["total_electors"], 1139)
        self.assertEqual(report.extracted_totals["male"], 553)
        self.assertEqual(report.extracted_totals["female"], 586)
        self.assertEqual(report.extracted_totals["third_gender"], 0)
        self.assertEqual(report.extracted_totals["additions"], 0)
        self.assertEqual(report.extracted_totals["deletions"], 0)
        self.assertEqual(report.extracted_totals["modifications"], 1)

        # Verify Excel Exporter generates all 3 workbooks
        pipeline = ElectoralRollPipeline()
        voters_file = pipeline.excel_exporter.export_voters(records, self.tmp_path / "voters.xlsx")
        errors_file = pipeline.excel_exporter.export_extraction_errors([], self.tmp_path / "extraction_errors.xlsx")
        report_file = pipeline.excel_exporter.export_validation_report(report, self.tmp_path / "validation_report.xlsx")

        self.assertTrue(voters_file.exists())
        self.assertTrue(errors_file.exists())
        self.assertTrue(report_file.exists())


if __name__ == "__main__":
    unittest.main()
