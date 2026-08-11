"""Unit and regression tests for field extractor, variable relationships, and house number/age isolation."""

import unittest
from src.field_extractor import FieldExtractor
from src.models import GenderEnum, RelationshipEnum


class TestFieldExtractor(unittest.TestCase):

    def setUp(self):
        self.extractor = FieldExtractor()

    def test_regression_serial_19_card(self):
        """
        Card 19 ground truth from PDF Page 3:
        Name: ENA. BHOOSHANA | Relationship_Type: Husband | Relative_Name: PAPAAIAH
        House_No: 1-3 | Age: 42 | Gender: Female | Voter_ID: WWB0167114
        """
        raw_text = (
            "19 WWB0167114\n"
            "Name : ENA. BHOOSHANA\n"
            "Husbands Name: PAPAAIAH\n"
            "House Number : 1-3 Photo\n"
            "Age : 42 Gender : Female\n"
            "Available"
        )
        res = self.extractor.extract_from_card_text(raw_text)
        self.assertEqual(res["serial_number"], 19)
        self.assertEqual(res["voter_id"], "WWB0167114")
        self.assertEqual(res["name"], "ENA. BHOOSHANA")
        self.assertEqual(res["relationship_type"], RelationshipEnum.HUSBAND)
        self.assertEqual(res["relative_name"], "PAPAAIAH")
        self.assertEqual(res["house_no"], "1-3")
        self.assertEqual(res["age"], 42)
        self.assertEqual(res["gender"], GenderEnum.FEMALE)

    def test_regression_serial_20_card(self):
        """
        Card 20 ground truth from PDF Page 3:
        Name: VEMURU ANNAPOORNA | Relationship_Type: Mother | Relative_Name: V Rajeswari
        House_No: 1-3 | Age: 33 | Gender: Female | Voter_ID: WWB1878982
        """
        raw_text = (
            "20 WWB1878982\n"
            "Name : VEMURU ANNAPOORNA\n"
            "Mothers Name: V Rajeswari\n"
            "House Number : 1-3 Photo\n"
            "Age : 33 Gender : Female\n"
            "Available"
        )
        res = self.extractor.extract_from_card_text(raw_text)
        self.assertEqual(res["serial_number"], 20)
        self.assertEqual(res["voter_id"], "WWB1878982")
        self.assertEqual(res["name"], "VEMURU ANNAPOORNA")
        self.assertEqual(res["relationship_type"], RelationshipEnum.MOTHER)
        self.assertEqual(res["relative_name"], "V Rajeswari")
        self.assertEqual(res["house_no"], "1-3")
        self.assertEqual(res["age"], 33)
        self.assertEqual(res["gender"], GenderEnum.FEMALE)

    def test_regression_serial_21_card(self):
        """
        Card 21 ground truth from PDF Page 3:
        Name: MOHITHA PANGALA | Relationship_Type: Father | Relative_Name: NARASIMHULU PANGALA
        House_No: 1-3 | Age: 25 | Gender: Female | Voter_ID: WWB0964452
        """
        raw_text = (
            "21 | WWB0964452\n"
            "Name : MOHITHA PANGALA\n"
            "Fathers Name: NARASIMHULU PANGALA\n"
            "House Number : 1-3\n"
            "Photo\n"
            "Age : 25 Gender : Female\n"
            "Available"
        )
        res = self.extractor.extract_from_card_text(raw_text)
        self.assertEqual(res["serial_number"], 21)
        self.assertEqual(res["voter_id"], "WWB0964452")
        self.assertEqual(res["name"], "MOHITHA PANGALA")
        self.assertEqual(res["relationship_type"], RelationshipEnum.FATHER)
        self.assertEqual(res["relative_name"], "NARASIMHULU PANGALA")
        self.assertEqual(res["house_no"], "1-3")
        self.assertEqual(res["age"], 25)
        self.assertEqual(res["gender"], GenderEnum.FEMALE)

    def test_regression_serial_25_card(self):
        """
        Card 25 ground truth from PDF Page 3:
        Name: Somasekhar Palleboyina | Relationship_Type: Father | Relative_Name: Chandraiah P
        House_No: 1-4 | Age: 21 | Gender: Male | Voter_ID: WWB2051100
        """
        raw_text = (
            "25 WWB2051100\n"
            "Name : Somasekhar Palleboyina\n"
            "Fathers Name: Chandraiah P\n"
            "House Number : 1-4 Photo\n"
            "Age : 21 Gender : Male\n"
            "Available"
        )
        res = self.extractor.extract_from_card_text(raw_text)
        self.assertEqual(res["serial_number"], 25)
        self.assertEqual(res["voter_id"], "WWB2051100")
        self.assertEqual(res["name"], "Somasekhar Palleboyina")
        self.assertEqual(res["relationship_type"], RelationshipEnum.FATHER)
        self.assertEqual(res["relative_name"], "Chandraiah P")
        self.assertEqual(res["house_no"], "1-4")
        self.assertEqual(res["age"], 21)
        self.assertEqual(res["gender"], GenderEnum.MALE)

    def test_extract_others_relationship(self):
        sample_text = (
            "71 WWB1122334\n"
            "Name : KRISHNA M\n"
            "Others: SULOCHANA P\n"
            "House Number : 2-45\n"
            "Age : 45 Gender : Male"
        )
        res = self.extractor.extract_from_card_text(sample_text)
        self.assertEqual(res["relationship_type"], RelationshipEnum.OTHER)
        self.assertEqual(res["relative_name"], "SULOCHANA P")

    def test_gender_enum_strict_mapping(self):
        self.assertEqual(self.extractor.parse_gender("Male"), GenderEnum.MALE)
        self.assertEqual(self.extractor.parse_gender("MALE"), GenderEnum.MALE)
        self.assertEqual(self.extractor.parse_gender("Female"), GenderEnum.FEMALE)
        self.assertEqual(self.extractor.parse_gender("FEMALE"), GenderEnum.FEMALE)
        self.assertEqual(self.extractor.parse_gender("Third Gender"), GenderEnum.THIRD_GENDER)
        self.assertEqual(self.extractor.parse_gender("TG"), GenderEnum.THIRD_GENDER)
        self.assertIsNone(self.extractor.parse_gender("Invalid"))

    def test_separate_house_number_and_age_no_bleed(self):
        sample_text = (
            "50 WWB4455667\n"
            "Name: RAMU K\n"
            "Fathers Name: NARAYANA K\n"
            "House Number: 12-34/B Age: 42 Gender: Male"
        )
        res = self.extractor.extract_from_card_text(sample_text)
        self.assertEqual(res["house_no"], "12-34/B")
        self.assertEqual(res["age"], 42)
        self.assertEqual(res["gender"], GenderEnum.MALE)

    def test_house_number_with_slashes_and_hyphens(self):
        sample_text = (
            "88 WWB9988776\n"
            "Name: SUNITHA R\n"
            "Husbands Name: RAVI R\n"
            "Door No: 4/12-A/1\n"
            "Age: 38 Gender: Female"
        )
        res = self.extractor.extract_from_card_text(sample_text)
        self.assertEqual(res["house_no"], "4/12-A/1")
        self.assertEqual(res["age"], 38)
        self.assertEqual(res["gender"], GenderEnum.FEMALE)


if __name__ == "__main__":
    unittest.main()
