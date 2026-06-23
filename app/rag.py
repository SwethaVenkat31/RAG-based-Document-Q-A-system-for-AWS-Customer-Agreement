import os
import pickle
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer
from groq import Groq

from chunking import chunk_document

EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"
TOP_K = 3
INDEX_PATH = "faiss_index.bin"
CHUNKS_PATH = "chunks.pkl"

_model = None
_index = None
_chunks = None


def _get_model():
    global _model
    if _model is None:
        _model = SentenceTransformer(EMBEDDING_MODEL_NAME)
    return _model


def build_index(pdf_path: str) -> int:
    """Chunks the PDF, embeds every chunk, and builds + saves a FAISS index."""
    chunks = chunk_document(pdf_path)
    model = _get_model()

    texts = [c["text"] for c in chunks]
    embeddings = model.encode(texts, show_progress_bar=True)
    embeddings = np.array(embeddings).astype("float32")

    # Normalize vectors so we can use inner product as cosine similarity
    faiss.normalize_L2(embeddings)

    index = faiss.IndexFlatIP(embeddings.shape[1])
    index.add(embeddings)

    faiss.write_index(index, INDEX_PATH)
    with open(CHUNKS_PATH, "wb") as f:
        pickle.dump(chunks, f)

    return len(chunks)


def _load_index():
    global _index, _chunks
    if _index is None:
        if not os.path.exists(INDEX_PATH):
            raise FileNotFoundError("No index found. Call /ingest first.")
        _index = faiss.read_index(INDEX_PATH)
        with open(CHUNKS_PATH, "rb") as f:
            _chunks = pickle.load(f)
    return _index, _chunks


def retrieve(query: str, k: int = TOP_K):
    """Embeds the query and returns the top-k most similar chunks."""
    index, chunks = _load_index()
    model = _get_model()

    query_emb = model.encode([query]).astype("float32")
    faiss.normalize_L2(query_emb)

    scores, indices = index.search(query_emb, k)
    results = []
    for score, idx in zip(scores[0], indices[0]):
        chunk = chunks[idx]
        results.append({"text": chunk["text"], "section": chunk["section"], "score": float(score)})
    return results


def generate_answer(query: str, retrieved_chunks: list):
    """Builds a context-grounded prompt and calls Groq's LLM to answer.
    Returns (answer_text, found_in_context: bool)."""
    key = os.environ["GROQ_API_KEY"]
    print(f"[CALL-TIME DEBUG] Using key: {key[:10]}... length={len(key)}")
    client = Groq(api_key=os.environ["GROQ_API_KEY"])

    context = "\n\n".join([f"[{c['section']}]\n{c['text']}" for c in retrieved_chunks])

    prompt = f"""You are answering questions ONLY using the context below, taken from the AWS Customer Agreement.

Context:
{context}

Question: {query}

Rules:
- If the answer is clearly present in the context, answer it concisely and accurately.
- If the answer is NOT present in the context, respond EXACTLY with: "NOT_FOUND: This information is not present in the provided document."
- Do not use any outside knowledge. Only use the context above.
"""

    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
    )

    answer = response.choices[0].message.content.strip()
    found_in_context = not answer.startswith("NOT_FOUND")
    if not found_in_context:
        answer = "This information is not present in the provided document."

    return answer, found_in_context
