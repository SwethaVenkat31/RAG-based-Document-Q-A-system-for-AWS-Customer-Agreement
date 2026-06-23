"""
chunking.py

Splits the AWS Customer Agreement PDF into retrieval-ready chunks.

Strategy (3 rules, decided and tested step-by-step):
  Rule 1: Split primarily by numbered legal section headers (e.g. "5.2 Termination.")
          so each chunk usually holds one complete clause.
  Rule 2: If a section-based chunk is still too large (> MAX_WORDS), break it further
          into smaller overlapping pieces (SUB_CHUNK_WORDS, OVERLAP_WORDS), so no
          single chunk dilutes its embedding by mixing multiple unrelated topics.
  Rule 3: If breaking a large chunk leaves a tiny leftover piece (< MIN_TAIL_WORDS),
          merge it backward into the previous piece instead of discarding it --
          in a legal document, even a small leftover fragment could matter.
"""

import fitz
import re

MAX_WORDS = 400
SUB_CHUNK_WORDS = 300
OVERLAP_WORDS = 50
MIN_TAIL_WORDS = 30

SECTION_PATTERN = r'\d+(\.\d+)?\s[A-Z][a-zA-Z\s;]+\.'


def extract_text(pdf_path: str) -> str:
    """Pulls raw text out of every page of the PDF and joins it into one string."""
    doc = fitz.open(pdf_path)
    full_text = ""
    for page in doc:
        full_text += page.get_text()
    return full_text


def _split_with_overlap(text: str, header: str, chunk_size: int, overlap: int, min_tail: int):
    """Rule 2 + Rule 3: cuts a long chunk into overlapping pieces, merging a tiny
    leftover tail backward instead of discarding it."""
    words = text.split()
    pieces = []
    start = 0
    while start < len(words):
        end = start + chunk_size
        piece_words = words[start:end]
        pieces.append(" ".join(piece_words))
        start += chunk_size - overlap

    if len(pieces) >= 2 and len(pieces[-1].split()) < min_tail:
        pieces[-2] = pieces[-2] + " " + pieces[-1]
        pieces.pop()

    return [f"[{header}] {p}" for p in pieces]


def chunk_document(pdf_path: str) -> list[dict]:
    """
    Returns a list of chunks, each as a dict:
      {"chunk_id": int, "section": str, "text": str}
    """
    full_text = extract_text(pdf_path)
    boundaries = [m.start() for m in re.finditer(SECTION_PATTERN, full_text)]
    boundaries.append(len(full_text))

    final_chunks = []
    for i in range(len(boundaries) - 1):
        chunk_text = full_text[boundaries[i]:boundaries[i + 1]].strip()
        word_count = len(chunk_text.split())

        header_match = re.match(SECTION_PATTERN, chunk_text)
        header = header_match.group().strip() if header_match else "Unknown section"

        if word_count <= MAX_WORDS:
            final_chunks.append({"section": header, "text": chunk_text})
        else:
            sub_pieces = _split_with_overlap(chunk_text, header, SUB_CHUNK_WORDS, OVERLAP_WORDS, MIN_TAIL_WORDS)
            for piece in sub_pieces:
                final_chunks.append({"section": header, "text": piece})

    for i, c in enumerate(final_chunks):
        c["chunk_id"] = i

    return final_chunks


if __name__ == "__main__":
    chunks = chunk_document("/mnt/user-data/uploads/AWS_Customer_Agreement.pdf")
    print(f"Total chunks created: {len(chunks)}")
    print(f"\nExample chunk #0:\n{chunks[0]}")
    print(f"\nExample chunk #20:\n{chunks[20]['text'][:200]}...")
