from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.agent.graph import TextToSQLAgent
from app.api.auth import get_authenticated_tenant
from app.api.schemas import QueryRequest, QueryResponse
from app.tenants.models import TenantConfig

router = APIRouter(prefix="/v1", tags=["Text-to-SQL"])


@router.post(
    "/query",
    response_model=QueryResponse,
)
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

    await limiter.check(tenant.tenant_id)

    try:
        result = await agent.run(
            question=payload.question,
            tenant=tenant,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except Exception:
        # Do not return internal exception details to clients.
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The query could not be processed.",
        ) from None

    if result.get("error"):
        return QueryResponse(
            answer="I could not safely complete this query.",
            error=result["error"],
        )

    query_result = result.get("query_result")

    return QueryResponse(
        answer=result.get("answer", "Query completed."),
        row_count=query_result.row_count if query_result else None,
    )