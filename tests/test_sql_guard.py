from pathlib import Path

import pytest

from app.sql.guard import SQLGuard, SQLGuardError
from app.tenants.registry import TenantRegistry


@pytest.fixture
def tenant():
    registry = TenantRegistry.from_directory(
        Path("config/tenants")
    )
    return registry.get("acme")


@pytest.fixture
def guard():
    return SQLGuard()


def test_valid_select_is_accepted(guard, tenant):

    sql = """
        SELECT s.shipment_id, s.status
        FROM logistics.shipments AS s
        WHERE s.status = 'delivered'
    """

    result = guard.validate(sql, tenant)

    assert result.tenant_id == "acme"
    assert result.tables_used == ("logistics.shipments",)


def test_unauthorized_schema_is_rejected(guard, tenant):

    sql = """
        SELECT t.ticket_id
        FROM support.tickets AS t
    """

    with pytest.raises(SQLGuardError, match="not allowed"):
        guard.validate(sql, tenant)


def test_unauthorized_table_is_rejected(guard, tenant):

    sql = """
        SELECT s.shipment_id
        FROM logistics.payments AS s
    """

    with pytest.raises(SQLGuardError, match="not allowed"):
        guard.validate(sql, tenant)


def test_unqualified_table_is_rejected(guard, tenant):

    sql = """
        SELECT s.shipment_id
        FROM shipments AS s
    """

    with pytest.raises(SQLGuardError, match="specify its schema"):
        guard.validate(sql, tenant)


def test_unqualified_column_is_rejected(guard, tenant):

    sql = """
        SELECT shipment_id
        FROM logistics.shipments AS s
    """

    with pytest.raises(SQLGuardError, match="qualified"):
        guard.validate(sql, tenant)


def test_unauthorized_column_is_rejected(guard, tenant):

    sql = """
        SELECT s.password
        FROM logistics.shipments AS s
    """

    with pytest.raises(SQLGuardError, match="not allowed"):
        guard.validate(sql, tenant)


def test_wildcard_is_rejected(guard, tenant):

    sql = """
        SELECT *
        FROM logistics.shipments AS s
    """

    with pytest.raises(SQLGuardError, match="Wildcard"):
        guard.validate(sql, tenant)


def test_delete_is_rejected(guard, tenant):

    sql = """
        DELETE FROM logistics.shipments
    """

    with pytest.raises(SQLGuardError, match="Only SELECT"):
        guard.validate(sql, tenant)


def test_multiple_statements_are_rejected(guard, tenant):

    sql = """
        SELECT s.status
        FROM logistics.shipments AS s;

        DELETE FROM logistics.shipments;
    """

    with pytest.raises(SQLGuardError, match="one SQL statement"):
        guard.validate(sql, tenant)


def test_nested_select_is_rejected(guard, tenant):

    sql = """
        SELECT s.shipment_id
        FROM logistics.shipments AS s
        WHERE s.customer_id IN (
            SELECT c.customer_id
            FROM logistics.customers AS c
        )
    """

    with pytest.raises(SQLGuardError, match="Nested SELECT"):
        guard.validate(sql, tenant)


def test_blocked_function_is_rejected(guard, tenant):

    sql = """
        SELECT pg_sleep(10)
        FROM logistics.shipments AS s
    """

    with pytest.raises(SQLGuardError, match="not allowed"):
        guard.validate(sql, tenant)