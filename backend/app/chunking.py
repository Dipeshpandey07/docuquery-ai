"""Turns uploaded files into small, page-labelled chunks."""

from dataclasses import dataclass
from io import BytesIO

from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

CHUNK_SIZE = 900
CHUNK_OVERLAP = 150


@dataclass(frozen=True)
class Chunk:
    source: str
    page: int
    text: str


def read_pages(filename: str, data: bytes) -> list[str]:
    name = filename.lower()
    if name.endswith(".pdf"):
        return [page.extract_text() or "" for page in PdfReader(BytesIO(data)).pages]
    if name.endswith((".txt", ".md")):
        return [data.decode("utf-8", errors="replace")]
    raise ValueError("Only PDF, TXT and MD files are supported.")


def split_document(filename: str, data: bytes) -> list[Chunk]:
    splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)
    chunks = [
        Chunk(source=filename, page=number, text=text)
        for number, page in enumerate(read_pages(filename, data), start=1)
        for text in splitter.split_text(page)
        if text.strip()
    ]
    if not chunks:
        raise ValueError("No readable text found. Scanned PDFs need OCR first.")
    return chunks
