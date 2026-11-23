"""VAT rates per country. Imports invoice for the Invoice type: a cycle the module map should flag."""
from __future__ import annotations

from billing import invoice  # noqa: F401  (cycle: invoice imports tax)

RATES = {"PL": 23, "DE": 19, "FR": 20, "NL": 21}


def rate(country: str) -> int:
    try:
        return RATES[country.upper()]
    except KeyError:
        raise ValueError(f"no VAT rate for {country!r}") from None


def vat_cents(net_cents: int, country: str) -> int:
    return round(net_cents * rate(country) / 100)
