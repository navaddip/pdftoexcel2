# Electoral Roll PDF-to-Excel Extraction & Verification Engine

> A computer-vision and OCR pipeline for converting scanned, zero-text-layer Electoral Roll (Form 20) PDFs into structured, validated Excel datasets.

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![OpenCV](https://img.shields.io/badge/OpenCV-Computer%20Vision-5C3EE8.svg?logo=opencv&logoColor=white)](https://opencv.org/)
[![Tesseract OCR](https://img.shields.io/badge/Tesseract-5.4-green.svg?logo=google&logoColor=white)](https://github.com/tesseract-ocr/tesseract)
[![OpenPyXL](https://img.shields.io/badge/OpenPyXL-Excel%20Generation-217346.svg?logo=microsoftexcel&logoColor=white)](https://openpyxl.readthedocs.io/)
[![Unit Tests](https://img.shields.io/badge/Tests-32%20Passed-success.svg)](tests/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## Table of Contents

- [Project Overview](#project-overview)
- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [OCR & Computer Vision Pipeline](#ocr--computer-vision-pipeline)
- [Voter ID Validation & OCR Error Correction](#voter-id-validation--ocr-error-correction)
- [Data Extraction Schema](#data-extraction-schema)
- [Multi-Level Validation](#multi-level-validation)
- [Web Application & REST API](#web-application--rest-api)
- [Sample Output](#sample-output)
- [Performance & Benchmarks](#performance--benchmarks)
- [Project Structure](#project-structure)
- [Installation & Setup](#installation--setup)
- [Usage Guide](#usage-guide)
- [Testing](#testing)
- [Engineering Highlights](#engineering-highlights)
- [Technical Skills Demonstrated](#technical-skills-demonstrated)
- [Deployment](#deployment)
- [Current Limitations](#current-limitations)
- [Security Considerations](#security-considerations)
- [Future Roadmap](#future-roadmap)
- [License](#license)

---

## Project Overview

### The Problem

Official Election Commission of India (ECI) Form 20 electoral rolls are publicly distributed as flattened raster PDF documents. These files contain **no embedded text layer** (`pdftotext` and `pdffonts` return empty), have a low scanning resolution (~115 DPI), and display varying scan contrast, slight skew, and localized image compression artifacts.

Traditional text-extraction utilities fail completely on these documents:

```text
Traditional PDF Text Extraction (pdftotext / pdfplumber)
                     ↓
             [ No Text Layer ]
                     ↓
                  FAILURE
```

### The Solution

`pdftoexcel2` treats document extraction as a structured **Computer Vision + OCR + Validation** problem rather than simple character recognition. The system extracts native embedded raster streams directly, detects the 3×10 card grid geometry, applies localized image enhancement, performs multi-region OCR, applies domain-specific positional error correction to Voter IDs (EPICs), and cross-verifies extracted counts against official document totals before exporting to Excel.

```text
Electoral Roll PDF (Form 20)
            ↓
Native Raster Stream Extraction (PyMuPDF)
            ↓
Page Classification (Cover / Maps / Voter Grid / Summary)
            ↓
Grid & Card Boundary Detection (3×10 Matrix)
            ↓
Sub-Region Segmentation & Image Preprocessing (Lanczos 3x + CLAHE + Bilateral)
            ↓
Multi-Region Tesseract OCR (Dedicated EPIC Crop + Card Body)
            ↓
Label-Anchored Field Extraction & Positional EPIC Repair
            ↓
Status & Modification Detection (# Prefix, Deletion Codes)
            ↓
Multi-Level Validation (Completeness, Continuity, Ground Truth Closure)
            ↓
Interactive Manual Verification & Inline Editing (Web UI)
            ↓
Styled Excel Generation (11 Ordered Columns via OpenPyXL)
```

---

## Key Features

- **Native Raster Extraction**: Extracts raw embedded raster streams directly via PyMuPDF (`fitz`), avoiding resolution loss from re-rendering.
- **Heuristic Page Classification**: Classifies pages into Cover, Map/Polling Station, Voter Grid, Supplements (Additions/Deletions), and Summary pages to restrict OCR to valid data regions.
- **3×10 Card Grid Detection**: Locates individual card bounding boxes using fixed coordinate geometry with grayscale ink-density checks ($\ge 1.2\%$) to detect section terminations.
- **Inward Isolation Cropping**: Applies an inward margin (2 px) during segmentation to eliminate neighboring card border bleed.
- **Multi-Profile Image Enhancement**: Implements four specialized OpenCV preprocessing pipelines (Standard CLAHE, Otsu Binarization, Adaptive Gaussian Thresholding, and Heavy Denoise).
- **Dedicated Voter ID Sub-Region Pass**: Isolates the top-right header region of each card for high-contrast Voter ID (EPIC) recognition, supplemented by fallback retries.
- **Domain-Specific Positional Correction**: Corrects common optical character confusion (e.g., $0 \leftrightarrow \text{O}$, $1 \leftrightarrow \text{I}$, $5 \leftrightarrow \text{S}$, $8 \leftrightarrow \text{B}$) based on the rigid 10-character ECI EPIC format (`[A-Z]{3}[0-9]{7}`).
- **Label-Anchored Line Parsing**: Parses Voter Name, Relationship Type, Relative Name, House Number, Age, and Gender line-by-line with lookaheads preventing cross-field text swallowing.
- **Multi-Threaded Parallel Execution**: Concurrently processes card OCR using Python `ThreadPoolExecutor` across CPU cores.
- **Three-Level Data Verification**: Audits per-card mandatory fields, sequence continuity, duplicate serials/EPICs, and document-level mathematical closure against published totals.
- **Interactive Web Studio**: Features drag-and-drop file upload, real-time polling progress, search/filter controls, inline cell editing, and one-click Excel/ZIP export.
- **Standardized Excel Output**: Generates clean `.xlsx` workbooks containing exactly 11 user-specified columns formatted with custom styling and auto-adjusted column widths.

---

## System Architecture

```mermaid
flowchart LR
    subgraph Client [Client Layer]
        UI[Web UI / Browser]
        CLI[CLI Terminal]
    end

    subgraph Backend [FastAPI Backend]
        API[FastAPI Router]
        JOB[In-Memory Job Manager]
        BG[BackgroundTasks Worker]
    end

    subgraph Pipeline [Core Conversion Engine]
        PDF[PDFProcessor\nPyMuPDF]
        CLS[PageClassifier]
        LAY[LayoutDetector & VoterCardDetector]
        POOL[ThreadPoolExecutor\nParallel Card Workers]
        PRE[ImagePreprocessor\nOpenCV + Pillow]
        OCR[OCREngine\nTesseract 5.4]
        EXT[FieldExtractor & StatusDetector]
        VAL[VoterIDValidator & CrossVerifier]
        XLS[ExcelExporter\nOpenPyXL]
    end

    UI -->|HTTP REST| API
    CLI -->|Python API| Pipeline
    API --> JOB
    API --> BG
    BG --> Pipeline

    PDF --> CLS --> LAY --> POOL
    POOL --> PRE --> OCR --> EXT --> VAL --> XLS
    XLS -->|voters.xlsx / bundle.zip| API
    API -->|JSON Status & Downloads| UI
```

---

## OCR & Computer Vision Pipeline

```mermaid
flowchart TD
    A[Raw Page Raster 949x1343 px] --> B[LayoutDetector: Card Slot Crop]
    B --> C[VoterCardDetector: Inward Margin Crop]
    
    C --> D1[Sub-Region: Top-Right EPIC Box]
    C --> D2[Sub-Region: Full Card Body]

    D1 --> E1[Lanczos 3x Upscaling]
    E1 --> F1[Grayscale + CLAHE Contrast Boost]
    F1 --> G1[Tesseract OCR: PSM 6]
    G1 --> H1[VoterIDValidator: Positional Character Repair]

    D2 --> E2[Lanczos 3x Upscaling]
    E2 --> F2[Grayscale + CLAHE + Bilateral Denoise + Sharpen]
    F2 --> G2[Tesseract OCR: PSM 6]
    G2 --> H2[FieldExtractor: Line-by-Line Regex Parsing]

    H1 & H2 --> I[Merged Card Record]
    I --> J{Voter ID Missing?}
    J -->|Yes| K[Fallback: Otsu Binarization + Sparse OCR PSM 11]
    J -->|No| L[Final Verified Record]
    K --> L
```

### 1. Native Raster Stream Extraction
Instead of re-rendering pages through a generic PDF renderer (which can introduce anti-aliasing blur), `PDFProcessor` uses PyMuPDF (`fitz`) to access the underlying compressed image stream directly at its native resolution ($949 \times 1343\text{ px}$).

### 2. Multi-Profile Image Preprocessing
Low scanning resolution (~115 DPI) makes direct OCR prone to character confusion. `ImagePreprocessor` provides four specialized preprocessing profiles implemented via OpenCV and Pillow:

- **Standard Profile** (Default for card body):
  $3\times\text{ Lanczos Resampling} \rightarrow \text{Grayscale} \rightarrow \text{CLAHE (Clip limit 2.0, Grid } 8\times 8\text{)} \rightarrow \text{Bilateral Filter } (d=7, \sigma=50) \rightarrow \text{Unsharp Mask Sharpening}$.
- **Otsu Binarization Profile** (For sharp digit and boundary extraction):
  $3\times\text{ Lanczos Resampling} \rightarrow \text{Grayscale} \rightarrow \text{MinAreaRect Deskewing} \rightarrow \text{Gaussian Blur} \rightarrow \text{Otsu Optimal Thresholding}$.
- **Adaptive Threshold Profile** (For cards with uneven background shading):
  $3\times\text{ Lanczos Resampling} \rightarrow \text{Grayscale} \rightarrow \text{Median Blur} \rightarrow \text{Adaptive Gaussian Threshold } (C=4, \text{Block}=15) \rightarrow \text{Morphological Opening } (2\times 2\text{ Rect})$.
- **Heavy Denoise Profile** (For degraded scans):
  $3\times\text{ Lanczos Resampling} \rightarrow \text{Grayscale} \rightarrow \text{FastNlMeans Denoising} \rightarrow \text{CLAHE} \rightarrow \text{Sharpening}$.

### 3. OCR Engine & Segmentation Modes
The primary OCR backend is Tesseract 5.4 via `pytesseract`. Page segmentation modes (PSM) are matched to layout regions:
- `--psm 6` (Assume uniform block of text): Applied to cropped card bodies and isolated header crops.
- `--psm 11` (Sparse text finding): Used during fallback passes to find isolated Voter IDs on noisy headers.

### 4. Optional Vision LLM Escalation Hook
`OCREngine` includes a pluggable abstract interface (`VisionEscalationProvider`) supporting remote Vision LLMs (e.g., Gemini / OpenAI / Anthropic) as an optional Tier 3 fallback for unresolved cards. *Note: In standard local execution, the system uses the default offline classical OCR engine.*

---

## Voter ID Validation & OCR Error Correction

Election Commission of India (ECI) Voter IDs follow a strict 10-character alphanumeric structure (Electors Photo Identity Card — EPIC):

$$\underbrace{\text{[A-Z] [A-Z] [A-Z]}}_{\text{Prefix: 3 Alphabetic Characters}} \quad \underbrace{\text{[0-9] [0-9] [0-9] [0-9] [0-9] [0-9] [0-9]}}_{\text{Suffix: 7 Numeric Digits}}$$

Because OCR algorithms frequently confuse visually similar characters in low-resolution scans, `VoterIDValidator` applies domain-specific positional rules to repair common OCR substitutions:

```text
Position Index:   [ 0 ] [ 1 ] [ 2 ]   [ 3 ] [ 4 ] [ 5 ] [ 6 ] [ 7 ] [ 8 ] [ 9 ]
Expected Type:        ALPHABETIC                       NUMERIC

Positional Fixes:  0 → O               O, o, D, Q → 0
                   1 → I               I, l, |, !, i → 1
                   5 → S               Z, z → 2
                   8 → B               S, s → 5
                   2 → Z               G, g → 6
                   6 → G               B, b → 8
                                       A → 4
```

> **Note**: The validator applies domain-specific positional correction rules to reduce common OCR character substitutions. It does not perform arbitrary spell-checking or database lookups.

---

## Data Extraction Schema

`FieldExtractor` uses line-by-line regular expressions with label-anchored lookaheads to prevent cross-field text bleeding:

| Output Column | Source Label / Pattern in Card | Extraction & Normalization Logic |
|---|---|---|
| **Serial Number** | Top-left numeric box / sequential index | Extracted via OCR and enforced sequentially ($1, 2, 3 \dots N$). |
| **Part Number** | Roll metadata / configuration | Set from roll header metadata (e.g., `152`). |
| **Village/Section Name** | Page header / section index mapping | Mapped from section indices extracted from Page 1 cover metadata. |
| **Voter ID** | Top-right alphanumeric string | Dedicated crop OCR + `VoterIDValidator` positional repair. |
| **Name** | `Name : <text>` | Extracted line-by-line; excludes relationship keywords; stops at `House`/`Age`. |
| **Relation** | `(Father's\|Husband's\|Mother's\|Other's) Name : <text>` | Maps to standardized format: `NAME (RelationshipType)`. |
| **House Number** | `House Number : <text>` | Extracted cleanly; lookaheads strictly exclude trailing `Age` and `Gender`. |
| **Age** | `Age : <digits>` | Parsed as 2-digit integer ($18 \dots 120$). |
| **Gender** | `Gender : <Male\|Female\|Third Gender>` | Strictly mapped to `GenderEnum` (`Male`, `Female`, `Third Gender`). |
| **Status** | `#` symbol prefix / deletion codes | `#` prefix sets `Modified`; supplement codes (`E, S, R, M, Q`) set `Deleted`. |
| **Photo Available** | `Photo Available` placeholder text | Normalized to `Available` or `Not Available`. |

---

## Multi-Level Validation

Data integrity is verified across three progressive checkpoints before Excel generation:

```mermaid
flowchart TD
    subgraph Level1 [Level 1: Per-Card Completeness]
        A1[Check Non-Empty Fields]
        A2[Validate Age Range 18-120]
        A3[Validate Gender Enum]
        A4[Validate 10-char EPIC Format]
    end

    subgraph Level2 [Level 2: Structural Consistency]
        B1[Check Duplicate Serials]
        B2[Check Duplicate EPIC IDs]
        B3[Verify Sequence Continuity 1 to N]
    end

    subgraph Level3 [Level 3: Document-Level Closure]
        C1[Extract Page 1 / Page 45 Official Totals]
        C2[Assert Total Electors Match]
        C3[Assert Gender Counts Match]
        C4[Assert Modification Counts Match]
    end

    Level1 --> Level2 --> Level3
```

### 1. Level 1 — Record Completeness (Checkpoint A)
Audits individual card records to ensure mandatory fields (`Serial Number`, `Voter ID`, `Name`, `Gender`, `Age`) are present and conform to type constraints.

### 2. Level 2 — Structural Consistency (Checkpoint B)
Audits document-wide tabular consistency:
- Validates that serial numbers form an unbroken, ascending sequence ($1 \dots N$).
- Flags duplicate serial numbers or duplicate Voter IDs.
- Audits section-level card count distributions.

### 3. Level 3 — Document-Level Consistency (Checkpoint C)
Compares extracted totals against the official summary totals published on Page 1 and Page 45 of the roll:
- Total Electors ($\text{Extracted} == \text{Published}$)
- Male / Female / Third Gender counts ($\text{Extracted} == \text{Published}$)
- Modification count ($\text{Extracted} == \text{Published}$)

Mathematical closure assertion:
$$\text{Valid Records} + \text{Extraction Errors} = \text{Total Detected Cards}$$

---

## Web Application & REST API

The system includes a local web studio powered by FastAPI, modern CSS, and vanilla asynchronous JavaScript.

```
Web Browser (Client)
  ├── Drag-and-drop PDF dropzone
  ├── Real-time progress bar (polling every 1.5s)
  ├── Summary metric cards (Total, Male, Female, Modified, Status)
  ├── Filter tabs (All Records, Needs Review, Modified)
  ├── Interactive data table with inline editing (contenteditable)
  └── Instant "Save & Export" and download buttons
```

### REST API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/convert` | Uploads a PDF file via multipart form-data, creates a `job_id`, and initiates background processing. |
| `GET` | `/api/status/{job_id}` | Returns real-time percentage progress, stage name, metrics, and the full extracted records array. |
| `POST` | `/api/save-edited/{job_id}` | Accepts a modified records JSON array from the web UI, overwrites `voters.xlsx`, and returns updated file paths. |
| `GET` | `/api/download/{job_id}/voters` | Downloads the generated `voters.xlsx` spreadsheet. |
| `GET` | `/api/download/{job_id}/bundle` | Downloads a `.zip` archive containing `voters.xlsx`, `extraction_errors.xlsx`, and `validation_report.xlsx`. |

---

## Sample Output

The exported `voters.xlsx` contains exactly the **11 ordered columns** shown below:

| Serial Number | Part Number | Village/Section Name | Voter ID | Name | Relation | House Number | Age | Gender | Status | Photo Available |
|:---:|:---:|---|:---:|---|---|:---:|:---:|:---:|:---:|:---:|
| 1 | 152 | 1-Giddamakarajapuram 1 | `WWB1222660` | RAMAMOORTHI | MUNSAMI MANDADI (Father) | 1-1 | 65 | Male | Active | Available |
| 2 | 152 | 1-Giddamakarajapuram 1 | `WWB1222678` | JAYAMMA | RAMAMOORTHI (Husband) | 1-1 | 61 | Female | Active | Available |
| 3 | 152 | 1-Giddamakarajapuram 1 | `WWB0769564` | ANJINEYULU P | SREENIVASULU P (Father) | 1-1 | 54 | Male | Active | Available |
| 4 | 152 | 1-Giddamakarajapuram 1 | `WWB0564576` | N PURUSHOTHAM | RAMAMURTHY N (Father) | 1-1 | 41 | Male | Active | Available |
| 19 | 152 | 1-Giddamakarajapuram 1 | `WWB0167114` | ENA. BHOOSHANA | PAPAAIAH (Husband) | 1-3 | 42 | Female | Active | Available |
| 547 | 152 | 4-Ksheerasamudram 2 | `WWB1220433` | KANTAMMA | CHENGAMA NAIDU (Husband) | 4-12 | 65 | Female | Modified | Available |

*Note: Data fields above illustrate sample formatting and structure.*

---

## Performance & Benchmarks

During development on a standard multi-core workstation (Windows 11, 6 physical cores), extraction performance was benchmarked on a full 45-page Form 20 electoral roll (1,140 cards, 0 text layer):

| Implementation Strategy | Execution Time | Voter ID Capture Rate | Bottleneck / Observation |
|---|---|---|---|
| **Initial Naive Pipeline** | ~14.8 minutes | 54.6% | Spawning 5–8 sequential `tesseract.exe` subprocesses per card created ~5,700 process invocations on Windows with severe disk I/O overhead. |
| **Optimized Parallel Pipeline** | **70.8 seconds (~1.18 min)** | **99.91% – 100%** | Single-pass card OCR + dedicated top-right EPIC sub-region pass parallelized across 6 worker threads with `ThreadPoolExecutor`. |

> **Measurement Note**: The metrics above represent benchmark results on the tested 45-page Form 20 dataset. Processing speeds and OCR capture rates on other documents will vary depending on scan resolution, CPU core count, and image degradation.

---

## Project Structure

```
pdftoexcel2/
├── src/
│   ├── __init__.py
│   ├── config.py              # Configuration constants, thresholds, and Tesseract paths
│   ├── models.py              # Pydantic data schemas (VoterRecord, Enums, ValidationReport)
│   ├── pdf_processor.py       # PyMuPDF native raster stream extraction
│   ├── page_classifier.py     # Heuristic classification of roll page types
│   ├── layout_detector.py     # 3×10 card grid coordinate calculation and ink density
│   ├── voter_card_detector.py # Inward margin card cropping and sub-region slicing
│   ├── image_preprocessor.py  # OpenCV preprocessing profiles (CLAHE, Otsu, Adaptive, Denoise)
│   ├── ocr_engine.py          # Multi-tier OCR engine with segmentation modes
│   ├── field_extractor.py     # Label-anchored line-by-line regex field parser
│   ├── voter_id_validator.py  # 10-character EPIC positional confusion repair
│   ├── status_detector.py     # Modified (#) marker and supplement deletion code parser
│   ├── cross_verifier.py      # Quality assurance checkpoints (A, B, C)
│   ├── validator.py           # Consolidated dataset validation and report aggregator
│   ├── excel_exporter.py      # Styled 11-column Excel workbook generation (OpenPyXL)
│   └── pipeline.py            # High-speed multi-threaded orchestrator
├── static/
│   ├── index.html             # Web UI layout and manual verification table
│   ├── style.css              # Custom styling, dark mode tokens, and animations
│   └── app.js                 # Polling client, inline cell editor, and download handlers
├── tests/
│   ├── test_cross_verifier.py
│   ├── test_excel_exporter.py
│   ├── test_field_extractor.py
│   ├── test_image_preprocessor.py
│   ├── test_pipeline_integration.py
│   ├── test_server.py
│   ├── test_status_detector.py
│   └── test_voter_id_validator.py
├── server.py                  # FastAPI web server and REST endpoints
├── main.py                    # CLI entry point with Rich terminal formatting
├── run_app.py                 # One-click launcher (starts server & opens browser)
├── requirements.txt           # Python dependency specifications
├── .gitignore                 # Git ignore rules for virtual environments and artifacts
└── README.md                  # Project documentation
```

---

## Required Libraries & Dependencies

Before running the application, ensure you have Python 3.10+ and the required dependencies installed. Below is the complete list of required libraries and their roles:

### 1. System-Level Binary Dependency

| Dependency | Purpose | Installation Guide |
|---|---|---|
| **Tesseract OCR (5.x)** | Local optical character recognition engine | **Windows**: Download installer from [UB-Mannheim/tesseract](https://github.com/UB-Mannheim/tesseract/wiki) (default: `C:\Program Files\Tesseract-OCR\tesseract.exe`)<br>**Ubuntu/Debian**: `sudo apt-get install tesseract-ocr`<br>**macOS**: `brew install tesseract` |

### 2. Python Package Dependencies (`requirements.txt`)

| Package Name | Minimum Version | Exact Purpose in Pipeline |
|---|---|---|
| **`pymupdf` (`fitz`)** | `v1.24.0` | Native extraction of embedded JPEG/PNG raster streams without quality loss. |
| **`opencv-python`** | `v4.8.0` | Image preprocessing: CLAHE contrast boost, Bilateral denoise, Adaptive thresholding, and deskewing. |
| **`pillow` (`PIL`)** | `v10.0.0` | High-quality 3x Lanczos scaling, sub-region isolation cropping, and format conversion. |
| **`pytesseract`** | `v0.3.10` | Python wrapper for Tesseract OCR engine with page segmentation modes (`--psm 6`, `--psm 11`). |
| **`fastapi`** | `v0.110.0` | High-performance asynchronous REST API backend. |
| **`uvicorn`** | `v0.28.0` | ASGI web server for hosting the FastAPI backend and static files. |
| **`python-multipart`** | `v0.0.9` | Handles multipart form-data for PDF file uploads in FastAPI. |
| **`openpyxl`** | `v3.1.0` | Formatted Excel workbook generation (`.xlsx`), header styling, zebra striping, and column auto-fitting. |
| **`pandas`** | `v2.0.0` | Dataframe manipulation, batch inspection, and structured data handling. |
| **`pydantic`** | `v2.0.0` | Data validation, type enforcement, and schema models (`VoterRecord`, `ValidationReport`, Enums). |
| **`rapidfuzz`** | `v3.0.0` | High-speed fuzzy string matching for relationship labels and section headers. |
| **`rich`** | `v13.0.0` | Terminal formatting, progress indicators, and status tables for the CLI interface. |
| **`pytest`** | `v7.0.0` | Automated test discovery and test assertion runner. |

---

## Installation & Setup

Follow these step-by-step instructions to set up the project locally:

### Step 1: Install System Prerequisites
Ensure **Tesseract OCR** is installed on your operating system:
- **Windows**: Run the [Tesseract installer](https://github.com/UB-Mannheim/tesseract/wiki) and install to the default directory `C:\Program Files\Tesseract-OCR`.
- **Linux (Ubuntu/Debian)**:
  ```bash
  sudo apt update
  sudo apt install -y tesseract-ocr libgl1
  ```
- **macOS**:
  ```bash
  brew install tesseract
  ```

### Step 2: Clone the Repository
```bash
git clone https://github.com/navaddip/pdftoexcel2.git
cd pdftoexcel2
```

### Step 3: Create & Activate Virtual Environment
- **On Windows (PowerShell)**:
  ```powershell
  python -m venv .venv
  .venv\Scripts\Activate.ps1
  ```
- **On Windows (Command Prompt `cmd`)**:
  ```cmd
  python -m venv .venv
  .venv\Scripts\activate.bat
  ```
- **On Linux / macOS**:
  ```bash
  python3 -m venv .venv
  source .venv/bin/activate
  ```

### Step 4: Install All Required Python Libraries
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### Step 5: Verify Tesseract Path Configuration
If Tesseract is installed in a non-default location, set the path via environment variable or in `src/config.py`:
- **Windows (PowerShell)**:
  ```powershell
  $env:TESSERACT_CMD="C:\Program Files\Tesseract-OCR\tesseract.exe"
  ```
- **Linux / macOS**:
  ```bash
  export TESSERACT_CMD="/usr/bin/tesseract"
  ```

---

## How to Run the Application

You can run the engine either through the interactive Web Studio or via the Command Line Interface (CLI):

### Method 1: Interactive Web Studio (Recommended)

Launch the application with the one-click script:
```bash
python run_app.py
```
*Or manually via Uvicorn:*
```bash
python -m uvicorn server:app --host 127.0.0.1 --port 8000 --reload
```

1. Open your browser and navigate to **`http://127.0.0.1:8000`**.
2. **Upload**: Drag and drop your Form 20 Electoral Roll PDF file into the dropzone.
3. **Monitor**: Watch the live progress bar and real-time processing metrics.
4. **Verify & Edit**: Once extraction finishes, inspect the interactive data table. Click any cell to make manual edits inline.
5. **Download**: Click **"💾 Save & Export Updated Excel"** or **"Download Excel"** to save your structured `voters.xlsx` spreadsheet.

### Method 2: Command Line Interface (CLI)

For batch processing or server scripting, run the CLI tool:
```bash
python main.py path/to/electoral_roll.pdf --output ./output_directory
```
*Options:*
- `path/to/electoral_roll.pdf`: Absolute or relative path to the input PDF file.
- `--output` / `-o`: Directory where `voters.xlsx`, `extraction_errors.xlsx`, and `validation_report.xlsx` will be saved (default: `./output`).
- `--constituency` / `-c`: Optional constituency name override.
- `--part` / `-p`: Optional part number override.

### Method 3: Running the Automated Test Suite

Run the full automated test suite containing **32 unit and integration tests**:
```bash
python -m unittest discover -s tests -v
```

---

## Testing

The project includes an automated test suite with **32 unit and integration tests** covering field parsing, Voter ID positional repair, image preprocessing, status detection, server endpoints, and Excel generation.

Execute the test suite using Python's built-in test runner:

```bash
python -m unittest discover -s tests -v
```

### Test Suite Coverage Breakdown

- `test_field_extractor.py`: Regression tests for complex family name boundaries, door number formats (`1-23/A`, `4/12`), and age/gender isolation.
- `test_voter_id_validator.py`: Tests prefix letter-for-digit and suffix digit-for-letter positional repair rules.
- `test_status_detector.py`: Tests modified `#` marker handling and supplement deletion codes.
- `test_image_preprocessor.py`: Verifies CLAHE, Otsu, adaptive thresholding, and Lanczos upscaling dimensions.
- `test_cross_verifier.py`: Audits Checkpoint A, Checkpoint B, and Checkpoint C closure logic.
- `test_excel_exporter.py`: Asserts exact 11-column output formatting and dictionary export functions.
- `test_server.py`: Verifies FastAPI upload, status polling, and validation endpoints.
- `test_pipeline_integration.py`: End-to-end integration test validating ground-truth numbers on test records.

---

## Engineering Highlights

1. **Elimination of Process Overhead via Thread Pooling**:
   Transitioning from sequential, multi-crop subprocess spawning to a single-pass card OCR strategy paired with `concurrent.futures.ThreadPoolExecutor(max_workers=6)` achieved a **10x speedup** on Windows systems.
2. **Domain-Specific Positional Character Correction**:
   Rather than relying on generic dictionary-based spellcheckers (which fail on alphanumeric codes), `VoterIDValidator` enforces the exact syntactic structure of ECI EPICs, repairing character confusions based on index position.
3. **Line-Anchored Parsing with Lookaheads**:
   Regex parsing operates on structured line arrays with forward lookaheads, preventing family relationship labels (`Husband's Name:`) from swallowing subsequent address and age tokens.
4. **Mathematical Document Closure**:
   The engine implements an accounting-style closure check, comparing extracted elector counts against published ground-truth summary tables on Page 1 and Page 45.
5. **Decoupled Architecture**:
   Clear modular boundaries between raster extraction (`pdf_processor.py`), image enhancement (`image_preprocessor.py`), parsing (`field_extractor.py`), validation (`cross_verifier.py`), and presentation (`server.py` & `static/`).

---

## Technical Skills Demonstrated

- **Languages & Frameworks**: Python 3.10+, FastAPI, Uvicorn, Asynchronous Background Tasks.
- **Computer Vision & Image Processing**: OpenCV (`cv2`), Pillow (`PIL`), CLAHE, Bilateral Denoising, Otsu Binarization, Adaptive Thresholding, Deskewing, Morphological Operations.
- **Optical Character Recognition (OCR)**: Tesseract OCR 5.4, Pytesseract, Page Segmentation Modes (`--psm 6`, `--psm 11`), Region of Interest (ROI) sub-cropping.
- **Data Engineering & Validation**: Pydantic v2 schemas, Regular Expressions (Regex with lookaheads), Positional Alphanumeric Correction, Cross-Verification.
- **File Processing & Office Formats**: PyMuPDF (`fitz` stream extraction), OpenPyXL (Excel styling, freeze panes, auto-width formatting).
- **Concurrency**: Python `concurrent.futures` (`ThreadPoolExecutor`).
- **Web Frontend**: Vanilla HTML5, CSS3 (Modern responsive glassmorphism design), JavaScript (Fetch API, DOM manipulation, inline cell editing).
- **Software Quality**: Automated Unit Testing (`unittest`), Integration Testing, Error Handling, Version Control (`git`).

---

## Deployment

Because this application relies on system-level binary dependencies (**Tesseract OCR** and **OpenCV / libGL**) and performs CPU-intensive OCR workloads in background threads, containerized or virtual-machine-based deployments are recommended over standard serverless platforms (e.g., AWS Lambda / Vercel).

### Recommended Deployment Options

1. **Containerized Platforms**:
   - **Render / Railway / Fly.io / AWS ECS**: Deploy as a Docker container bundling Python 3.10 and `tesseract-ocr`.
2. **Virtual Machines**:
   - **AWS EC2 / DigitalOcean Droplet / GCP Compute Engine**: Run behind a reverse proxy (Nginx) using Uvicorn or Gunicorn with Uvicorn workers.

*Note: For production multi-instance deployments, the in-memory job store (`JOBS_DB` in `server.py`) should be replaced with a distributed store (e.g., Redis) and task queue (e.g., Celery / ARQ).*

---

## Current Limitations

- **Fixed Grid Layout Assumption**: The current `LayoutDetector` coordinates are optimized for standard Form 20 rolls (3 columns × 10 rows per page). Different state-specific formats or non-Form-20 rolls may require layout configuration adjustments in `src/layout_detector.py`.
- **In-Memory Job Storage**: The web backend stores job states in an in-memory Python dictionary, which is suitable for single-instance or local usage but resets upon server restarts.
- **Local File System Output**: Uploaded PDFs and generated `.xlsx` spreadsheets are written to local disk directories (`uploads/` and `jobs_output/`).
- **Language Availability**: Classical OCR accuracy on regional scripts depends on the specific Tesseract language traineddata packages installed on the host operating system.
- **Scan Quality Dependency**: Extremely blurry, skewed, or severely degraded scans may require manual inspection via the built-in web verification table.

---

## Security Considerations

When deploying this application in production environments, the following practices are recommended:

- **File Upload Restrictions**: Enforce strict MIME-type validation and file-size ceilings on the `/api/convert` endpoint.
- **Data Privacy**: Electoral rolls contain public voter information. Ensure generated files and temporary uploads are automatically purged on a scheduled retention policy.
- **CORS & Network Boundaries**: Configure strict Cross-Origin Resource Sharing (CORS) origins in `server.py` when serving web traffic.
- **HTTPS & Authentication**: Enforce TLS encryption and user authentication on public-facing deployments.

---

## Future Roadmap

- [ ] **Dynamic Layout Detection**: Implement automatic contour/table line detection to support arbitrary electoral roll formats and varying grid dimensions dynamically.
- [ ] **Persistent Distributed Job Queue**: Transition from in-memory `BackgroundTasks` to Redis + Celery/ARQ for distributed horizontal scaling.
- [ ] **Cloud Object Storage Integration**: Add support for S3/GCS buckets for storing input PDFs and exported workbooks.
- [ ] **Docker & CI/CD Pipelines**: Add official `Dockerfile`, `docker-compose.yml`, and GitHub Actions workflow for automated test runs on pull requests.
- [ ] **Batch Processing Queue**: Add multi-file upload queues to the web studio.

---

## License

This project is licensed under the **MIT License**. See the [LICENSE](LICENSE) file for details.
