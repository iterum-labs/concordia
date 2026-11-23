"""Customer lookup. Old camelCase names kept for the shop backend; everything else is snake_case."""
from __future__ import annotations

_CUSTOMERS = {
    "c-1": {"name": "Anna Nowak", "country": "PL", "email": "anna@example.com"},
    "c-2": {"name": "Jonas Weber", "country": "DE", "email": "jonas@example.com"},
}


def getCustomer(customer_id: str) -> dict:  # noqa: N802
    return dict(_CUSTOMERS[customer_id])


def customerCountry(customer_id: str) -> str:  # noqa: N802
    return _CUSTOMERS[customer_id]["country"]
