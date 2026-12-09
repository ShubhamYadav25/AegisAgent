from uuid import UUID

from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    conversation_id: UUID | None = None


class QueryResponse(BaseModel):
    conversation_id: UUID
    answer: str
    row_count: int | None = None
    error: str | None = None