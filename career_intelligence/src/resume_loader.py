"""
Resume document ingestion for the Career Intelligence Profile.

This module is intentionally limited to document extraction.
It does not interpret the career information or call an LLM.
"""

from pathlib import Path

from docx import Document
from pypdf import PdfReader


SUPPORTED_EXTENSIONS = {".pdf", ".docx"}


class ResumeDocument:
    """
    Represents a resume after its text has been extracted.
    """

    def __init__(
        self,
        filename: str,
        source_path: str,
        text: str,
    ):
        self.filename = filename
        self.source_path = source_path
        self.text = text


def extract_pdf_text(path: Path) -> str:
    """
    Extract text from a PDF resume.
    """

    reader = PdfReader(path)

    pages = []

    for page in reader.pages:
        text = page.extract_text()

        if text:
            pages.append(text)

    return "\n\n".join(pages).strip()


def extract_docx_text(path: Path) -> str:
    """
    Extract text from a DOCX resume.
    """

    document = Document(path)

    paragraphs = [
        paragraph.text.strip()
        for paragraph in document.paragraphs
        if paragraph.text.strip()
    ]

    return "\n".join(paragraphs).strip()


def load_resume(path: str | Path) -> ResumeDocument:
    """
    Load a PDF or DOCX resume and return its extracted text.
    """

    path = Path(path)

    if not path.exists():
        raise FileNotFoundError(
            f"Resume file not found: {path}"
        )

    extension = path.suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported resume format: {extension}. "
            f"Supported formats: {sorted(SUPPORTED_EXTENSIONS)}"
        )

    if extension == ".pdf":
        text = extract_pdf_text(path)

    else:
        text = extract_docx_text(path)

    if not text:
        raise ValueError(
            f"No text could be extracted from resume: {path.name}"
        )

    return ResumeDocument(
        filename=path.name,
        source_path=str(path),
        text=text,
    )