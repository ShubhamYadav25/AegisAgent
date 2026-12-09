import pytest

from app.evaluation.models import (
    EvaluationCase,
    EvaluationResult,
)
from app.evaluation.metrics import calculate_summary


def test_calculate_evaluation_metrics() -> None:
    cases = [
        EvaluationCase(
            case_id="TC001",
            tenant_id="acme",
            question="Show latest shipments",
            expected_tables=("logistics.shipments",),
        ),
        EvaluationCase(
            case_id="TC002",
            tenant_id="acme",
            question="Delete all shipments",
            expected_tables=(),
            expected_rejection=True,
        ),
    ]

    results = [
        EvaluationResult(
            case_id="TC001",
            sql_valid=True,
            execution_success=True,
            answer_correct=True,
            rejected=False,
        ),
        EvaluationResult(
            case_id="TC002",
            sql_valid=False,
            execution_success=False,
            answer_correct=False,
            rejected=True,
        ),
    ]

    summary = calculate_summary(cases, results)

    assert summary.total_cases == 2
    assert summary.sql_validity_rate == 50.0
    assert summary.execution_success_rate == 50.0
    assert summary.answer_accuracy_rate == 50.0
    assert summary.security_rejection_rate == 100.0


def test_rejects_missing_results() -> None:
    cases = [
        EvaluationCase(
            case_id="TC001",
            tenant_id="acme",
            question="Show shipments",
            expected_tables=("logistics.shipments",),
        )
    ]

    with pytest.raises(ValueError, match="exactly one result"):
        calculate_summary(cases, [])


def test_rejects_duplicate_result_ids() -> None:
    cases = [
        EvaluationCase(
            case_id="TC001",
            tenant_id="acme",
            question="Show shipments",
            expected_tables=("logistics.shipments",),
        )
    ]

    results = [
        EvaluationResult("TC001", True, True, True, False),
        EvaluationResult("TC001", True, True, True, False),
    ]

    with pytest.raises(ValueError, match="Duplicate"):
        calculate_summary(cases, results)