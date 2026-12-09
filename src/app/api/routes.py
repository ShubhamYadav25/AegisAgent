
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.agent.graph import TextToSQLAgent
from app.api.auth import get_authenticated_tenant
from app.api.schemas import QueryRequest, QueryResponse
from app.memory.repository import ConversationRepository
from app.tenants.models import TenantConfig

router = APIRouter(prefix="/v1", tags=["Text-to-SQL"])


@router.post("/query", response_model=QueryResponse)
async def execute_question(
    payload: QueryRequest,
    request: Request,
    tenant: Annotated[
        TenantConfig,
        Depends(get_authenticated_tenant),
    ],
) -> QueryResponse:
    limiter = request.app.state.rate_limiter
    agent: TextToSQLAgent = request.app.state.agent
    memory: ConversationRepository = request.app.state.memory_repository

    await limiter.check(tenant.tenant_id)

    conversation_id: UUID = payload.conversation_id or uuid4()
    conversation_id_text = str(conversation_id)

    # The repository always scopes this read by authenticated tenant.
    history = await memory.load(
        tenant_id=tenant.tenant_id,
        conversation_id=conversation_id_text,
        limit=10,
    )

    history_for_agent = [
        {
            "role": message.role,
            "content": message.content,
        }
        for message in history.messages
    ]

    try:
        result = await agent.run(
            question=payload.question,
            tenant=tenant,
            conversation_history=history_for_agent,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The query could not be processed.",
        ) from None

    if result.get("error"):
        return QueryResponse(
            conversation_id=conversation_id,
            answer="I could not safely complete this query.",
            error=result["error"],
        )

    answer = result.get("answer", "Query completed.")
    query_result = result.get("query_result")

    await memory.append_exchange(
        tenant_id=tenant.tenant_id,
        conversation_id=conversation_id_text,
        question=payload.question,
        answer=answer,
    )

    return QueryResponse(
        conversation_id=conversation_id,
        answer=answer,
        row_count=query_result.row_count if query_result else None,
    )
