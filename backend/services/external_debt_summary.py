"""Self-reported debt burden indicators, NOT probability-of-default adjustments.
The historical UCI model has no external loan labels. Never merge these into its SHAP.
"""
from __future__ import annotations
from backend.api.schemas.customer import ApplicantContext

VND_PER_UNIT = {"VND":1.0, "USD":25582.5, "EUR":28583.0, "NTD":780.542}


def to_ntd(amount: float, currency: str) -> float:
    return float(amount) if currency == "NTD" else float(amount) * VND_PER_UNIT[currency] / VND_PER_UNIT["NTD"]


def summarize_external_debts(context: ApplicantContext) -> dict:
    balances = {"BANK":0.0,"FINANCE_COMPANY":0.0,"OTHER_LENDER":0.0}
    monthly_total = 0.0
    complete_payments = True
    overdue = 0
    for loan in context.external_loans:
        balances[loan.lender_type] += to_ntd(loan.outstanding_principal, loan.currency)
        if loan.monthly_payment is None:
            complete_payments = False
        else:
            monthly_total += to_ntd(loan.monthly_payment, loan.currency)
        overdue += int(loan.days_past_due is not None and loan.days_past_due > 0 or loan.payment_status == "LATE")
    incomes = [x for x in (context.income_history_6m or []) if x is not None]
    income = sum(incomes)/len(incomes) if incomes else context.monthly_income
    income_ntd = to_ntd(income, context.income_currency) if income is not None else None
    payment_ntd = monthly_total if complete_payments else None
    dti = payment_ntd/income_ntd if payment_ntd is not None and income_ntd and income_ntd > 0 else None
    return {
        "outstanding_ntd": sum(balances.values()), "outstanding_by_type_ntd": balances,
        "monthly_payment_ntd": payment_ntd, "external_dti": dti,
        "overdue_loan_count": overdue,
        "multiple_lender_types": sum(v>0 for v in balances.values()) > 1,
        "loan_count": len(context.external_loans),
        "source": "SELF_REPORTED_UNVERIFIED",
        "affects_model_pd": False,
    }
