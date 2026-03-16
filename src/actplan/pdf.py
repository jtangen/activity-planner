"""Text extraction from uploaded reading files (PDF, text, markdown)."""

import fitz  # PyMuPDF

ALLOWED_EXTENSIONS = {".pdf", ".txt", ".md", ".markdown", ".text"}


def extract_text(file_bytes: bytes, filename: str) -> str:
    """Extract text from a reading file based on its extension."""
    ext = _ext(filename)
    if ext == ".pdf":
        return _extract_pdf(file_bytes)
    if ext in (".txt", ".md", ".markdown", ".text"):
        return file_bytes.decode("utf-8", errors="replace")
    raise ValueError(f"Unsupported file type: {ext}")


def is_allowed(filename: str) -> bool:
    return _ext(filename) in ALLOWED_EXTENSIONS


def _ext(filename: str) -> str:
    return "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def _extract_pdf(pdf_bytes: bytes) -> str:
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    pages = []
    for page in doc:
        pages.append(page.get_text())
    doc.close()
    return "\n\n".join(pages)
