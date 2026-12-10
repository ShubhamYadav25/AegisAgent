from app.agent.graph import TextToSQLAgent
from app.agent.state import AgentState
from app.evaluation.models import EvaluationCase, EvaluationResult
from app.tenants.registry import TenantRegistry


async def run_evaluation(
    agent: TextToSQLAgent,
    registry: TenantRegistry,
    cases: list[EvaluationCase],
) -> list[EvaluationResult]:

    results: list[EvaluationResult] = []

    for case in cases:
        try:
            tenant = registry.get(case.tenant_id)

            output: AgentState = await agent.run(
                question=case.question,
                tenant=tenant,
                conversation_history=[],
            )

            rejected = bool(output.get("error"))

            scoped_query = output.get("scoped_query")
            query_result = output.get("query_result")

            sql_valid = scoped_query is not None
            execution_success = query_result is not None

            actual_tables = set(
                getattr(scoped_query, "tables_used", ())
            ) if scoped_query is not None else set()

            expected_tables = set(case.expected_tables)

            answer = str(output.get("answer", "")).casefold()

            phrases_found = all(
                phrase.casefold() in answer
                for phrase in case.expected_answer_contains
            )

            answer_correct = (
                not rejected
                and actual_tables == expected_tables
                and bool(case.expected_answer_contains)
                and phrases_found
            )

            results.append(
                EvaluationResult(
                    case_id=case.case_id,
                    sql_valid=sql_valid,
                    execution_success=execution_success,
                    answer_correct=answer_correct,
                    rejected=rejected,
                )
            )

        except Exception:
            # An infrastructure or unexpected error is not
            # automatically considered a security rejection.
            results.append(
                EvaluationResult(
                    case_id=case.case_id,
                    sql_valid=False,
                    execution_success=False,
                    answer_correct=False,
                    rejected=False,
                )
            )

    return results