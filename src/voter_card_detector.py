"""Voter Card Detector: Crops individual cards with isolation margins and sub-region slicing."""

from typing import Dict, List, Tuple
import cv2
import numpy as np
from PIL import Image
from src.config import ISOLATION_MARGIN_PX
from src.models import CardBoundingBox


class CardCropResult:
    """Holds a card's full crop and its sub-region crops."""

    def __init__(
        self,
        bbox_info: CardBoundingBox,
        full_image: Image.Image,
        serial_image: Image.Image,
        epic_image: Image.Image,
        details_image: Image.Image,
        photo_image: Image.Image,
    ):
        self.bbox_info = bbox_info
        self.card_id = bbox_info.card_id
        self.page_num = bbox_info.page_num
        self.row_idx = bbox_info.row_idx
        self.col_idx = bbox_info.col_idx
        self.full_image = full_image
        self.serial_image = serial_image
        self.epic_image = epic_image
        self.details_image = details_image
        self.photo_image = photo_image


class VoterCardDetector:
    """Extracts isolated card crops and sub-regions from a page raster."""

    def __init__(self, isolation_margin: int = 2):
        self.isolation_margin = isolation_margin

    def crop_card(
        self,
        page_image: Image.Image,
        card_meta: Dict[str, any]
    ) -> CardCropResult:
        """
        Crop a single card with inward isolation margins and segment its internal regions.
        """
        x, y, w, h = card_meta["bbox"]
        page_num = card_meta["page_num"]
        row_idx = card_meta["row_idx"]
        col_idx = card_meta["col_idx"]
        card_id = card_meta["card_id"]

        # Apply inward isolation margin
        m = self.isolation_margin
        crop_x1 = max(0, x + m)
        crop_y1 = max(0, y + m)
        crop_x2 = min(page_image.width, x + w - m)
        crop_y2 = min(page_image.height, y + h - m)

        card_pil = page_image.crop((crop_x1, crop_y1, crop_x2, crop_y2))
        cw, ch = card_pil.size

        # Normalized sub-region bounding boxes
        # Top-left box: Serial Number (0..40% width, 0..30% height)
        serial_box = (0, 0, int(cw * 0.40), int(ch * 0.30))
        # Top-right box: EPIC / Voter ID (30%..100% width, 0..30% height)
        epic_box = (int(cw * 0.30), 0, cw, int(ch * 0.30))
        # Main details area: Full left body including Name, Relation, House No, Age, Gender (0..78% width, 18%..100% height)
        details_box = (0, int(ch * 0.16), int(cw * 0.78), ch)
        # Right photo placeholder box: (74%..100% width, 20%..100% height)
        photo_box = (int(cw * 0.74), int(ch * 0.20), cw, ch)

        serial_crop = card_pil.crop(serial_box)
        epic_crop = card_pil.crop(epic_box)
        details_crop = card_pil.crop(details_box)
        photo_crop = card_pil.crop(photo_box)

        bbox_info = CardBoundingBox(
            x=crop_x1,
            y=crop_y1,
            w=crop_x2 - crop_x1,
            h=crop_y2 - crop_y1,
            row_idx=row_idx,
            col_idx=col_idx,
            page_num=page_num,
            card_id=card_id,
        )

        return CardCropResult(
            bbox_info=bbox_info,
            full_image=card_pil,
            serial_image=serial_crop,
            epic_image=epic_crop,
            details_image=details_crop,
            photo_image=photo_crop,
        )
