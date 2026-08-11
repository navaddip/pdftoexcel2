"""FastAPI Backend Server for Electoral Roll PDF-to-Excel Web Application."""

import io
import os
import shutil
import threading
import uuid
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, UploadFile, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from src.config import DEFAULT_CONSTITUENCY, DEFAULT_PART_NO, OUTPUT_DIR
from src.excel_exporter import ExcelExporter
from src.models import ProgressUpdate
from src.pipeline import ElectoralRollPipeline

# Application setup
app = FastAPI(title="Electoral Roll PDF to Excel Studio", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
UPLOADS_DIR = BASE_DIR / "uploads"
JOBS_DIR = BASE_DIR / "jobs_output"

STATIC_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
JOBS_DIR.mkdir(parents=True, exist_ok=True)

# In-memory job state store
jobs_db: Dict[str, Dict[str, Any]] = {}
excel_exporter = ExcelExporter()


def run_pipeline_worker(
    job_id: str,
    pdf_path: Path,
    output_dir: Path,
    constituency: str = DEFAULT_CONSTITUENCY,
    part_no: str = DEFAULT_PART_NO
):
    """Background worker executing the ElectoralRollPipeline."""
    def progress_callback(update: ProgressUpdate):
        if job_id in jobs_db:
            jobs_db[job_id]["progress"] = {
                "stage": update.stage,
                "current": update.current,
                "total": update.total,
                "percentage": update.percentage,
                "message": update.message,
            }

    try:
        pipeline = ElectoralRollPipeline(
            constituency=constituency,
            part_no=part_no
        )
        res = pipeline.run(
            pdf_path=pdf_path,
            output_dir=output_dir,
            progress_callback=progress_callback
        )

        # Full records list for UI verification & inline editing
        records_data = []
        for r in res["records"]:
            # Format relation
            rel_str = r.relative_name or ""
            if r.relationship_type:
                rel_str = f"{r.relative_name} ({r.relationship_type.value})" if r.relative_name else r.relationship_type.value

            records_data.append({
                "serial_number": r.serial_number,
                "part_number": r.part_no or part_no,
                "village_section_name": r.section_name or f"Section {r.section_no}",
                "voter_id": r.voter_id,
                "name": r.name,
                "relation": rel_str,
                "house_number": r.house_no,
                "age": r.age,
                "gender": r.gender.value if r.gender else "",
                "status": r.status.value if r.status else "Active",
                "photo_available": "Available" if (r.photo_status and "not" not in r.photo_status.lower() and "del" not in r.photo_status.lower()) else "Not Available",
                "card_id": r.card_id,
                "has_flags": not r.name or not r.voter_id or r.serial_number is None,
            })

        rep = res["validation_report"]
        jobs_db[job_id]["status"] = "completed"
        jobs_db[job_id]["progress"]["percentage"] = 100.0
        jobs_db[job_id]["progress"]["stage"] = "COMPLETED"
        jobs_db[job_id]["progress"]["message"] = "Processing successfully completed!"
        jobs_db[job_id]["result"] = {
            "is_valid": res["is_valid"],
            "total_cards_detected": res["total_cards_detected"],
            "valid_records_count": res["valid_records_count"],
            "errors_count": res["errors_count"],
            "closure_assertion_passed": rep.closure_assertion_passed,
            "expected_totals": rep.expected_totals.model_dump(),
            "extracted_totals": rep.extracted_totals,
            "match_results": rep.match_results,
            "section_breakdown": rep.section_breakdown,
            "records": records_data,
            "output_files": {
                "voters": str(res["output_files"]["voters"]),
                "errors": str(res["output_files"]["errors"]),
                "validation_report": str(res["output_files"]["validation_report"]),
            }
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        jobs_db[job_id]["status"] = "failed"
        jobs_db[job_id]["error"] = str(e)
        jobs_db[job_id]["progress"]["message"] = f"Extraction failed: {str(e)}"


@app.post("/api/convert")
async def start_conversion(
    file: UploadFile = File(...),
    constituency: str = Form(DEFAULT_CONSTITUENCY),
    part_no: str = Form(DEFAULT_PART_NO),
):
    """Upload PDF and start high-speed extraction job."""
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    job_id = str(uuid.uuid4())[:8]
    job_upload_dir = UPLOADS_DIR / job_id
    job_output_dir = JOBS_DIR / job_id
    job_upload_dir.mkdir(parents=True, exist_ok=True)
    job_output_dir.mkdir(parents=True, exist_ok=True)

    dest_pdf = job_upload_dir / file.filename
    with open(dest_pdf, "wb") as f:
        content = await file.read()
        f.write(content)

    jobs_db[job_id] = {
        "job_id": job_id,
        "filename": file.filename,
        "file_size": len(content),
        "status": "processing",
        "progress": {
            "stage": "INITIALIZING",
            "current": 0,
            "total": 100,
            "percentage": 0.0,
            "message": "Initializing extraction worker...",
        },
        "constituency": constituency,
        "part_no": part_no,
        "result": None,
        "error": None,
        "pdf_path": str(dest_pdf),
        "output_dir": str(job_output_dir),
    }

    # Start multi-threaded worker thread
    thread = threading.Thread(
        target=run_pipeline_worker,
        args=(job_id, dest_pdf, job_output_dir, constituency, part_no),
        daemon=True
    )
    thread.start()

    return JSONResponse({
        "job_id": job_id,
        "filename": file.filename,
        "status": "processing"
    })


@app.get("/api/status/{job_id}")
async def get_job_status(job_id: str):
    """Poll job extraction status, progress, metrics, and complete data records."""
    if job_id not in jobs_db:
        raise HTTPException(status_code=404, detail="Job ID not found.")
    return JSONResponse(jobs_db[job_id])


@app.post("/api/save-edited/{job_id}")
async def save_edited_records(job_id: str, payload: Dict[str, Any] = Body(...)):
    """Save manual edits from the UI table and regenerate voters.xlsx."""
    if job_id not in jobs_db:
        raise HTTPException(status_code=404, detail="Job ID not found.")

    job = jobs_db[job_id]
    if job["status"] != "completed" or not job.get("result"):
        raise HTTPException(status_code=400, detail="Job is not completed.")

    records = payload.get("records", [])
    if not records:
        raise HTTPException(status_code=400, detail="No records provided.")

    voters_path = Path(job["result"]["output_files"]["voters"])
    excel_exporter.export_from_dict_list(records, voters_path)

    # Update in-memory records
    job["result"]["records"] = records

    return JSONResponse({
        "success": True,
        "message": f"Successfully updated and exported {len(records)} records.",
        "download_url": f"/api/download/{job_id}/voters"
    })


@app.get("/api/download/{job_id}/{file_type}")
async def download_file(job_id: str, file_type: str):
    """Download generated Excel workbooks (voters, errors, report, or zip bundle)."""
    if job_id not in jobs_db:
        raise HTTPException(status_code=404, detail="Job ID not found.")

    job = jobs_db[job_id]
    if job["status"] != "completed" or not job["result"]:
        raise HTTPException(status_code=400, detail="Job is not completed yet.")

    out_files = job["result"]["output_files"]

    if file_type == "voters":
        p = Path(out_files["voters"])
        return FileResponse(p, filename="voters.xlsx", media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    elif file_type == "errors":
        p = Path(out_files["errors"])
        return FileResponse(p, filename="extraction_errors.xlsx", media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    elif file_type == "report":
        p = Path(out_files["validation_report"])
        return FileResponse(p, filename="validation_report.xlsx", media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    elif file_type == "bundle":
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
            for fname, fpath in out_files.items():
                p = Path(fpath)
                if p.exists():
                    zip_file.write(p, arcname=p.name)

        zip_buffer.seek(0)
        return StreamingResponse(
            zip_buffer,
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="electoral_roll_{job_id}_export.zip"'}
        )
    else:
        raise HTTPException(status_code=400, detail=f"Invalid file_type: {file_type}")


# Serve static files and UI
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", response_class=HTMLResponse)
async def serve_index():
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        with open(index_file, "r", encoding="utf-8") as f:
            return f.read()
    return "<h1>Electoral Roll Converter API Running</h1>"


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
