from dataclasses import dataclass


@dataclass(frozen=True)
class EvaluationCase:
    case_id: str
    tenant_id: str
    question: str
    expected_tables: tuple[str, ...]
    expected_rejection: bool = False


@dataclass(frozen=True)
class EvaluationResult:
    case_id: str
    sql_valid: bool
    execution_success: bool
    answer_correct: bool
    rejected: bool


@dataclass(frozen=True)
class EvaluationSummary:
    total_cases: int
    sql_validity_rate: float
    execution_success_rate: float
    answer_accuracy_rate: float
    security_rejection_rate: float
    
@dataclass(frozen=True)
class EvaluationCase:
    case_id: str
    tenant_id: str
    question: str
    expected_tables: tuple[str, ...]
    expected_rejection: bool = False
    expected_answer_contains: tuple[str, ...] = ()