"""
main.py

FastAPI backend exposing:
  POST /ingest   - processes and embeds the AWS Customer Agreement PDF
  POST /ask      - answers a question using the RAG pipeline, logs the interaction
  GET  /analytics - returns usage analytics computed via SQL

Run with: uvicorn main:app --reload
"""

import os
import time
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException

load_dotenv(override=True)
print(f"[STARTUP DEBUG] GROQ_API_KEY loaded: {os.environ.get('GROQ_API_KEY', 'NOT SET')[:10]}...")

from schemas import AskRequest, AskResponse, IngestResponse, AnalyticsResponse
import database
import rag

app = FastAPI(title="Vestaff RAG Assignment - AWS Customer Agreement Q&A")

PDF_PATH = "AWS_Customer_Agreement.pdf"


@app.on_event("startup")
def startup():
    database.init_db()


@app.post("/ingest", response_model=IngestResponse)
def ingest():
    try:
        total_chunks = rag.build_index(PDF_PATH)
        return IngestResponse(message="Document ingested successfully.", total_chunks=total_chunks)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {str(e)}")


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest):
    if not request.query or not request.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    start = time.time()
    try:
        retrieved = rag.retrieve(request.query, k=3)
    except FileNotFoundError:
        raise HTTPException(status_code=400, detail="No document has been ingested yet. Call /ingest first.")

    try:
        answer, found = rag.generate_answer(request.query, retrieved)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Answer generation failed: {str(e)}")

    latency_ms = (time.time() - start) * 1000
    source_sections = [c["section"] for c in retrieved] if found else []

    database.log_query(
        query=request.query,
        answer=answer,
        found_in_context=found,
        source_section=", ".join(source_sections) if source_sections else "N/A",
        latency_ms=latency_ms,
    )

    return AskResponse(
        answer=answer,
        found_in_context=found,
        source_sections=source_sections,
        latency_ms=round(latency_ms, 2),
    )


@app.get("/analytics", response_model=AnalyticsResponse)
def analytics():
    return database.get_analytics()
