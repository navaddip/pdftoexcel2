"""Unit tests for EPIC validation and positional character confusion repair."""

import unittest
from src.voter_id_validator import VoterIDValidator


class TestVoterIDValidator(unittest.TestCase):

    def setUp(self):
        self.validator = VoterIDValidator()

    def test_valid_standard_epic(self):
        is_valid, repaired, conf = self.validator.validate_epic("WWB1222660")
        self.assertTrue(is_valid)
        self.assertEqual(repaired, "WWB1222660")
        self.assertEqual(conf, 100.0)

    def test_positional_repair_alpha_confusion(self):
        # Prefix '0WB' should become 'OWB'
        raw = "0WB1222660"
        is_valid, repaired, _ = self.validator.validate_epic(raw)
        self.assertTrue(is_valid)
        self.assertEqual(repaired, "OWB1222660")

        raw2 = "1WB1222660"
        is_valid2, repaired2, _ = self.validator.validate_epic(raw2)
        self.assertTrue(is_valid2)
        self.assertEqual(repaired2, "IWB1222660")

        raw3 = "5WB1222660"
        is_valid3, repaired3, _ = self.validator.validate_epic(raw3)
        self.assertTrue(is_valid3)
        self.assertEqual(repaired3, "SWB1222660")

    def test_positional_repair_digit_confusion(self):
        # Suffix with O/I/S/B/Z
        raw = "WWB122O66O"
        is_valid, repaired, _ = self.validator.validate_epic(raw)
        self.assertTrue(is_valid)
        self.assertEqual(repaired, "WWB1220660")

        raw2 = "WWB122I66S"
        is_valid2, repaired2, _ = self.validator.validate_epic(raw2)
        self.assertTrue(is_valid2)
        self.assertEqual(repaired2, "WWB1221665")

        raw3 = "WWB122B66Z"
        is_valid3, repaired3, _ = self.validator.validate_epic(raw3)
        self.assertTrue(is_valid3)
        self.assertEqual(repaired3, "WWB1228662")


if __name__ == "__main__":
    unittest.main()
