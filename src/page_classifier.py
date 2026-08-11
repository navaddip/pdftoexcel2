"""Page Classifier: Classifies Electoral Roll pages into functional categories."""

from typing import Dict, Optional
from PIL import Image
from src.models import PageType


class PageClassifier:
    """Classifies electoral roll pages based on page index, visual layout, and OCR keywords."""

    def __init__(self, total_pages: int = 45):
        self.total_pages = total_pages

    def classify(
        self,
        page_num: int,
        page_image: Optional[Image.Image] = None,
        extracted_text: str = ""
    ) -> PageType:
        """
        Classify a page (1-indexed) into its PageType.
        Combines structural position in a 45-page roll with text heuristics.
        """
        norm_text = extracted_text.upper() if extracted_text else ""

        # Explicit keyword checks
        if "SUMMARY OF ELECTORS" in norm_text or "SUMMARY OF ROLL" in norm_text or "FORM 20" in norm_text:
            return PageType.SUMMARY

        if "LIST OF ADDITIONS" in norm_text or "SUPPLEMENT - 1" in norm_text or "ADDITIONS LIST" in norm_text:
            return PageType.ADDITIONS

        if "LIST OF DELETIONS" in norm_text or "DELETIONS LIST" in norm_text:
            return PageType.DELETIONS

        if "NAZRI NAKSHA" in norm_text or "GOOGLE MAP" in norm_text or "POLLING STATION BUILDING" in norm_text:
            return PageType.MAPS_PHOTOS

        if "ELECTORAL ROLL 2024" in norm_text and ("DETAILS OF POLLING" in norm_text or "NUMBER OF ELECTORS" in norm_text):
            return PageType.COVER

        # Position-based classification for standard ECI Form 20 45-page roll
        if page_num == 1:
            return PageType.COVER
        elif page_num == 2:
            return PageType.MAPS_PHOTOS
        elif page_num == self.total_pages:
            return PageType.SUMMARY
        elif page_num == self.total_pages - 1:
            # Usually List of Additions
            return PageType.ADDITIONS
        elif 3 <= page_num <= self.total_pages - 2:
            return PageType.VOTER_GRID

        return PageType.VOTER_GRID

    def should_extract_voters(self, page_type: PageType) -> bool:
        """Return True if this page type contains voter cards."""
        return page_type in (PageType.VOTER_GRID, PageType.ADDITIONS, PageType.DELETIONS)
