"""
test_queries.py

Runs 30 test queries against the live /ask endpoint -- a mix of genuinely
answerable questions (based on real clauses in the AWS Customer Agreement)
and a few irrelevant/out-of-scope ones, so the logs table has realistic data
for the analytics endpoint to query.

Run this AFTER starting the FastAPI server and calling /ingest once.
"""

import requests
import time

API_URL = "http://localhost:8000"

# 24 genuinely answerable questions (based on real sections in the document)
answerable_queries = [
    "What happens if AWS suspends my account?",
    "How can I terminate this agreement?",
    "Who is responsible for paying taxes?",
    "What is the notice period for changes to the Services?",
    "Can I assign this agreement to someone else?",
    "What is AWS's responsibility regarding data privacy?",
    "What happens to my content after termination?",
    "How are disputes resolved if I'm in India?",
    "What is the damages cap under this agreement?",
    "Am I responsible for end users' actions?",
    "What language must notices be given in?",
    "How much notice does AWS give before discontinuing a service?",
    "What is the late payment interest rate?",
    "Can AWS access my content?",
    "What are my obligations regarding account security?",
    "What happens if I breach the agreement?",
    "Who owns the rights to suggestions I provide to AWS?",
    "What is the governing law for AWS Inc.?",
    "How long is AWS confidential information protected after the term ends?",
    "What is the process for filing an indemnification claim?",
    "Can I reverse engineer the AWS services?",
    "What happens during the post-termination period?",
    "What is the force majeure clause?",
    "How does AWS bill for fees and charges?",
    "What is the notice period for service level agreement changes?",
    "Are AWS's services provided with any warranty?",
]

# 4 deliberately irrelevant / out-of-scope questions
irrelevant_queries = [
    "What is the capital of France?",
    "How do I cook pasta?",
    "What is the AWS refund policy for a stolen laptop?",
    "Who won the cricket world cup?",
]

all_queries = answerable_queries + irrelevant_queries  # 30 total

if __name__ == "__main__":
    print(f"Running {len(all_queries)} test queries against {API_URL}/ask ...\n")
    for i, q in enumerate(all_queries, 1):
        try:
            res = requests.post(f"{API_URL}/ask", json={"query": q})
            if res.status_code == 200:
                data = res.json()
                status = "FOUND" if data["found_in_context"] else "NOT FOUND"
                print(f"{i}. [{status}] {q}")
            else:
                print(f"{i}. [ERROR {res.status_code}] {q}")
        except Exception as e:
            print(f"{i}. [REQUEST FAILED] {q} -- {e}")
        time.sleep(0.5)  # small pause so we don't hammer the free API tier

    print("\nDone. Now check GET /analytics to see the results.")
