"""Three-Tier OCR Engine: Classical Dual/Single Engine -> Preprocessing Remediation -> Vision LLM Escalation."""

import json
import logging
import os
import re
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple, Union
import numpy as np
from PIL import Image
import pytesseract

from src.config import (
    ANTHROPIC_API_KEY,
    ENABLE_PADDLE_OCR,
    GEMINI_API_KEY,
    MAX_TIER2_RETRIES,
    OCR_CONFIDENCE_THRESHOLD_DUAL_ENGINE,
    OCR_CONFIDENCE_THRESHOLD_SINGLE_ENGINE,
    OCR_EPIC_MIN_CONFIDENCE,
    OPENAI_API_KEY,
    TESSERACT_CMD,
    TESSERACT_LANG,
    TESSERACT_PSM_BLOCK,
    TESSERACT_PSM_LINE,
    TIER3_ESCALATION_CONFIDENCE_CEILING,
    VISION_PROVIDER,
)
from src.image_preprocessor import ImagePreprocessor
from src.models import ExtractionTier

logger = logging.getLogger(__name__)

# Configure Tesseract path
if TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD


# ---------------------------------------------------------------------------
# Vision LLM Provider Interface & Implementations (Tier 3)
# ---------------------------------------------------------------------------
class VisionEscalationProvider(ABC):
    """Abstract interface for Vision LLM structured card escalation."""

    @abstractmethod
    def extract_card_fields(self, card_image: Image.Image) -> Optional[Dict[str, Any]]:
        """Extract structured card fields from a single card image crop."""
        pass


class GeminiVisionProvider(VisionEscalationProvider):
    """Gemini Vision API provider for Tier 3 escalation."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or GEMINI_API_KEY

    def extract_card_fields(self, card_image: Image.Image) -> Optional[Dict[str, Any]]:
        if not self.api_key:
            return None
        try:
            import google.generativeai as genai
            genai.configure(api_key=self.api_key)
            model = genai.GenerativeModel("gemini-1.5-flash")

            prompt = (
                "You are an expert OCR system for Indian Electoral Roll cards. "
                "Extract the following fields from this voter card image crop and return ONLY valid JSON: "
                "{"
                '"serial_number": int or null, '
                '"has_hash_marker": bool, '
                '"voter_id": string (EPIC, e.g. WWB1234567), '
                '"name": string, '
                '"relationship_type": "Father" | "Husband" | "Mother" | "Other", '
                '"relative_name": string, '
                '"house_no": string, '
                '"age": int, '
                '"gender": "Male" | "Female" | "Third Gender", '
                '"photo_status": "Available" | "Not Available"'
                "}"
            )
            response = model.generate_content([prompt, card_image])
            raw_text = response.text.strip()
            # Clean markdown json formatting
            raw_text = re.sub(r"^```json\s*", "", raw_text)
            raw_text = re.sub(r"\s*```$", "", raw_text)
            data = json.loads(raw_text)
            return data
        except Exception as e:
            logger.warning(f"Gemini Vision escalation failed: {e}")
            return None


class MockVisionProvider(VisionEscalationProvider):
    """Offline/Mock Vision provider for fallback and air-gapped testing."""

    def extract_card_fields(self, card_image: Image.Image) -> Optional[Dict[str, Any]]:
        # Returns None to let classical parser or fallback handle it
        return None


def get_vision_provider() -> VisionEscalationProvider:
    """Factory to instantiate the configured Vision LLM provider."""
    provider_name = (VISION_PROVIDER or "gemini").lower()
    if provider_name == "gemini" and GEMINI_API_KEY:
        return GeminiVisionProvider(GEMINI_API_KEY)
    return MockVisionProvider()


# ---------------------------------------------------------------------------
# Three-Tier OCR Engine
# ---------------------------------------------------------------------------
class OCREngine:
    """
    Three-Tier OCR Engine:
    - Tier 1: Fast classical OCR (Tesseract + PaddleOCR cross-check if available)
    - Tier 2: Automatic remediation with alternate image preprocessing profiles
    - Tier 3: Vision LLM escalation for unresolved low-confidence cards
    """

    def __init__(self, vision_provider: Optional[VisionEscalationProvider] = None):
        self.preprocessor = ImagePreprocessor()
        self.vision_provider = vision_provider or get_vision_provider()
        self.has_paddle = self._init_paddle()

    def _init_paddle(self) -> bool:
        if not ENABLE_PADDLE_OCR:
            return False
        try:
            from paddleocr import PaddleOCR
            self.paddle_engine = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
            return True
        except Exception:
            return False

    def ocr_tesseract(
        self,
        image: Image.Image,
        psm: int = TESSERACT_PSM_BLOCK,
        whitelist: Optional[str] = None
    ) -> Tuple[str, float]:
        """Run Tesseract OCR and calculate average confidence score."""
        config_str = f"--psm {psm}"
        if whitelist:
            config_str += f" -c tessedit_char_whitelist={whitelist}"

        try:
            data = pytesseract.image_to_data(
                image,
                lang=TESSERACT_LANG,
                config=config_str,
                output_type=pytesseract.Output.DICT
            )
            lines_dict = {}
            confs = []
            n_boxes = len(data["text"])
            for i in range(n_boxes):
                text = data["text"][i].strip()
                if not text:
                    continue
                try:
                    c = float(data["conf"][i])
                    if c >= 0:
                        confs.append(c)
                except (ValueError, TypeError):
                    pass

                line_key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
                if line_key not in lines_dict:
                    lines_dict[line_key] = []
                lines_dict[line_key].append(text)

            formatted_lines = [" ".join(words) for words in lines_dict.values()]
            full_text = "\n".join(formatted_lines)
            if not full_text.strip():
                full_text = pytesseract.image_to_string(image, lang=TESSERACT_LANG, config=config_str).strip()

            avg_conf = sum(confs) / max(1, len(confs)) if confs else 0.0
            return full_text, avg_conf
        except Exception as e:
            logger.warning(f"Tesseract OCR error: {e}")
            try:
                raw_text = pytesseract.image_to_string(image, lang=TESSERACT_LANG, config=config_str)
                return raw_text.strip(), 50.0
            except Exception:
                return "", 0.0

    def ocr_paddle(self, image: Image.Image) -> Tuple[str, float]:
        """Run PaddleOCR if available."""
        if not self.has_paddle:
            return "", 0.0
        try:
            np_img = np.array(image.convert("RGB"))
            result = self.paddle_engine.ocr(np_img, cls=True)
            if not result or not result[0]:
                return "", 0.0

            lines = []
            confs = []
            for line in result[0]:
                text = line[1][0].strip()
                conf = float(line[1][1]) * 100.0
                if text:
                    lines.append(text)
                    confs.append(conf)

            full_text = "\n".join(lines)
            avg_conf = sum(confs) / max(1, len(confs)) if confs else 0.0
            return full_text, avg_conf
        except Exception as e:
            logger.warning(f"PaddleOCR error: {e}")
            return "", 0.0

    def run_tier1(self, image: Image.Image) -> Dict[str, Any]:
        """
        Tier 1: Fast classical OCR with primary profile.
        If dual engines are enabled, cross-checks Tesseract and PaddleOCR.
        """
        prep_img = self.preprocessor.preprocess_profile_standard(image)
        tess_text, tess_conf = self.ocr_tesseract(prep_img, psm=TESSERACT_PSM_BLOCK)

        if self.has_paddle:
            paddle_text, paddle_conf = self.ocr_paddle(prep_img)
            # Combine or select highest confidence
            primary_text = tess_text if tess_conf >= paddle_conf else paddle_text
            avg_conf = (tess_conf + paddle_conf) / 2.0
            agreement = tess_text.strip().lower() == paddle_text.strip().lower()
            threshold = OCR_CONFIDENCE_THRESHOLD_DUAL_ENGINE
            needs_retry = (avg_conf < threshold) or (not agreement and avg_conf < 85.0)

            return {
                "text": primary_text,
                "confidence": avg_conf,
                "tier": ExtractionTier.TIER_1.value,
                "tesseract_text": tess_text,
                "paddle_text": paddle_text,
                "needs_remediation": needs_retry,
            }
        else:
            # Single-engine mode (Tesseract only) with higher threshold
            threshold = OCR_CONFIDENCE_THRESHOLD_SINGLE_ENGINE
            needs_retry = tess_conf < threshold

            return {
                "text": tess_text,
                "confidence": tess_conf,
                "tier": ExtractionTier.TIER_1.value,
                "tesseract_text": tess_text,
                "paddle_text": None,
                "needs_remediation": needs_retry,
            }

    def run_tier2_remediation(self, image: Image.Image) -> Dict[str, Any]:
        """
        Tier 2: Automatic remediation with alternate image preprocessing profiles.
        """
        profiles = ["adaptive_thresh", "otsu", "denoise_heavy"]
        best_text = ""
        best_conf = 0.0

        for profile in profiles:
            prep_img = self.preprocessor.get_preprocessed_image(image, profile)
            tess_text, tess_conf = self.ocr_tesseract(prep_img, psm=TESSERACT_PSM_BLOCK)
            if tess_conf > best_conf:
                best_conf = tess_conf
                best_text = tess_text

            if best_conf >= OCR_CONFIDENCE_THRESHOLD_SINGLE_ENGINE:
                break

        needs_tier3 = best_conf < TIER3_ESCALATION_CONFIDENCE_CEILING
        return {
            "text": best_text,
            "confidence": best_conf,
            "tier": ExtractionTier.TIER_2.value,
            "needs_escalation": needs_tier3,
        }

    def run_tier3_vision_escalation(self, image: Image.Image) -> Optional[Dict[str, Any]]:
        """
        Tier 3: Vision LLM escalation for difficult cards.
        """
        data = self.vision_provider.extract_card_fields(image)
        if data:
            data["tier"] = ExtractionTier.TIER_3.value
            data["confidence"] = 95.0
            return data
        return None
