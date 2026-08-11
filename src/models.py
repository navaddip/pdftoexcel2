"""Pydantic data models and enums for the Electoral Roll extraction pipeline."""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class GenderEnum(str, Enum):
    MALE = "Male"
    FEMALE = "Female"
    THIRD_GENDER = "Third Gender"


class RelationshipEnum(str, Enum):
    FATHER = "Father"
    HUSBAND = "Husband"
    MOTHER = "Mother"
    OTHER = "Other"


class ElectorStatus(str, Enum):
    ACTIVE = "ACTIVE"
    MODIFIED = "MODIFIED"
    ADDED = "ADDED"
    DELETED = "DELETED"
    UNKNOWN = "UNKNOWN"


class RecordType(str, Enum):
    MOTHER_ROLL = "MOTHER_ROLL"
    SUPPLEMENT_ADDITION = "SUPPLEMENT_ADDITION"
    SUPPLEMENT_DELETION = "SUPPLEMENT_DELETION"
    SUPPLEMENT_MODIFICATION = "SUPPLEMENT_MODIFICATION"


class PageType(str, Enum):
    COVER = "COVER"
    MAPS_PHOTOS = "MAPS_PHOTOS"
    VOTER_GRID = "VOTER_GRID"
    ADDITIONS = "ADDITIONS"
    DELETIONS = "DELETIONS"
    SUMMARY = "SUMMARY"
    UNKNOWN = "UNKNOWN"


class ExtractionTier(str, Enum):
    TIER_1 = "Tier 1"
    TIER_2 = "Tier 2 retry"
    TIER_3 = "Tier 3 vision escalation"
    MANUAL_REVIEW = "Manual review required"


class CardBoundingBox(BaseModel):
    x: int
    y: int
    w: int
    h: int
    row_idx: int
    col_idx: int
    page_num: int
    card_id: str


class VoterRecord(BaseModel):
    serial_number: Optional[int] = None
    raw_serial_text: str = ""
    has_hash_marker: bool = False
    voter_id: str = ""
    name: str = ""
    relationship_type: Optional[RelationshipEnum] = None
    relative_name: str = ""
    house_no: str = ""
    age: Optional[int] = None
    gender: Optional[GenderEnum] = None
    photo_status: str = "Available"
    section_no: Optional[int] = None
    section_name: str = ""
    assembly_constituency: str = ""
    part_no: str = ""
    page_no: int = 0
    card_id: str = ""
    status: ElectorStatus = ElectorStatus.ACTIVE
    record_type: RecordType = RecordType.MOTHER_ROLL
    deletion_reason_code: Optional[str] = None
    deletion_reason_desc: Optional[str] = None
    ocr_confidence: float = 0.0
    extraction_tier: str = ExtractionTier.TIER_1.value
    extraction_notes: str = ""


class ExtractionError(BaseModel):
    card_id: str
    page_no: int
    row_idx: int
    col_idx: int
    raw_ocr_text: str = ""
    error_reason: str = ""
    attempted_tiers: List[str] = Field(default_factory=list)
    suggested_action: str = "Manual review required"


class GroundTruthSummary(BaseModel):
    starting_serial: int = 1
    ending_serial: int = 1139
    total_electors: int = 1139
    male: int = 553
    female: int = 586
    third_gender: int = 0
    additions: int = 0
    deletions: int = 0
    modifications: int = 1


class CheckpointResult(BaseModel):
    checkpoint_name: str
    passed: bool
    details: str
    metrics: Dict[str, Any] = Field(default_factory=dict)


class ValidationReport(BaseModel):
    is_valid: bool = False
    expected_totals: GroundTruthSummary = Field(default_factory=GroundTruthSummary)
    extracted_totals: Dict[str, int] = Field(default_factory=dict)
    match_results: Dict[str, bool] = Field(default_factory=dict)
    closure_assertion_passed: bool = False
    total_cards_detected: int = 0
    valid_records_count: int = 0
    errors_count: int = 0
    checkpoints: List[CheckpointResult] = Field(default_factory=list)
    section_breakdown: List[Dict[str, Any]] = Field(default_factory=list)


class ProgressUpdate(BaseModel):
    stage: str
    current: int
    total: int
    percentage: float
    message: str
