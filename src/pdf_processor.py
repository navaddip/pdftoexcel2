"""PDF Processor: Extracts native embedded raster images directly via PyMuPDF."""

import io
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union
import numpy as np
from PIL import Image
import pymupdf  # PyMuPDF


class PDFProcessor:
    """Extracts raw embedded raster page images from Electoral Roll PDFs."""

    def __init__(self, pdf_path: Union[str, Path]):
        self.pdf_path = Path(pdf_path)
        if not self.pdf_path.exists():
            raise FileNotFoundError(f"PDF file not found: {self.pdf_path}")
        self.doc = pymupdf.open(str(self.pdf_path))
        self.total_pages = len(self.doc)

    def __len__(self) -> int:
        return self.total_pages

    def close(self):
        """Close the PDF document handle."""
        if hasattr(self, "doc") and self.doc:
            self.doc.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def get_native_page_image(self, page_index: int) -> Tuple[Image.Image, Dict[str, Union[int, str]]]:
        """
        Extract native embedded raster image for a given page index (0-indexed).
        Falls back to page pixmap rendering only if no embedded raster image is found.
        """
        if page_index < 0 or page_index >= self.total_pages:
            raise IndexError(f"Page index {page_index} out of range (0..{self.total_pages-1})")

        page = self.doc[page_index]
        image_list = page.get_images(full=True)

        meta = {
            "page_num": page_index + 1,
            "extraction_method": "embedded_raster",
            "format": "RGB",
            "width": 0,
            "height": 0,
        }

        if image_list:
            # Use the largest image on the page (the full page raster)
            largest_image = None
            max_pixels = 0
            for img_info in image_list:
                xref = img_info[0]
                base_image = self.doc.extract_image(xref)
                image_bytes = base_image["image"]
                width = base_image["width"]
                height = base_image["height"]
                pixels = width * height
                if pixels > max_pixels:
                    max_pixels = pixels
                    largest_image = (image_bytes, width, height, base_image.get("ext", "png"))

            if largest_image:
                img_bytes, width, height, ext = largest_image
                pil_img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
                meta["width"] = pil_img.width
                meta["height"] = pil_img.height
                meta["format"] = ext
                return pil_img, meta

        # Fallback: render pixmap at 1.0 zoom (native PDF page dimensions)
        pix = page.get_pixmap(dpi=150)
        img_bytes = pix.tobytes("png")
        pil_img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        meta["extraction_method"] = "rendered_pixmap"
        meta["width"] = pil_img.width
        meta["height"] = pil_img.height
        return pil_img, meta

    def get_page_text(self, page_index: int) -> str:
        """Extract any underlying vector text if present (e.g. For hybrid PDFs)."""
        if 0 <= page_index < self.total_pages:
            return self.doc[page_index].get_text("text")
        return ""
