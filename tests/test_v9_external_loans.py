import pytest
from pydantic import ValidationError
from backend.api.schemas.customer import ApplicantContext, ExternalLoan
from backend.services.external_debt_summary import summarize_external_debts


def loan(kind, balance=10000, **kw):
    return ExternalLoan(lender_type=kind, currency="NTD", outstanding_principal=balance, **kw)


def test_multiple_lenders_combined_and_burden():
    c=ApplicantContext(income_currency="NTD",income_history_6m=[10000]*6,
        external_loans=[loan("BANK",10000,monthly_payment=1000, payment_status="ON_TIME", days_past_due=0),
                        loan("FINANCE_COMPANY",5000,monthly_payment=500, payment_status="LATE",days_past_due=5)])
    s=summarize_external_debts(c)
    assert s['outstanding_ntd']==15000
    assert s['monthly_payment_ntd']==1500
    assert s['external_dti']==pytest.approx(.15)
    assert s['multiple_lender_types'] is True
    assert s['overdue_loan_count']==1
    assert s['affects_model_pd'] is False


def test_missing_monthly_payment_dti_not_invented():
    c=ApplicantContext(monthly_income=20000,income_currency='NTD',external_loans=[loan('BANK')])
    assert summarize_external_debts(c)['external_dti'] is None


def test_validation_rejects_inconsistent_or_negative():
    for kwargs in [dict(annual_interest_pct=-1),dict(days_past_due=10,payment_status='ON_TIME'),
                   dict(missed_payments_6m=7),dict(monthly_payment=-3)]:
        with pytest.raises(ValidationError): loan('BANK',**kwargs)


def test_rejects_invalid_lender_and_excess_loans():
    with pytest.raises(ValidationError): loan('UNRECOGNIZED')
    with pytest.raises(ValidationError): ApplicantContext(external_loans=[loan('BANK')]*21)


def test_ntd_is_base_and_currency_conversion():
    from backend.services.external_debt_summary import to_ntd
    assert to_ntd(100,'NTD')==100
    assert to_ntd(780.542,'VND')==pytest.approx(1)
