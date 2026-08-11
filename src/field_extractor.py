"""Field Extractor: Robust line-by-line label-anchored parser for voter cards."""

import re
from typing import Any, Dict, Optional, Tuple
from src.models import GenderEnum, RelationshipEnum
from src.voter_id_validator import VoterIDValidator


class FieldExtractor:
    """
    Extracts structured voter card fields from raw OCR text using a line-by-line parser
    with strict lookaheads and boundary stops, preventing cross-field bleed.
    """

    def __init__(self):
        self.epic_validator = VoterIDValidator()

    def parse_relationship(self, label: str, value: str) -> Tuple[Optional[RelationshipEnum], str]:
        """Map extracted relationship label and clean relative name."""
        norm_label = re.sub(r"[^A-Za-z]", "", label).lower()
        rel_type = None

        if "father" in norm_label:
            rel_type = RelationshipEnum.FATHER
        elif "husband" in norm_label:
            rel_type = RelationshipEnum.HUSBAND
        elif "mother" in norm_label:
            rel_type = RelationshipEnum.MOTHER
        elif "other" in norm_label:
            rel_type = RelationshipEnum.OTHER

        clean_val = self.clean_text_field(value)
        return rel_type, clean_val

    def parse_gender(self, raw_gender: str) -> Optional[GenderEnum]:
        """Strictly map OCR gender string to GenderEnum closed 3-value set."""
        if not raw_gender:
            return None
        norm = raw_gender.strip().lower()
        if "third" in norm or norm == "tg":
            return GenderEnum.THIRD_GENDER
        elif norm.startswith("f") or norm == "female" or "female" in norm:
            return GenderEnum.FEMALE
        elif norm.startswith("m") or norm == "male" or "male" in norm:
            return GenderEnum.MALE
        return None

    def clean_text_field(self, text: str) -> str:
        """Sanitize text values by stripping unwanted punctuation and excess whitespace."""
        if not text:
            return ""
        # Remove trailing OCR noise characters
        cleaned = re.sub(r"[\t\r\n]+", " ", text)
        cleaned = re.sub(r"^[^\w]+|[^\w\.\-\s]+$", "", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        return cleaned

    def clean_house_no(self, text: str) -> str:
        """Sanitize house numbers preserving standard formats (e.g. 1-3, 1-23/A, 4-12)."""
        if not text:
            return ""
        # Strip any leading label tokens
        cleaned = re.sub(r"^(?:House\s*Number|House\s*No|Door\s*No|H\s*No|HNO|D\s*No)\s*[:;\-\.]?\s*", "", text, flags=re.IGNORECASE)
        # Strip any trailing label artifacts (e.g. Age, Gender, Photo)
        cleaned = re.split(r"\b(?:Age|Gender|Sex|Photo|Available)\b", cleaned, flags=re.IGNORECASE)[0]
        cleaned = re.sub(r"[\t\r\n]+", " ", cleaned)
        # Keep letters, digits, hyphens, slashes, dots, commas, spaces
        cleaned = re.sub(r"[^\w\-\/\.\,\s]", "", cleaned).strip()
        return cleaned

    def extract_from_card_text(
        self,
        full_text: str,
        serial_box_text: str = "",
        epic_box_text: str = "",
        details_box_text: str = "",
        photo_box_text: str = ""
    ) -> Dict[str, Any]:
        """
        Extract all structured fields from OCR outputs of a card and its sub-regions.
        Operates line-by-line first with strict label exclusion to prevent data bleed.
        """
        result: Dict[str, Any] = {
            "serial_number": None,
            "has_hash_marker": False,
            "raw_serial_text": serial_box_text or "",
            "voter_id": "",
            "name": "",
            "relationship_type": None,
            "relative_name": "",
            "house_no": "",
            "age": None,
            "gender": None,
            "photo_status": "Available",
        }

        # First inspect top header texts for Serial and EPIC
        header_blob = f"{serial_box_text}\n{epic_box_text}"
        for h_line in header_blob.splitlines():
            h_line = h_line.strip()
            if not h_line:
                continue

            # Check for EPIC ID
            if not result["voter_id"]:
                epic_m = re.search(r"\b([A-Z0-9]{3}[0-9OISBZAl]{7,8})\b", h_line, re.IGNORECASE)
                if epic_m:
                    valid, repaired, _ = self.epic_validator.validate_epic(epic_m.group(1))
                    if valid:
                        result["voter_id"] = repaired

            # Check for Serial Number in header
            if result["serial_number"] is None:
                s_m = re.search(r"(?:^|[\[\|\(\s])(#?\s*\d{1,4})(?:[\]\|\)\s]|$)", h_line)
                if s_m:
                    s_str = s_m.group(1).strip()
                    if "#" in s_str:
                        result["has_hash_marker"] = True
                    d = re.search(r"\d+", s_str)
                    if d:
                        val = int(d.group(0))
                        if 1 <= val <= 2000:
                            result["serial_number"] = val

        # Now parse all lines from full text
        all_text = f"{full_text}\n{details_box_text}"
        lines = [line.strip() for line in all_text.splitlines() if line.strip()]

        for line in lines:
            # 1. EPIC ID
            if not result["voter_id"]:
                epic_m = re.search(r"\b([A-Z0-9]{3}[0-9OISBZAl]{7,8})\b", line, re.IGNORECASE)
                if epic_m:
                    valid, repaired, _ = self.epic_validator.validate_epic(epic_m.group(1))
                    if valid:
                        result["voter_id"] = repaired

            # 2. Serial Number (Strictly exclude lines containing Age, Gender, House, or Name labels)
            if result["serial_number"] is None:
                if not re.search(r"\b(?:Age|Gender|Sex|House|Door|Name|Father|Husband|Mother|Other)\b", line, re.IGNORECASE):
                    serial_m = re.search(r"(?:^|[\[\|\(\s])(#?\s*\d{1,4})(?:[\]\|\)\s]|$)", line)
                    if serial_m:
                        s_str = serial_m.group(1).strip()
                        if not re.search(r"[A-Z]", s_str):
                            if "#" in s_str:
                                result["has_hash_marker"] = True
                            digits = re.search(r"\d+", s_str)
                            if digits:
                                val = int(digits.group(0))
                                if 1 <= val <= 2000:
                                    result["serial_number"] = val

            # 3. Relationship Line (Fathers Name / Husbands Name / Mothers Name / Others)
            rel_m = re.search(
                r"\b(Fathers?\s*Name|Husbands?\s*Name|Mothers?\s*Name|Others?)\s*[:;\-\.=\#]\s*(.*)",
                line,
                re.IGNORECASE
            )
            if rel_m and not result["relative_name"]:
                rel_label = rel_m.group(1)
                rel_raw_val = rel_m.group(2)
                # Stop at next field label
                rel_clean_val = re.split(r"\b(?:House|Door|H\s*No|Age|Gender|Sex|Photo|Available)\b", rel_raw_val, flags=re.IGNORECASE)[0]
                rel_type, clean_rel_name = self.parse_relationship(rel_label, rel_clean_val)
                result["relationship_type"] = rel_type
                result["relative_name"] = clean_rel_name
                continue

            # 4. Voter Name Line (MUST NOT start with Father/Husband/Mother/Other)
            name_m = re.search(
                r"^(?:Name|Elector'?s?\s*Name)\s*[:;\-\.=\#]\s*(.*)",
                line,
                re.IGNORECASE
            )
            if name_m and not result["name"]:
                # Ensure line doesn't start with relationship prefix
                if not re.search(r"^(?:Fathers|Husbands|Mothers|Others)", line, re.IGNORECASE):
                    name_raw_val = name_m.group(1)
                    # Stop at next field label
                    name_clean_val = re.split(
                        r"\b(?:Fathers?|Husbands?|Mothers?|Others?|House|Door|H\s*No|Age|Gender|Sex|Photo|Available)\b",
                        name_raw_val,
                        flags=re.IGNORECASE
                    )[0]
                    result["name"] = self.clean_text_field(name_clean_val)
                    continue

            # 5. House Number Line
            house_m = re.search(
                r"(?:House\s*Number|House\s*No|Door\s*No|H\s*No|HNO|D\s*No)\s*[:;\-\.=\#]?\s*(.*)",
                line,
                re.IGNORECASE
            )
            if house_m and not result["house_no"]:
                h_raw = house_m.group(1)
                h_clean = self.clean_house_no(h_raw)
                if h_clean:
                    result["house_no"] = h_clean

            # 6. Age
            if result["age"] is None:
                age_m = re.search(r"\b(?:Age)\s*[:;\-\.=\#]?\s*(\d{1,3})\b", line, re.IGNORECASE)
                if age_m:
                    try:
                        result["age"] = int(age_m.group(1))
                    except ValueError:
                        pass

            # 7. Gender
            if result["gender"] is None:
                gender_m = re.search(
                    r"\b(?:Gender|Sex)\s*[:;\-\.=\#]?\s*(Male|Female|Third\s*Gender|M|F|TG)\b",
                    line,
                    re.IGNORECASE
                )
                if gender_m:
                    result["gender"] = self.parse_gender(gender_m.group(1))

        # -------------------------------------------------------------------
        # Pass 2: Multi-line Lookahead Fallbacks for any missing fields
        # -------------------------------------------------------------------
        combined_blob = f"{full_text}\n{details_box_text}"

        # Fallback for Voter Name
        if not result["name"]:
            fb_name = re.search(
                r"(?:^|\n)\s*(?:Name|Elector'?s?\s*Name)\s*[:;\-\.=\#]\s*(.*?)(?=\b(?:Fathers?|Husbands?|Mothers?|Others?|House|Door|H\s*No|Age|Gender|Sex|Photo)\b|[\r\n]|$)",
                combined_blob,
                re.IGNORECASE
            )
            if fb_name and not re.search(r"^(?:Fathers|Husbands|Mothers|Others)", fb_name.group(0).strip(), re.IGNORECASE):
                result["name"] = self.clean_text_field(fb_name.group(1))

        # Fallback for Relationship & Relative Name
        if not result["relative_name"]:
            fb_rel = re.search(
                r"\b(Fathers?\s*Name|Husbands?\s*Name|Mothers?\s*Name|Others?)\s*[:;\-\.=\#]\s*(.*?)(?=\b(?:House|Door|H\s*No|Age|Gender|Sex|Photo|Available)\b|[\r\n]|$)",
                combined_blob,
                re.IGNORECASE
            )
            if fb_rel:
                rel_type, clean_rel = self.parse_relationship(fb_rel.group(1), fb_rel.group(2))
                result["relationship_type"] = rel_type
                result["relative_name"] = clean_rel

        # Fallback for House Number
        if not result["house_no"]:
            fb_house = re.search(
                r"(?:House\s*Number|House\s*No|Door\s*No|H\s*No|HNO|D\s*No)\s*[:;\-\.=\#]?\s*(.*?)(?=\b(?:Age|Gender|Sex|Photo|Available)\b|[\r\n]|$)",
                combined_blob,
                re.IGNORECASE
            )
            if fb_house:
                result["house_no"] = self.clean_house_no(fb_house.group(1))

        # Fallback for Age
        if result["age"] is None:
            fb_age = re.search(r"\b(?:Age)\s*[:;\-\.=\#]?\s*(\d{1,3})\b", combined_blob, re.IGNORECASE)
            if fb_age:
                try:
                    result["age"] = int(fb_age.group(1))
                except ValueError:
                    pass

        # Fallback for Gender
        if result["gender"] is None:
            fb_gender = re.search(
                r"\b(?:Gender|Sex)\s*[:;\-\.=\#]?\s*(Male|Female|Third\s*Gender|M|F|TG)\b",
                combined_blob,
                re.IGNORECASE
            )
            if fb_gender:
                result["gender"] = self.parse_gender(fb_gender.group(1))

        # 8. Photo status
        photo_candidate = f"{photo_box_text} {full_text}"
        if re.search(r"\b(?:Not\s*Available|Deleted)\b", photo_candidate, re.IGNORECASE):
            result["photo_status"] = "Not Available"
        else:
            result["photo_status"] = "Available"

        return result
