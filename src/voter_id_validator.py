"""Voter ID (EPIC) Validator and Positional Character Confusion Repair Engine."""

import re
from typing import Optional, Tuple


class VoterIDValidator:
    """
    Validates ECI EPIC Voter ID format (typically 3 letters + 7 digits, e.g. WWB1222660).
    Repairs OCR character confusion based on positional alpha vs numeric constraints.
    """

    # Primary standard pattern: 3 uppercase letters followed by 7 digits
    STANDARD_EPIC_REGEX = re.compile(r"^[A-Z]{3}[0-9]{7}$")

    # Broader pattern for older/variant formats (e.g. AP/07/054/012345 or 2 letters + 7/8 digits)
    LEGACY_EPIC_REGEX = re.compile(r"^[A-Z]{2,3}/?[0-9]{2,3}/?[0-9]{2,3}/?[0-9]{5,7}$")

    # Positional character confusion maps
    ALPHA_CONFUSION_MAP = {
        "0": "O",
        "1": "I",
        "5": "S",
        "8": "B",
        "2": "Z",
        "6": "G",
    }

    DIGIT_CONFUSION_MAP = {
        "O": "0",
        "o": "0",
        "D": "0",
        "Q": "0",
        "I": "1",
        "l": "1",
        "|": "1",
        "!": "1",
        "i": "1",
        "Z": "2",
        "z": "2",
        "S": "5",
        "s": "5",
        "G": "6",
        "g": "6",
        "B": "8",
        "b": "8",
        "A": "4",
    }

    def repair_epic(self, raw_id: str) -> str:
        """
        Clean and positionally repair OCR errors in an EPIC ID.
        Strictly enforces 10-character (3 alpha + 7 digit) format for standard ECI IDs.
        """
        if not raw_id:
            return ""

        # Remove spaces, punctuation, hyphens
        cleaned = re.sub(r"[^A-Za-z0-9]", "", raw_id).upper()

        # If a valid 10-char pattern exists as a substring, extract it directly
        match_10 = re.search(r"([A-Z]{3}[0-9]{7})", cleaned)
        if match_10:
            return match_10.group(1)

        # If 11 chars starting with 3 letters followed by 8 digits (e.g. WWB80621442):
        if len(cleaned) == 11 and cleaned[:3].isalpha() and cleaned[3:].isdigit():
            # Extra digit is at the boundary; take 3 letters + last 7 digits
            return cleaned[:3] + cleaned[4:]

        # If 11 chars starting with digit + 3 letters + 7 digits (e.g. 2WWB0621442):
        if len(cleaned) == 11 and cleaned[0].isdigit() and cleaned[1:4].isalpha() and cleaned[4:].isdigit():
            return cleaned[1:]

        # If exactly 10 characters, apply positional 3-alpha + 7-digit repair
        if len(cleaned) == 10:
            prefix = list(cleaned[:3])
            suffix = list(cleaned[3:])

            # First 3 characters must be uppercase letters
            for i in range(3):
                char = prefix[i]
                if char.isdigit() and char in self.ALPHA_CONFUSION_MAP:
                    prefix[i] = self.ALPHA_CONFUSION_MAP[char]

            # Last 7 characters must be digits
            for i in range(7):
                char = suffix[i]
                if char.isalpha() and char in self.DIGIT_CONFUSION_MAP:
                    suffix[i] = self.DIGIT_CONFUSION_MAP[char]

            repaired = "".join(prefix) + "".join(suffix)
            return repaired

        return cleaned

    def validate_epic(self, epic_id: str) -> Tuple[bool, str, float]:
        """
        Validate and repair EPIC ID.
        Returns: (is_valid, repaired_epic, confidence_score)
        """
        if not epic_id:
            return False, "", 0.0

        repaired = self.repair_epic(epic_id)

        if self.STANDARD_EPIC_REGEX.match(repaired):
            return True, repaired, 100.0

        if self.LEGACY_EPIC_REGEX.match(repaired):
            return True, repaired, 85.0

        # Partial validation if 10 chars
        if len(repaired) == 10 and repaired[:3].isalpha() and repaired[3:].isdigit():
            return True, repaired, 95.0

        return False, repaired, 30.0
