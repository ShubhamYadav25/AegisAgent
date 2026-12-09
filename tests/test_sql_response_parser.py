
import pytest

from app.agent.sql_parser import (
    SQLResponseError,
    extract_sql_response,
)


def test_extracts_plain_sql() -> None:
    sql = "SELECT s.shipment_id FROM logistics.shipments AS s"

    assert extract_sql_response(sql) == sql


def test_extracts_markdown_sql() -> None:
    response = """
```sql
SELECT s.shipment_id
FROM logistics.shipments AS s
```
"""

    result = extract_sql_response(response)

    assert result.startswith("SELECT")
    assert "logistics.shipments" in result


def test_rejects_empty_response() -> None:
    with pytest.raises(SQLResponseError, match="empty"):
        extract_sql_response("  ")


def test_rejects_explanation_with_sql() -> None:
    response = """
Here is the SQL:
SELECT s.shipment_id
FROM logistics.shipments AS s
"""

    with pytest.raises(SQLResponseError, match="SELECT"):
        extract_sql_response(response)


def test_rejects_delete_statement() -> None:
    with pytest.raises(SQLResponseError, match="SELECT"):
        extract_sql_response(
            "DELETE FROM logistics.shipments"
        )


def test_rejects_cte() -> None:
    response = """
WITH recent AS (
    SELECT shipment_id FROM logistics.shipments
)
SELECT * FROM recent
"""

    with pytest.raises(SQLResponseError, match="SELECT"):
        extract_sql_response(response)


def test_rejects_multiple_code_blocks() -> None:
    response = """
```sql
SELECT 1
```

```sql
SELECT 2
```
"""

    with pytest.raises(SQLResponseError, match="code block"):
        extract_sql_response(response)
