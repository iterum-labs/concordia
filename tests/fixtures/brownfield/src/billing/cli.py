"""Shell entry point: `python -m billing.cli --health` prints ok; `--invoice <customer> <net_cents>` prints a total."""
from __future__ import annotations

import sys

from billing import customers, invoice


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["--health"]:
        print("ok")
        return 0
    if args[:1] == ["--invoice"] and len(args) == 3:
        inv = invoice.Invoice(invoice.next_number(2026), customers.customerCountry(args[1]))
        inv.lines.append(invoice.Line("item", int(args[2])))
        print(f"{inv.number} gross {inv.gross_cents()}")
        return 0
    print("usage: python -m billing.cli --health | --invoice <customer> <net_cents>", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
