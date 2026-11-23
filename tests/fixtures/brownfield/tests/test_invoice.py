import unittest

from billing import invoice


class InvoiceTest(unittest.TestCase):
    def test_gross_adds_vat_for_poland(self):
        inv = invoice.Invoice("2026-00001", "PL", [invoice.Line("mug", 1000, 2)])
        self.assertEqual(inv.net_cents(), 2000)
        self.assertEqual(inv.gross_cents(), 2460)

    def test_numbers_are_sequential(self):
        a, b = invoice.next_number(2026), invoice.next_number(2026)
        self.assertLess(a, b)


if __name__ == "__main__":
    unittest.main()
