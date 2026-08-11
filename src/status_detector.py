"""Status Detector: Detects inline # modification markers, additions, and flexible deletion codes."""

import re
from typing import Optional, Tuple
from src.config import DELETION_CODE_LEGEND
from src.models import ElectorStatus, RecordType


class StatusDetector:
    """Detects elector status, record origin provenance, and maps deletion codes dynamically."""

    def __init__(self, deletion_legend=None):
        self.deletion_legend = deletion_legend or DELETION_CODE_LEGEND

    def detect_serial_and_status(
        self,
        raw_serial_text: str,
        page_type_str: str = "VOTER_GRID"
    ) -> Tuple[Optional[int], bool, ElectorStatus, RecordType, str]:
        """
        Parse raw serial text from the card's top-left box.
        Detects '#' prefix which indicates an inline modification in the mother roll.

        Returns:
            (serial_number, has_hash_marker, status, record_type, notes)
        """
        if not raw_serial_text:
            return None, False, ElectorStatus.UNKNOWN, RecordType.MOTHER_ROLL, "Empty serial text"

        clean_text = raw_serial_text.strip()
        has_hash = bool(re.search(r"#", clean_text))

        # Extract digits
        digits_match = re.search(r"(\d+)", clean_text)
        serial_num = int(digits_match.group(1)) if digits_match else None

        notes = []
        if has_hash:
            notes.append("Inline # marker on mother roll")

        # Determine Status and RecordType based on page type and hash marker
        if page_type_str == "ADDITIONS":
            status = ElectorStatus.ADDED
            record_type = RecordType.SUPPLEMENT_ADDITION
        elif page_type_str == "DELETIONS":
            status = ElectorStatus.DELETED
            record_type = RecordType.SUPPLEMENT_DELETION
        else:
            if has_hash:
                status = ElectorStatus.MODIFIED
                record_type = RecordType.MOTHER_ROLL
            else:
                status = ElectorStatus.ACTIVE
                record_type = RecordType.MOTHER_ROLL

        notes_str = "; ".join(notes)
        return serial_num, has_hash, status, record_type, notes_str

    def parse_deletion_code(self, raw_code_text: str) -> Tuple[Optional[str], Optional[str]]:
        """
        Parse deletion code with flexible unmapped fallback.
        Preserves any unrecognized deletion code as-is without raising errors.
        """
        if not raw_code_text:
            return None, None

        code_match = re.search(r"\b([A-Za-z])\b", raw_code_text.strip())
        if not code_match:
            return raw_code_text.strip()[:10], None

        code = code_match.group(1).upper()
        description = self.deletion_legend.get(code, None)

        return code, description
