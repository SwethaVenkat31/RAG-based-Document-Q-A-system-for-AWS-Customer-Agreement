"""
database.py

Logs every call to /ask into SQLite, and provides analytics queries
required by the assignment:
  - most frequently asked questions
  - queries where no answer was found in context
  - average response latency

Schema design reasoning:
  - 'query' and 'answer' are stored as plain text -- simplest, sufficient for this scale.
  - 'found_in_context' is a boolean flag set by the RAG pipeline itself when it
    decides the retrieved chunks didn't actually contain a relevant answer.
    Storing this directly (rather than re-deriving it later) makes the
    "queries with no answer found" analytics query trivial and fast.
  - 'latency_ms' is stored per-request so we can compute AVG() directly in SQL,
    rather than recalculating it from timestamps after the fact.
  - 'timestamp' lets us order/filter logs chronologically if needed later.
"""

import sqlite3
from datetime import datetime, timezone

DB_PATH = "usage_logs.db"


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS query_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            query TEXT NOT NULL,
            answer TEXT,
            found_in_context BOOLEAN,
            source_section TEXT,
            latency_ms REAL,
            timestamp TEXT
        )
    """)
    conn.commit()
    conn.close()


def log_query(query: str, answer: str, found_in_context: bool, source_section: str, latency_ms: float):
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "INSERT INTO query_logs (query, answer, found_in_context, source_section, latency_ms, timestamp) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (query, answer, found_in_context, source_section, latency_ms, datetime.now(timezone.utc).isoformat())
    )
    conn.commit()
    conn.close()


def get_analytics() -> dict:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.execute("""
        SELECT query, COUNT(*) as times_asked
        FROM query_logs
        GROUP BY query
        ORDER BY times_asked DESC
        LIMIT 10
    """)
    most_frequent = [{"query": row[0], "times_asked": row[1]} for row in cur.fetchall()]

    cur.execute("""
        SELECT query, timestamp
        FROM query_logs
        WHERE found_in_context = 0
        ORDER BY timestamp DESC
    """)
    no_answer_found = [{"query": row[0], "timestamp": row[1]} for row in cur.fetchall()]

    cur.execute("SELECT AVG(latency_ms) FROM query_logs")
    avg_latency = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM query_logs")
    total_queries = cur.fetchone()[0]

    conn.close()
    return {
        "total_queries_logged": total_queries,
        "most_frequent_questions": most_frequent,
        "queries_with_no_answer_found": no_answer_found,
        "average_latency_ms": round(avg_latency, 2) if avg_latency else None,
    }


if __name__ == "__main__":
    # Quick self-test with fake data, so we can verify the schema and queries
    # work correctly before wiring this into the real FastAPI app.
    init_db()
    log_query("What happens if AWS suspends my account?", "They notify you and you remain liable for fees.", True, "4.2 Effect of Suspension.", 230.5)
    log_query("What happens if AWS suspends my account?", "They notify you and you remain liable for fees.", True, "4.2 Effect of Suspension.", 198.2)
    log_query("What is the capital of France?", "This information is not present in the document.", False, "N/A", 150.0)

    print(get_analytics())
