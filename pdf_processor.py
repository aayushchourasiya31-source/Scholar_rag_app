"""
Extracts text from an uploaded PDF page-by-page, then splits it into
overlapping chunks suitable for embedding, tracking source page numbers.
"""
from pypdf import PdfReader
from config import CHUNK_SIZE, CHUNK_OVERLAP


def extract_pages(file_path: str) -> list[dict]:
    reader = PdfReader(file_path)
    pages = []
    for i, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        pages.append({"page": i, "text": text.strip()})
    return pages


def chunk_pages(pages: list[dict]) -> list[dict]:
    chunks = []
    chunk_index = 0
    for page_data in pages:
        page_num = page_data["page"]
        text = page_data["text"]
        if not text:
            continue
        start = 0
        while start < len(text):
            end = start + CHUNK_SIZE
            chunk_text = text[start:end].strip()
            if chunk_text:
                chunks.append({"chunk_id": str(chunk_index), "page": page_num, "text": chunk_text})
                chunk_index += 1
            start += CHUNK_SIZE - CHUNK_OVERLAP
    return chunks


def get_full_text(pages: list[dict]) -> str:
    return "\n\n".join(p["text"] for p in pages if p["text"])


def process_pdf(file_path: str) -> dict:
    pages = extract_pages(file_path)
    chunks = chunk_pages(pages)
    return {
        "pages": pages, "chunks": chunks,
        "num_pages": len(pages), "num_chunks": len(chunks),
        "full_text": get_full_text(pages),
    }
