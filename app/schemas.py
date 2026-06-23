from pydantic import BaseModel
from typing import List, Optional


class AskRequest(BaseModel):
    query: str


class AskResponse(BaseModel):
    answer: str
    found_in_context: bool
    source_sections: List[str]
    latency_ms: float


class IngestResponse(BaseModel):
    message: str
    total_chunks: int


class FrequentQuestion(BaseModel):
    query: str
    times_asked: int


class NoAnswerQuery(BaseModel):
    query: str
    timestamp: str


class AnalyticsResponse(BaseModel):
    total_queries_logged: int
    most_frequent_questions: List[FrequentQuestion]
    queries_with_no_answer_found: List[NoAnswerQuery]
    average_latency_ms: Optional[float]
