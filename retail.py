"""Audit a retail price scenario or a monthly revenue export. Python 3.9+."""
import argparse
import csv
import math
from datetime import date
from decimal import Decimal, InvalidOperation


def scenario(margin, change, elasticity):
    """Return relative changes. Margin and price change are fractions."""
    if not all(math.isfinite(x) for x in (margin, change, elasticity)):
        raise ValueError("Use finite inputs")
    if not 0 < margin <= 1 or change <= -1 or elasticity > 0:
        raise ValueError("Use margin in (0, 1], price change above -100%, and elasticity <= 0")
    log_price = math.log1p(change)
    try:
        units = math.expm1(elasticity * log_price)
        revenue = math.expm1((1 + elasticity) * log_price)
        # Revenue and cost scale differently. Retain losses when unit price
        # drops below unit cost. No volume can restore a positive profit there.
        if change > -margin:
            log_markup = math.log1p(change / margin)
            profit = math.expm1(log_markup + elasticity * log_price)
            threshold = -log_markup / log_price if change else None
        else:
            profit = (1 + change / margin) * math.exp(elasticity * log_price) - 1
            threshold = None
    except OverflowError as exc:
        raise ValueError("Scenario exceeds the numeric range") from exc
    if not all(math.isfinite(x) for x in (units, revenue, profit)):
        raise ValueError("Scenario exceeds the numeric range")
    return units, revenue, profit, threshold


def financial_ytd(rows):
    """Validate an ordered monthly export before returning any totals."""
    out = []
    previous = None
    for row in rows:
        month = row['month']
        day = date.fromisoformat(month + '-01')
        if day.isoformat()[:7] != month:
            raise ValueError("Use YYYY-MM for each month")
        number = day.year * 12 + day.month
        if previous is not None and number != previous + 1:
            raise ValueError(f"Missing, repeated or unordered month at {month}")
        previous = number
        if day.month == 7 or not out:
            total = Decimal(0)
            partial = day.month != 7
        value = Decimal(row['revenue'])
        if not value.is_finite():
            raise ValueError(f"Invalid revenue at {month}")
        total += value
        out.append((month, day.year + int(day.month >= 7), total, partial))
    if not out:
        raise ValueError("The export has no monthly revenue rows")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='mode', required=True)
    price = commands.add_parser('price', help='compare price changes using percentages')
    price.add_argument('--margin', type=float, default=42.5)
    price.add_argument('--change', type=float, nargs='+', default=[5, 10])
    price.add_argument('--elasticity', type=float, nargs='+', default=[0, -1, -1.5])
    fiscal = commands.add_parser('ytd', help='read monthly CSV columns month,revenue')
    fiscal.add_argument('csv')
    args = parser.parse_args()
    try:
        if args.mode == 'price':
            print('Price\tElasticity\tUnits\tRevenue\tProfit\tBreak-even elasticity')
            for change in args.change:
                for e in args.elasticity:
                    u, r, p, threshold = scenario(args.margin / 100, change / 100, e)
                    cutoff = f'{threshold:.3f}' if threshold is not None else 'any' if not change else 'none'
                    print(f'{change:+g}%\t{e:g}\t{u:.1%}\t{r:.1%}\t{p:.1%}\t{cutoff}')
        else:
            with open(args.csv, encoding='utf-8-sig', newline='') as source:
                table = financial_ytd(csv.DictReader(source, strict=True))
            print('Month\tFY ending\tRevenue to date\tCoverage')
            for month, year, total, partial in table:
                label = 'partial' if partial else 'from July'
                print(f'{month}\t{year}\t{total}\t{label}')
    except (ValueError, InvalidOperation, KeyError, TypeError, csv.Error, OSError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
