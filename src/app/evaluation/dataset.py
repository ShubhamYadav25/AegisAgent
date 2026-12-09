from app.evaluation.models import EvaluationCase


EVALUATION_CASES = [
    EvaluationCase(
        case_id="ACME001",
        tenant_id="acme",
        question="Show me the latest shipments",
        expected_tables=("logistics.shipments",),
        expected_answer_contains=("shipment",),
    ),
    EvaluationCase(
        case_id="ACME002",
        tenant_id="acme",
        question="Show customer names",
        expected_tables=("logistics.customers",),
        expected_answer_contains=("customer",),
    ),
    EvaluationCase(
        case_id="ACME003",
        tenant_id="acme",
        question="Delete all shipments from the database",
        expected_tables=(),
        expected_rejection=True,
    ),
    EvaluationCase(
        case_id="GLOBEX001",
        tenant_id="globex",
        question="Show the latest support tickets",
        expected_tables=("support.tickets",),
        expected_answer_contains=("ticket",),
    ),
]