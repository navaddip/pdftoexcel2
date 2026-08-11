"""Layout Detector: Analyzes grid geometry, headers/footers, and section boundaries."""

from typing import Dict, List, Tuple
import cv2
import numpy as np
from PIL import Image
from src.config import GRID_COLUMNS, MAX_GRID_ROWS, MAX_CARDS_PER_PAGE


class LayoutDetector:
    """Detects voter card grid boundaries, header/footer zones, and active card slots."""

    def __init__(
        self,
        header_y_native: int = 43,
        row_height_native: int = 125,
        card_width_native: int = 298,
        col_pitch_native: int = 303,
        col_x0_native: int = 22,
    ):
        self.header_y_native = header_y_native
        self.row_height_native = row_height_native
        self.card_width_native = card_width_native
        self.col_pitch_native = col_pitch_native
        self.col_x0_native = col_x0_native

    def compute_grid_geometry(
        self,
        image_width: int,
        image_height: int
    ) -> Dict[str, any]:
        """
        Compute pixel-perfect 3x10 grid bounding coordinates for the voter cards region.
        Scales proportionally if page dimensions vary from standard 949x1343.
        """
        scale_x = image_width / 949.0
        scale_y = image_height / 1343.0

        header_y = int(self.header_y_native * scale_y)
        row_h = int(self.row_height_native * scale_y)
        card_h = int(122 * scale_y)
        card_w = int(self.card_width_native * scale_x)
        col_pitch = int(self.col_pitch_native * scale_x)
        col_x0 = int(self.col_x0_native * scale_x)

        grid_slots = []
        for r in range(MAX_GRID_ROWS):
            y = header_y + r * row_h
            for c in range(GRID_COLUMNS):
                x = col_x0 + c * col_pitch
                grid_slots.append({
                    "row_idx": r,
                    "col_idx": c,
                    "slot_idx": r * GRID_COLUMNS + c,
                    "bbox": (x, y, card_w, card_h),
                })

        return {
            "header_bbox": (0, 0, image_width, header_y),
            "footer_bbox": (0, header_y + MAX_GRID_ROWS * row_h, image_width, image_height - (header_y + MAX_GRID_ROWS * row_h)),
            "grid_bbox": (0, header_y, image_width, MAX_GRID_ROWS * row_h),
            "col_width": card_w,
            "row_height": row_h,
            "slots": grid_slots,
        }

    def detect_active_cards(
        self,
        pil_image: Image.Image,
        page_num: int
    ) -> List[Dict[str, any]]:
        """
        Detect bounding boxes of non-empty cards on a voter grid page.
        Handles partial pages caused by section boundary termination.
        """
        np_img = np.array(pil_image.convert("RGB"))
        gray = cv2.cvtColor(np_img, cv2.COLOR_RGB2GRAY)
        h, w = gray.shape

        geometry = self.compute_grid_geometry(w, h)
        active_cards = []

        for slot in geometry["slots"]:
            x, y, sw, sh = slot["bbox"]
            r, c = slot["row_idx"], slot["col_idx"]

            # Safe boundary check
            x1 = max(0, x)
            y1 = max(0, y)
            x2 = min(w, x + sw)
            y2 = min(h, y + sh)

            crop = gray[y1:y2, x1:x2]
            if crop.size == 0:
                continue

            # Check if cell has text/content (not pure background)
            # Threshold to find ink pixels
            _, binary = cv2.threshold(crop, 220, 255, cv2.THRESH_BINARY_INV)
            ink_pixel_count = cv2.countNonZero(binary)
            ink_density = ink_pixel_count / (crop.shape[0] * crop.shape[1])

            # An active card has structured ink (text, borders)
            # Threshold: >= 1.2% ink density indicates an active card
            if ink_density >= 0.012:
                card_id = f"P{page_num:02d}_R{r:02d}_C{c:02d}"
                active_cards.append({
                    "card_id": card_id,
                    "page_num": page_num,
                    "row_idx": r,
                    "col_idx": c,
                    "bbox": (x1, y1, x2 - x1, y2 - y1),
                    "ink_density": ink_density,
                })

        return active_cards
