# AWS Customer Agreement — RAG Document Q&A System

A Retrieval-Augmented Generation system that answers questions about the AWS Customer Agreement, with a FastAPI backend, SQL-based usage logging, and a Streamlit dashboard.

## Architecture Overview

```
PDF (AWS Customer Agreement)
        |
        v
  chunking.py  -- splits the document into retrieval-ready chunks
        |
        v
  rag.py  -- embeds chunks (MiniLM) and stores them in a FAISS index
        |
        v
  main.py (FastAPI)
    /ingest   -> builds the FAISS index from the PDF
    /ask      -> retrieves top-k chunks, calls Groq LLM, logs to SQLite
    /analytics-> runs SQL aggregation queries over the logs
        |
        v
  streamlit_app.py  -- chat UI + analytics dashboard, calls the API over HTTP
```

## Setup & Run Instructions

1. **Install dependencies**
   ```
   pip install -r requirements.txt
   ```

2. **Set your Groq API key**
  In `app/.env`, fill in your key:
   ```
   GROQ_API_KEY=your_actual_key_here
   ```

3. **Start the backend** (from the `app/` folder)
   ```
   cd app
   uvicorn main:app --reload
   ```
   This starts the API at `http://localhost:8000`.

4. **Ingest the document** (one-time step — builds the FAISS index)
   ```
   curl -X POST http://localhost:8000/ingest
   ```
   Or just click "Ingest document" in the Streamlit UI (step 6).

5. **Run the 30 test queries** (populates realistic analytics data)
   ```
   cd ..
   python test_queries.py
   ```

6. **Start the frontend** (from the `frontend/` folder, in a separate terminal)
   ```
   cd frontend
   streamlit run streamlit_app.py
   ```

7. Open the Streamlit URL shown in the terminal, ask questions in the **Chat** tab, and view usage stats in the **Analytics** tab.

## Key Design Decisions

### Chunking strategy (3 rules)

The AWS Customer Agreement has numbered legal section headers throughout (e.g. `5.2 Termination.`, `1.4 Data Privacy.`). Chunking was designed around this structure rather than blind fixed-size splitting, for three reasons worked through directly against the real document:

1. **Primary split: by section header.** Each chunk usually holds one complete clause. This was tested against the actual document and correctly identified 43 of ~45 section boundaries using a pattern that matches "number, optional sub-number, capital letter, words, period" (e.g. `5.2 Termination.`).

2. **Secondary split: size cap with overlap.** A few sections (notably 11.5, "Disputes," which lists separate arbitration rules for over a dozen countries) ran to 1,700+ words — far too large for one chunk, since a single embedding would end up averaging many unrelated topics (India arbitration rules, Brazil arbitration rules, Japan arbitration rules, etc.), making retrieval less precise for any one of them. Oversized chunks are split into ~300-word pieces with a 50-word overlap, so a clause split across a cut point isn't lost. Each piece keeps its parent section header attached, so a sub-piece still identifies which clause it belongs to.

3. **Tiny leftover handling.** Splitting a large chunk into fixed-size pieces can leave a small leftover fragment at the end (in testing, one fragment was only 6 words). Rather than discarding it — which would silently lose real text from a legal document — it is merged backward into the previous piece.

Result: 56 final chunks from the original ~45 section boundaries, with no text discarded.

### Top-k retrieval

`k=3` chunks are retrieved per query. This balances giving the LLM enough surrounding context to answer accurately against keeping the prompt focused — too high a `k` risks pulling in irrelevant clauses that could distract the model.

### Embedding model

`all-MiniLM-L6-v2` (sentence-transformers) — a lightweight, fast, free model well-suited for semantic similarity on short-to-medium text chunks like these, with no API cost for embedding.

### Hallucination handling

The LLM prompt explicitly restricts answers to the provided context only, and instructs the model to respond with a fixed `NOT_FOUND` marker if the answer isn't present, rather than guessing. The backend checks for this marker and reports `found_in_context: false` to the caller and in the logs — rather than re-deriving this after the fact, the model declares it directly at generation time.

### SQL logging schema

Each `/ask` call logs: the query, the answer, whether it was found in context (boolean), the source section(s) used, the latency in milliseconds, and a timestamp. Storing `found_in_context` directly (rather than re-checking the answer text later) makes the "queries with no answer found" analytics query a simple `WHERE` filter. Storing `latency_ms` per row makes the average latency a simple `AVG()` aggregation, rather than recomputing timing from raw timestamps after the fact.

## A note on AI assistance

Parts of this implementation were built with AI assistance (Claude) as a learning and pair-programming aid — used to work through design tradeoffs (chunking strategy, leftover-fragment handling, schema design) interactively rather than to generate unreviewed code. Every design decision above was reasoned through against the actual document and can be explained and defended directly.
