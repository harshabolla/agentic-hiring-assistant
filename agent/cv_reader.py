from collections.abc import Callable
from pathlib import Path
import subprocess

import pymupdf


MIN_NATIVE_WORDS = 12
OCR_DPI = 220
OCR_TIMEOUT_SECONDS = 30


def _ocr_page(page: pymupdf.Page) -> str:
    """Render one PDF page and return the text Tesseract recognizes."""
    image = page.get_pixmap(dpi=OCR_DPI, alpha=False).tobytes("png")

    try:
        result = subprocess.run(
            ["tesseract", "stdin", "stdout", "-l", "eng"],
            input=image,
            capture_output=True,
            check=True,
            timeout=OCR_TIMEOUT_SECONDS,
        )
    except FileNotFoundError as exc:
        raise RuntimeError("Install Tesseract OCR and add it to PATH.") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"OCR timed out on page {page.number + 1}.") from exc
    except subprocess.CalledProcessError as exc:
        details = exc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"OCR failed on page {page.number + 1}. {details}") from exc

    return result.stdout.decode("utf-8").strip()


def extract_pdf_text(
    path: str | Path,
    on_event: Callable[[dict], None] | None = None,
) -> str:
    """Extract CV text in page order, using OCR on pages with sparse text."""
    page_texts: list[str] = []

    with pymupdf.open(str(path)) as pdf:
        total_pages = len(pdf)
        for index, page in enumerate(pdf, start=1):
            if on_event:
                on_event({
                    "type": "progress",
                    "stage": "reading_pdf",
                    "status": "active",
                    "page": index,
                    "total_pages": total_pages,
                    "message": f"Reading PDF (page {index} of {total_pages})",
                })

            native_text = page.get_text(sort=True).strip()

            if len(native_text.split()) < MIN_NATIVE_WORDS:
                if on_event:
                    on_event({
                        "type": "progress",
                        "stage": "ocr_started",
                        "status": "active",
                        "page": index,
                        "total_pages": total_pages,
                        "message": f"OCR started (page {index} of {total_pages})",
                    })
                native_text = _ocr_page(page) or native_text
                if on_event:
                    on_event({
                        "type": "progress",
                        "stage": "ocr_finished",
                        "status": "completed",
                        "page": index,
                        "total_pages": total_pages,
                        "message": f"OCR finished (page {index} of {total_pages})",
                    })

            if native_text:
                page_texts.append(native_text)

    if not page_texts:
        raise ValueError(f"No readable text found in {Path(path).name}.")

    return "\n\n".join(page_texts)