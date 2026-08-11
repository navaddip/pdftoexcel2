"""Unit tests for status detector, inline hash marker, and flexible deletion codes."""

import unittest
from src.models import ElectorStatus, RecordType
from src.status_detector import StatusDetector


class TestStatusDetector(unittest.TestCase):

    def setUp(self):
        self.detector = StatusDetector()

    def test_standard_mother_roll_active(self):
        serial_num, has_hash, status, rec_type, notes = self.detector.detect_serial_and_status("546", "VOTER_GRID")
        self.assertEqual(serial_num, 546)
        self.assertFalse(has_hash)
        self.assertEqual(status, ElectorStatus.ACTIVE)
        self.assertEqual(rec_type, RecordType.MOTHER_ROLL)

    def test_inline_hash_marker_modified(self):
        # Record 547 with # prefix
        serial_num, has_hash, status, rec_type, notes = self.detector.detect_serial_and_status("# 547", "VOTER_GRID")
        self.assertEqual(serial_num, 547)
        self.assertTrue(has_hash)
        self.assertEqual(status, ElectorStatus.MODIFIED)
        self.assertEqual(rec_type, RecordType.MOTHER_ROLL)
        self.assertIn("Inline # marker", notes)

    def test_additions_page_record(self):
        serial_num, has_hash, status, rec_type, notes = self.detector.detect_serial_and_status("1140", "ADDITIONS")
        self.assertEqual(serial_num, 1140)
        self.assertEqual(status, ElectorStatus.ADDED)
        self.assertEqual(rec_type, RecordType.SUPPLEMENT_ADDITION)

    def test_deletions_page_record(self):
        serial_num, has_hash, status, rec_type, notes = self.detector.detect_serial_and_status("32", "DELETIONS")
        self.assertEqual(serial_num, 32)
        self.assertEqual(status, ElectorStatus.DELETED)
        self.assertEqual(rec_type, RecordType.SUPPLEMENT_DELETION)

    def test_known_deletion_codes(self):
        code, desc = self.detector.parse_deletion_code("E")
        self.assertEqual(code, "E")
        self.assertEqual(desc, "Expired")

        code, desc = self.detector.parse_deletion_code("S")
        self.assertEqual(code, "S")
        self.assertEqual(desc, "Shifted/Change of Residence")

        code, desc = self.detector.parse_deletion_code("R")
        self.assertEqual(code, "R")
        self.assertEqual(desc, "Duplicate")

        code, desc = self.detector.parse_deletion_code("M")
        self.assertEqual(code, "M")
        self.assertEqual(desc, "Missing")

        code, desc = self.detector.parse_deletion_code("Q")
        self.assertEqual(code, "Q")
        self.assertEqual(desc, "Disqualified")

    def test_unmapped_deletion_code_preservation(self):
        # Unknown state code 'X' should not crash and should be preserved
        code, desc = self.detector.parse_deletion_code("X")
        self.assertEqual(code, "X")
        self.assertIsNone(desc)


if __name__ == "__main__":
    unittest.main()
