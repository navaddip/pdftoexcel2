"""Unit tests for ExcelExporter."""

import tempfile
import unittest
from pathlib import Path
import openpyxl
from src.excel_exporter import ExcelExporter
from src.models import (
    ElectorStatus,
    ExtractionError,
    GenderEnum,
    GroundTruthSummary,
    RelationshipEnum,
    ValidationReport,
    VoterRecord,
)


class TestExcelExporter(unittest.TestCase):

    def setUp(self):
        self.exporter = ExcelExporter()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_export_voters_file(self):
        records = [
            VoterRecord(
                serial_number=1,
                voter_id="WWB1222660",
                name="VENKATESH G",
                relationship_type=RelationshipEnum.FATHER,
                relative_name="GOPAL G",
                house_no="1-23/A",
                age=34,
                gender=GenderEnum.MALE,
                photo_status="Available",
                section_no=1,
                section_name="1-Giddamakarajapuram 1",
                assembly_constituency="171-GANGADHARA NELLORE (SC)",
                part_no="152",
                page_no=3,
                card_id="P03_R00_C00",
                status=ElectorStatus.ACTIVE,
            )
        ]
        out_file = self.tmp_path / "voters.xlsx"
        self.exporter.export_voters(records, out_file)
        self.assertTrue(out_file.exists())

        wb = openpyxl.load_workbook(str(out_file))
        ws = wb["Electoral Roll"]
        
        # Verify exact 11 columns in order
        expected_headers = [
            "Serial Number",
            "Part Number",
            "Village/Section Name",
            "Voter ID",
            "Name",
            "Relation",
            "House Number",
            "Age",
            "Gender",
            "Status",
            "Photo Available"
        ]
        for col_idx, expected_h in enumerate(expected_headers, start=1):
            self.assertEqual(ws.cell(row=1, column=col_idx).value, expected_h)

        # Row 2 values
        self.assertEqual(ws.cell(row=2, column=1).value, 1)
        self.assertEqual(ws.cell(row=2, column=2).value, "152")
        self.assertEqual(ws.cell(row=2, column=3).value, "1-Giddamakarajapuram 1")
        self.assertEqual(ws.cell(row=2, column=4).value, "WWB1222660")
        self.assertEqual(ws.cell(row=2, column=5).value, "VENKATESH G")
        self.assertEqual(ws.cell(row=2, column=6).value, "GOPAL G (Father)")
        self.assertEqual(ws.cell(row=2, column=7).value, "1-23/A")
        self.assertEqual(ws.cell(row=2, column=8).value, 34)
        self.assertEqual(ws.cell(row=2, column=9).value, "Male")
        self.assertEqual(ws.cell(row=2, column=10).value, "Active")
        self.assertEqual(ws.cell(row=2, column=11).value, "Available")

    def test_export_from_dict_list(self):
        records_dict = [
            {
                "serial_number": 2,
                "part_number": "152",
                "village_section_name": "1-Giddamakarajapuram 1",
                "voter_id": "WWB1222678",
                "name": "JAYARAMA",
                "relation": "Ramamoorthi (Husband)",
                "house_number": "1-1",
                "age": 61,
                "gender": "Female",
                "status": "Active",
                "photo_available": "Available"
            }
        ]
        out_file = self.tmp_path / "voters_edited.xlsx"
        self.exporter.export_from_dict_list(records_dict, out_file)
        self.assertTrue(out_file.exists())

        wb = openpyxl.load_workbook(str(out_file))
        ws = wb["Electoral Roll"]
        self.assertEqual(ws.cell(row=2, column=1).value, 2)
        self.assertEqual(ws.cell(row=2, column=5).value, "JAYARAMA")

    def test_export_validation_report_file(self):
        report = ValidationReport(
            closure_assertion_passed=True,
            checkpoint_a_passed=True,
            checkpoint_b_passed=True,
            checkpoint_c_passed=True,
            total_cards_detected=1139,
            valid_records_count=1139,
            quarantined_errors_count=0,
            expected_totals=GroundTruthSummary(
                starting_serial=1,
                ending_serial=1139,
                total_electors=1139,
                male_count=553,
                female_count=586,
                third_gender_count=0,
                additions_count=0,
                deletions_count=0,
                modifications_count=1,
            ),
            extracted_totals={"total_electors": 1139},
            match_results={"total_electors_match": True},
            section_breakdown=[],
        )
        out_file = self.tmp_path / "validation_report.xlsx"
        self.exporter.export_validation_report(report, out_file)
        self.assertTrue(out_file.exists())


if __name__ == "__main__":
    unittest.main()
