"""Configuration and constants for the Electoral Roll Extraction Pipeline."""

import os
import shutil
from pathlib import Path
from typing import Dict, List, Optional

# ---------------------------------------------------------------------------
# Base Directories
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = BASE_DIR / "src"
OUTPUT_DIR = BASE_DIR / "output"

# ---------------------------------------------------------------------------
# Tesseract OCR Configuration
# ---------------------------------------------------------------------------
def detect_tesseract_path() -> Optional[str]:
    """Auto-detect Tesseract executable path on Windows and Linux/macOS."""
    env_path = os.getenv("TESSERACT_CMD")
    if env_path and os.path.exists(env_path):
        return env_path

    which_path = shutil.which("tesseract")
    if which_path:
        return which_path

    common_windows_paths = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
    ]
    for path in common_windows_paths:
        if os.path.exists(path):
            return path
    return None

TESSERACT_CMD = detect_tesseract_path()
TESSERACT_LANG = "eng"
TESSERACT_PSM_BLOCK = 6     # Assume a single uniform block of text
TESSERACT_PSM_LINE = 7      # Treat the image as a single text line
TESSERACT_PSM_SPARSE = 11   # Sparse text with OSD

# ---------------------------------------------------------------------------
# PaddleOCR Configuration
# ---------------------------------------------------------------------------
ENABLE_PADDLE_OCR = os.getenv("ENABLE_PADDLE_OCR", "true").lower() in ("true", "1", "yes")

# ---------------------------------------------------------------------------
# Vision LLM Escalation Settings (Tier 3)
# ---------------------------------------------------------------------------
VISION_PROVIDER = os.getenv("VISION_PROVIDER", "gemini")  # gemini, anthropic, openai, mock
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

# ---------------------------------------------------------------------------
# OCR Confidence & Manual Review Thresholds
# ---------------------------------------------------------------------------
OCR_CONFIDENCE_THRESHOLD_DUAL_ENGINE = float(os.getenv("OCR_CONF_DUAL", "70.0"))
OCR_CONFIDENCE_THRESHOLD_SINGLE_ENGINE = float(os.getenv("OCR_CONF_SINGLE", "80.0"))
OCR_EPIC_MIN_CONFIDENCE = float(os.getenv("OCR_EPIC_MIN_CONF", "85.0"))
TIER3_ESCALATION_CONFIDENCE_CEILING = float(os.getenv("TIER3_CONF_CEILING", "65.0"))
MAX_TIER2_RETRIES = int(os.getenv("MAX_TIER2_RETRIES", "2"))

# ---------------------------------------------------------------------------
# Image Preprocessing & Grid Layout Constants
# ---------------------------------------------------------------------------
NATIVE_PAGE_WIDTH = 949
NATIVE_PAGE_HEIGHT = 1343
ESTIMATED_DPI = 115

GRID_COLUMNS = 3
MAX_GRID_ROWS = 10
MAX_CARDS_PER_PAGE = 30

ISOLATION_MARGIN_PX = 3
UPSCALE_FACTOR = 3  # Lanczos 3x scaling for low-res ~115 DPI source

CLAHE_CLIP_LIMIT = 2.0
CLAHE_GRID_SIZE = (8, 8)

# ---------------------------------------------------------------------------
# Constituency & Part Ground Truth Standards (171-Gangadhara Nellore SC, Part 152)
# ---------------------------------------------------------------------------
DEFAULT_CONSTITUENCY = "171-GANGADHARA NELLORE (SC)"
DEFAULT_PART_NO = "152"

KNOWN_SECTIONS: List[str] = [
    "1-Giddamakarajapuram 1",
    "2-Vaddikandriga",
    "3-Ksheerasamudram 1",
    "4-Ksheerasamudram 2",
    "5-Ksheerasamudram bc colony",
    "6-Giddamakarajapuram 2",
]

SECTIONS_MAP: Dict[int, str] = {
    1: "1-Giddamakarajapuram 1",
    2: "2-Vaddikandriga",
    3: "3-Ksheerasamudram 1",
    4: "4-Ksheerasamudram 2",
    5: "5-Ksheerasamudram bc colony",
    6: "6-Giddamakarajapuram 2",
}

GROUND_TRUTH_TOTALS = {
    "total_electors": 1139,
    "male": 553,
    "female": 586,
    "third_gender": 0,
    "additions": 0,
    "deletions": 0,
    "modifications": 1,
}

# ---------------------------------------------------------------------------
# Deletion Codes & Descriptions (Page 45 Legend + Extensible fallback)
# ---------------------------------------------------------------------------
DELETION_CODE_LEGEND: Dict[str, str] = {
    "E": "Expired",
    "S": "Shifted/Change of Residence",
    "R": "Duplicate",
    "M": "Missing",
    "Q": "Disqualified",
}
