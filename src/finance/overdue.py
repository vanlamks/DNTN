"""User-defined non-compounding demo late fee, not the legal lending rate.

0 days: 100% principal; 1..29 days: 105%; >=30 days: 110% (capped).
This calculation must NOT be used to alter UCI observations/ground truth labels.
"""
from decimal import Decimal, ROUND_HALF_UP


def overdue_amount(principal, days_late):
    if isinstance(days_late, bool) or not isinstance(days_late, int) or days_late < 0:
        raise ValueError('days_late must be a non-negative integer')
    amount = Decimal(str(principal))
    if not amount.is_finite() or amount < 0:
        raise ValueError('principal must be finite and non-negative')
    rate = Decimal('0') if days_late == 0 else Decimal('0.05') if days_late < 30 else Decimal('0.10')
    fee = (amount * rate).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    return {'principal': amount, 'days_late': days_late, 'rate': rate, 'fee': fee,
            'total': amount + fee}
