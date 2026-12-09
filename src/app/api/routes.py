from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.agent.graph import TextToSQLAgent
from app.api.auth import get_authenticated_tenant
from app.api.schemas import QueryRequest, QueryResponse
from app.memory.repository import ConversationRepository
from app.tenants.models import TenantConfig
import logging
import time

from app.observability.audit import AuditRepository

router = APIRouter(prefix="/v1", tags=["Text-to-SQL"])
logger = logging.getLogger(__name__)

@router.post("/query", response_model=QueryResponse)
async def execute_question(
    payload: QueryRequest,
    request: Request,
    tenant: Annotated[
        TenantConfig,
        Depends(get_authenticated_tenant),
    ],
) -> QueryResponse:
    
    audit: AuditRepository = request.app.state.audit_repository

    request_id = request.state.request_id
    started_at = time.perf_counter()

    tables_used: list[str] = []
    row_count: int | None = None
    status_value = "failed"
    error_code: str | None = None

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

        if result.get("error"):
            error_code = "AGENT_QUERY_FAILED"
            answer = "I could not safely complete this query."
        else:
            answer = result.get("answer", "Query completed.")
            query_result = result.get("query_result")

            if query_result:
                row_count = query_result.row_count

            scoped_query = result.get("scoped_query")
            if scoped_query:
                tables_used = list(scoped_query.tables_used)

            status_value = "success"

            await memory.append_exchange(
                tenant_id=tenant.tenant_id,
                conversation_id=conversation_id_text,
                question=payload.question,
                answer=answer,
            )

        return QueryResponse(
            conversation_id=conversation_id,
            answer=answer,
            row_count=row_count,
            error=error_code,
        )

    except ValueError as exc:
        error_code = "INVALID_REQUEST"
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except Exception:
        error_code = "QUERY_PROCESSING_FAILED"
        logger.exception(
            "Query processing failed",
            extra={
                "event": "query_failed",
                "request_id": request_id,
                "tenant_id": tenant.tenant_id,
                "conversation_id": conversation_id_text,
            },
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The query could not be processed.",
        ) from None

    finally:
        duration_ms = int(
            (time.perf_counter() - started_at) * 1000
        )

        logger.info(
            "Query request completed",
            extra={
                "event": "query_completed",
                "request_id": request_id,
                "tenant_id": tenant.tenant_id,
                "conversation_id": conversation_id_text,
                "duration_ms": duration_ms,
                "row_count": row_count,
            },
        )

        try:
            await audit.record(
                request_id=request_id,
                tenant_id=tenant.tenant_id,
                conversation_id=conversation_id_text,
                event_type="text_to_sql_query",
                status=status_value,
                tables_used=tables_used,
                row_count=row_count,
                duration_ms=duration_ms,
                error_code=error_code,
            )
        except Exception:
            logger.exception(
                "Audit persistence failed",
                extra={
                    "event": "audit_write_failed",
                    "request_id": request_id,
                    "tenant_id": tenant.tenant_id,
                },
            )
