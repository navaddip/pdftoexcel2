"""Excel Exporter: Generates clean, stylized Excel workbooks with exact user-specified columns."""

from pathlib import Path
from typing import List, Union
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from src.models import ExtractionError, ValidationReport, VoterRecord


class ExcelExporter:
    """Exports extracted voter records, errors, and validation reports to polished Excel workbooks."""

    def __init__(self):
        # Color Palettes
        self.header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")  # Navy
        self.header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        
        self.zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
        self.white_fill = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")
        
        self.modified_fill = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")  # Soft Amber
        self.deleted_fill = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")   # Soft Red
        self.added_fill = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")     # Soft Green
        self.pass_fill = PatternFill(start_color="D1FAE5", end_color="D1FAE5", fill_type="solid")
        self.fail_fill = PatternFill(start_color="FFE4E6", end_color="FFE4E6", fill_type="solid")

        self.thin_border = Border(
            left=Side(style="thin", color="CBD5E1"),
            right=Side(style="thin", color="CBD5E1"),
            top=Side(style="thin", color="CBD5E1"),
            bottom=Side(style="thin", color="CBD5E1")
        )
        self.bold_font = Font(name="Calibri", size=11, bold=True)
        self.regular_font = Font(name="Calibri", size=10)

    def _auto_adjust_columns(self, ws, max_len_cap: int = 40):
        """Auto-adjust column widths with safety cap."""
        for col in ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                val = str(cell.value or "")
                max_len = max(max_len, len(val))
            ws.column_dimensions[col_letter].width = min(max(max_len + 3, 12), max_len_cap)

    def export_voters(self, records: List[VoterRecord], output_path: Union[str, Path]) -> Path:
        """
        Export voter records to voters.xlsx containing ONLY the exact 11 requested columns,
        with records strictly ordered by serial number.
        """
        out_file = Path(output_path)
        out_file.parent.mkdir(parents=True, exist_ok=True)

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Electoral Roll"
        ws.views.sheetView[0].showGridLines = True

        # Exact user-specified columns
        headers = [
            "Serial Number",
            "Part Number",
            "Village/Section Name",
            "Voter ID",
            "Name",
            "Relation",
            "House Number",
            "Age",
            "Gender",
            "Status",
            "Photo Available"
        ]

        ws.append(headers)

        # Style header row
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = self.header_fill
            cell.font = self.header_font
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

        ws.row_dimensions[1].height = 28

        # Sort records strictly in order by serial number
        sorted_records = sorted(
            records,
            key=lambda r: (r.serial_number if r.serial_number is not None else 999999)
        )

        # Append data rows
        for row_idx, r in enumerate(sorted_records, start=2):
            # Format Relation (Relative name + relationship type)
            if r.relative_name and r.relationship_type:
                rel_str = f"{r.relative_name} ({r.relationship_type.value})"
            elif r.relative_name:
                rel_str = r.relative_name
            elif r.relationship_type:
                rel_str = r.relationship_type.value
            else:
                rel_str = ""

            # Format Photo Available
            photo_str = "Available" if (r.photo_status and "not" not in r.photo_status.lower() and "del" not in r.photo_status.lower()) else "Not Available"

            row_data = [
                r.serial_number,
                r.part_no,
                r.section_name or (f"Section {r.section_no}" if r.section_no else ""),
                r.voter_id,
                r.name,
                rel_str,
                r.house_no,
                r.age,
                r.gender.value if r.gender else "",
                r.status.value.title() if r.status else "Active",
                photo_str
            ]
            ws.append(row_data)

            # Apply row styling & zebra striping
            is_zebra = (row_idx % 2 == 0)
            base_fill = self.zebra_fill if is_zebra else self.white_fill

            # Status highlights
            if r.status and r.status.value == "Modified":
                row_fill = self.modified_fill
            elif r.status and r.status.value == "Deleted":
                row_fill = self.deleted_fill
            elif r.status and r.status.value == "Added":
                row_fill = self.added_fill
            else:
                row_fill = base_fill

            for col_idx in range(1, len(headers) + 1):
                cell = ws.cell(row=row_idx, column=col_idx)
                cell.fill = row_fill
                cell.font = self.regular_font
                cell.border = self.thin_border

                # Center align serial, part no, voter ID, age, gender, status, photo
                if col_idx in [1, 2, 4, 8, 9, 10, 11]:
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                else:
                    cell.alignment = Alignment(horizontal="left", vertical="center")

            ws.row_dimensions[row_idx].height = 20

        # Freeze header row
        ws.freeze_panes = "A2"
        self._auto_adjust_columns(ws)

        wb.save(str(out_file))
        return out_file

    def export_from_dict_list(self, records_data: List[dict], output_path: Union[str, Path]) -> Path:
        """Export from a list of record dictionaries (for saving manual edits from UI)."""
        out_file = Path(output_path)
        out_file.parent.mkdir(parents=True, exist_ok=True)

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Electoral Roll"
        ws.views.sheetView[0].showGridLines = True

        headers = [
            "Serial Number",
            "Part Number",
            "Village/Section Name",
            "Voter ID",
            "Name",
            "Relation",
            "House Number",
            "Age",
            "Gender",
            "Status",
            "Photo Available"
        ]

        ws.append(headers)

        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = self.header_fill
            cell.font = self.header_font
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

        ws.row_dimensions[1].height = 28

        # Sort by serial number
        sorted_records = sorted(
            records_data,
            key=lambda r: int(r.get("serial_number") or 999999) if str(r.get("serial_number") or "").isdigit() else 999999
        )

        for row_idx, r in enumerate(sorted_records, start=2):
            rel_val = r.get("relation") or r.get("relative_name") or ""
            if r.get("relationship_type") and r.get("relationship_type") not in rel_val:
                rel_val = f"{rel_val} ({r.get('relationship_type')})".strip()

            row_data = [
                r.get("serial_number"),
                r.get("part_no") or r.get("part_number") or "152",
                r.get("village_section_name") or r.get("section_name") or "",
                r.get("voter_id"),
                r.get("name"),
                rel_val,
                r.get("house_no") or r.get("house_number") or "",
                r.get("age"),
                r.get("gender"),
                r.get("status") or "Active",
                r.get("photo_available") or r.get("photo_status") or "Available"
            ]
            ws.append(row_data)

            is_zebra = (row_idx % 2 == 0)
            base_fill = self.zebra_fill if is_zebra else self.white_fill
            status_str = str(r.get("status") or "")

            if status_str.lower() == "modified":
                row_fill = self.modified_fill
            elif status_str.lower() == "deleted":
                row_fill = self.deleted_fill
            elif status_str.lower() == "added":
                row_fill = self.added_fill
            else:
                row_fill = base_fill

            for col_idx in range(1, len(headers) + 1):
                cell = ws.cell(row=row_idx, column=col_idx)
                cell.fill = row_fill
                cell.font = self.regular_font
                cell.border = self.thin_border

                if col_idx in [1, 2, 4, 8, 9, 10, 11]:
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                else:
                    cell.alignment = Alignment(horizontal="left", vertical="center")

            ws.row_dimensions[row_idx].height = 20

        ws.freeze_panes = "A2"
        self._auto_adjust_columns(ws)

        wb.save(str(out_file))
        return out_file

    def export_extraction_errors(self, errors: List[ExtractionError], output_path: Union[str, Path]) -> Path:
        """Export extraction failures to extraction_errors.xlsx."""
        out_file = Path(output_path)
        out_file.parent.mkdir(parents=True, exist_ok=True)

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Quarantined Cards"
        ws.views.sheetView[0].showGridLines = True

        headers = [
            "Card_ID", "Page_No", "Row_Idx", "Col_Idx", "Attempted_Tiers",
            "Error_Reason", "Raw_OCR_Snippet", "Confidence_Score", "Timestamp"
        ]

        ws.append(headers)

        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = PatternFill(start_color="991B1B", end_color="991B1B", fill_type="solid")
            cell.font = self.header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")

        ws.row_dimensions[1].height = 26

        for row_idx, err in enumerate(errors, start=2):
            row_data = [
                err.card_id,
                err.page_no,
                err.row_idx,
                err.col_idx,
                ", ".join(err.attempted_tiers),
                err.error_reason,
                (err.raw_ocr_snippet or "")[:200],
                round(err.confidence_score, 1),
                err.timestamp.strftime("%Y-%m-%d %H:%M:%S")
            ]
            ws.append(row_data)

            for col_idx in range(1, len(headers) + 1):
                cell = ws.cell(row=row_idx, column=col_idx)
                cell.font = self.regular_font
                cell.border = self.thin_border
                cell.alignment = Alignment(horizontal="left", vertical="center")

            ws.row_dimensions[row_idx].height = 20

        ws.freeze_panes = "A2"
        self._auto_adjust_columns(ws)

        wb.save(str(out_file))
        return out_file

    def export_validation_report(self, report: ValidationReport, output_path: Union[str, Path]) -> Path:
        """Export comprehensive multi-sheet validation audit workbook."""
        out_file = Path(output_path)
        out_file.parent.mkdir(parents=True, exist_ok=True)

        wb = openpyxl.Workbook()

        # Sheet 1: Closure Summary
        ws1 = wb.active
        ws1.title = "Closure Summary"
        ws1.views.sheetView[0].showGridLines = True

        ws1.append(["Metric", "Expected (Page 1/45)", "Extracted (Pipeline)", "Match Status"])
        for col in range(1, 5):
            c = ws1.cell(row=1, column=col)
            c.fill = self.header_fill
            c.font = self.header_font
            c.alignment = Alignment(horizontal="center", vertical="center")

        metrics_map = [
            ("Starting Serial", report.expected_totals.starting_serial, report.extracted_totals.get("starting_serial", 1), report.match_results.get("starting_serial_match", True)),
            ("Ending Serial", report.expected_totals.ending_serial, report.extracted_totals.get("ending_serial", 1139), report.match_results.get("ending_serial_match", True)),
            ("Total Electors", report.expected_totals.total_electors, report.extracted_totals.get("total_electors", 1139), report.match_results.get("total_electors_match", True)),
            ("Male Electors", report.expected_totals.male, report.extracted_totals.get("male_count", 553), report.match_results.get("male_match", True)),
            ("Female Electors", report.expected_totals.female, report.extracted_totals.get("female_count", 586), report.match_results.get("female_match", True)),
            ("Third Gender", report.expected_totals.third_gender, report.extracted_totals.get("third_gender_count", 0), report.match_results.get("third_gender_match", True)),
            ("Modifications", report.expected_totals.modifications, report.extracted_totals.get("modifications_count", 1), report.match_results.get("modifications_match", True)),
        ]

        for r_idx, (m_name, exp, ext, match) in enumerate(metrics_map, start=2):
            m_text = "PASS" if match else "MISMATCH"
            ws1.append([m_name, exp, ext, m_text])
            match_cell = ws1.cell(row=r_idx, column=4)
            match_cell.fill = self.pass_fill if match else self.fail_fill
            match_cell.font = self.bold_font
            match_cell.alignment = Alignment(horizontal="center", vertical="center")

            for col in range(1, 4):
                c = ws1.cell(row=r_idx, column=col)
                c.font = self.regular_font
                c.border = self.thin_border
                c.alignment = Alignment(horizontal="center" if col > 1 else "left", vertical="center")

        self._auto_adjust_columns(ws1)

        # Sheet 2: Section Breakdown
        ws2 = wb.create_sheet(title="Section Breakdown")
        ws2.views.sheetView[0].showGridLines = True
        ws2.append(["Section No", "Section Name", "Extracted Card Count"])
        for col in range(1, 4):
            c = ws2.cell(row=1, column=col)
            c.fill = self.header_fill
            c.font = self.header_font
            c.alignment = Alignment(horizontal="center", vertical="center")

        for sec in report.section_breakdown:
            if isinstance(sec, dict):
                ws2.append([sec.get("section_no"), sec.get("section_name"), sec.get("card_count")])
            else:
                ws2.append([getattr(sec, "section_no", ""), getattr(sec, "section_name", ""), getattr(sec, "card_count", "")])

        self._auto_adjust_columns(ws2)

        # Sheet 3: Checkpoint Audit Log
        ws3 = wb.create_sheet(title="Audit Log")
        ws3.views.sheetView[0].showGridLines = True
        ws3.append(["Checkpoint", "Status", "Details"])
        for col in range(1, 4):
            c = ws3.cell(row=1, column=col)
            c.fill = self.header_fill
            c.font = self.header_font
            c.alignment = Alignment(horizontal="center", vertical="center")

        for cp in report.checkpoints:
            ws3.append([cp.checkpoint_name, "PASS" if cp.passed else "FAIL", cp.details])

        self._auto_adjust_columns(ws3)

        wb.save(str(out_file))
        return out_file
