# billing

Invoices with EU VAT for the shop. A customer buys lines; we price them, apply the country's VAT and emit an
invoice number. Used by the shop backend through `billing.invoice`, and from the shell through `python -m billing.cli`.

Run the tests with `make test`. There is no linter configured; CI runs the tests only.

Known rough edges: `tax` and `invoice` import each other, customer lookups still use the old camelCase names,
and only the invoice module has tests.
