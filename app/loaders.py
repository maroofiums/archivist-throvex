"""Turn uploaded files into [(page_number, text)]."""
import io
from pypdf import PdfReader


def load_pages(filename: str, data: bytes) -> list[tuple[int, str]]:
    name = filename.lower()
    if name.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(data))
        return [(i + 1, (p.extract_text() or "")) for i, p in enumerate(reader.pages)]
    if name.endswith(".docx"):
        from docx import Document
        doc = Document(io.BytesIO(data))
        return [(1, "\n".join(p.text for p in doc.paragraphs))]
    if name.endswith((".txt", ".md", ".csv", ".log")):
        return [(1, data.decode("utf-8", errors="ignore"))]
    raise ValueError(f"Unsupported file type: {filename} (use PDF, DOCX, TXT, MD)")
