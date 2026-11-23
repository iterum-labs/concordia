"""Invoices: lines, totals, numbering."""
from __future__ import annotations

from dataclasses import dataclass, field

from billing import tax


@dataclass
class Line:
    description: str
    net_cents: int
    quantity: int = 1


@dataclass
class Invoice:
    number: str
    country: str
    lines: list[Line] = field(default_factory=list)

    def net_cents(self) -> int:
        return sum(line.net_cents * line.quantity for line in self.lines)

    def vat_cents(self) -> int:
        return tax.vat_cents(self.net_cents(), self.country)

    def gross_cents(self) -> int:
        return self.net_cents() + self.vat_cents()


_counter = 0


def next_number(year: int) -> str:
    """Sequential per process; the real sequence lives in the shop database."""
    global _counter
    _counter += 1
    return f"{year}-{_counter:05d}"
