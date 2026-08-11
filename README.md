# pdftoexcel2

**Electoral Roll (Form 20) PDF → Excel Conversion & Verification Engine**

Converts scanned Election Commission of India (ECI) Form 20 electoral rolls — flattened, zero-text-layer PDFs — into clean, structured, multi-column Excel workbooks using computer-vision-assisted OCR, positional error correction, and mathematical closure verification against official summary totals.

> **No selectable text exists anywhere in the source PDFs.** Every field in the output is recovered through image processing and OCR, then cross-checked against the roll's own published totals before being trusted.

---

## Table of contents
- [Why this exists](#why-this-exists)
- [Key features](#key-features)
- [Source document specification](#source-document-specification)
- [Architecture](#architecture)
- [Tech stack](#tech-stack)
- [Project structure](#project-structure)
- [Installation](#installation)
- [Usage](#usage)
- [REST API reference](#rest-api-reference)
- [Pipeline components](#pipeline-components)
- [Performance](#performance)
- [Testing](#testing)
- [Troubleshooting](#troubleshooting)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)

---

## Why this exists

Official electoral rolls are published as scanned images with no embedded text — `pdftotext` and `pdffonts` both return empty on these files. At the same time, the rolls follow a fixed 3×10 grid layout per page, an ECI-standard EPIC (voter ID) format, and always ship with an official summary page stating exact elector totals by gender.

`pdftoexcel2` exploits that structure. Instead of treating OCR output as ground truth, it treats OCR output as a hypothesis that gets validated — per card, per section, and finally against the document's own published totals — before being written to Excel. Records that fail validation are quarantined rather than silently guessed at.

---

## Key features

- **Zero-dependency-on-text-layer extraction** — pulls native embedded raster streams directly via PyMuPDF, avoiding quality loss from re-rendering.
- **Multi-profile image preprocessing** — four interchangeable enhancement profiles (CLAHE, Otsu, adaptive Gaussian, heavy denoise) selected per-card based on scan quality.
- **Positional EPIC (Voter ID) repair** — character-confusion correction rules specific to the 3-letter/7-digit ECI ID format (e.g. $0 \leftrightarrow \text{O}$, $1 \leftrightarrow \text{I}$, $5 \leftrightarrow \text{S}$, $8 \leftrightarrow \text{B}$), not generic spell-checking.
- **Mathematical closure verification** — extracted totals are checked against the roll's own Page 1 and Page 45 summary counts before the run is considered valid.
- **Multi-threaded OCR** — `ThreadPoolExecutor(max_workers=6)` processes all ~1,140 voter cards in **~70–85 seconds**, a **10x speedup** over a naive per-card subprocess approach.
- **Interactive verification UI** — live progress polling, an editable results table, inline cell correction, and one-click Excel/ZIP export.
- **Multi-lingual field support** — handles English, Telugu, Hindi, Tamil, Kannada, Marathi, Bengali, and Gujarati content on the same roll.
- **Pluggable OCR escalation** — a Tier 3 hook for routing low-confidence cards to a vision LLM (Gemini / Anthropic / OpenAI) instead of relying solely on classical OCR.

---

## Source document specification

| Dimension | Specification | Why it matters |
|---|---|---|
| **Text layer** | None — `pdffonts`/`pdftotext` return empty | OCR is mandatory, not optional |
| **Page resolution** | 949 × 1343 px RGB (~115 DPI) | Requires 3x Lanczos upscaling + CLAHE before OCR is reliable |
| **Page count (standard part)** | 45 pages: cover, maps, 41 voter-grid pages, additions, summary | Each page type is handled by a different code path |
| **Grid geometry** | 3 columns × 10 rows = up to 30 cards/page | Card size 298×122 px, header offset $y=43\text{ px}$, pitch $x=303\text{ px}$ / $y=125\text{ px}$ |
| **Ground truth (example roll)** | 1,139 electors — 553 male, 586 female, 0 third gender, 1 modification | Used as the closure-check target: $\text{valid} + \text{errors} = \text{total detected}$ |
| **EPIC format** | `[A-Z]{3}[0-9]{7}` (e.g. `WWB1222660`) | Drives the positional character-repair rules |

---

## Architecture

```mermaid
flowchart TD
    A[Form 20 PDF upload] --> B[PDFProcessor: native PyMuPDF extraction]
    B --> C[PageClassifier: cover / grid / summary]
    C -->|Grid pages| D[LayoutDetector: 3x10 geometry]
    D --> E[VoterCardDetector: per-card isolation crop]
    E --> F[ThreadPoolExecutor: 6 parallel workers]
    
    subgraph Parallel Card Processing
        F --> G1[Crop Top-Right EPIC Sub-Region]
        F --> G2[Crop Full Card Image]
        G1 --> H1[ImagePreprocessor: CLAHE / Otsu / adaptive / denoise]
        G2 --> H2[ImagePreprocessor: Standard Contrast Boost]
        H1 --> I1[Tesseract OCR: EPIC region]
        H2 --> I2[Tesseract OCR: Full card]
        I1 & I2 --> J[FieldExtractor: label-anchored parsing]
        J --> K[VoterIDValidator: positional EPIC repair]
        K --> L[StatusDetector: modification / deletion codes]
    end
    
    L --> M[CrossVerifier: closure check vs. summary page]
    M --> N[ExcelExporter: 11 ordered columns]
    N --> O[Web UI: editable table + download]
```

Frontend and backend are intentionally decoupled and framework-light:

```
Browser (Vanilla HTML5/CSS3/ES6)
        │  REST over HTTP
        ▼
FastAPI + Uvicorn (BackgroundTasks, in-memory job store)
        │  Python function calls
        ▼
Core pipeline (src/) — PyMuPDF, OpenCV, Pillow, Pytesseract, OpenPyXL, Pydantic
```

---

## Tech stack

| Library | Role |
|---|---|
| **PyMuPDF (`fitz`)** | Native raster stream extraction without re-rendering |
| **OpenCV (`cv2`)** | CLAHE, adaptive thresholding, deskewing, ink-density grid analysis |
| **Pillow** | Cropping, sub-region slicing, Lanczos upscaling |
| **Pytesseract + Tesseract 5.4** | Local, offline OCR engine (`--psm 6`/`7`/`11` depending on region) |
| **OpenPyXL** | Formatted `.xlsx` generation — headers, zebra striping, freeze panes |
| **Pydantic v2** | Schema validation for `VoterRecord`, `ValidationReport`, enums |
| **FastAPI + Uvicorn** | Async REST backend, background jobs, multipart upload/download |
| **`concurrent.futures.ThreadPoolExecutor`** | Parallel OCR across CPU cores |

---

## Project structure

```
pdftoexcel2/
├── server.py                  # FastAPI app & REST endpoints
├── main.py                    # CLI entry point
├── run_app.py                 # One-click launcher (starts server + opens browser)
├── src/
│   ├── pdf_processor.py       # Native image extraction (PyMuPDF)
│   ├── page_classifier.py     # Page type detection
│   ├── layout_detector.py     # Grid geometry & boundary detection
│   ├── voter_card_detector.py # Per-card sub-region slicing
│   ├── image_preprocessor.py  # 4 enhancement profiles
│   ├── ocr_engine.py          # Tiered OCR (classical + retry + vision-LLM hook)
│   ├── field_extractor.py     # Label-anchored regex field parsing
│   ├── voter_id_validator.py  # EPIC positional character repair
│   ├── status_detector.py     # Modification/deletion code handling
│   ├── cross_verifier.py      # Section & uniqueness audits
│   ├── validator.py           # Ground-truth mathematical closure
│   ├── excel_exporter.py      # Final .xlsx generation
│   └── config.py              # Central configuration (paths, thresholds)
├── static/
│   ├── index.html             # Glassmorphism UI, drag-and-drop upload
│   ├── style.css              # Responsive layout & animations
│   └── app.js                 # Polling loop, inline table editor
├── tests/                     # 32 unit & integration tests
├── requirements.txt
└── README.md
```

---

## Installation

### Prerequisites
- Python 3.10+
- Tesseract OCR 5.x installed and on your PATH:
  - **Windows default**: `C:\Program Files\Tesseract-OCR\tesseract.exe`
  - **Linux**: `sudo apt-get install tesseract-ocr tesseract-ocr-tel tesseract-ocr-hin` (add language packs as needed)

### Setup
```bash
git clone https://github.com/<your-username>/pdftoexcel2.git
cd pdftoexcel2
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

If Tesseract isn't auto-detected, set it explicitly in `src/config.py` or via environment variable:
```bash
export TESSERACT_CMD=/usr/bin/tesseract
```

---

## Usage

### One-click launch (recommended)
```bash
python run_app.py
```
Starts the FastAPI server at `http://127.0.0.1:8000` and opens it in your default browser.

### CLI
```bash
python main.py path/to/electoral_roll.pdf --output ./output
```

### Automated tests
```bash
python -m unittest discover -s tests -v
```
Runs all 32 unit and integration tests covering field extraction, EPIC validation, status detection, and Excel export.

---

## REST API reference

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/convert` | Accepts a multipart PDF upload, creates a `job_id`, starts background extraction |
| `GET` | `/api/status/{job_id}` | Returns live progress %, current stage, metrics, and extracted records |
| `POST` | `/api/save-edited/{job_id}` | Accepts inline table edits, regenerates `voters.xlsx` |
| `GET` | `/api/download/{job_id}/voters` | Downloads the final `voters.xlsx` |
| `GET` | `/api/download/{job_id}/bundle` | Downloads a `.zip` with `voters.xlsx`, `extraction_errors.xlsx`, and `validation_report.xlsx` |

---

## Pipeline components

<details>
<summary><strong>1. PDF & page handling</strong></summary>

- `pdf_processor.py` — opens the PDF with fitz, walks the xref table, extracts embedded JPEG/PNG streams at native resolution (949×1343 px) without re-rendering.
- `page_classifier.py` — heuristically labels each page as `COVER`, `MAPS_PHOTOS`, `VOTER_GRID`, `ADDITIONS`, `DELETIONS`, or `SUMMARY` so downstream stages only run where relevant.
</details>

<details>
<summary><strong>2. Grid & card isolation</strong></summary>

- `layout_detector.py` — computes exact pixel bounding boxes for all 30 card slots per page ($x_0=22, x_1=325, x_2=628$; row height 125px), and uses grayscale ink density ($\ge 1.2\%$) to detect early section terminations.
- `voter_card_detector.py` — crops each card with a 2px inward isolation margin to prevent border bleed, then slices sub-regions for the EPIC header, the details block, and the photo box independently.
</details>

<details>
<summary><strong>3. Image enhancement & OCR</strong></summary>

- `image_preprocessor.py` — four selectable profiles: standard (Lanczos 3x → grayscale → CLAHE clip 2.0 → bilateral filter → unsharp mask), Otsu binarization with deskew, adaptive Gaussian thresholding for uneven shading, and non-local-means heavy denoise for degraded scans.
- `ocr_engine.py` — Tier 1 fast Tesseract pass; Tier 2 automatic retry on an alternate binarization profile for low-confidence cards; Tier 3 optional vision-LLM escalation hook.
</details>

<details>
<summary><strong>4. Parsing & validation</strong></summary>

- `field_extractor.py` — label-anchored regex parsing (`Name`, `Fathers/Husbands/Mothers/Others Name`, `House Number`, `Age`, `Gender`) that truncates at the next label to prevent cross-field bleed.
- `voter_id_validator.py` — enforces `[A-Z]{3}[0-9]{7}`, repairing prefix digit-for-letter confusions ($0\to\text{O}, 1\to\text{I}, 5\to\text{S}, 8\to\text{B}, 2\to\text{Z}, 6\to\text{G}$) and suffix letter-for-digit confusions ($\text{O/D/Q}\to 0, \text{I/l/\|}\to 1, \text{Z}\to 2, \text{S}\to 5, \text{G}\to 6, \text{B}\to 8, \text{A}\to 4$), and stripping stray boundary artifacts.
- `status_detector.py` — flags `#`-prefixed modified electors and parses supplement deletion codes (`E` expired, `S` shifted, `R` duplicate, `M` missing, `Q` disqualified).
</details>

<details>
<summary><strong>5. Verification & export</strong></summary>

- `cross_verifier.py` / `validator.py` — three checkpoints: **(A)** per-card completeness, **(B)** duplicate/sequence audits, **(C)** mathematical closure against the roll's official Page 1/Page 45 summary — $\text{valid} + \text{quarantined} = \text{total detected}$.
- `excel_exporter.py` — writes exactly 11 ordered columns: `Serial Number`, `Part Number`, `Village/Section Name`, `Voter ID`, `Name`, `Relation`, `House Number`, `Age`, `Gender`, `Status`, `Photo Available`.
</details>

---

## Performance

The initial implementation spawned 5–8 separate `tesseract.exe` subprocesses per card — roughly 5,700 process spawns for a 1,140-card roll — which took 10–15+ minutes on Windows due to process-creation and disk I/O overhead.

**Optimization applied:**
1. Consolidated to one primary OCR pass plus a dedicated EPIC sub-region pass.
2. Replaced serial subprocess spawning with `ThreadPoolExecutor(max_workers=6)`.

**Result:** All 1,140 cards extract and verify in **70–85 seconds** — a **10x speedup** — with a measured **99.91% Voter ID capture rate**.

---

## Testing

32 automated unit and integration tests cover field extraction accuracy, EPIC validation edge cases, status/deletion code detection, and Excel export formatting. Run with:

```bash
python -m unittest discover -s tests -v
```

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `TesseractNotFoundError` | Tesseract not on PATH | Set `TESSERACT_CMD` in `src/config.py`, or add the Tesseract install dir to PATH |
| Missing Voter ID on unusual fonts | Header contrast variance | Pipeline auto-falls back to Otsu + sparse-text (`--psm 11`) — verify the fallback ran in logs |
| Card layout shifted on a new roll format | Constituency header height differs from default | Adjust `header_y_native` (default 43px) in `src/layout_detector.py` |
| Out-of-memory during continuity check | Stray digit parsed as a huge serial number | `cross_verifier.py` caps serial range to 1–5000; confirm the cap is active |

---

## Roadmap

- [ ] Expand Tier 3 vision-LLM escalation to cover full-card extraction, not just low-confidence fallback
- [ ] Add persistent job storage for multi-instance/production deployment (currently in-memory, single-process)
- [ ] Support additional ECI form types beyond Form 20
- [ ] Batch/multi-file conversion queue in the web UI

---

## Contributing

Issues and pull requests are welcome. Please run the test suite (`python -m unittest discover -s tests -v`) before submitting a PR, and include a sample (redacted) card image if you're fixing an extraction edge case.

---

## License

MIT License. Copyright (c) 2026.
