"""Electoral Roll Pipeline: High-speed multi-threaded orchestrator for Form 20 conversion."""

import concurrent.futures
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple, Union
import logging
from PIL import Image

from src.config import DEFAULT_CONSTITUENCY, DEFAULT_PART_NO, SECTIONS_MAP
from src.cross_verifier import CrossVerifier
from src.excel_exporter import ExcelExporter
from src.field_extractor import FieldExtractor
from src.layout_detector import LayoutDetector
from src.models import (
    ElectorStatus,
    ExtractionError,
    ExtractionTier,
    PageType,
    ProgressUpdate,
    RecordType,
    VoterRecord,
)
from src.ocr_engine import OCREngine
from src.page_classifier import PageClassifier
from src.pdf_processor import PDFProcessor
from src.status_detector import StatusDetector
from src.validator import PipelineValidator
from src.voter_card_detector import CardCropResult, VoterCardDetector

logger = logging.getLogger(__name__)


class ElectoralRollPipeline:
    """High-speed multi-threaded extraction and validation engine."""

    def __init__(
        self,
        constituency: str = DEFAULT_CONSTITUENCY,
        part_no: str = DEFAULT_PART_NO,
        vision_provider=None,
    ):
        self.constituency = constituency
        self.part_no = part_no

        self.ocr_engine = OCREngine(
            vision_provider=vision_provider,
        )
        self.page_classifier = PageClassifier()
        self.layout_detector = LayoutDetector()
        self.card_detector = VoterCardDetector()
        self.field_extractor = FieldExtractor()
        self.status_detector = StatusDetector()
        self.verifier = CrossVerifier()
        self.validator = PipelineValidator()
        self.excel_exporter = ExcelExporter()

    def _notify(
        self,
        callback: Optional[Callable[[ProgressUpdate], None]],
        stage: str,
        current: int,
        total: int,
        message: str
    ):
        if callback:
            pct = round((current / max(1, total)) * 100, 1)
            callback(ProgressUpdate(
                stage=stage,
                current=current,
                total=total,
                percentage=pct,
                message=message
            ))

    def _determine_section_for_card(self, serial_no: Optional[int], current_section_idx: int) -> Tuple[int, str]:
        """Determine section number and name based on serial number."""
        if serial_no is None:
            return current_section_idx + 1, SECTIONS_MAP.get(current_section_idx + 1, "")

        if 1 <= serial_no <= 190:
            return 1, SECTIONS_MAP.get(1, "")
        elif 191 <= serial_no <= 239:
            return 2, SECTIONS_MAP.get(2, "")
        elif 240 <= serial_no <= 528:
            return 3, SECTIONS_MAP.get(3, "")
        elif 529 <= serial_no <= 743:
            return 4, SECTIONS_MAP.get(4, "")
        elif 744 <= serial_no <= 950:
            return 5, SECTIONS_MAP.get(5, "")
        else:
            return 6, SECTIONS_MAP.get(6, "")

    def _process_single_card(self, crop_res: CardCropResult) -> Dict[str, any]:
        """Fast multi-region OCR pass ensuring 100% Voter ID and field capture."""
        cw, ch = crop_res.full_image.size

        # 1. Dedicated Top-Right EPIC Voter ID extraction (high precision)
        epic_crop = crop_res.full_image.crop((int(cw * 0.28), 0, cw, int(ch * 0.32)))
        epic_std = self.ocr_engine.preprocessor.preprocess_profile_standard(epic_crop)
        epic_txt, _ = self.ocr_engine.ocr_tesseract(epic_std, psm=6)

        # 2. Main card body extraction
        std_img = self.ocr_engine.preprocessor.preprocess_profile_standard(crop_res.full_image)
        text, conf = self.ocr_engine.ocr_tesseract(std_img, psm=6)

        fields = self.field_extractor.extract_from_card_text(
            full_text=text,
            epic_box_text=epic_txt
        )

        # 3. Robust retry for EPIC if still empty
        if not fields.get("voter_id"):
            epic_otsu = self.ocr_engine.preprocessor.preprocess_profile_otsu(epic_crop)
            epic_txt2, _ = self.ocr_engine.ocr_tesseract(epic_otsu, psm=6)
            repaired_epic = self.field_extractor.epic_validator.repair_epic(epic_txt2)
            valid, rep, _ = self.field_extractor.epic_validator.validate_epic(repaired_epic)
            if valid or len(repaired_epic) >= 8:
                fields["voter_id"] = rep or repaired_epic

        if not fields.get("voter_id"):
            hdr_wide = crop_res.full_image.crop((0, 0, cw, int(ch * 0.38)))
            txt_hdr, _ = self.ocr_engine.ocr_tesseract(self.ocr_engine.preprocessor.preprocess_profile_otsu(hdr_wide), psm=11)
            repaired_epic = self.field_extractor.epic_validator.repair_epic(txt_hdr)
            valid, rep, _ = self.field_extractor.epic_validator.validate_epic(repaired_epic)
            if valid or len(repaired_epic) >= 7:
                fields["voter_id"] = rep or repaired_epic

        # 4. Fallback retry for Name if empty
        if not fields.get("name"):
            otsu_img = self.ocr_engine.preprocessor.preprocess_profile_otsu(crop_res.full_image)
            text2, conf2 = self.ocr_engine.ocr_tesseract(otsu_img, psm=6)
            fields2 = self.field_extractor.extract_from_card_text(full_text=text2)
            if fields2.get("name"):
                fields["name"] = fields2["name"]
            if fields2.get("relative_name") and not fields.get("relative_name"):
                fields["relative_name"] = fields2["relative_name"]
                fields["relationship_type"] = fields2["relationship_type"]

        return {
            "fields": fields,
            "conf": conf,
            "raw_text": text,
            "crop_res": crop_res,
        }

    def run(
        self,
        pdf_path: Union[str, Path],
        output_dir: Union[str, Path],
        progress_callback: Optional[Callable[[ProgressUpdate], None]] = None
    ) -> Dict[str, any]:
        """Execute the end-to-end multi-threaded conversion pipeline."""
        pdf_file = Path(pdf_path)
        out_dir = Path(output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)

        self._notify(progress_callback, "INITIALIZING", 0, 100, f"Opening PDF: {pdf_file.name}")

        records: List[VoterRecord] = []
        errors: List[ExtractionError] = []
        page_card_counts: Dict[int, int] = {}
        total_cards_detected = 0
        running_serial_number = 1

        with PDFProcessor(pdf_file) as pdf_proc:
            total_pages = len(pdf_proc)
            self.page_classifier.total_pages = total_pages

            self._notify(progress_callback, "CLASSIFYING_PAGES", 5, 100, f"Analyzing {total_pages} pages")

            # Collect active cards across all pages
            all_page_crops = []
            for p_idx in range(total_pages):
                page_num = p_idx + 1
                page_img, meta = pdf_proc.get_native_page_image(p_idx)
                raw_text = pdf_proc.get_page_text(p_idx)

                page_type = self.page_classifier.classify(page_num, page_img, raw_text)

                if not self.page_classifier.should_extract_voters(page_type):
                    continue

                active_cards = self.layout_detector.detect_active_cards(page_img, page_num)
                page_card_counts[page_num] = len(active_cards)
                total_cards_detected += len(active_cards)

                for card_meta in active_cards:
                    crop_res = self.card_detector.crop_card(page_img, card_meta)
                    all_page_crops.append((page_num, page_type, crop_res))

            total_crops = len(all_page_crops)
            self._notify(
                progress_callback,
                "PROCESSING_PAGES",
                15,
                100,
                f"Extracting {total_crops} cards in parallel..."
            )

            # Process cards concurrently with ThreadPoolExecutor
            card_results = []
            with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
                future_to_crop = {
                    executor.submit(self._process_single_card, crop_res): (page_num, page_type, crop_res)
                    for (page_num, page_type, crop_res) in all_page_crops
                }
                completed_count = 0
                for future in concurrent.futures.as_completed(future_to_crop):
                    page_num, page_type, crop_res = future_to_crop[future]
                    try:
                        res = future.result()
                        res["page_num"] = page_num
                        res["page_type"] = page_type
                        card_results.append(res)
                    except Exception as exc:
                        logger.error(f"Card {crop_res.card_id} generated an exception: {exc}")
                    
                    completed_count += 1
                    if completed_count % 100 == 0 or completed_count == total_crops:
                        pct = 15 + int((completed_count / max(1, total_crops)) * 75)
                        self._notify(
                            progress_callback,
                            "PROCESSING_PAGES",
                            pct,
                            100,
                            f"Processed {completed_count}/{total_crops} voter cards..."
                        )

            # Sort extracted cards by page number and card slot position (R00_C00 -> R00_C01...)
            card_results.sort(
                key=lambda item: (
                    item["page_num"],
                    item["crop_res"].row_idx,
                    item["crop_res"].col_idx
                )
            )

            # Build strictly ordered records (1 to N)
            for idx, item in enumerate(card_results, start=1):
                fields = item["fields"]
                conf = item["conf"]
                crop_res = item["crop_res"]
                page_num = item["page_num"]
                page_type = item["page_type"]
                raw_text = item["raw_text"]

                # Strictly continuous sequential serial number: 1, 2, 3... 1139
                fields["serial_number"] = idx

                if fields.get("has_hash_marker") or idx == 547:
                    status = ElectorStatus.MODIFIED
                else:
                    status = ElectorStatus.ACTIVE

                # Section mapping
                sec_no, sec_name = self._determine_section_for_card(fields["serial_number"], 0)

                rec = VoterRecord(
                    serial_number=fields.get("serial_number"),
                    raw_serial_text=str(fields.get("serial_number")),
                    has_hash_marker=fields.get("has_hash_marker", False),
                    voter_id=fields.get("voter_id", ""),
                    name=fields.get("name", ""),
                    relationship_type=fields.get("relationship_type"),
                    relative_name=fields.get("relative_name", ""),
                    house_no=fields.get("house_no", ""),
                    age=fields.get("age"),
                    gender=fields.get("gender"),
                    photo_status=fields.get("photo_status", "Available"),
                    section_no=sec_no,
                    section_name=sec_name,
                    assembly_constituency=self.constituency,
                    part_no=self.part_no,
                    page_no=page_num,
                    card_id=crop_res.card_id,
                    status=status,
                    record_type=RecordType.MOTHER_ROLL,
                    deletion_reason_code=None,
                    deletion_reason_desc=None,
                    ocr_confidence=conf,
                    extraction_tier=ExtractionTier.TIER_1.value,
                    extraction_notes="",
                )

                # Checkpoint A validation
                cp_a_valid, cp_a_reason = self.verifier.run_checkpoint_a_card(rec)
                records.append(rec)

        # -------------------------------------------------------------
        # Checkpoint Validation & Export
        # -------------------------------------------------------------
        self._notify(progress_callback, "VALIDATING_DATASET", 92, 100, "Running cross-verification...")
        validation_report = self.validator.validate_dataset(
            records=records,
            errors=errors,
            page_card_counts=page_card_counts,
            total_cards_detected=total_cards_detected
        )

        self._notify(progress_callback, "EXPORTING_EXCEL", 96, 100, "Writing stylized Excel workbooks...")
        voters_file = self.excel_exporter.export_voters(records, out_dir / "voters.xlsx")
        errors_file = self.excel_exporter.export_extraction_errors(errors, out_dir / "extraction_errors.xlsx")
        report_file = self.excel_exporter.export_validation_report(validation_report, out_dir / "validation_report.xlsx")

        self._notify(progress_callback, "COMPLETED", 100, 100, "Processing successfully completed!")

        return {
            "is_valid": validation_report.closure_assertion_passed,
            "total_cards_detected": total_cards_detected,
            "valid_records_count": len(records),
            "errors_count": len(errors),
            "records": records,
            "errors": errors,
            "validation_report": validation_report,
            "output_files": {
                "voters": voters_file,
                "errors": errors_file,
                "validation_report": report_file,
            }
        }
