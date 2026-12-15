import unittest
from decimal import Decimal
from retail import financial_ytd, scenario


class RetailTests(unittest.TestCase):
    def test_published_sensitivity_grid(self):
        cases = [(5, 0, 5, 11.8), (5, -1, 0, 6.4), (5, -1.5, -2.4, 3.9),
                 (10, 0, 10, 23.5), (10, -1, 0, 12.3), (10, -1.5, -4.7, 7.1)]
        for change, e, revenue, profit in cases:
            _, r, p, _ = scenario(.425, change / 100, e)
            self.assertEqual((round(100*r, 1), round(100*p, 1)), (revenue, profit))

    def test_threshold_against_individual_items(self):
        # Two products with different prices, volumes and unit costs.
        sales = [(5, 2, 10), (10, 8, 5)]
        profit = sum((p-c)*q for p,c,q in sales)
        margin = profit / sum(p*q for p,c,q in sales)
        for change in (-.2, .1):
            *_, e = scenario(margin, change, -1)
            adjusted = sum((p*(1+change)-c)*q*(1+change)**e for p,c,q in sales)
            self.assertAlmostEqual(adjusted, profit)

    def test_no_change_and_unprofitable_prices(self):
        self.assertEqual(scenario(.2, 0, -2), (0, 0, 0, None))
        self.assertEqual(scenario(.2, -.2, -1)[2:], (-1, None))
        self.assertLess(scenario(.2, -.3, -1)[2], -1)

    def test_invalid_assumptions(self):
        for args in [(0, .2, -1), (.4, -1, 0), (.3, .1, 2), (.3, float('nan'), -1)]:
            with self.assertRaises(ValueError):
                scenario(*args)

    def test_july_resets_but_january_does_not(self):
        months = [f'2025-{m:02d}' for m in range(6,13)] + ['2026-01']
        rows = financial_ytd([dict(month=m, revenue='1.10') for m in months])
        self.assertTrue(rows[0][-1])
        self.assertEqual(rows[1], ('2025-07', 2026, Decimal('1.10'), False))
        self.assertEqual(rows[-1], ('2026-01', 2026, Decimal('7.70'), False))

    def test_incomplete_exports_fail(self):
        first = dict(month='2025-07', revenue='10')
        for bad in [first, dict(month='2025-09', revenue='1'), dict(month='2025-08', revenue='NaN')]:
            with self.assertRaises(ValueError):
                financial_ytd([first, bad])
