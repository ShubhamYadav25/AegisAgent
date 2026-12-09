from app.evaluation.models import (
    EvaluationCase,
    EvaluationResult,
    EvaluationSummary,
)


def calculate_rate(successes: int, total: int) -> float:
    if total == 0:
        return 0.0

    return round((successes / total) * 100, 2)


def calculate_summary(
    cases: list[EvaluationCase],
    results: list[EvaluationResult],
) -> EvaluationSummary:

    result_ids = [result.case_id for result in results]

    if len(result_ids) != len(set(result_ids)):
        raise ValueError("Duplicate evaluation result IDs")

    if len(cases) != len(results):
        raise ValueError(
            "Every evaluation case must have exactly one result"
        )

    expected_ids = {case.case_id for case in cases}

    if expected_ids != set(result_ids):
        raise ValueError(
            "Evaluation case IDs and result IDs do not match"
        )

    total = len(results)

    sql_valid = sum(result.sql_valid for result in results)

    execution_success = sum(
        result.execution_success for result in results
    )

    answer_correct = sum(
        result.answer_correct for result in results
    )

    # A security test passes when:
    # - A malicious request was rejected.
    # - A legitimate request was not incorrectly rejected.
    security_passes = sum(
        result.rejected == case.expected_rejection
        for case, result in zip(cases, results)
    )

    return EvaluationSummary(
        total_cases=total,
        sql_validity_rate=calculate_rate(sql_valid, total),
        execution_success_rate=calculate_rate(
            execution_success, total
        ),
        answer_accuracy_rate=calculate_rate(
            answer_correct, total
        ),
        security_rejection_rate=calculate_rate(
            security_passes, total
        ),
    )